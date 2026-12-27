"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE KIND 'github.action' OF A HOST (intend/78; spec/63 section 15,
         D-41): a job of a workflow. No wire leads into it: its share of a
         run travels there as a file ('hwut.plan --shares'), it runs it by
         'hwut.run.remote_agent', and what it has to say comes back as a
         file, its REPORT ('report.py').

    hosts { r1 { kind: "github.action", runner: "ubuntu-24.04" } }

    runner     what the workflow's 'runs-on' gets, in 'shares/matrix.json';
               'RUNNER_DEFAULT' where none is stated

IT ANSWERS BY A REPORT ('report.py', ReportLink): the run that books does
not start it, it asks its report ('reported_host.py'). hwut starts no job of
a workflow; the workflow does.
______________________________________________________________________________
"""
from .report import ReportLink

RUNNER_DEFAULT = "ubuntu-24.04"


class GithubAction(ReportLink):
    """The host 'host' (a CHost) as a job of a workflow."""
    KIND      = "github.action"
    KEY_TUPLE = ("runner",)
