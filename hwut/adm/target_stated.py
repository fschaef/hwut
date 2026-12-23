"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: The tree rewritten to intend/66 -- 'build' states its target, and
         '$file' is written out.

             python3 adm/target_stated.py [--check]

DESCRIPTION
       Two rules, over the TRACKED files below the current directory that
       hold a specification: 'hwut.conf', and the files under a 'TEST'
       directory but 'GOOD' and 'OUT'.

         T-1  build: "make"      =>  build { framework: "make",
                                             target: "app" }
              'app' is what was built and started where no target stood:
              the page behaves as before.
         T-2  in a 'hwut.conf', below an entry '"<name>" {' of 'apps':
              execute: "$( ... $file ... )"  =>  '<name>' in its place

       IT MAY BE RUN AGAIN: neither right side holds its left side, so a
       second run changes nothing. A file merged in later is brought over
       by running it once more.

       WHAT IT CANNOT SEE: a fixture whose string breaks between 'build:'
       and its value. The census names such a page.

       WHAT IT DOES NOT TOUCH: 'KEPT', the pages whose subject is the
       refused form itself; 'execute' over several choices, which needs a
       word per choice and was written by hand.

EXIT STATUS: 0 -- done, or '--check' found nothing; 1 -- '--check' found
a file to change.
______________________________________________________________________________
"""
import re
import subprocess
import sys

KEPT = ("engine/orchestrator/exploration/TEST/test-target-stated.py",)

_BUILD_RE   = re.compile(r'\bbuild:( *)"(\w+)"')
_ENTRY_RE   = re.compile(r'^\s*"([^"]+)"\s*\{')
_EXECUTE_RE = re.compile(r'\bexecute:\s*\$?"')


def subject_list():
    """
    RETURN: list[str], the tracked files that hold a specification, by
            their path from here: every 'hwut.conf', and what stands
            under a 'TEST' directory outside 'GOOD', 'OUT' and 'KEPT'.
    """
    name_list = subprocess.run(["git", "ls-files"], check=True, text=True,
                               capture_output=True).stdout.splitlines()
    return [name for name in name_list if name not in KEPT
            and (name.split("/")[-1] == "hwut.conf" or "TEST" in name.split("/")[:-1])
            and not {"GOOD", "OUT", "BOOK"} & set(name.split("/"))]


def rewritten(name, text):
    """
    RETURN: str, 'text', the content of file 'name', after T-1 and T-2;
            'text' itself where neither applies.
    """
    text = _BUILD_RE.sub(r'build { framework: "\2", target: "app" }', text)
    if name.split("/")[-1] != "hwut.conf": return text
    line_list, entry = text.splitlines(True), None
    for i, line in enumerate(line_list):
        match = _ENTRY_RE.match(line)
        if match: entry = match.group(1)
        if entry is not None and _EXECUTE_RE.search(line):
            line_list[i] = re.sub(r"\$file\b", lambda _: entry, line)
    return "".join(line_list)


def main(argv):
    """
    RETURN: int, the exit status. Rewrites the files, naming each; with
            '--check' names them only.
    """
    check_f, count = "--check" in argv, 0
    for name in subject_list():
        try:
            with open(name, encoding="utf-8", newline="") as handle:
                text = handle.read()
        except (UnicodeDecodeError, IsADirectoryError):
            continue
        after = rewritten(name, text)
        if after == text: continue
        count += 1
        print(name)
        if not check_f:
            with open(name, "w", encoding="utf-8", newline="") as handle:
                handle.write(after)
    print("%i file(s) %s" % (count, "to change" if check_f else "changed"))
    return 1 if check_f and count else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
