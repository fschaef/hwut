"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE KIND OF A HOST (intend/78 K-1, K-3; spec/63 section 15): how hwut
         gets at a host of a hosts file -- by a wire, or by none. ONE BASE
         CLASS says what a host is asked on its way up and down; each kind
         answers in its own way.

    hosts { pc-lab3 { kind: "ssh", user: "frank" } }      # 'ssh' where none

    Link                 the base: what 'host.py' asks of every kind
        KIND             its word in the hosts file
        KEY_TUPLE        the keys of a host that this kind alone reads
                         (spec/42, ruling 14: the keys are the kind's)
        fault_of_reach() can the host be reached now?
        fault_of_hwut()  hwut's daemon stands there now
        fault_of_root()  'root' stands there now
        sent(), removed()    a file brought there; a directory taken away
        daemon_argv()    how the daemon there is started from here

        live_f           True: a wire leads there, the host is started and
                         walked through its steps from here ('host.py').
                         False: it answers by a REPORT, a file; nothing of
                         it is started, and the methods above are not asked

    ssh.py            Ssh            a machine that runs already: 'ssh', 'scp'
    github_action.py  GithubAction   a job of a workflow: it answers by a
                                     report

EVERY 'fault_of_...' ANSWERS None WHERE ALL IS WELL, and else one line: what
is missing, for the NOTE of the run.

A KIND WITHOUT A WIRE is not walked through its steps from a desk: its share
travels there as a file ('hwut.plan --shares'), and what it has to say comes
back as one, its REPORT ('report.py'). The run that books asks the report
what it would have asked the host ('reported_host.py'). NO HOST WRITES A
VERDICT, of whatever kind: the run that hands out the cases books what is
reported (ruled 2026-12-26).
______________________________________________________________________________
"""


class Link:
    """How the host 'host' (a CHost of a hosts file) is reached; 'root' is
    where the project stands there."""
    KIND      = None
    KEY_TUPLE = ()
    live_f    = True

    def __init__(self, host, root):
        self.name = host.name
        self.root = root

    def fault_of_reach(self):
        """RETURN: None, where the host can be reached now, as this kind
        reaches it; str, else: why not, one line."""
        raise NotImplementedError

    def fault_of_hwut(self):
        """RETURN: None, where the daemon of this hwut stands on the host
        now; str, else: what failed and the remedy, one line."""
        raise NotImplementedError

    def fault_of_root(self):
        """RETURN: None, where 'root' stands on the host now; str, else: why
        not, one line."""
        raise NotImplementedError

    def sent(self, local, directory, target):
        """RETURN: None, where the file 'local' of this host stands at
        'target' in 'directory' there now -- both below the home there --,
        executable; str, else: why not, one line."""
        raise NotImplementedError

    def removed(self, directory):
        """RETURN: None. 'directory' below the home there is gone; where that
        failed, it stays."""
        raise NotImplementedError

    def daemon_argv(self, *word_tuple):
        """RETURN: list of str, the call that starts, from this host, the
        daemon there with the words 'word_tuple'; its stdin and stdout are
        the wire."""
        raise NotImplementedError
