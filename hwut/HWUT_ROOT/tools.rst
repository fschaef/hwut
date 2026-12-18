.. SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer

=============================================================================
THE TOOLS -- what the platforms of 'HWUT_ROOT/setup.conf' announce
=============================================================================

Every tool a platform announces (``tools = [...]``) and every tool a conf
``requires`` is explained here, one ``[[name]]`` each (intend/26 o-52). The
file is optional; where it stands it binds: a name it does not explain is
refused at the start. A tool is an informal name for what a subtree needs;
an announcement is a hint, not a complete list.

A ``probe:`` line under a tool names the programs it needs on PATH. Where
a platform declares such a tool and one of them is not found there, the
declaration stands -- it is the contract -- and every case of a directory
requiring the tool is SKIPPED, never booked: the platform's provision, not
the test's fault, on every platform, ``local`` included. The NOTE names it,
``platform local does not provide tool iverilog (not on PATH: iverilog, vvp;
HWUT_ROOT/tools.rst probe)``, and the run exits 4 (run O-55; intend/45 R-7). A tool without a ``probe:`` line is taken as
declared.

What differs per system is a program's name; the line says it (spec/50
D-12)::

    probe: pwsh | windows: pwsh, powershell

The part before the first ``|`` holds in general; ``<system>: ...``
replaces it on that system (``linux``, ``windows``, ``darwin``). Programs
are separated by blanks, each needed; names joined by commas are
alternatives, any one enough. A part that does not read refuses the run.
A tool is probed where it runs: a remote host's by its daemon, on the
host; a toolbox's stand-ins take the ``linux`` names.

A ``library:<name>`` among the programs is a shared library: found by the
system's loader, or named by the variable ``HWUT_LIB<NAME>`` (``HWUT_LIBVTERM``)
as the test writing support names it. The NOTE then says ``not found``.

[[libvterm]]
    libvterm -- the terminal the test writing support's ``hwut_vterm``
    reads a program's screen through (support/test_writing, support/demo,
    the keyed merge screen's own page). ``hwut_vterm`` needs a POSIX
    pseudo-terminal besides: Windows has none, and the library is no
    requirement there (adm/requirement-list.txt, ``census@linux,...``).
    probe: library:vterm

[[iverilog]]
    Icarus Verilog -- ``iverilog`` and its runtime ``vvp``: the simulator
    under which the remote agent and its prototype are tested
    (support/remote/iverilog).
    probe: iverilog vvp

[[ssh-keygen]]
    OpenSSH's ``ssh-keygen``: signs and verifies a record of verdicts with
    a public key (``-Y sign``, ``-Y verify``) -- hwut's own root signs its
    release evidence so (intend/53 V-27), and services/TEST/test-verify.sh
    'ssh' proves the road.
    probe: ssh-keygen

[[verilator]]
    Verilator, the SystemVerilog simulator and its coverage
    (the Verilog port).

[[ghdl]]
    GHDL, the VHDL simulator: the VHDL port and demo.

[[gcc]]
    The GNU C and C++ compilers with make and libc headers: the C and C++
    ports and demos.

[[gfortran]]
    GNU Fortran: the Fortran port.

[[go]]
    The Go tool chain (``go run``): the Go port.

[[rustc]]
    The Rust compiler: the Rust port.

[[ghc]]
    The Glasgow Haskell Compiler with ``runghc``: the Haskell port.

[[erlang]]
    Erlang/OTP with ``escript``: the Erlang port.

[[guile]]
    GNU Guile 3: the Scheme port.

[[swipl]]
    SWI-Prolog: the Prolog port.

[[java]]
    A Java 21 JDK: the Java port.

[[node]]
    Node.js: the JavaScript port.

[[perl]]
    Perl 5 with FFI::Platypus: the Perl port.

[[pwsh]]
    PowerShell 7: the PowerShell port.

[[gcov]]
    GCC's coverage tool, for 'hwut.coverage' over C, C++ and Fortran.

[[lcov]]
    lcov and gcovr, the coverage report tools beside gcov.
