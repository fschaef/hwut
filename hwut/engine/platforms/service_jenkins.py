"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE DIALECT OF JENKINS ('service.py'; spec/88 section 5).

MEASURED, 2026-12-31 (the note of S-7), Jenkins 2.580.3:
    start     answers 201 and a PLACE IN THE QUEUE; the number of the build
              stands there as soon as it has begun. Two equal starts become one
              build: each carries a word of its own ('START_WORD')
    commit    any that the repository of the job has; no branch is needed
    cancel    in the queue: 204. Just out of it: 500, and the build goes on; so
              the number is asked for and the build stopped (302)

THE NAMES of the fields, of the line that says a host is done, and of the
archived file are those of the template ('template/jenkins.groovy').
______________________________________________________________________________
"""
import base64
import re
import urllib.parse
import uuid

from .service import (CServiceRun, CServiceState, E_ServiceFault,
                      E_ServiceStage, Service, written_file)

REPORT_NAME = "result.report"
REVISION    = "REVISION"
START_WORD  = "START_WORD"
DONE_RE     = re.compile(rb"HWUT HOST DONE: ([A-Za-z0-9_.-]+)")
QUEUE_RE    = re.compile(r"/queue/item/(\d+)/?$")
BUILD_TREE  = "number,url,building,inProgress,result," \
              "actions[lastBuiltRevision[SHA1]]"


class ServiceJenkins(Service):
    """The job 'job' ('shop', or 'team/shop' in a folder) of the Jenkins at
    'url'."""
    KIND           = "jenkins"
    TOKEN_VARIABLE = "JENKINS_TOKEN"
    TOKEN_FORM     = "<user>:<token>"

    def __init__(self, url, job, token):
        super().__init__(url, token)
        self._job  = job
        self._base = "".join("/job/%s" % urllib.parse.quote(part, safe="")
                             for part in job.split("/") if part)

    @staticmethod
    def _token_form_f(token):
        """RETURN: bool, True where a user's name stands before the token:
        Jenkins answers 401 to the token alone."""
        user, colon, secret = token.partition(":")
        return bool(user and colon and secret)

    def _authorization(self):
        """RETURN: str, as 'Service' wants it."""
        return "Basic %s" % self._packed()

    def _packed(self):
        """RETURN: str, the token as it travels."""
        return base64.b64encode(self._token.encode()).decode()

    def _fault(self, kind, text):
        """RETURN: as 'Service._fault'; the token does not stand in it alone,
        or as it travels, either."""
        for secret in (self._packed(), self._token,
                       self._token.partition(":")[2]):
            text = str(text).replace(secret, "<token>")
        return super()._fault(kind, text)

    def ref_of(self, commit):
        """RETURN: as 'Service.ref_of': the commit itself."""
        return commit, None

    def start(self, ref, field_db):
        """RETURN: as 'Service.start'; the run stands in the queue."""
        what = "start '%s' on '%s'" % (self._job, ref)
        answer, fault = self._asked(
            "%s/buildWithParameters?delay=0sec" % self._base,
            urllib.parse.urlencode({**field_db, REVISION: ref,
                                    START_WORD: uuid.uuid4().hex}).encode(),
            {"Content-Type": "application/x-www-form-urlencoded"})
        if fault is not None: return None, fault
        if answer.code != 201: return None, self._fault_of(answer, what)
        #  THE NUMBER ALONE is taken of the place it names: it is asked at the
        #  address of this service, for the token goes along.
        place = QUEUE_RE.search(answer.location or "")
        if place is None:
            return None, self._odd("the place in the queue", answer)
        return CServiceRun(None, "%s%s/" % (self._url, self._base),
                           int(place.group(1))), None

    def state(self, run):
        """RETURN: as 'Service.state'."""
        if run.number is None:
            run, result, fault = self._out_of_the_queue(run)
            if fault is not None:  return None, fault
            if result is not None: return result, None
        what = "build %i of '%s'" % (run.number, self._job)
        answer, fault = self._asked("%s/api/json?tree=%s"
                                    % (self._build_path(run), BUILD_TREE))
        if fault is not None: return None, fault
        if answer.code != 200: return None, self._fault_of(answer, what)
        data = answer.data()
        if not isinstance(data, dict) \
           or not isinstance(data.get("building"), bool):
            return None, self._odd("how far %s is" % what, answer)
        #  'building' alone is not enough: a build that was stopped says for an
        #  instant that it does not build and is in progress.
        ended_f = not data["building"] and data.get("inProgress") is not True
        answer, fault = self._asked("%s/consoleText" % self._build_path(run))
        if fault is not None: return None, fault
        result = data.get("result") if ended_f else None
        return CServiceState(
            run      = run,
            stage    = E_ServiceStage.ENDED if ended_f
                       else E_ServiceStage.RUNNING,
            done_set = frozenset(name.decode() for name
                                 in DONE_RE.findall(answer.body))
                       if answer.code == 200 else frozenset(),
            result   = result,
            good_f   = result == "SUCCESS",
            cancel_f = result == "ABORTED",
            revision = _revision_of(data)), None

    def _out_of_the_queue(self, run):
        """RETURN: (CServiceRun, None, None), 'run' with its number: it has
        left the queue; (run, CServiceState, None): it waits there, or was
        cancelled there; (run, None, CServiceFault)."""
        answer, fault = self._asked("/queue/item/%i/api/json" % run.queue)
        if fault is not None: return run, None, fault
        what = "place %i in the queue" % run.queue
        if answer.code != 200:
            return run, None, self._fault_of(answer, what)
        data = answer.data()
        if not isinstance(data, dict):
            return run, None, self._odd(what, answer)
        number = (data.get("executable") or {}).get("number")
        if isinstance(number, int):
            return CServiceRun(number, "%s%s/%i/" % (self._url, self._base,
                                                     number),
                               run.queue), None, None
        if data.get("cancelled"):
            return run, CServiceState(run, E_ServiceStage.ENDED,
                                      result="ABORTED", cancel_f=True), None
        return run, CServiceState(run, E_ServiceStage.WAITING), None

    def cancel(self, run):
        """RETURN: as 'Service.cancel'. First the queue; where the run has just
        left it, the build."""
        if run.number is None:
            answer, fault = self._asked("/queue/cancelItem?id=%i" % run.queue,
                                        post_f=True)
            if fault is not None: return None, fault
            if answer.code in (401, 403):
                return None, self._fault_of(answer, "cancel in the queue")
            #  WHATEVER IT ANSWERS ELSE, the place in the queue says what came
            #  of it.
            run, state, fault = self._out_of_the_queue(run)
            if fault is not None: return None, fault
            if state is not None:
                if state.stage is E_ServiceStage.ENDED: return True, None
                return None, self._fault(E_ServiceFault.NOT_NOW,
                                         "cancel: it still stands in the "
                                         "queue")
        what = "stop build %i of '%s'" % (run.number, self._job)
        answer, fault = self._asked("%s/stop" % self._build_path(run),
                                    post_f=True)
        if fault is not None: return None, fault
        if answer.code in (200, 302): return True, None
        if answer.code == 500:
            return None, self._fault(E_ServiceFault.NOT_NOW, "%s: answered 500"
                                     % what)
        return None, self._fault_of(answer, what)

    def fetch(self, run, path):
        """RETURN: as 'Service.fetch'."""
        what = "the result of build %i of '%s'" % (run.number, self._job)
        answer, fault = self._asked("%s/artifact/%s"
                                    % (self._build_path(run), REPORT_NAME))
        if fault is not None:  return None, fault
        if answer.code != 200: return None, self._fault_of(answer, what)
        written_file(path, answer.body)
        return path, None

    def cancel_line(self, run):
        """RETURN: as 'Service.cancel_line'."""
        return "curl -X POST -u \"$%s\" \"%s%s\"" \
               % (self.TOKEN_VARIABLE, self._url,
                  "/queue/cancelItem?id=%i" % run.queue
                  if run.number is None
                  else "%s/stop" % self._build_path(run))

    def _build_path(self, run):
        """RETURN: str, where the build of 'run' stands below the address."""
        return "%s/%i" % (self._base, run.number)


def _revision_of(data):
    """RETURN: str, the commit that the build 'data' was checked out at; None,
    while it does not say."""
    for action in data.get("actions") or ():
        found = (action or {}).get("lastBuiltRevision") or {}
        if found.get("SHA1"): return found["SHA1"]
    return None
