# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
"""
THE SANITIZE FACES, and the commands they share
(services E-125).

    command.py   the commands -- remove, forget, move, book, remark,
                 unlink_good, unlink_requirement, rename, ignore, run, root,
                 move_caps
                 -- each JUDGING AGAIN before it acts;
                 the reader of one line; the re-run trigger.
    <command>.py ONE FACE PER COMMAND, 'hwut.sanitize.<command>
                 <entity>', does one (ruled 2026-11-29, replacing E-125's
                 'hwut.sanitize <command>'); 'hwut.sanitize.apply' a
                 file; 'hwut.sanitize' alone refuses and names them.
    propose.py   'hwut.sanitize.propose [-o <file>]': ACTS ON NOTHING.
                 Walks the tree and writes what it finds as commands,
                 kind by kind, each block headed by the problem and
                 what its command heals.
    apply.py     'hwut.sanitize.apply <file>': does every command the
                 file still holds -- the reading was the consent.

The judgement of what is insane is 'services/sanitize.py's, one
function per aspect; propose writes what it finds and every command
asks the same function again. One law, one place.
"""
