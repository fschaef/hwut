#! /usr/bin/env python3
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: A BOARD ON A PSEUDO-TERMINAL, for the pages of plan/50 PF-7
         (approved 2026-12-09: "Both pf are good as proposed"). A board
         is reached through a serial line; this one through a pty, so a
         test, a flash tool and hwut's 'check' meet it as they meet a
         '/dev/ttyUSB0' -- by a path.

    board_emulator.py serve <directory>
        opens a pty, links its far end as '<directory>/tty', writes its
        pid to '<directory>/pid' and serves lines until 'QUIT'.
    board_emulator.py talk <tty> <line> ...
        one SESSION: 'OPEN', each line, 'CLOSE'; prints every answer.
        The lines 'OPEN CLOSE' make it two sessions at once, by one
        client: what a page shows its instrument by.

    line            answer
    OPEN            OPENED            a session begins (one at a time)
    FLASH <image>   FLASHED <image>   the board holds the image
    PING            PONG <image>      'none' before a flash
    RUN <word>      OUT <image>:<word>
    CLOSE           CLOSED
    QUIT            BYE               the emulator ends

Every session is logged to '<directory>/sessions.log', one line
'<n> <begin> <end>' in its own order; a session OPENED while another
stands is logged 'OVERLAP' -- what a board's one job prevents.
______________________________________________________________________________
"""
import os
import select
import sys
import time
import tty

#  AN ANSWER THAT NEVER COMES IS WAITED FOR THIS LONG. The bound stops what
#  never ends and measures no speed (ruled 2026-12-25): an answer takes
#  milliseconds. ONE CLIENT AT A TIME: where two are on the pty at once, one
#  takes the other's answer, and that one waits in its read behind this bound
#  (MEASURED 2026-12-26: 2 of 243 pairs). Reading without blocking is no
#  cure: a write that does not wait fails where two write at once (4 of 250).
ANSWER_SEC = 120


def serve(directory):
    """RETURN: None, once 'QUIT' was served: the board emulated on a pty
    linked as '<directory>/tty'."""
    master, slave = os.openpty()
    tty.setraw(slave)                       # no echo, no line discipline
    link = os.path.join(directory, "tty")
    if os.path.lexists(link): os.unlink(link)
    os.symlink(os.ttyname(slave), link)
    with open(os.path.join(directory, "pid"), "w") as fh:
        fh.write("%i\n" % os.getpid())
    log = open(os.path.join(directory, "sessions.log"), "a")
    image, open_n, session_n, buffer = "none", 0, 0, b""

    def answer(text):
        os.write(master, (text + "\n").encode())

    while True:
        ready, _, _ = select.select([master], [], [], 0.5)
        if not ready: continue
        buffer += os.read(master, 4096)
        while b"\n" in buffer:
            raw, buffer = buffer.split(b"\n", 1)
            word, _, rest = raw.decode(errors="replace").strip().partition(" ")
            if word == "OPEN":
                session_n += 1
                if open_n: log.write("OVERLAP %i\n" % session_n)
                open_n += 1
                log.write("%i begin\n" % session_n); log.flush()
                answer("OPENED")
            elif word == "CLOSE":
                open_n = max(open_n - 1, 0)
                log.write("%i end\n" % session_n); log.flush()
                answer("CLOSED")
            elif word == "FLASH":
                image = rest or "none"; answer("FLASHED %s" % image)
            elif word == "PING":
                answer("PONG %s" % image)
            elif word == "RUN":
                answer("OUT %s:%s" % (image, rest))
            elif word == "QUIT":
                answer("BYE"); log.close(); os.unlink(link); return
            elif word:
                answer("ERROR %s" % word)


def talk(path, line_list):
    """RETURN: int, 0 where every line was answered; 1 where the board is
    not there (no such tty) or does not answer -- no status of its own
    (intend/56: whether the board is there is said by its 'check')."""
    if not os.path.exists(path):
        print("no board at %s" % path); return 1
    fd = os.open(path, os.O_RDWR | os.O_NOCTTY)
    buffer = b""
    for line in ["OPEN"] + list(line_list) + ["CLOSE"]:
        os.write(fd, (line + "\n").encode())
        deadline = time.monotonic() + ANSWER_SEC
        while b"\n" not in buffer:
            ready, _, _ = select.select([fd], [], [], 0.5)
            if ready: buffer += os.read(fd, 4096)
            if time.monotonic() > deadline:
                print("the board did not answer '%s'" % line); return 1
        reply, buffer = buffer.split(b"\n", 1)
        if line not in ("OPEN", "CLOSE"): print(reply.decode().strip())
        #  A SESSION HOLDS THE BOARD A WHILE: two at once would overlap.
        if line == "OPEN": time.sleep(0.3)
    os.close(fd)
    return 0


if __name__ == "__main__":
    if sys.argv[1] == "serve":  serve(sys.argv[2])
    elif sys.argv[1] == "talk": sys.exit(talk(sys.argv[2], sys.argv[3:]))
