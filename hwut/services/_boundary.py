"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE BOUNDARY -- WHAT IS WRITTEN, AND WHERE IT MAY GO.

Every face of this framework works inside a TREE, and a tree is what
'HWUT_ROOT/setup.conf' bounds. Without it there is no root to make a path
relative to, no place for 'HWUT_ROOT/labels.txt', and no answer to 'which
directories are mine'. A face that proceeds without one is guessing,
so every face refuses -- and HINTS at the way out
('tree_explorer.ROOT_CONF_HINT_STR').

PLACING ONE IS 'hwut.sanitize's (services E-25, amended 2026-10-08):
'hwut.sanitize.propose' proposes 'root <directory>' and
'hwut.sanitize.apply' -- or 'hwut.sanitize.root <directory>' -- writes
it. This module holds the TEXT that is written and the CANDIDATES;
the asking is the sanitize face's.

THE CANDIDATES (ruled 2026-10-08) are the REPOSITORY ROOTS at or above
the directory -- of the open-source version control tools, each by
the marker it leaves ('REPOSITORY_MARK_TUPLE') -- and THE CURRENT
DIRECTORY.
'hwut.sanitize.root' with no directory puts them before a person as a
menu; 'hwut.sanitize.propose' writes them as commands.

WHAT IS WRITTEN IS NOT AN EMPTY BLOCK (E-25). The file carries the
whole 'language-setup' table: every language with the coverage tool
hwut drives for it, if any (coverage D-46), its 'extensions' -- every one owned
by a single entry -- its 'interpreter' where a launcher takes a source
file, and 'coverage_target = "%.cov.exe"' for the gcc family.
'hwut.config.show --root-conf-template' prints the same text.
______________________________________________________________________________
"""
import os

CANDIDATE_MAX_N = 8

#  THE MARKER OF A REPOSITORY'S ROOT, and the system's name. OPEN-SOURCE
#  TOOLS ONLY (ruled 2026-10-08), each known by a directory or file it
#  leaves at the root -- nothing is run to find one.
REPOSITORY_MARK_TUPLE = ((".git",      "git"),
                         (".hg",       "mercurial"),
                         (".svn",      "svn"),
                         (".jj",       "jujutsu"),
                         (".bzr",      "bazaar"),
                         ("_darcs",    "darcs"),
                         (".pijul",    "pijul"),
                         (".fslckout", "fossil"),
                         ("_FOSSIL_",  "fossil"))

from hwut.auxiliary.no_entry import ROOT_CONF_NAME       # noqa: E402  (E-235)

#  WHAT IS WRITTEN (E-25): the boundary WITH the language table. Every
#  per-language default HWUT once carried in code -- the coverage
#  candidates of coverage D-2, the interpreters of the adapter -- stands
#  here, in the one file an author reads, and nowhere else (exploration
#  R-73, coverage D-26). This text is the ONE template; 'offered_text'
#  shows it, 'placed' writes it, byte for byte.
ROOT_CONF_TEXT = """\
#  SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#  --------------------------------------------------------------------------
#
#  THE ROOT OF THIS TREE, and the boundary of the climb.
#
#  Every face ASCENDS from where it is called, collecting each
#  'hwut.conf' it passes, until it reaches this file. What is collected
#  is then applied OUTERMOST FIRST -- this file first of all -- so the
#  innermost word wins and a test directory's own 'hwut.conf' has the
#  last word before the source headers.
#
#  It plays TWO ROLES: it is the MOST DOMINANT configuration there is,
#  and it STOPS the climb, so nothing above this project can reach into
#  it. An empty block is a complete statement -- it says only 'the tree
#  ends here', which is what this one says.
#
#  LOCAL KEYS ARE REFUSED HERE -- 'on_entry', 'on_exit', 'collision',
#  'dependency' and the directory's own targets name local matters and
#  belong in a test directory's own 'hwut.conf'.
#
#  'language-setup' STANDS HERE AND NOWHERE ELSE (exploration R-73): one
#  block per language, holding everything HWUT does WITH that language.
#  The block's NAME is the language; a source file's 'language' word
#  selects it by that name, and the name is free -- 'dep4711_c' is a
#  language. Where a header states no language, 'extensions' selects.
#
#      extensions       the file extensions that select this entry
#      interpreter      the call for an interpreted test; the entry's
#                       own name where unstated
#      coverage         the ONE coverage tool, one hwut drives; absent
#                       where hwut drives none for the language
#      format           what that tool writes, one it offers; absent for
#                       its default
#      coverage_target  the coverage-capable build target of a compiled
#                       test; '%' is the source file's stem (R-74)
#
#  NO TOOL IS ELECTED (coverage D-46): a tool this machine lacks is a
#  refusal naming it, and no other is tried. 'hwut.cov.formats' prints
#  the tools hwut drives and the formats each offers.
#
#  WHAT IS LEFT OUT IS LEFT OUT ON PURPOSE. No 'interpreter' where a
#  language is compiled, or where no launcher takes a source file as
#  its first argument. Every extension is owned by ONE entry: '.m' is
#  objective-c's (a MATLAB or Octave file states 'language'), '.pl' is
#  perl's (Prolog has '.pro'), '.sh' is bash's ('shell' names 'sh' and
#  claims nothing). '.h' is not claimed: a header is not a test. A
#  language's name is a bare word, shell-safe: 'csharp', 'fsharp',
#  'vbdotnet'.
#  --------------------------------------------------------------------------
hwut {
    language-setup {
        c             { extensions      = [".c"]
                        coverage        = "gcov"
                        coverage_target = "%.cov.exe" }
        c++           { extensions      = [".cpp", ".cc", ".cxx"]
                        coverage        = "gcov"
                        coverage_target = "%.cov.exe" }
        objective-c   { extensions      = [".m"]
                        coverage        = "gcov"
                        coverage_target = "%.cov.exe" }
        objective-c++ { extensions      = [".mm"]
                        coverage        = "gcov"
                        coverage_target = "%.cov.exe" }
        fortran       { extensions      = [".f", ".for", ".f77", ".f90", ".f95", ".f03", ".f08"]
                        coverage        = "gcov"
                        coverage_target = "%.cov.exe" }
        ada           { extensions      = [".adb", ".ads"]
                        coverage        = "gcov"
                        coverage_target = "%.cov.exe" }
        modula-2      { extensions      = [".mod", ".def"]
                        coverage        = "gcov"
                        coverage_target = "%.cov.exe" }
        cobol         { extensions      = [".cob", ".cbl"]
                        coverage        = "gcov"
                        coverage_target = "%.cov.exe" }
        vala          { extensions      = [".vala"]
                        coverage        = "gcov"
                        coverage_target = "%.cov.exe" }
        nim           { extensions      = [".nim"]
                        interpreter     = "nim r"
                        coverage        = "gcov" }
        assembly      { extensions      = [".s", ".asm"]
                        coverage        = "gcov"
                        coverage_target = "%.cov.exe" }
        python        { extensions      = [".py", ".pyw"]
                        interpreter     = "python3"
                        coverage        = "coverage" }
        cython        { extensions      = [".pyx"]
                        coverage        = "coverage" }
        lua           { extensions      = [".lua"]
                        interpreter     = "luau" }
        #  'go run' COMPILES AT EVERY CALL, under the RUN'S caps: on a cold
        #  cache Go writes its runtime archive, above the default 10 MB per
        #  file, and the application ends before it answers ('no-session').
        #  State 'caps { file_size_mb = 256 }', or build by make with the cap
        #  in 'build { caps }' (services E-212).
        go            { extensions      = [".go"]
                        interpreter     = "go run" }
        rust          { extensions      = [".rs"] }
        swift         { extensions      = [".swift"]
                        interpreter     = "swift" }
        d             { extensions      = [".d", ".di"]
                        interpreter     = "rdmd"
                        coverage        = "gcov" }
        zig           { extensions      = [".zig"]
                        interpreter     = "zig run" }
        crystal       { extensions      = [".cr"]
                        interpreter     = "crystal run" }
        julia         { extensions      = [".jl"]
                        interpreter     = "julia" }
        r             { extensions      = [".r", ".R"]
                        interpreter     = "Rscript" }
        haskell       { extensions      = [".hs", ".lhs"]
                        interpreter     = "runghc" }
        erlang        { extensions      = [".erl", ".hrl"]
                        interpreter     = "escript" }
        elixir        { extensions      = [".ex", ".exs"]
                        interpreter     = "elixir" }
        ocaml         { extensions      = [".ml", ".mli"]
                        interpreter     = "ocaml" }
        clojure       { extensions      = [".clj", ".cljs", ".cljc"]
                        interpreter     = "clojure" }
        scheme        { extensions      = [".scm", ".ss"]
                        interpreter     = "guile --no-auto-compile" }
        common-lisp   { extensions      = [".lisp", ".lsp"]
                        interpreter     = "sbcl --script" }
        prolog        { extensions      = [".pro"]
                        interpreter     = "swipl" }
        solidity      { extensions      = [".sol"] }
        dart          { extensions      = [".dart"]
                        interpreter     = "dart" }
        flutter       { }
        java          { extensions      = [".java"]
                        interpreter     = "java" }
        kotlin        { extensions      = [".kt", ".kts"]
                        interpreter     = "kotlinc -script" }
        scala         { extensions      = [".scala", ".sc"]
                        interpreter     = "scala" }
        groovy        { extensions      = [".groovy"]
                        interpreter     = "groovy" }
        javascript    { extensions      = [".js", ".mjs", ".cjs", ".jsx"]
                        interpreter     = "node" }
        typescript    { extensions      = [".ts", ".tsx"]
                        interpreter     = "ts-node" }
        ruby          { extensions      = [".rb"]
                        interpreter     = "ruby" }
        php           { extensions      = [".php"]
                        interpreter     = "php" }
        perl          { extensions      = [".pl", ".pm", ".t"]
                        interpreter     = "perl" }
        shell         { interpreter     = "sh" }
        bash          { extensions      = [".sh", ".bash"]
                        interpreter     = "bash"
                        coverage        = "kcov" }
        zsh           { extensions      = [".zsh"]
                        interpreter     = "zsh" }
        powershell    { extensions      = [".ps1"]
                        interpreter     = "pwsh" }
        tcl           { extensions      = [".tcl"]
                        interpreter     = "tclsh" }
        csharp        { extensions      = [".cs", ".csx"] }
        fsharp        { extensions      = [".fs", ".fsx"]
                        interpreter     = "dotnet fsi" }
        vbdotnet      { extensions      = [".vb"] }
        matlab        { }
        octave        { interpreter     = "octave" }
        verilog       { extensions      = [".v", ".vh"] }
        systemverilog { extensions      = [".sv", ".svh"] }
        vhdl          { extensions      = [".vhd", ".vhdl"]
                        coverage        = "gcov" }
        pascal        { extensions      = [".pas", ".pp"] }
        delphi        { extensions      = [".dpr"] }
    }

    #  HOW DIFFERENCES ARE ALIGNED FOR DISPLAY (compare C-16). These shape
    #  what a diff SHOWS -- which line stands beside which -- and never a
    #  verdict. Every application of the tree receives them through
    #  'app_defaults'; a test directory's 'hwut.conf' may state its own.
    app_defaults {
        diff_display_parameters {
            search_budget = 20000   # expansions a section may search
            margin        = 0.1     # 'clearly the closest' by this much
            lowest_n      = 4       # else the n cheapest pairs anchor
            context_k     = 1       # lines either side in a pair's cost
        }
    }
}
"""


#  HOW EACH CONFIGURATION MANAGEMENT SYSTEM IS ASKED (intend/53 V-4,
#  V-7): its revision, its local changes, and the hint in its own words.
#  'hwut.sanitize.root' writes the one whose repository it finds ACTIVE
#  and the others commented; where it finds none it can ask, a revision
#  named by hand stands active (HAND_NAMED_REVISION).
GET_DATA_DB = {
    "git":       ("$(git rev-parse HEAD)",
                  "$(git status --porcelain)",
                  "avoid untracked files and commit modifications"),
    "mercurial": ("$(hg log -r . -T '{node}')",
                  "$(hg status)",
                  "commit modifications, add or forget unknown files"),
    "svn":       ("$(svn info --show-item revision)",
                  "$(svn status)",
                  "commit modifications, add or delete unversioned items"),
    "perforce":  ("$(p4 changes -m1 ...#have | cut -d' ' -f2)",
                  "$(p4 opened 2>/dev/null)",
                  "submit open changelists, reconcile offline edits"),
}
GET_DATA_ORDER_TUPLE = ("git", "mercurial", "svn", "perforce")


#  A REVISION NAMED BY HAND (ruled 2026-12-14): where no repository hwut
#  can ask stands, the revision is a name the user gives -- in practice a
#  version, by nature a name -- and its first one is LUCA.
from hwut.auxiliary.revision import HAND_NAMED_REVISION      # noqa: E402


def get_data_text(system):
    """
    RETURN: str, the 'get_data { }' block of a root conf, four spaces in:
                 'system''s commands active and the other systems'
                 commented, if 'system' is one of GET_DATA_DB;
            str, a revision NAMED BY HAND active -- HAND_NAMED_REVISION,
                 nothing detected -- and every system commented, else.
    """
    line_list = [
        "    #  HOW THE CONFIGURATION MANAGEMENT IS ASKED (intend/53): the",
        "    #  revision every verdict record of a run names; whether the",
        "    #  files differ from it ('<revision>+changes', no evidence);",
        "    #  the hint for a clean revision. A value is fixed, or a",
        "    #  '$( ... )' run by 'bash -c' beside 'HWUT_ROOT/'. Combine",
        "    #  several systems in a script of the project's own.",
    ]
    if system not in GET_DATA_DB:
        line_list += [
            "    #  NO REPOSITORY HWUT CAN ASK: the revision is NAMED BY HAND.",
            "    #  Rename it for every release; nothing can tell local",
            "    #  changes, so a record under it rests on that discipline.",
            "    #  While it is %s, a run names no revision in its closing" % HAND_NAMED_REVISION,
            "    #  NOTE; the verdicts are recorded under it all the same.",
            "    get_data { revision:             \"%s\"" % HAND_NAMED_REVISION,
            "               local_changes_detect: \"\"",
            "               local_changes_hint:   \"name a new revision in "
            "HWUT_ROOT/setup.conf\" }"]
    for name in GET_DATA_ORDER_TUPLE:
        revision, detect, hint = GET_DATA_DB[name]
        mark = "" if name == system else "# "
        line_list += ["    #  %s" % name,
                      "    %sget_data { revision:             \"%s\"" % (mark, revision),
                      "    %s           local_changes_detect: \"%s\"" % (mark, detect),
                      "    %s           local_changes_hint:   \"%s\" }" % (mark, hint)]
    return "\n".join(line_list) + "\n"


#  WHO SIGNS A RECORD OF VERDICTS (intend/53 V-23): offered commented --
#  a key is the user's to place, never hwut's to invent.
SIGN_TEXT = "\n".join([
    "    #  SIGNED RECORDS (intend/53 V-23): the root's commands sign every",
    "    #  'BOOK/<revision>.csv' and 'hwut.verify' checks it. 'record' gets",
    "    #  the bytes on stdin and prints the signature; 'verify' gets them",
    "    #  on stdin, the signature in '$HWUT_SIGNATURE', exit 0 = good. Keep",
    "    #  the key where forgers are not: CI alone, an HSM.",
    "    # sign {",
    "    #     record: \"$(ssh-keygen -Y sign -q -f <key> -n hwut-record)\"",
    "    #     verify: \"$(ssh-keygen -Y verify -f HWUT_ROOT/allowed_signers"
    " -I <identity> -n hwut-record -s \\\"$HWUT_SIGNATURE\\\")\"",
    "    # }"])


def root_conf_text(system):
    """
    RETURN: str, the root conf template, ROOT_CONF_TEXT, with the
                 'get_data' block of 'system' (get_data_text) and the
                 commented 'sign' block (SIGN_TEXT) as the first entries
                 of its 'hwut {' block.
    """
    head, sep, tail = ROOT_CONF_TEXT.partition("\nhwut {\n")
    return head + sep + get_data_text(system) + "\n" + SIGN_TEXT + "\n" \
           + tail


def get_data_lacking_f(directory):
    """
    RETURN: bool, True where the 'HWUT_ROOT/setup.conf' in 'directory' is
                  read without a 'get_data' of its own -- the faces refuse
                  such a root (intend/53 V-19).
    """
    from hwut.engine.orchestrator.exploration import reader
    try:
        with open(os.path.join(directory, ROOT_CONF_NAME),
                  encoding="utf-8") as handle:
            text = handle.read()
    except OSError:
        return False
    spec, _app_db, _fault_list = reader.read_conf(text, ROOT_CONF_NAME)
    return spec is not None and getattr(spec, "get_data", None) is None \
           and "get_data" not in text


def get_data_entered(directory):
    """
    RETURN: str, the path of the 'HWUT_ROOT/setup.conf' in 'directory', its
                 'get_data' block entered as the first entry of its 'hwut {'
                 block -- the repository's found at or above it
            raises ValueError, where the file holds no 'hwut {' block
            raises OSError, where it cannot be read or written.
    """
    path = os.path.join(directory, ROOT_CONF_NAME)
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    head, sep, tail = text.partition("hwut {\n")
    if not sep:
        raise ValueError("'%s' holds no 'hwut {' block" % ROOT_CONF_NAME)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(head + sep + get_data_text(repository_above(directory))
                     + "\n" + tail)
    return path


def repository_above(directory):
    """
    RETURN: str, the version control system of the nearest repository
                 root at or above 'directory' ('git', 'mercurial', ...);
            None, where none stands below the transient ground.
    """
    from hwut.engine.orchestrator.exploration.tree_explorer \
                                               import transient_ground_f
    here = os.path.abspath(directory)
    while True:
        name = _repository_of(here)
        if name is not None: return name
        parent = os.path.dirname(here)
        if parent == here or transient_ground_f(parent): return None
        here = parent


def _repository_of(path):
    """
    RETURN: str, the version control system whose repository ROOT 'path'
                 is -- 'git', 'mercurial', 'svn', ... as its marker
                 says
            None, where it is the root of none

    Subversion before 1.7 kept a '.svn' in EVERY directory: the root is
    the one whose parent holds none.
    """
    for mark, name in REPOSITORY_MARK_TUPLE:
        if not os.path.exists(os.path.join(path, mark)): continue
        if mark == ".svn" and os.path.exists(
               os.path.join(os.path.dirname(path), mark)): continue
        return name
    return None


def candidate_list(directory):
    """
    RETURN: list[(str, str)], (absolute directory, what it is) for every
            place a boundary is offered at, in the order offered: each
            REPOSITORY ROOT at or above 'directory', nearest first --
            'the git repository's root', ... -- and then 'the current
            directory', unless it is one of those already.

    THAT IS THE WHOLE LIST (ruled 2026-10-08): where a project is under
    version control its root is where a boundary belongs, and where it
    is not, the person stands where they mean. Any other directory is
    named in words: 'hwut.sanitize.root <dir>'.

    THE CLIMB ENDS WHERE THE CONFIGURATION CLIMB ENDS (exploration
    R-76): a test directory's transient ground 'TEST/TMP' is not
    looked at, nor anything above it -- a fixture built there must not
    be handed the enclosing project as the place for its boundary.
    """
    from hwut.engine.orchestrator.exploration.tree_explorer \
                                               import transient_ground_f
    start     = os.path.abspath(directory)
    found     = []
    here      = start
    while len(found) < CANDIDATE_MAX_N:
        name = _repository_of(here)
        if name is not None:
            found.append((here, "the %s repository's root" % name))
        parent = os.path.dirname(here)
        if parent == here or transient_ground_f(parent): break
        here = parent
    if start not in [path for path, _ in found]:
        found.append((start, "the current directory"))
    return found


def writeable_f(path):
    """
    RETURN: bool, True where the person running this may create a file
            in the directory.
    """
    return os.access(path, os.W_OK | os.X_OK)


def written(directory):
    """
    RETURN: str, the path of the 'HWUT_ROOT/setup.conf' written into
                 'directory' -- the template, whole, 'HWUT_ROOT/' made,
                 its 'get_data' the repository's found at or above it
            raises OSError, where the file cannot be written
    """
    path = os.path.join(directory, ROOT_CONF_NAME)
    os.makedirs(os.path.dirname(path), exist_ok=True)               # E-235
    with open(path, "w", encoding="utf-8") as file_handle:
        file_handle.write(root_conf_text(repository_above(directory)))
    return path
