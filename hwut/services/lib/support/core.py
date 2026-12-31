"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE 'hwut.support' COMMAND LINE -- the test writing support of one
         language and its demonstration, written where the person says,
         from any installed form (services E-217).

    hwut.support <language> <dir>
    hwut.support <language>-vterm <dir>

<language> is one of 'support/test_writing/LANGUAGES.conf': python, perl,
c, cpp, java, csharp, rust, go, node, verilog_c_testbench, vhdl_c_testbench, bash, powershell, erlang,
guile, haskell, prolog, fortran. '<language>-vterm' writes the TERMINAL
demonstration of that language instead (intend/59 N-13): a full-screen
program driven by hwut_vterm, which needs libvterm -- pip does not install
it. '<language>' alone needs nothing pip does not install: its first run is
green.

<dir> receives

    HWUT_ROOT/setup.conf      the template a new root receives
    HWUT_ROOT/toolbox.conf    the tools the copied files name: how each is
                              found and started. Where one is absent, the
                              tests that need it are skipped, not red
    <language>/         the language's test writing support
    <required>/         each port it stands on ('requires' in LANGUAGES.conf,
                        e.g. 'c' below 'cpp')
    hwucon/<language>/  the HWUCON parser, where the demonstration reads its
                        cases with it, from the package 'hwucon' (the face
                        'hwucon.libs'); Python's is the package itself
    TEST/               the demonstration in that language: its tests and
                        GOOD files ('.link's resolved into the files they
                        name)

and the face ends with MAKE IT IMPORTABLE: the lines that make the support
in '<dir>/<language>' reach a test of the person's own, and the line such a
test then writes. Then

    cd <dir>/TEST && hwut --plain

runs green. Nothing outside <dir> is written.

THE SOURCE is 'support/' where it stands (a clone), else the archive
'support.tar.xz' an installed hwut carries beside this module. The
demonstration names the support's place on ONE line, marked 'HWUT-SUPPORT-PATH', by the literal
'../../../test_writing/<language>'; written out it reads '../<language>',
the copy beside it. A line that names '../../../hwucon' reads '../hwucon'; a
line marked 'HWUT-TREE-ONLY' serves hwut's own tree and is left out.

REFUSED where <dir> stands and is not empty: the support lands in a place of
its own, never over what stands.

EXIT STATUS (E-1, services/_exit.py):
    0  OK       the tree written
    2  REFUSED  no such language, <dir> not empty or not writable, the
                language not carried, the package 'hwucon' without a parser
                in it, or the command line cannot be read
