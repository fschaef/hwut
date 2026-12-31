==============================================================================
THE TERMINAL DEMONSTRATION OVER NODE -- a full-screen program, tested as a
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
'hwut.support node-vterm' writes, probes it.

    hwut --plain                    every test here: 2 ok
    hwut.play screen.js open         one choice, run and shown

FILE              WHAT IT SHOWS
------------------------------------------------------------------------------
screen.js         A TERMINAL PROGRAM'S SCREEN: hwut_vterm runs 'viewer.js'
viewer.js         on a pseudo-terminal and presses its keys; the screen is
                  compared as seen -- 'regions', 'comment', 'whitespace'
                  off. Needs libvterm ('apt install libvterm0') and koffi
                  ('npm install' in the support's directory).

The rest of the node demonstration: 'hwut.support node <dir>'.
