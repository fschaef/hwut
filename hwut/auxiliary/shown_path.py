"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: A PATH AS hwut WRITES IT IN ITS OWN TEXT (intend/59 N-11).

hwut names a path in what it says -- a diff's head, 'forgotten:', a
listing, a STAIN, a REFUSED -- with '/' on every system. A GOOD that shows
hwut's output then holds on Linux, macOS and Windows alike; '/' is
understood by Windows too.

    shown_path("GOOD\\demo.py--basic.txt")   ->  "GOOD/demo.py--basic.txt"
                                                 (on Windows; elsewhere as is)

What a TEST APPLICATION prints is not hwut's text: a path there is marked
'((://<path>))' by the application (compare C-28).

MEASURED before (d108252, windows-latest): 49 failing cases of hwut's own
tree differed in nothing but the separator of a path hwut had written.
______________________________________________________________________________
"""
import os
import sys

#  The separator hwut replaces: the system's own, where it is not '/'.
SEPARATOR = os.sep


def shown_path(path):
    """
    RETURN: str, 'path' (a str or a Path) with every separator of this
            system written '/'; unchanged where the system's separator is
            '/' already; None, where 'path' is None.
    """
    if path is None: return None
    text = os.fspath(path) if not isinstance(path, str) else path
    if SEPARATOR == "/": return text
    return text.replace(SEPARATOR, "/")


def marked_path(path, root=None, name="<root>"):
    """
    RETURN: str, '((://<path>))', the path as a TEST APPLICATION prints it
            (compare C-28): where 'root' is given and the path lies in
            it, the root is written 'name' and the rest follows it; the
            separators as the system wrote them, for the comparison
            reads the parts; None, where 'path' is None.

    A nominal recorded on Linux then holds on Windows and macOS: the
    random or machine part is masked, the separator is no difference.
    """
    if path is None: return None
    text = os.fspath(path) if not isinstance(path, str) else path
    if root is not None: text = root_masked(text, root, name)
    return "((://%s))" % text


def root_masked(text, root, name="<root>"):
    """
    RETURN: str, 'text' with every spelling of the directory 'root' -- as
            the system writes it, and with '/' as hwut writes it in its
            own text (shown_path) -- replaced by 'name'.
    """
    root = os.fspath(root) if not isinstance(root, str) else root
    for spelling in sorted({root, shown_path(root)}, key=len, reverse=True):
        text = text.replace(spelling, name)
    return text


def spelling_list(directory):
    """
    RETURN: list of str, every spelling under which 'directory' may stand
            in a text -- as given, normalised, absolute, resolved; each
            with the system's separator and with '/' -- longest first.
    """
    candidate_set = set()
    for form in (directory, os.path.normpath(directory),
                 os.path.abspath(directory), os.path.realpath(directory)):
        candidate_set.update((form, shown_path(form)))
    candidate_set.discard("")
    return sorted(candidate_set, key=len, reverse=True)


def main(argv):
    """
    RETURN: int, 0 where standard input went to standard output with
            every spelling of each '<directory>' written '<name>'; 2,
            else (the arguments are not pairs).

    For a SHELL test page: a directory the shell knows by its own spelling
    (MSYS writes '/d/a/x' where Python writes 'D:\\a\\x') is masked in
    hwut's output by the system's spellings, which Python knows:

        ... | python3 -m hwut.auxiliary.shown_path '$WORK' "$WORK"
    """
    if not argv or len(argv) % 2:
        sys.stderr.write("usage: python3 -m hwut.auxiliary.shown_path "
                         "<name> <directory> [<name> <directory>...]\n")
        return 2
    pair_list = [(argv[i], argv[i + 1]) for i in range(0, len(argv), 2)]
    text = sys.stdin.buffer.read().decode("utf-8", "surrogateescape")
    for name, directory in pair_list:
        for spelling in spelling_list(directory):
            text = text.replace(spelling, name)
    sys.stdout.buffer.write(text.encode("utf-8", "surrogateescape"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
