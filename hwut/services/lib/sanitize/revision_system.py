"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'hwut.sanitize.revision_system' -- the commands by which hwut asks a revision system, to be copied.

    hwut.sanitize.revision_system           the systems this face knows
    hwut.sanitize.revision_system <name>    the section 'revision_system { }'
                                            for that system
    hwut.sanitize.revision_system --help    this text

WHAT hwut KNOWS OF A REVISION SYSTEM IS A COMMAND IN THE CONFIGURATION
(intend/74 R-1). This face holds the commands of the systems it knows as a
TABLE and prints one entry as the section a 'setup.conf' takes. hwut's
code asks no system by name; it runs what the section says.

    key                 hwut reads of the command
    ------------------  ---------------------------------------------
    get_revision        one line: the revision the tree stands on
    has_local_changes   one path per line; no line, no change. A LIST
                        of commands gives all their lines (R-8, R-11)
    local_changes_hint  a text, shown as it is
    is_tracked          the exit code: 0, the file is the system's
    move                the exit code
    add                 the exit code: the file is given to the system
    remove              the exit code: out of the system, the file gone
    forget              the exit code: out of the system, the file stays
                        (the way back of 'add')

A COMMAND IS STARTED AS IT STANDS, NO SHELL: no pipe, no redirection. A
key a system cannot answer in that way is LEFT OUT of its entry and named
below it with the reason. Where no 'move' stands hwut copies and removes
(R-10).

EVERY ENTRY SAYS HOW IT IS PROVED: by the test page
('auxiliary/TEST/test-revision_system.py' runs every command against a
repository at every census), by hand (run once, with the version and the
day), or 'unproved' -- written from what is known of the system, and has
met no installation yet.

IT NEEDS NO TREE AND TOUCHES NO FILE.

NOT YET READ BY hwut (2026-12-24): 'HWUT_ROOT/setup.conf' still states
'get_data { }'; the section printed here becomes its successor with
intend/74 B-1.

EXIT STATUS (E-1, services/_exit.py):
    0  written
    2  the command line cannot be read, or names no system of the table
