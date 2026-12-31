==============================================================================
THE TERMINAL DEMONSTRATION OVER PERL -- a full-screen program, tested as a
person sees it
==============================================================================

IT NEEDS libvterm, the terminal hwut_vterm reads a screen through. pip does
not install it:

    apt install libvterm0               (Debian, Ubuntu)
    brew install libvterm               (macOS)
    HWUT_LIBVTERM=<path of the library> where the loader does not find it

and a POSIX pseudo-terminal: on Windows this demonstration does not run.
Where libvterm is absent, its cases are untested and a NOTE says why; the
page states it in 'tools:', and 'HWUT_ROOT/toolbox.conf', which
'hwut.support perl-vterm' writes, probes it.

    hwut --plain                    every test here: 2 ok
    hwut.play screen.pl open         one choice, run and shown

FILE              WHAT IT SHOWS
------------------------------------------------------------------------------
screen.pl         A TERMINAL PROGRAM'S SCREEN: Hwut::Vterm runs 'viewer.pl'
viewer.pl         on a pseudo-terminal and presses its keys; the screen is
                  compared as seen -- 'regions', 'comment', 'whitespace'
                  off. Needs libvterm and FFI::Platypus ('apt install
                  libvterm0 libffi-platypus-perl').

The rest of the perl demonstration: 'hwut.support perl <dir>'.
