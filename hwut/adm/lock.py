"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: WRITE OR CHECK 'adm/requirements.lock' (intend/54 P-2) -- the
         version of every Python package of 'adm/requirement-list.txt' as
         installed in the environment this runs in.

    python3 adm/lock.py            write the lock from this environment,
                                   and its pins into the Containerfile
    python3 adm/lock.py --check    exit 0 where this environment and the
                                   Containerfile equal the lock; 1, each
                                   difference named

THE CONTAINERFILE CARRIES THE PINS between '# BEGIN requirements.lock' and
'# END requirements.lock': its two builds ('hwut.dev.podman.build', the
'linux' platform) use different build contexts, so the lock is written
into it, not copied by it.

Run it where the census is green -- the reference image
('adm/container/Containerfile') -- and commit the lock beside the census.
______________________________________________________________________________
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
                   os.path.abspath(__file__)))))
from hwut.services.lib import requirements                       # noqa: E402

CONTAINERFILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                             "container", "Containerfile")
BEGIN, END    = "# BEGIN requirements.lock\n", "# END requirements.lock\n"


def pin_block(pinned_db):
    """RETURN: str, the Containerfile's 'RUN' line installing every pin of
    'pinned_db' (name -> version) into the image's venv, four to a line."""
    word_list = ["%s==%s" % (name, version)
                 for name, version in pinned_db.items()]
    line_list = ["        " + " ".join(word_list[i:i + 4])
                 for i in range(0, len(word_list), 4)]
    return ("RUN python3.13 -m venv /opt/hwut-venv \\\n"
            " && /opt/hwut-venv/bin/pip install --no-cache-dir \\\n"
            + " \\\n".join(line_list) + "\n")


def containerfile_parts():
    """
    RETURN: [0] str, the Containerfile up to and including BEGIN
            [1] str, what stands between the marks
            [2] str, END and the rest
            None, where the marks do not stand.
    """
    with open(CONTAINERFILE) as fh: text = fh.read()
    if BEGIN not in text or END not in text: return None
    head, rest = text.split(BEGIN, 1)
    middle, tail = rest.split(END, 1)
    return head + BEGIN, middle, END + tail


def main(argv):
    """
    RETURN: int, 0 where the lock was written, or '--check' found this
            environment equal to it; 1 where '--check' found a difference
            or no lock; 2 for a word not taken.
    """
    if argv == ["--check"]:
        difference_list = requirements.lock_difference_list()
        if difference_list is None:
            print("REFUSED: no lock at '%s'" % requirements.LOCK_PATH)
            return 1
        part = containerfile_parts()
        if part is None:
            difference_list.append("Containerfile: no '%s' mark"
                                   % BEGIN.strip())
        elif part[1] != pin_block(requirements.lock_db()):
            difference_list.append("Containerfile: its pins are not the lock's"
                                   " -- 'python3 adm/lock.py' writes them")
        for line in difference_list: print("differs: %s" % line)
        print("equal to the lock" if not difference_list
              else "%i difference(s)" % len(difference_list))
        return 1 if difference_list else 0
    if argv:
        print("usage: python3 adm/lock.py [--check]")
        return 2
    with open(requirements.LOCK_PATH, "w") as fh:
        fh.write(requirements.lock_text())
    part = containerfile_parts()
    if part is not None:
        with open(CONTAINERFILE, "w") as fh:
            fh.write(part[0] + pin_block(requirements.lock_db()) + part[2])
    print("written: %s, and its pins into %s"
          % (requirements.LOCK_PATH, CONTAINERFILE))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
