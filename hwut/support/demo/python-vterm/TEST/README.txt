==============================================================================
THE TERMINAL DEMONSTRATION OVER PYTHON -- a full-screen program, tested as a
person sees it
==============================================================================

IT NEEDS libvterm, the terminal hwut_vterm reads a screen through. pip does
not install it:

    apt install libvterm0               (Debian, Ubuntu)
    brew install libvterm               (macOS)
    HWUT_LIBVTERM=<path of the library> where the loader does not find it

and a POSIX pseudo-terminal: on Windows this demonstration does not run.
Where libvterm is absent, its cases are SKIPPED and a NOTE says why; the
page states 'requires = ["libvterm"]', and 'HWUT_ROOT/tools.rst', which
'hwut.support python-vterm' writes, probes it.

    hwut --plain                    every test here: 2 ok
    hwut.play screen.py open        one choice, run and shown

FILE              WHAT IT SHOWS
------------------------------------------------------------------------------
screen.py         A TERMINAL PROGRAM'S SCREEN: hwut_vterm runs 'viewer.py'
viewer.py         on a pseudo-terminal and presses its keys; the screen is
                  compared as seen -- 'regions', 'comment', 'whitespace'
                  off.

The rest of the python demonstration: 'hwut.support python <dir>'.
