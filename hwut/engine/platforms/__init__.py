"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: WHAT IS MADE READY FOR A RUN AND ENDED AFTER IT (spec/50 section 1;
         spec/63 sections 4 and 14): an OBJECT walked through its steps
         ('platform.py').

    LaunchedTool    a tool of 'HWUT_ROOT/tools.conf' with scripts or 'jobs':
                    a container that holds others, a board, a server
    Host            a host of a hosts file, with hwut's daemon on it
    LocalHost, SshHost, lacking_on
                    how a command line reaches a host, and what the probe of a
                    tool misses there

THE ENGINE IMPORTS NOTHING OF THE FACES: this package imports the engine,
the foundation ('auxiliary', 'adm') and the standard library, as
adm/LAYERING.txt allows (spec/42 section 4, amended 2026-12-22).
______________________________________________________________________________
"""
from .host      import CRevisionAsked, Host                     # noqa: F401
from .host_wire import LOCAL, LocalHost, SshHost, lacking_on    # noqa: F401
from .launched_tool import LaunchedTool, run_word               # noqa: F401
from .platform  import (CStepResult, E_PlatformFailure,        # noqa: F401
                        E_PlatformStage, Platform)
