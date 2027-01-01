"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: WHAT IS MADE READY FOR A RUN AND ENDED AFTER IT (spec/50 section 1;
         spec/63 sections 4 and 14): an OBJECT walked through its steps
         ('platform.py').

    LaunchedTool    a tool of 'HWUT_ROOT/toolbox.conf' with scripts or 'jobs':
                    a container that holds others, a board, a server
    Host            a host of a hosts file, with hwut's daemon on it
    ReportedHost    a runner, which answers by a report: the same steps,
                    asked of a file
    Link, LINK_DB, KIND_DEFAULT, kind_key_db
                    the kinds of a host: the base class, the class of each
                    kind, the kind of a host that states none, their keys
    LocalHost, lacking_on, lacking_text
                    how a command line is started on this host, and what the
                    probe of a tool misses here

THE DIALECTS OF A SERVICE ('service_github.py', 'service_jenkins.py') are imported
by who starts a run there, not here: what speaks HTTP would cost every face 25 ms
more at its start (measured 2027-01-01).

THE ENGINE IMPORTS NOTHING OF THE FACES: this package imports the engine,
the foundation ('auxiliary', 'adm') and the standard library, as
adm/LAYERING.txt allows (spec/42 section 4, amended 2026-12-22).
______________________________________________________________________________
"""
from .host      import (CRevisionAsked, Host, KIND_DEFAULT,     # noqa: F401
                        LINK_DB, kind_key_db)
from .reported_host import ReportedHost                         # noqa: F401
from .local_host import (LOCAL, LocalHost, lacking_on,          # noqa: F401
                         lacking_text)
from .link      import Link                                     # noqa: F401
from .launched_tool import LaunchedTool, run_word               # noqa: F401
from .platform  import (CStepResult, E_PlatformFailure,        # noqa: F401
                        E_PlatformStage, Platform)
