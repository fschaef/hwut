"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: A HOST THAT ANSWERS BY A REPORT, WALKED THROUGH ITS STEPS (spec/63
         section 15, D-55): the run that books starts nothing of it. Every
         step is asked of '<directory>/<host>.report', as if the host had
         just answered.

    check      the report stands, is one, and its head      NOT AVAILABLE
               names this host
    setup      it is of THIS hwut: 'version', 'compare',    NOT PROVIDED
               the form of a record (U-61, D-59); it is of
               THE REVISION OF THIS RUN (D-32)
    launch     nothing: no step of the host is run from
               here
    (record_tuple()   its records, before any step is walked: a run reads
               every report before it books the first case, D-60)
    active     its lines, one by one, to who hears a host   NOT FUNCTIONAL
               ('run_part'); it ends with 'plan.done', or
               it was cut
    shutdown, teardown    nothing

'Host' ('host.py') walks a host with a wire; this one has the same steps and
the same names of failure, so that whoever carries out a part of a run
('orchestrator/run/host_part.py') asks either without knowing which. What the
steps ask is answered by the host's link ('report.py', ReportLink), as those
of a host with a wire are by its.

LOCAL CHANGES HERE are the revision of no other run: the host is not taken
(intend/75).
______________________________________________________________________________
"""
import os

from .platform import CStepResult, E_PlatformFailure, Platform
from .report   import RECORD_KIND, ReportLink


class ReportedHost(Platform):
    """The host 'spec' (a CHost), of a hosts file or a runner, whatever its
    kind, for one run of the project at 'root' whose revision is 'asked' (CRevisionAsked); its report stands
    in 'directory'."""
    KIND = "host"

    def __init__(self, spec, root, asked, directory):
        Platform.__init__(self, spec.name, {}, os.path.abspath(root))
        self.host  = spec
        self.asked = asked
        self.link  = ReportLink(spec, self.root)
        self.link.directory = directory

    @property
    def path(self):
        """RETURN: str, where the report of this host stands."""
        return self.link.path()

    def job_n(self):
        """RETURN: None: how many jobs it ran with was the host's to say."""
        return None

    def record_tuple(self):
        """
        RETURN: tuple of dict, the 'platform.record' lines of the report,
                where it would pass 'check' and 'setup' -- what it holds
                whole, where it was cut;
                empty, else: nothing of such a report is booked.
        """
        if not self._check().good_f or not self._setup().good_f: return ()
        return tuple(message for message in self.link.report().message_tuple
                     if message.get("kind") == RECORD_KIND)

    # -- the steps ---------------------------------------------------------
    def _check(self):
        """RETURN: CStepResult, passed where the report of this host stands
        and is one of this host."""
        fault = self.link.fault_of_reach()
        if fault is None: return CStepResult.passed()
        return CStepResult.failed(E_PlatformFailure.NOT_AVAILABLE, fault)

    def _setup(self, write=None, log=None):
        """RETURN: CStepResult, passed where the report is of this hwut and
        of the revision of this run."""
        fault = self.link.fault_of_hwut() or self._fault_of_revision()
        if fault is None: return CStepResult.passed()
        return CStepResult.failed(E_PlatformFailure.NOT_PROVIDED, fault)

    def _launch(self, instance):
        """RETURN: CStepResult, passed: nothing is launched from here."""
        return CStepResult.passed()

    def _shutdown(self, instance):
        """RETURN: CStepResult, passed: nothing was launched from here."""
        return CStepResult.passed()

    def _teardown(self):
        """RETURN: CStepResult, passed: nothing was set up from here."""
        return CStepResult.passed()

    def run_part(self, order, directory, on_message):
        """
        RETURN: CStepResult, passed where the report ends with 'plan.done' --
                every message before it handed to 'on_message' (dict), in
                order; failed NOT_FUNCTIONAL where it was cut: what it holds
                was handed on all the same.
                'order' and 'directory' are what a host with a wire is told;
                this one was told by its share, before.
        """
        report = self.link.report()
        for message in report.message_tuple: on_message(message)
        if report.whole_f: return CStepResult.passed()
        return CStepResult.failed(E_PlatformFailure.NOT_FUNCTIONAL,
                                  "its report ends without 'plan.done'")

    def _fault_of_revision(self):
        """RETURN: None, where the report is of the revision of this run;
        str, else."""
        if self.asked.changed_f:
            return "local changes here are the revision of no report " \
                   "=> commit"
        found = self.link.report().head["revision"]
        if found == self.asked.revision: return None
        return "its report is of revision %s, the run is of %s" \
               % (found, self.asked.revision)
