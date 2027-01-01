"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE DIALECT OF GITHUB ACTIONS ('service.py'; spec/88 section 5).

MEASURED, 2026-12-31 and 2027-01-01 (the notes of intend/88):
    start     is given a branch or a tag, never a bare commit, and answers the
              number of the run at once ('return_run_details'). A workflow that
              has neither stood on the default branch nor run: 404
    cancel    409 right after the start, and 409 after the end
    artifact  302 to another machine, which refuses whoever shows the token

THE NAMES of the workflow's file, its host job and its result are those of the
template ('template/github.yml').
______________________________________________________________________________
"""
import io
import json
import urllib.parse
import zipfile

from .service import (CServiceRun, CServiceState, E_ServiceFault,
                      E_ServiceStage, Service, written_file)

URL_DEFAULT   = "https://api.github.com"
WORKFLOW_FILE = "hwut.yml"
HOST_JOB      = "JOB_RUN_HOST"
ARTIFACT      = "RESULT"
REPORT_NAME   = "result.report"
PAGE_SIZE     = 100
JSON_HEADER   = {"Accept":               "application/vnd.github+json",
                 "X-GitHub-Api-Version": "2022-11-28"}


class ServiceGithub(Service):
    """The workflow 'hwut.yml' of 'repository' ('<owner>/<name>')."""
    KIND           = "github"
    TOKEN_VARIABLE = "GH_TOKEN"

    def __init__(self, repository, token, url=URL_DEFAULT):
        super().__init__(url, token)
        self._repository = repository
        self._base       = "/repos/%s" % urllib.parse.quote(repository)

    def _authorization(self):
        """RETURN: str, as 'Service' wants it."""
        return "Bearer %s" % self._token

    def _not_now_f(self, answer, header_db):
        """RETURN: bool, as 'Service' wants it; GitHub says 403 also to one who
        has asked too often."""
        return super()._not_now_f(answer, header_db) \
               or answer.code == 500 \
               or (answer.code == 403
                   and (header_db["Retry-After"] is not None
                        or header_db["X-RateLimit-Remaining"] == "0"))

    def ref_of(self, commit):
        """RETURN: as 'Service.ref_of': 'refs/heads/<branch>' or, where no
        branch has 'commit' as its head, 'refs/tags/<tag>'. The full name, for
        a tag may be called as a branch is."""
        answer, fault = self._asked("%s/commits/%s/branches-where-head"
                                    % (self._base, commit),
                                    header_db=JSON_HEADER)
        if fault is not None: return None, fault
        if answer.code != 422:                        # 422: no such commit
            branch_list, fault = self._listed(answer, None,
                                              "the branches at %s"
                                              % commit[:12])
            if fault is not None: return None, fault
            for branch in branch_list:
                if branch.get("name"):
                    return "refs/heads/%s" % branch["name"], None
            tag_list, fault = self._all("/tags", None, "the tags")
            if fault is not None: return None, fault
            for tag in tag_list:
                if (tag.get("commit") or {}).get("sha") == commit \
                   and tag.get("name"):
                    return "refs/tags/%s" % tag["name"], None
        return None, self._fault(
            E_ServiceFault.NO_REF,
            "no branch and no tag of '%s' has %s as its head, and GitHub "
            "starts nothing else => git push <remote> HEAD:<branch>"
            % (self._repository, commit[:12]))

    def start(self, ref, field_db):
        """RETURN: as 'Service.start'."""
        what = "start '%s' on '%s'" % (WORKFLOW_FILE, ref)
        answer, fault = self._asked(
            "%s/actions/workflows/%s/dispatches" % (self._base, WORKFLOW_FILE),
            json.dumps({"ref": ref, "inputs": field_db,
                        "return_run_details": True}).encode(),
            {**JSON_HEADER, "Content-Type": "application/json"})
        if fault is not None: return None, fault
        if answer.code // 100 != 2: return None, self._fault_of(answer, what)
        data   = answer.data()
        number = data.get("workflow_run_id") if isinstance(data, dict) \
                 else None
        if not isinstance(number, int):
            return None, self._odd("the number of the run that it started",
                                   answer)
        return CServiceRun(number, str(data.get("html_url") or "")), None

    def state(self, run):
        """RETURN: as 'Service.state'."""
        answer, fault = self._asked(self._run_path(run),
                                    header_db=JSON_HEADER)
        if fault is not None: return None, fault
        what = "run %i" % run.number
        if answer.code != 200: return None, self._fault_of(answer, what)
        data = answer.data()
        if not isinstance(data, dict) or not isinstance(data.get("status"),
                                                        str):
            return None, self._odd("how far %s is" % what, answer)
        job_list, fault = self._all("/actions/runs/%i/jobs" % run.number,
                                    "jobs", "the jobs of %s" % what)
        if fault is not None: return None, fault
        ended_f = data["status"] == "completed"
        begun_f = data["status"] == "in_progress" \
                  or any(job.get("status") != "queued" for job in job_list)
        result  = data.get("conclusion") if ended_f else None
        return CServiceState(
            run      = CServiceRun(run.number,
                                   str(data.get("html_url") or run.address)),
            stage    = E_ServiceStage.ENDED   if ended_f else
                       E_ServiceStage.RUNNING if begun_f else
                       E_ServiceStage.WAITING,
            done_set = frozenset(
                           name for name in
                           (_host_of(job.get("name")) for job in job_list
                            if job.get("status") == "completed")
                           if name is not None),
            result   = result,
            good_f   = result == "success",
            cancel_f = result == "cancelled",
            revision = data.get("head_sha")), None

    def cancel(self, run):
        """RETURN: as 'Service.cancel'."""
        answer, fault = self._asked(self._run_path(run) + "/cancel",
                                    header_db=JSON_HEADER, post_f=True)
        if fault is not None: return None, fault
        what = "cancel run %i" % run.number
        if answer.code == 202: return True, None
        if answer.code == 409:
            return None, self._fault(E_ServiceFault.NOT_NOW, "%s: %s"
                                     % (what, self._said_by(answer)))
        return None, self._fault_of(answer, what)

    def fetch(self, run, path):
        """RETURN: as 'Service.fetch'. Of the archive that GitHub hands out one
        file is read, by its name; nothing is unpacked."""
        what = "the result of run %i" % run.number
        artifact_list, fault = self._all("/actions/runs/%i/artifacts"
                                         % run.number, "artifacts", what)
        if fault is not None: return None, fault
        #  The newest: a run that was started again has one of each time.
        number_list = [item["id"] for item in artifact_list
                       if item.get("name") == ARTIFACT
                       and not item.get("expired")
                       and isinstance(item.get("id"), int)]
        if not number_list:
            return None, self._fault(E_ServiceFault.NOT_THERE,
                                     "%s: the run left none" % what)
        answer, fault = self._asked("%s/actions/artifacts/%i/zip"
                                    % (self._base, max(number_list)),
                                    header_db=JSON_HEADER)
        if fault is not None: return None, fault
        if answer.code != 302 or not answer.location:
            return None, self._fault_of(answer, what)
        answer, fault = self._asked_elsewhere(answer.location)
        if fault is not None: return None, fault
        if answer.code != 200: return None, self._fault_of(answer, what)
        try:
            with zipfile.ZipFile(io.BytesIO(answer.body)) as archive:
                content = archive.read(REPORT_NAME)
        except (zipfile.BadZipFile, KeyError, OSError, ValueError) as error:
            return None, self._fault(E_ServiceFault.ODD, "%s: %s"
                                     % (what, error))
        written_file(path, content)
        return path, None

    def cancel_line(self, run):
        """RETURN: as 'Service.cancel_line'."""
        return "curl -X POST -H \"Authorization: Bearer $%s\" %s%s/cancel" \
               % (self.TOKEN_VARIABLE, self._url, self._run_path(run))

    def _run_path(self, run):
        """RETURN: str, where 'run' stands below the address."""
        return "%s/actions/runs/%i" % (self._base, run.number)

    def _all(self, path, key, what):
        """RETURN: (list of dict, None), all pages of the list at 'path', which
        stands under 'key', None: alone; (None, CServiceFault)."""
        found, page = [], 1
        while True:
            answer, fault = self._asked("%s%s?per_page=%i&page=%i"
                                        % (self._base, path, PAGE_SIZE, page),
                                        header_db=JSON_HEADER)
            if fault is None: part, fault = self._listed(answer, key, what)
            if fault is not None: return None, fault
            found += part
            if len(part) < PAGE_SIZE: return found, None
            page += 1

    def _listed(self, answer, key, what):
        """RETURN: (list of dict, None), what 'answer' lists, under 'key' or
        alone; (None, CServiceFault)."""
        if answer.code != 200: return None, self._fault_of(answer, what)
        data = answer.data()
        if key is not None and isinstance(data, dict): data = data.get(key)
        if not isinstance(data, list) \
           or not all(isinstance(item, dict) for item in data):
            return None, self._odd(what, answer)
        return data, None


def _host_of(job_name):
    """RETURN: str, 'github-2', the host that the job 'JOB_RUN_HOST
    (github-2)' is; None, where the job is none of a host."""
    job_name = str(job_name)
    if not job_name.startswith(HOST_JOB + " (") \
       or not job_name.endswith(")"): return None
    return job_name[len(HOST_JOB) + 2:-1]