______________________________________________________________________________
"""
import sys
from   collections import namedtuple

NAME  = "hwut.sanitize.revision_system"
USAGE = "usage: %s [<name>] | --help" % NAME
HELP  = __doc__.split("\n", 2)[2].rsplit("_" * 10, 1)[0].rstrip() \
        + "\n\n" + USAGE

#  THE KEYS OF THE SECTION, in the order it is written.
KEY_TUPLE = ("get_revision", "has_local_changes", "local_changes_hint",
             "is_tracked", "move", "add", "remove", "forget")

#  ONE SYSTEM.
#     .name        how the system is asked for
#     .mark_tuple  what it leaves at a repository's root; () where nothing
#     .proof       how its commands were proved; None: not yet run against
#                  the system
#     .command_db  key -> text, or tuple of texts (a list of commands)
#     .absent_db   key -> why the system has no command for it
CSystem = namedtuple("CSystem", ("name", "mark_tuple", "proof",
                                 "command_db", "absent_db"))

_BY_HAND = "name it by hand; rename it for every release"

SYSTEM_TUPLE = (
    CSystem("git", (".git",), "proved by the test page", {
        "get_revision":       "$(git rev-parse HEAD)",
        "has_local_changes":  (
            "$(git -c core.quotePath=false diff --name-only --no-renames HEAD)",
            "$(git -c core.quotePath=false ls-files --others --exclude-standard)"),
        "local_changes_hint": "avoid untracked files and commit modifications",
        "is_tracked":         "$(git ls-files --error-unmatch %{file})",
        "move":               "$(git mv %{source} %{target})",
        "add":                "$(git add %{file})",
        "remove":             "$(git rm --quiet %{file})",
        "forget":             "$(git rm --quiet --cached %{file})",
    }, {}),
    CSystem("mercurial", (".hg",), "run by hand 2026-12-24, hg 7.2.6", {
        "get_revision":       "$(hg log -r . -T {node})",
        "has_local_changes":  "$(hg status --no-status)",
        "local_changes_hint": "commit modifications, add or forget unknown files",
        "is_tracked":         "$(hg files %{file})",
        "move":               "$(hg mv %{source} %{target})",
        "add":                "$(hg add %{file})",
        "remove":             "$(hg rm %{file})",
        "forget":             "$(hg forget %{file})",
    }, {}),
    CSystem("svn", (".svn",), None, {
        "get_revision":       "$(svn info --show-item revision)",
        "local_changes_hint": "commit modifications, add or delete unversioned items",
        "is_tracked":         "$(svn info %{file})",
        "move":               "$(svn mv %{source} %{target})",
        "add":                "$(svn add %{file})",
        "remove":             "$(svn rm %{file})",
        "forget":             "$(svn rm --keep-local %{file})",
    }, {
        "has_local_changes":  "'svn status' sets signs before each path; "
                              "state a script of yours that prints the paths",
    }),
    CSystem("perforce", (), None, {
        "get_revision":       "$(p4 -ztag -F %change% changes -m1 ...#have)",
        "has_local_changes":  "$(p4 -ztag -F %clientFile% opened)",
        "local_changes_hint": "submit open changelists, reconcile offline edits",
        "add":                "$(p4 add %{file})",
        "remove":             "$(p4 delete %{file})",
        "forget":             "$(p4 revert -k %{file})",
    }, {
        "is_tracked":         "'p4 files' exits 0 for a file it does not know",
        "move":               "'p4 move' wants 'p4 edit' first: two commands",
    }),
    CSystem("bazaar", (".bzr",), None, {
        "get_revision":       "$(bzr revno)",
        "has_local_changes":  ("$(bzr modified)", "$(bzr added)",
                               "$(bzr deleted)", "$(bzr unknowns)"),
        "local_changes_hint": "commit modifications, add or ignore unknown files",
        "is_tracked":         "$(bzr file-id %{file})",
        "move":               "$(bzr mv %{source} %{target})",
        "add":                "$(bzr add %{file})",
        "remove":             "$(bzr rm %{file})",
        "forget":             "$(bzr rm --keep %{file})",
    }, {}),
    CSystem("breezy", (), "run by hand 2026-12-24, brz 3.3.26 "
            "(a move into a directory the system does not hold is refused; "
            "a remove taken back shows as a new file)", {
        "get_revision":       "$(brz revno)",
        "has_local_changes":  ("$(brz modified)", "$(brz added)",
                               "$(brz deleted)", "$(brz unknowns)"),
        "local_changes_hint": "commit modifications, add or ignore unknown files",
        "is_tracked":         "$(brz file-id %{file})",
        "move":               "$(brz mv %{source} %{target})",
        "add":                "$(brz add %{file})",
        "remove":             "$(brz rm %{file})",
        "forget":             "$(brz rm --keep %{file})",
    }, {}),
    CSystem("jujutsu", (".jj",), None, {
        "get_revision":       "$(jj log --no-graph -r @- -T commit_id)",
        "has_local_changes":  "$(jj diff --name-only)",
        "local_changes_hint": "start a new change: jj new",
        "is_tracked":         "$(jj file show %{file})",
    }, {
        "move":               "the system follows a plain move by itself",
        "add":                "the system takes a new file by itself",
        "remove":             "the system follows a plain removal by itself",
        "forget":             "'jj file untrack' wants the file ignored first",
    }),
    CSystem("sapling", (".sl",), None, {
        "get_revision":       "$(sl log -r . -T {node})",
        "has_local_changes":  "$(sl status --no-status)",
        "local_changes_hint": "commit modifications, add or forget unknown files",
        "move":               "$(sl mv %{source} %{target})",
        "add":                "$(sl add %{file})",
        "remove":             "$(sl rm %{file})",
        "forget":             "$(sl forget %{file})",
    }, {
        "is_tracked":         "not known which command answers it by its "
                              "exit code",
    }),
    CSystem("fossil", (".fslckout", "_FOSSIL_"), None, {
        "get_revision":       _BY_HAND,
        "has_local_changes":  ("$(fossil changes --no-classify)",
                               "$(fossil extras)"),
        "local_changes_hint": "commit modifications, add or clean extra files",
        "move":               "$(fossil mv --hard %{source} %{target})",
        "add":                "$(fossil add %{file})",
        "remove":             "$(fossil rm --hard %{file})",
        "forget":             "$(fossil rm --soft %{file})",
    }, {
        "is_tracked":         "no command answers it by its exit code",
    }),
    CSystem("monotone", ("_MTN",), None, {
        "get_revision":       "$(mtn automate get_base_revision_id)",
        "has_local_changes":  ("$(mtn ls changed)", "$(mtn ls unknown)",
                               "$(mtn ls missing)"),
        "local_changes_hint": "commit modifications, add or ignore unknown files",
        "move":               "$(mtn mv %{source} %{target})",
        "add":                "$(mtn add %{file})",
        "remove":             "$(mtn drop %{file})",
        "forget":             "$(mtn drop --bookkeep-only %{file})",
    }, {
        "is_tracked":         "no command answers it by its exit code",
    }),
    CSystem("darcs", ("_darcs",), None, {
        "get_revision":       _BY_HAND,
        "local_changes_hint": "record modifications, add new files",
        "move":               "$(darcs move %{source} %{target})",
        "add":                "$(darcs add %{file})",
        "forget":             "$(darcs remove %{file})",
    }, {
        "has_local_changes":  "'darcs whatsnew' sets a sign before each "
                              "path; state a script of yours that prints "
                              "the paths",
        "is_tracked":         "no command answers it by its exit code",
        "remove":             "'darcs remove' leaves the file standing: it "
                              "is this table's 'forget'",
    }),
    CSystem("pijul", (".pijul",), None, {
        "get_revision":       _BY_HAND,
        "local_changes_hint": "record modifications, add new files",
        "move":               "$(pijul mv %{source} %{target})",
        "add":                "$(pijul add %{file})",
        "forget":             "$(pijul remove %{file})",
    }, {
        "has_local_changes":  "not known which command prints bare paths",
        "is_tracked":         "no command answers it by its exit code",
        "remove":             "'pijul remove' leaves the file standing: it "
                              "is this table's 'forget'",
    }),
    CSystem("cvs", (), None, {
        "get_revision":       _BY_HAND,
        "local_changes_hint": "commit modifications, add unknown files",
        "add":                "$(cvs add %{file})",
        "remove":             "$(cvs remove -f %{file})",
    }, {
        "has_local_changes":  "'cvs -nq update' sets a sign before each "
                              "path; state a script of yours that prints "
                              "the paths",
        "is_tracked":         "no command answers it by its exit code",
        "move":               "the system knows no move",
        "forget":             "the system takes an 'add' back by 'remove' "
                              "alone, which wants the file gone",
    }),
    CSystem("tfvc", (), None, {
        "get_revision":       _BY_HAND,
        "local_changes_hint": "check in pending changes",
        "move":               "$(tf rename %{source} %{target})",
        "add":                "$(tf add %{file})",
        "remove":             "$(tf delete %{file})",
        "forget":             "$(tf undo %{file})",
    }, {
        "has_local_changes":  "'tf status' prints a table; state a script "
                              "of yours that prints the paths",
        "is_tracked":         "no command answers it by its exit code",
    }),
    CSystem("clearcase", (), None, {
        "get_revision":       _BY_HAND,
        "has_local_changes":  (
            "$(cleartool lscheckout -short -cview -me -recurse)",
            "$(cleartool lsprivate -short)"),
        "local_changes_hint": "check in what is checked out, "
                              "add or remove view-private files",
    }, {
        "is_tracked":         "no command answers it by its exit code",
        "move":               "'cleartool mv' wants the directories checked "
                              "out first: several commands",
        "add":                "'cleartool mkelem' wants the directory "
                              "checked out first: several commands",
        "remove":             "'cleartool rmname' wants the directory "
                              "checked out first: several commands",
        "forget":             "as 'remove'",
    }),
)

#  A FIXED TEXT IN PLACE OF A COMMAND: what the user is to do with it.
_BY_HAND_NOTE = "the system names no revision of the whole tree in one line"


def system_named(name):
    """
    RETURN: CSystem, the entry of the table for 'name'
            None,    where the table holds no such system.
    """
    for system in SYSTEM_TUPLE:
        if system.name == name: return system
    return None


def _value_text(value, indent):
    """
    RETURN: str, 'value' as the configuration writes it: one quoted text,
            or -- for a tuple -- a list of quoted texts, one per line, the
            later lines indented by 'indent' columns.
    """
    if not isinstance(value, tuple): return '"%s"' % value
    gap = "\n" + " " * (indent + 2)
    return "[ " + gap.join('"%s"' % text for text in value) + " ]"


def section_line_list(system):
    """
    RETURN: list[str], the section 'revision_system { }' for 'system', as
            a 'setup.conf' takes it: a head saying which system and whether
            its commands are proved, a line per key it answers, and a
            comment per key it does not, with the reason.
    """
    width = max(len(key) for key in KEY_TUPLE) + 1
    line_list = ["#  %s -- %s" % (system.name,
                                  system.proof or
                                  "unproved: not yet run against "
                                  "the system"),
                 "revision_system {"]
    for key in KEY_TUPLE:
        if key not in system.command_db: continue
        head = "    %-*s " % (width, key + ":")
        line_list.extend((head + _value_text(system.command_db[key],
                                             len(head))).split("\n"))
        if system.command_db[key] == _BY_HAND:
            line_list.append("    #  ^ %s" % _BY_HAND_NOTE)
    line_list.append("}")
    for key in KEY_TUPLE:
        if key in system.absent_db:
            line_list.append("#  no '%s': %s" % (key, system.absent_db[key]))
    return line_list


def table_line_list():
    """
    RETURN: list[str], one line per system of the table: its name, whether
            it is proved, the mark by which a repository of it is found,
            and the keys it leaves out.
    """
    line_list = []
    for system in SYSTEM_TUPLE:
        line_list.append("%-10s %-9s %-22s %s" % (
            system.name,
            "proved" if system.proof else "unproved",
            ", ".join(system.mark_tuple) or "(no mark)",
            ("without " + ", ".join(key for key in KEY_TUPLE
                                    if key in system.absent_db))
            if system.absent_db else "every key"))
    return line_list


def main(argv=None, write=None):
    """
    RETURN: E_ExitCode (E-1): OK with the table or one section written
            REFUSED, where the command line cannot be read or names no
            system of the table.

    'write' takes one line of text; 'print' where none is given.
    """
    from ..._exit import E_ExitCode
    if write is None: write = print
    if argv is None:  argv = sys.argv[1:]
    if "--help" in argv or "-h" in argv:
        from ..._core import man_page
        write(man_page(NAME, HELP))
        return E_ExitCode.OK
    if len(argv) > 1 or any(word.startswith("-") for word in argv):
        write("REFUSED: '%s' does not take: %s" % (NAME, " ".join(argv)))
        write(USAGE)
        return E_ExitCode.REFUSED
    if not argv:
        for line in table_line_list(): write(line)
        return E_ExitCode.OK
    system = system_named(argv[0])
    if system is None:
        write("REFUSED: '%s' is no revision system this face knows: %s"
              % (argv[0], ", ".join(entry.name for entry in SYSTEM_TUPLE)))
        return E_ExitCode.REFUSED
    for line in section_line_list(system): write(line)
    return E_ExitCode.OK


if __name__ == "__main__":
    #  A TERMINAL SIGNAL IS AN ENDING, NOT A CRASH (E-55).
    from ..._exit import guarded
    sys.exit(guarded(NAME, main, sys.argv[1:]))