______________________________________________________________________________
"""
import os
import re
import shutil
import sys
import tarfile
import tempfile

from ..cmdline import face_parser, parse_or_refuse, usage_of
from ..._exit  import E_ExitCode
from ....auxiliary.shown_path import shown_path
from .hwucon_port import port_written as hwucon_port_written

HWUT          = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(
                    __file__)), "..", "..", ".."))
SUPPORT       = os.path.join(HWUT, "support")
#  An installed hwut carries 'support/' as this archive, beside the face.
ARCHIVE       = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                             "support.tar.xz")
LANGUAGE_FILE = os.path.join("support", "test_writing", "LANGUAGES.conf")
MARK          = "HWUT-SUPPORT-PATH"
#  WHERE A DEMONSTRATION FINDS THE HWUCON PARSER: in the source tree, and in a
#  copy; and the mark of a line that a copy does not get.
HWUCON_LITERAL = "../../../hwucon"
HWUCON_COPY    = "../hwucon"
TREE_ONLY_MARK = "HWUT-TREE-ONLY"
#  What a run or a build left in the source tree is no part of what is
#  written; nor is the port's own TEST -- the demonstration is the one.
LEFT_BEHIND   = ("OUT", "TMP", "__pycache__", "hwut-traces*", "hwut.log",
                 ".coverage", "node_modules",
                 #  ... and what a build left: executables, objects,
                 #  libraries, per-target build directories.
                 "*.exe", "*.o", "*.hi", "*.dyn_hi", "*.dyn_o", "*.so",
                 "*.rlib", "*.beam", "*.class", "*.work", "*.classes", "*.out",
                 "*.o.d", "*.obj", "build-*", ".gowork", "hwut_vterm_server", "ebin",
                 "hwut_vterm_port")
#  Fortran's module files are products, Go's 'go.mod' is a source.
MODULE_PRODUCT = "*.mod"
KEPT_NAME_SET  = {"go.mod"}
LINK_SUFFIX   = ".link"
#  THE TERMINAL DEMONSTRATION of a language: 'support/demo/<language>-vterm'.
VTERM_SUFFIX  = "-vterm"


def port_of(demonstration):
    """
    RETURN: str, the language whose port the demonstration 'demonstration'
            stands on: 'python' for 'python' and for 'python-vterm'.
    """
    if demonstration.endswith(VTERM_SUFFIX):
        return demonstration[:-len(VTERM_SUFFIX)]
    return demonstration


def fallback_literal(language):
    """
    RETURN: str, the literal by which a demonstration in the source tree
            names its port: '../../../test_writing/<language>'.
    """
    return "../../../test_writing/%s" % language


def source_root(demonstration, temp_dir):
    """
    RETURN: str, a directory holding 'support/test_writing/<language>' and
                 'support/demo/<demonstration>/TEST' (and the Python demo
                 the links name) -- 'HWUT' itself in a clone, else
                 'temp_dir' with the archive's members for it extracted.
            None, where neither carries the demonstration.
    """
    language = port_of(demonstration)
    if os.path.isdir(os.path.join(SUPPORT, "demo", demonstration, "TEST")) \
       and os.path.isdir(os.path.join(SUPPORT, "test_writing", language)):
        return HWUT
    if not os.path.isfile(ARCHIVE): return None
    prefix_tuple = ("support/test_writing/",
                    "support/demo/%s/" % demonstration,
                    "support/demo/python/TEST/GOOD/")
    with tarfile.open(ARCHIVE, "r:xz") as archive:
        member_list = [m for m in archive.getmembers()
                       if m.name.startswith(prefix_tuple)]
        if not any(m.name.startswith(prefix_tuple[1]) for m in member_list):
            return None
        try:
            archive.extractall(temp_dir, members=member_list, filter="data")
        except TypeError:       # a Python before extraction filters
            archive.extractall(temp_dir, members=member_list)
    return temp_dir


#  THE VOCABULARY OF AN ENTRY OF 'LANGUAGES.conf' (ruled 2026-12-21: "nimm
#  die strukturpruefung in die luecken auf"): every key it may state, and
#  what its value is. A key not listed, or a value of another kind, is a
#  fault -- a typo never stands silently as a default.
ENTRY_KEY_DB = {
    "title":     "a string",
    "home":      "a string",
    "reference": "a boolean",
    "use":       "a list of strings",
    "test":      "a string or a list of strings",
    "note":      "a string",
    "requires":  "a list of strings",
}


def _kind_fits(what, node):
    """RETURN: bool, True where 'node' is the kind of value 'what' (a text
    of ENTRY_KEY_DB) names."""
    def string_f(n): return isinstance(getattr(n, "value", None), str)
    def list_f(n):   return hasattr(n, "item_list") \
                            and all(string_f(item) for item in n.item_list)
    if what == "a string":          return string_f(node)
    if what == "a boolean":         return getattr(node, "value", None) \
                                           in (True, False) \
                                           and isinstance(node.value, bool)
    if what == "a list of strings": return list_f(node)
    return string_f(node) or list_f(node)


def language_read(root):
    """
    RETURN: [0] dict, as 'language_db' gives it, of every entry read.
            [1] list[str], every fault of the file, 'file:line: text': the
                parse's, an entry that is no object, a key the vocabulary
                (ENTRY_KEY_DB) does not know, a value of another kind.
            ({}, []), where the file is absent.
    """
    from ....auxiliary import hwucon_facade as hwucon
    from ....auxiliary.command import system_reading
    from ....auxiliary.shown_path import shown_path
    path = os.path.join(root, LANGUAGE_FILE)
    if not os.path.isfile(path): return {}, []
    document, parse_fault_list = hwucon.read_file(path, **system_reading())
    shown      = shown_path(LANGUAGE_FILE)
    fault_list = ["%s:%i: %s" % (shown, f.position.line, f.message)
                  for f in parse_fault_list]
    known      = ", ".join(ENTRY_KEY_DB)
    result     = {}
    for entry in document.entry_list:
        node = entry.node
        if not hasattr(node, "get"):
            fault_list.append("%s:%i: '%s' is a language: an object "
                              "'{ ... }' of %s"
                              % (shown, entry.key_position.line, entry.key,
                                 known))
            continue
        for inner in node.entry_list:
            what = ENTRY_KEY_DB.get(inner.key)
            if what is None:
                fault_list.append("%s:%i: '%s.%s': LANGUAGES.conf knows no "
                                  "such key -- it knows %s"
                                  % (shown, inner.key_position.line,
                                     entry.key, inner.key, known))
            elif not _kind_fits(what, inner.node):
                fault_list.append("%s:%i: '%s.%s' is %s"
                                  % (shown, inner.key_position.line,
                                     entry.key, inner.key, what))

        def value(key, default=None):
            """RETURN: the plain value of 'key' in the entry; 'default', else."""
            item = node.get(key)
            if item is None: return default
            if hasattr(item.node, "item_list"):
                return [x.value for x in item.node.item_list]
            return item.node.value
        result[entry.key] = {"home": value("home"),
                             "use":  value("use", []),
                             "test": value("test", ""),
                             "note": value("note"),
                             "requires": value("requires", []),
                             "title": value("title"),
                             "reference": value("reference") is True,
                             "line": entry.key_position.line}
    return result, fault_list


def language_db(root):
    """
    RETURN: dict, language -> dict of its 'LANGUAGES.conf' entry: 'home',
            'use' (list[str], the MAKE IT IMPORTABLE lines, '<dir>' standing
            for where the support is written), 'test' (str, the line a test
            writes, or list[str], its lines), 'note' (str or None),
            'requires' (list[str], the ports it stands on), 'reference'
            (bool) and 'line' (int, where the entry stands); {} where the
            file is absent. Its faults
            are 'language_read's; 'main' refuses where there is one.
    """
    return language_read(root)[0]


def _ignored(directory, name_list, extra=()):
    """
    RETURN: set[str], the names in 'name_list' (below 'directory') that are
            not written: what a run or a build left, and 'extra'.
    """
    import fnmatch
    out = set(shutil.ignore_patterns(*(LEFT_BEHIND + tuple(extra)))(
              directory, name_list))
    out |= {n for n in name_list if fnmatch.fnmatch(n, MODULE_PRODUCT)
            and n not in KEPT_NAME_SET}
    return out


def _copied(source, target):
    """
    RETURN: None. 'source' is copied to 'target', what a run left behind
            excepted; a file opening with '#!' is made executable again (a
            wheel carries no mode bits).
    """
    shutil.copytree(source, target, ignore=_ignored)
    for directory, _, name_list in os.walk(target):
        for name in name_list:
            path = os.path.join(directory, name)
            with open(path, "rb") as fh: head = fh.read(2)
            if head == b"#!":
                os.chmod(path, os.stat(path).st_mode | 0o111)


def _port_written(root, language, target):
    """
    RETURN: str, '<target>/<language>', the language's support written:
            its modules and documents, its own TEST left out.
    """
    port = os.path.join(target, language)
    if os.path.isdir(port): return port            # required twice
    shutil.copytree(os.path.join(root, "support", "test_writing", language),
                    port, ignore=lambda d, n: _ignored(d, n, ("TEST",)))
    return port


def _links_resolved(test_dir, source_test_dir):
    """
    RETURN: int, the number of '.link's in 'test_dir/GOOD' replaced by the
            '.txt' nominal they name -- read from where the link stood in
            'source_test_dir'.
    """
    good, count = os.path.join(test_dir, "GOOD"), 0
    if not os.path.isdir(good): return 0
    for name in sorted(os.listdir(good)):
        if not name.endswith(LINK_SUFFIX): continue
        link = os.path.join(good, name)
        with open(link, encoding="utf-8") as fh: target = fh.read().strip()
        named = os.path.normpath(os.path.join(source_test_dir, "GOOD", target))
        shutil.copyfile(named, link[:-len(LINK_SUFFIX)] + ".txt")
        os.remove(link)
        count += 1
    return count


def _set_for_copy(text, literal, replacement):
    """
    RETURN: str, the 'text' of a demonstration's file as a copy holds it: the
            port at 'replacement' instead of the source tree's 'literal',
            the HWUCON parser at '../hwucon', no line marked
            'HWUT-TREE-ONLY'.
    """
    text = text.replace(literal, replacement).replace(HWUCON_LITERAL, HWUCON_COPY)
    if TREE_ONLY_MARK not in text: return text
    return "".join(line for line in text.splitlines(keepends=True)
                   if TREE_ONLY_MARK not in line)


def _marked_line_set(test_dir, language, replacement):
    """
    RETURN: int, the number of files in 'test_dir' that were changed for the
            copy ('_set_for_copy').
    """
    literal, count = fallback_literal(language), 0
    for directory, _, name_list in os.walk(test_dir):
        for name in name_list:
            path = os.path.join(directory, name)
            try:
                with open(path, encoding="utf-8") as fh: text = fh.read()
            except (UnicodeDecodeError, OSError):
                continue
            copy = _set_for_copy(text, literal, replacement)
            if copy == text: continue
            with open(path, "w", encoding="utf-8") as fh: fh.write(copy)
            count += 1
    return count


def _demo_features_written(language, target):
    """
    RETURN: int, 0: a copy takes no feature directory and no file of
            requirement ids with it (spec/47 2.5). It writes 'names' into
            'target/TEST/hwut.conf' (spec/46 4.2) -- 'p' the
            demonstration's own id, 'demo.<language>' -- so the copied
            headers' '$p.<member>' resolve as they did at home. Where the
            copy stands below no file of requirement ids, no link is checked.

    A COPY KEEPS ITS LINKS (ND1).
    """
    demo_id = "demo." + language
    #  THE NAMES STAND IN THE TEST DIRECTORY'S OWN CONF: every reading of
    #  the directory meets it, from above and from inside.
    conf  = os.path.join(target, "TEST", "hwut.conf")
    block = ("    #  The requirement names of the copied demonstration (spec/46 "
             "4.2): its\n    #  headers link '$p.<member>'.\n"
             "    requirements {\n        names { p: \"%s\" }\n    }\n"
             % demo_id)
    text  = ""
    if os.path.isfile(conf):
        with open(conf, encoding="utf-8") as fh: text = fh.read()
    if "hwut {" in text:
        cut  = text.rindex("}")
        text = text[:cut] + block + text[cut:]
    else:
        text += "hwut {\n" + block + "}\n"
    with open(conf, "w", encoding="utf-8") as fh:
        fh.write(text)
    return 0


def written(demonstration, target, replacement=None):
    """
    RETURN: [0] str, the 'TEST' directory written below 'target'.
            [1] dict, the language's 'LANGUAGES.conf' entry (language_db).
            None, where this installation carries no such language.
    Raises OSError where 'target' cannot be written, or the package 'hwucon'
    gives no parser in the language.

    'replacement' takes the place of the source literal on the marked line;
    by default '../<language>', the copy written beside TEST.
    """
    temp_dir = tempfile.mkdtemp(prefix="hwut_support_")
    language = port_of(demonstration)
    try:
        root = source_root(demonstration, temp_dir)
        if root is None: return None
        entry = language_db(root).get(language)
        if entry is None: return None
        source_test = os.path.join(root, "support", "demo", demonstration,
                                   "TEST")
        os.makedirs(target, exist_ok=True)
        for port in [language] + list(entry["requires"]):
            _port_written(root, port, target)
        if demonstration == language and _names_hwucon(source_test):
            fault = hwucon_port_written(language, os.path.join(target, "hwucon"))
            if fault is not None: raise OSError(fault)
        test = os.path.join(target, "TEST")
        _copied(source_test, test)
        _links_resolved(test, source_test)
        _marked_line_set(test, language,
                         replacement or "../%s" % language)
        _demo_features_written(language, target)
        #  THE ROOT IS THE TEMPLATE (services E-25, D-43); beside it stand
        #  the tools that the copied files name (spec/63 section 4).
        from ..._boundary import written as root_written
        setup_path = root_written(target)
        _tools_written(os.path.dirname(setup_path), target)
        return test, entry
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


def _names_hwucon(source_test):
    """
    RETURN: True, if a file of the demonstration 'source_test' names the place
                  of the HWUCON parser: the demonstration reads its cases with
                  it, and the copy is to hold the parser;
            False, else.
    """
    for name in sorted(os.listdir(source_test)):
        try:
            with open(os.path.join(source_test, name), encoding="utf-8") as fh:
                if HWUCON_LITERAL in fh.read(): return True
        except (OSError, UnicodeDecodeError):
            continue
    return False


BASH_PROBE = ("$( bash -c 'test \\\"$BASH_VERSINFO\\\" -ge 4 || { echo "
              "\\\"bash $BASH_VERSION is found, 4 or newer is needed "
              "=> macOS: brew install bash\\\"; exit 1; }' )")

FLOCK_PROBE = ("$( sh -c 'command -v flock > /dev/null || { echo "
               "\\\"flock is not found => macOS: brew install flock\\\"; "
               "exit 1; }' )")

#  HOW THE TOOLS OF THE SUPPORT ARE FOUND AND STARTED on the machine of whoever
#  receives a copy: name -> (its probe, its call; None: it has none). The root
#  of a copy names no toolbox: 'local' promises them all.
TOOL_DB = {
    #  THE START WORD (intend/85): on a machine that built the program itself,
    #  'env' starts it as it stands.
    "execute":   ("env", "env"),
    "sh":        ("sh", "sh"),                "make":     ("make", "make"),
    "gcc":       ("gcc", "gcc"),              "gfortran": ("gfortran",
                                                           "gfortran"),
    "go":        ("go", "go"),                "rustc":    ("rustc", "rustc"),
    "ghc":       ("ghc", "ghc"),              "erlang":   ("escript",
                                                           "escript"),
    "guile":     ("guile", "guile"),          "swipl":    ("swipl", "swipl"),
    "java":      ('[ "java", "javac" ]', "java"),
    "dotnet":    ("dotnet", "dotnet"),
    "node":      ("node", "node"),            "perl":     ("perl", "perl"),
    "pwsh":      ("pwsh", "pwsh"),            "ghdl":     ("ghdl", "ghdl"),
    "verilator": ("verilator", "verilator"),
    "libvterm":  ("library:vterm", None),
    #  bash 4 OR NEWER (intend/59, ruled 2026-12-31): the probe says the
    #  version it found and how a newer is had; nothing is started by it.
    "bash":      (BASH_PROBE, None),
    #  'flock' of util-linux, which macOS lacks: the bash demonstration.
    "flock":     (FLOCK_PROBE, None),
}

_TOOLS_RE = re.compile(r"(?<![\w.])tools\s*[=:]\s*\[([^\]]*)\]")


#  A TOOL CALL, '%( dev.gcc ... )'; a build, which takes 'make' of the place.
_CALL_RE  = re.compile(r"%\(\s*([A-Za-z0-9_][\w.+-]*)")
_BUILD_RE = re.compile(r"\bframework\s*[=:]\s*\"make\"")


def _named_path_set(target):
    """RETURN: set of str, the tools that the files below 'target' name, in
    'tools:' or in a tool call, each a name or a path whose last word
    'TOOL_DB' knows; the 'make' and the start word of each namespace named,
    where a file builds."""
    found, build_f = set(), False
    for directory, _, name_list in os.walk(target):
        for name in name_list:
            try:
                with open(os.path.join(directory, name),
                          encoding="utf-8") as fh:
                    text = fh.read()
            except (OSError, UnicodeDecodeError):
                continue
            for word_list in _TOOLS_RE.findall(text):
                found.update(re.findall(r'"([^"]+)"', word_list))
            found.update(_CALL_RE.findall(text))
            build_f = build_f or _BUILD_RE.search(text) is not None
    found = {path for path in found if path.rpartition(".")[2] in TOOL_DB}
    if build_f:
        found |= {"%s.%s" % (path.rpartition(".")[0], tool)
                  for path in found if "." in path
                  for tool in ("make", "execute")}
    return found


def _tools_written(record_directory, target):
    """
    RETURN: int, the number of tools that the files below 'target' name,
            each defined ('TOOL_DB') in the 'toolbox.conf' written into the
            'record_directory' of the copy, at the path it is named by:
            the namespace of 'dev.gcc' is there one of tools of this machine;
            0: none, no file.
    """
    found = _named_path_set(target)
    if not found: return 0
    line_list = ["#  THE TOOLS of the copied test writing support: 'probe'",
                 "#  says how one sees that a tool is there, 'call' how it",
                 "#  is started ('%( <tool> <argument>... )').", ""]
    with open(os.path.join(record_directory, "toolbox.conf"), "w",
              encoding="utf-8") as fh:
        fh.write("\n".join(line_list + _toolbox_line_list(found)) + "\n")
    return len(found)


def _tool_line(name):
    """RETURN: str, the entry of the tool 'name' of 'TOOL_DB'."""
    probe, call = TOOL_DB[name]
    return '%s { probe: %s%s, doc: "Named by the copied support." }' \
           % (name, probe if probe.startswith("[") else '"%s"' % probe,
              "" if call is None else ', call: "%s"' % call)


def _toolbox_line_list(path_set):
    """RETURN: list of str, the 'toolbox { }' that holds the tools 'path_set'
    by their paths, each namespace once, one level or more."""
    def body(outer, depth):
        """RETURN: list of str, what stands in the namespace 'outer'."""
        pad  = "    " * depth
        rest = [path[len(outer):] for path in sorted(path_set)
                if path.startswith(outer)]
        lines = [pad + _tool_line(name) for name in rest if "." not in name]
        for name in dict.fromkeys(name.partition(".")[0] for name in rest
                                  if "." in name):
            lines += ['%s%s { doc: "The tools of this machine.", toolbox {'
                      % (pad, name)] \
                     + body("%s%s." % (outer, name), depth + 1) \
                     + [pad + "} }"]
        return lines
    return ["toolbox {"] + body("", 1) + ["}"]


def importable_lines(entry, target):
    """
    RETURN: list[str], the MAKE IT IMPORTABLE block for 'entry' with
            '<dir>' replaced by the absolute 'target'.
    """
    where = shown_path(os.path.abspath(target))      # '/' everywhere (N-11)
    line_list = ["MAKE IT IMPORTABLE -- for a test of your own:"]
    line_list += ["    %s" % line.replace("<dir>", where)
                  for line in entry["use"]]
    test = entry["test"]
    for i, line in enumerate([test] if isinstance(test, str) else test):
        if not line: continue
        if i == 0: line_list.append("A TEST THEN WRITES:")
        line_list.append("    %s" % line.replace("<dir>", where))
    if entry["note"]:
        line_list.append("NOTE:    %s" % entry["note"].replace("<dir>", where))
    return line_list


NAME   = "hwut.support"
PARSER = face_parser(NAME, "Write the test writing support of a language "
                     "and its demonstration.", wish_f=False,
                     word_help="the language, then the directory to write",
                     word_metavar="<language> <dir>")
USAGE  = usage_of(PARSER, {"word": True})
HELP   = __doc__.split("\n", 2)[2].rsplit("_" * 10, 1)[0].rstrip() \
         + "\n" + USAGE


def main(argv=None, write=None):
    """
    RETURN: E_ExitCode, the exit status (see the module purpose).
    """
    write = write or print
    argv  = sys.argv[1:] if argv is None else list(argv)
    if "--help" in argv:
        from ..._core import man_page
        write(man_page(NAME, HELP))
        return E_ExitCode.OK
    arguments, completion_f = parse_or_refuse(PARSER, argv, write)
    if completion_f: return E_ExitCode.OK
    db, fault_list = language_read(HWUT)
    if fault_list:
        for fault in fault_list: write("REFUSED: %s" % fault)
        write("REFUSED: '%s' writes nothing while %s holds a fault"
              % (NAME, LANGUAGE_FILE.replace(os.sep, "/")))
        return E_ExitCode.REFUSED
    known = ", ".join(db)
    if arguments is None or len(arguments.word) != 2:
        if arguments is not None:
            write("REFUSED: '%s' takes two words, a language and the "
                  "directory to write -- the languages: %s" % (NAME, known))
        write(USAGE)
        return E_ExitCode.REFUSED
    demonstration, target = arguments.word
    language = port_of(demonstration)
    if language not in db:
        write("REFUSED: '%s' is no language of the test writing support "
              "-- the languages: %s; '<language>%s' for its terminal "
              "demonstration" % (demonstration, known, VTERM_SUFFIX))
        return E_ExitCode.REFUSED
    title = db[language]["title"] or language
    if os.path.isdir(target) and os.listdir(target):
        write("REFUSED: '%s' is not empty -- name a new directory" % target)
        return E_ExitCode.REFUSED
    if os.path.exists(target) and not os.path.isdir(target):
        write("REFUSED: '%s' stands and is no directory" % target)
        return E_ExitCode.REFUSED
    try:
        result = written(demonstration, target)
    except OSError as error:
        write("REFUSED: '%s' cannot be written: %s" % (target, error))
        return E_ExitCode.REFUSED
    if result is None:
        write("REFUSED: this installation carries no test writing support "
              "in %s (neither 'support/' nor 'support.tar.xz')" % title)
        return E_ExitCode.REFUSED
    test, entry = result
    write("WRITTEN: %s -- the test writing support in %s, and its %s"
          "demonstration" % (shown_path(target), title,
                             "terminal " if demonstration != language
                             else ""))
    write("    %s" % shown_path(os.path.join(target, language)))
    for port in entry["requires"]:
        write("    %s   (the %s support stands on it)"
              % (shown_path(os.path.join(target, port)), title))
    if os.path.isdir(os.path.join(target, "hwucon")):
        write("    %s   (the HWUCON parser in %s, from the package 'hwucon')"
              % (shown_path(os.path.join(target, "hwucon")), title))
    write("    %s" % shown_path(test))
    write("NEXT:    cd %s && hwut --plain" % shown_path(test))
    for line in importable_lines(entry, target):
        write(line)
    return E_ExitCode.OK


if __name__ == "__main__":
    #  A TERMINAL SIGNAL IS AN ENDING, NOT A CRASH (E-55).
    from ..._exit import guarded
    sys.exit(guarded(NAME, main))
