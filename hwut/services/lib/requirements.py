"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE ONE READER of 'adm/requirement-list.txt' for what a USER'S
         installation needs (adm/WORK/spec/24-installation-packages.txt).

The list is the one place; the wheel's dependencies, the Debian package's
'Depends' and what 'hwut.help' names as missing are read off it here and
nowhere restated. The list stands at the same place below the package
root in a clone and in every installed form.

IMPORTS 'os' AND 're' ALONE: 'hwut.help' asks before anything of the tree
is imported, since a missing module would end the import with a traceback
before a word could be said.
______________________________________________________________________________
"""
import os
import re

LIST_PATH = os.path.normpath(os.path.join(os.path.dirname(
                os.path.abspath(__file__)), "..", "..", "adm",
                "requirement-list.txt"))

_ROW_RE = re.compile(r"^(program|python|library)\s+(\S+)\s+(census|road)"
                     r"(?:@([a-z,]+))?\s+(\S+)\s*(.*)$")

#  THE SYSTEMS A ROW MAY NAME ('census@linux,macos'), named as 'env { }'
#  names them (auxiliary RATIONALE-command C-4).
SYSTEM_TUPLE = ("windows", "linux", "macos", "bsd", "qnx")


def system_name():
    """
    RETURN: str, this machine's system as a row names it: 'windows',
            'linux', 'macos', 'bsd' or 'qnx'; None, where it is none of
            them.
    """
    import sys
    platform = sys.platform
    if platform.startswith("win"):    return "windows"
    if platform.startswith("linux"):  return "linux"
    if platform == "darwin":          return "macos"
    if "bsd" in platform:             return "bsd"
    if platform.startswith("qnx"):    return "qnx"
    return None
_LEAST_RE = re.compile(r"^([^><=\s]+)(?:(>=|==)(\S+))?$")


class Row:
    """One entry of the list: 'kind', 'name' (the module, program or
    library), 'least' (pip's oldest version measured to work, or None),
    'exact_f' (True, where the row names THE version, '==', not the oldest),
    'need', 'system_tuple' (the systems it is a requirement on, None for
    every one), 'debian' (the package), 'debian_least' (Debian's
    numbering, or None), 'note'."""
    def __init__(self, kind, name_word, need, systems, debian_word, note):
        self.kind, self.need, self.note = kind, need, note
        self.system_tuple = tuple(systems.split(",")) if systems else None
        self.name, relation, self.least = _LEAST_RE.match(name_word).groups()
        self.exact_f                    = relation == "=="
        self.debian, _, self.debian_least = _LEAST_RE.match(debian_word).groups()

    def pip_spec(self):
        """
        RETURN: str, the row as pip takes it: 'regex>=2022.10.31',
                'hwucon==0.1.0a2', or the name alone.
        """
        if not self.least: return self.name
        return "%s%s%s" % (self.name, "==" if self.exact_f else ">=", self.least)

    def holds_on(self, system):
        """
        RETURN: True, if the row is a requirement on 'system' -- it names
                no system, or names this one; False, else.
        """
        return self.system_tuple is None or system in self.system_tuple


def rows(path=LIST_PATH):
    """
    RETURN: list[Row], every entry of the list in the order it stands.
            [], where the list cannot be read.
    """
    try:
        with open(path) as fh: text = fh.read()
    except OSError:
        return []
    result = []
    for line in text.splitlines():
        m = _ROW_RE.match(line)
        if m is not None: result.append(Row(*m.groups()))
    return result


#  WHAT A USER MAY LACK AND hwut STILL WORKS (intend/59 N-13, ruled
#  2026-12-19): each enables one road -- libvterm testing terminal
#  programs ('hwut_vterm'), coverage measuring Python ('hwut.cov.run').
#  'hwut.help' names them as optional; the Debian package recommends what
#  apt brings of them; neither is a dependency of the wheel.
OPTIONAL_TUPLE = (("library", "vterm"), ("program", "coverage"))


def user_rows(path=LIST_PATH):
    """
    RETURN: list[Row], what an installation of hwut needs to run: the
            'python' modules of need 'census' and the program 'python3'.
            The rest serves developing hwut, a road, or is optional
            ('optional_rows').
    """
    return [r for r in rows(path)
            if r.need == "census"
            and (r.kind == "python"
                 or (r.kind, r.name) == ("program", "python3"))]


def optional_rows(path=LIST_PATH):
    """
    RETURN: list[Row], what an installation may lack and still work
            (OPTIONAL_TUPLE), each with what it enables in its 'note'.
    """
    return [r for r in rows(path) if (r.kind, r.name) in OPTIONAL_TUPLE]


def wheel_dependencies(path=LIST_PATH):
    """
    RETURN: list[str], the wheel's 'dependencies' -- '<module>>=<least>', or
            '<module>==<version>' where the row pins it, per census module.
    """
    return [r.pip_spec() for r in user_rows(path) if r.kind == "python"]


def python_least(path=LIST_PATH):
    """
    RETURN: str, the oldest Python stated ('3.11'), the wheel's
            'requires-python'; None, where the list states none.
    """
    for r in user_rows(path):
        if r.kind == "program" and r.name == "python3": return r.debian_least
    return None


def debian_version(version):
    """
    RETURN: str, Python's 'version' as Debian orders it: '2.0.0a5' ->
            '2.0.0~a5'; a final one as it stands. Without the '~' a
            pre-release stands AFTER the final version, and apt would
            upgrade nobody to it.
    """
    return re.sub(r"\.?(a|b|rc|dev)(?=\d)", r"~\1", version)


def debian_depends(path=LIST_PATH):
    """
    RETURN: str, the Debian package's 'Depends' line, its versions in
            Debian's numbering: 'python3 (>= 3.11), python3-bidict (>=
            0.22.1), ..., python3-hwucon (= 0.1.0~a3)'. What a row takes
            from pip alone is a package of our own, 'python3-<name>', in the
            version that the row pins.
    """
    def depend(row):
        """RETURN: str, what the line says of 'row'."""
        if row.debian.startswith("pip:"):
            name = "python3-%s" % row.debian[len("pip:"):]
            return "%s (%s %s)" % (name, "=" if row.exact_f else ">=",
                                   debian_version(row.least)) \
                   if row.least else name
        return "%s (>= %s)" % (row.debian, row.debian_least) \
               if row.debian_least else row.debian
    return ", ".join(depend(r) for r in user_rows(path) if r.holds_on("linux"))


def pinned_version(name, path=LIST_PATH):
    """
    RETURN: str, the one version of the Python module 'name' that the list
                 takes ('hwucon==0.1.0a3' -> '0.1.0a3');
            None, where it pins none.
    """
    return next((r.least for r in rows(path)
                 if r.kind == "python" and r.name == name and r.exact_f), None)


def debian_recommends(path=LIST_PATH):
    """
    RETURN: str, the Debian package's 'Recommends' line: what apt brings
            of the optional rows that hold on Linux -- 'libvterm0'.
    """
    return ", ".join(r.debian for r in optional_rows(path)
                     if r.holds_on("linux")
                     and not r.debian.startswith("pip:"))


#  THE REFERENCE ENVIRONMENT (intend/54 P-2): the version of every Python
#  package the census ran green with, on the reference machine. The wheel
#  keeps '>=' -- a user's environment is his -- and 'hwut.about' says
#  where an installation stands against this list.
LOCK_PATH = os.path.join(os.path.dirname(LIST_PATH), "requirements.lock")


def locked_names(path=LIST_PATH):
    """
    RETURN: list[str], the distributions the lock pins, in the list's
            order: every 'python' row, and every program pip brings
            ('pip:<name>' in the package column).
    """
    return [r.name if r.kind == "python" else r.debian[len("pip:"):]
            for r in rows(path)
            if r.kind == "python" or r.debian.startswith("pip:")]


def brought_names(name_iterable):
    """
    RETURN: list[str], the distributions that those of 'name_iterable' need in
            this environment and that are not among them, sorted: what pip
            brings unasked, at the version of the day where nothing pins it.
    """
    from importlib import metadata
    def plain(name): return re.sub(r"[-_.]+", "_", name).lower()
    known, waiting, brought = set(map(plain, name_iterable)), \
                              list(name_iterable), []
    while waiting:
        try:            needed_list = metadata.requires(waiting.pop()) or []
        except metadata.PackageNotFoundError: continue
        for needed in needed_list:
            name, _, condition = needed.partition(";")
            name = plain(re.match(r"[\w.-]+", name.strip()).group(0))
            if name in known or "extra ==" in condition \
               or installed_version(name) is None: continue
            known.add(name); waiting.append(name); brought.append(name)
    return sorted(brought)


def lock_db(path=LOCK_PATH):
    """
    RETURN: dict, distribution name (lower case) -> the version the lock
            pins; empty where no lock can be read.
    """
    try:
        with open(path) as fh: text = fh.read()
    except OSError:
        return {}
    result = {}
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if "==" not in line: continue
        name, version = line.split("==", 1)
        result[name.strip().lower()] = version.strip()
    return result


def installed_version(name):
    """
    RETURN: str, the version of the distribution 'name' this Python
            would load; None, where it is not installed.
    """
    import importlib.metadata
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return None


def lock_text(path=LIST_PATH):
    """
    RETURN: str, the lock as THIS environment would write it: a header,
            then '<name>==<version>' per locked distribution and per one
            that these bring with them ('brought_names'); a name not
            installed here is written as a comment, '# <name> absent'.
    """
    line_list = ["# GENERATED by 'python3 adm/lock.py' -- the reference",
                 "# environment (intend/54 P-2): every Python package the",
                 "# census ran green with. 'adm/container/Containerfile'",
                 "# installs it; 'hwut.about' compares an installation to it."]
    name_list = locked_names(path)
    for name in name_list + brought_names(name_list):
        version = installed_version(name)
        line_list.append("%s==%s" % (name, version) if version is not None
                         else "# %s absent" % name)
    return "\n".join(line_list) + "\n"


def lock_difference_list(path=LOCK_PATH):
    """
    RETURN: list[str], each locked distribution whose installed version
            differs from the lock, as '<name> <installed> (lock <pinned>)'
            -- 'absent' where it is not installed; empty where every one
            equals the lock. None, where no lock can be read.
    """
    pinned_db = lock_db(path)
    if not pinned_db: return None
    result = []
    for name, pinned in pinned_db.items():
        installed = installed_version(name)
        if installed != pinned:
            result.append("%s %s (lock %s)"
                          % (name, installed or "absent", pinned))
    return result


def _version_tuple(text):
    """
    RETURN: tuple[int], the leading numbers of a version ('3.0.43' ->
            (3, 0, 43)); () where it holds none.
    """
    return tuple(int(n) for n in re.findall(r"\d+", text.split("+")[0])[:4])


def help_rows(path=LIST_PATH):
    """
    RETURN: list[Row], what 'hwut.help' requires: the user requirements
            ('user_rows'). What is optional is 'optional_rows'.
    """
    return user_rows(path)


def missing(path=LIST_PATH, row_list=None):
    """
    RETURN: list[(Row, str)], each requirement of 'row_list' (by default
            what 'hwut.help' requires) that this machine lacks, with what
            is wrong: 'absent', 'too old: <version>', or, of a pinned one,
            'another version: <version>'. A module is looked
            for without importing it, a program on PATH.
            [], where every one stands.
    """
    import importlib.util
    import shutil
    result = []
    system = system_name()
    for r in (help_rows(path) if row_list is None else row_list):
        #  A REQUIREMENT OF OTHER SYSTEMS is none here: 'libvterm' serves
        #  'hwut_vterm', which needs a POSIX pseudo-terminal.
        if not r.holds_on(system): continue
        if r.kind == "program":
            if r.name != "python3" and shutil.which(r.name) is None:
                result.append((r, "absent"))
            continue
        if r.kind == "python":
            if importlib.util.find_spec(r.name) is None:
                result.append((r, "absent"))
                continue
            if r.least:
                try:
                    from importlib.metadata import version
                    found = version(r.name)
                except Exception:   # noqa: S110 -- a module without metadata is not judged
                    continue
                if r.exact_f:
                    if found != r.least:
                        result.append((r, "another version: %s" % found))
                elif _version_tuple(found) < _version_tuple(r.least):
                    result.append((r, "too old: %s" % found))
        elif r.kind == "library":
            import ctypes.util
            if ctypes.util.find_library(r.name) is None:
                result.append((r, "absent"))
    return result


def _width():
    """
    RETURN: int, the columns a notice is wrapped to: 'COLUMNS' where it
            stands, the terminal's else, 78 where neither is known --
            held between 40 and 120, as 'hwut.run' holds its width.
    """
    try:
        width = int(os.environ.get("COLUMNS", ""))
    except ValueError:
        try:              width = os.get_terminal_size().columns
        except OSError:   width = 78
    return max(40, min(120, width))


def _wrapped(text, width, indent):
    """
    RETURN: list[str], 'text' broken at blanks into lines of at most
            'width' columns, every line after the first led by 'indent'.
            A word longer than a line stands alone on its line.
    """
    line_list, line = [], ""
    for word in text.split():
        if line and len(line) + 1 + len(word) > width:
            line_list.append(line)
            line = indent + word
        else:
            line = "%s %s" % (line, word) if line else word
    if line: line_list.append(line)
    return line_list


def missing_text(missing_list, width=None):
    """
    RETURN: str, one paragraph per missing requirement -- what it is,
            what is wrong, what it serves, how Debian/Ubuntu and pip
            install it -- wrapped to 'width' (the terminal's, where None).
            "", for an empty list.
    """
    if width is None: width = _width()
    out = []
    for row, what in missing_list:
        noun = {"python":  "the Python module",
                "library": "the shared library",
                "program": "the program"}.get(row.kind, row.kind)
        out.extend(_wrapped("MISSING: %s '%s' (%s) -- %s."
                            % (noun, row.name, what, row.note.rstrip(".")),
                            width, "    "))
        if row.debian.startswith("pip:"):
            #  ONLY pip BRINGS IT under the name hwut calls.
            out.append("    pip:            pip install '%s'" % row.pip_spec()
                       if row.exact_f else
                       "    pip:            pip install %s" % row.debian[4:])
            continue
        out.append("    Debian/Ubuntu:  sudo apt install %s" % row.debian)
        if row.kind == "python":
            out.append("    pip:            pip install '%s'" % row.pip_spec()
                       if row.least
                       else "    pip:            pip install %s" % row.name)
    return "\n".join(out) + ("\n" if out else "")


def optional_missing(path=LIST_PATH):
    """
    RETURN: list[(Row, str)], each optional piece this machine lacks
            (OPTIONAL_TUPLE), with what is wrong; [], where every one
            stands.
    """
    return missing(path, optional_rows(path))


def optional_text(missing_list, width=None):
    """
    RETURN: str, one paragraph per optional piece absent -- what it
            enables, how Debian/Ubuntu or pip installs it -- wrapped to
            'width' (the terminal's, where None), as 'missing_text'. No
            problem is said: hwut works without it. "", for an empty list.
    """
    if width is None: width = _width()
    out = []
    for row, what in missing_list:
        noun = {"python":  "the Python module",
                "library": "the shared library",
                "program": "the program"}.get(row.kind, row.kind)
        out.extend(_wrapped("OPTIONAL: %s '%s' (%s) -- %s."
                            % (noun, row.name, what, row.note.rstrip(".")),
                            width, "    "))
        if row.debian.startswith("pip:"):
            out.append("    pip:            pip install %s" % row.debian[4:])
        else:
            out.append("    Debian/Ubuntu:  sudo apt install %s" % row.debian)
    return "\n".join(out) + ("\n" if out else "")
