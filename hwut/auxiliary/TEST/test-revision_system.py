#! /usr/bin/env python3
#
# @hwut {
#     title:    "The adapter of revision systems: questions, plans, dry runs and the way back, against a real git"
#     choices {
#         questions { requirements: ["auxiliary.revision_system_adapter"] }
#         move      { requirements: ["auxiliary.revision_system_adapter"] }
#         add       { requirements: ["auxiliary.revision_system_adapter"] }
#         remove    { requirements: ["auxiliary.revision_system_adapter"] }
#         composed  { requirements: ["auxiliary.revision_system_adapter"] }
#         failing   { requirements: ["auxiliary.revision_system_adapter"] }
#         in-the-way { requirements: ["auxiliary.revision_system_adapter"] }
#         nothing   { requirements: ["auxiliary.revision_system_adapter"] }
#         bottleneck { requirements: ["auxiliary.revision_system_adapter"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'auxiliary/revision_system' (intend/74): the adapter fed from the
         commands of a table, its plans, their dry run and their way back.
         MEASURED before (8822bdc6): 'services/renovate.py' called
         'git ls-files' and 'git mv' itself; nothing could be tried dry,
         nothing taken back.

THE COMMANDS ARE git's ENTRY of the table ('hwut.sanitize.revision_system
git'), RUN AGAINST A REPOSITORY made in a scratch directory. After every
act the page shows what git itself says of the tree ('git status').

CHOICES:

questions   the revision (by its length), the changed paths, what is
            tracked.
move        a tracked file: dry run, run, taken back. A file git does not
            hold: moved plainly.
add         dry run, run, taken back by 'forget'.
remove      dry run, run, taken back: the content is written again and
            added.
composed    the same table WITHOUT 'move': the move is made of copy, add,
            remove (R-10) -- run, and taken back.
failing     the composed move of a file with an edit not committed: git
            refuses the removal, and the two steps done are taken back.
in-the-way  what a dry run sees before anything is started: no source, a
            target that stands, a program that is not there.
nothing     a table that states nothing: every act is done plainly, and
            says so.
bottleneck  every module of the tree is parsed: who starts a revision
            system's program by its name. (The tools of 'adm' stand
            apart: they serve this repository.)

BY HAND, not part of the census (the systems are not on every machine):
    python3 test-revision_system.py hand mercurial
    python3 test-revision_system.py hand breezy
runs questions, move, add, remove against that system, with its own
status command.
______________________________________________________________________________
"""
import ast
import os
import re
import subprocess
import sys
import tempfile

import config                                            # noqa: F401

from hwut.auxiliary.remove_tree import remove_tree
from hwut.auxiliary import revision_system
from hwut.services.lib.sanitize import revision_system as table

#  THE PROGRAMS OF THE REVISION SYSTEMS OF THE TABLE.
_PROGRAM_SET = frozenset(("git", "hg", "svn", "p4", "bzr", "brz", "jj", "sl",
                          "fossil", "mtn", "darcs", "pijul", "cvs", "tf",
                          "cleartool"))

#  HOW A REPOSITORY OF A SYSTEM IS MADE AND SHOWN: name -> (the commands
#  that make it of the files standing there, its status command).
_MAKE_DB = {
    "git":       ((("git", "init", "--quiet", "."),
                   ("git", "config", "user.email", "page@example.org"),
                   ("git", "config", "user.name", "page"),
                   ("git", "add", "."),
                   ("git", "commit", "--quiet", "-m", "one")),
                  ("git", "status", "--porcelain", "--no-renames")),
    "mercurial": ((("hg", "init"), ("hg", "add", "--quiet"),
                   ("hg", "commit", "-m", "one", "-u", "page")),
                  ("hg", "status")),
    "breezy":    ((("brz", "init", "--quiet"), ("brz", "add", "--quiet"),
                   ("brz", "commit", "--quiet", "-m", "one")),
                  ("brz", "status", "--short")),
}
_ENV = dict(os.environ, EMAIL="page <page@example.org>",
            BRZ_EMAIL="page <page@example.org>", HGPLAIN="1")


def _shown(line):
    """RETURN: str, a line of a dry run as every system shows it: a path
    below '<work>' with '/', and without the quotes that a path gets where
    it holds a backslash and no blank (MEASURED on Windows: "git add
    '<work>/there\\moved.txt'", six red cases)."""
    line = re.sub(r"'(<work>[^' ]*)'", r"\1", line)
    return re.sub(r"<work>[^ ']*", lambda m: m.group(0).replace("\\", "/"),
                  line)


class CScene:
    """A SCRATCH REPOSITORY of one system and the adapter upon it.
        .work     the directory
        .adapter  the RevisionSystem fed by 'command_db'
    """
    def __init__(self, name="git", command_db=None, without=()):
        self.name = name
        self.work = os.path.realpath(tempfile.mkdtemp(prefix="hwut-revsys-"))
        for file_name in ("kept.txt", "to move.txt", "to-remove.txt"):
            self.written(file_name, "one of %s\n" % file_name)
        for word_tuple in _MAKE_DB[name][0]: self.system(word_tuple)
        self.written("new.txt", "new\n")
        if command_db is None:
            command_db = dict(table.system_named(name).command_db)
        for key in without: del command_db[key]
        self.adapter = revision_system.RevisionSystem(command_db, self.work)

    def written(self, name, text):
        """RETURN: None. The file 'name' of the scene holds 'text'."""
        with open(os.path.join(self.work, name), "w",
                  encoding="utf-8") as handle:
            handle.write(text)

    def system(self, word_tuple):
        """
        RETURN: str, what the system's own program prints for the words
                'word_tuple' -- the page's instrument, not what is under
                test.
        """
        return subprocess.run(word_tuple, cwd=self.work, check=True, env=_ENV,
                              capture_output=True, text=True).stdout

    def state(self):
        """RETURN: None. What the system says of the tree, and which files
                   stand, printed."""
        line_list = self.system(_MAKE_DB[self.name][1]).splitlines()
        for line in line_list or ["(clean)"]:
            print("        | %s" % line)
        print("        files: %s" % ", ".join(sorted(
              name for name in os.listdir(self.work)
              if not name.startswith(".") and name != "there")
              + (["there/ (empty)"] if os.path.isdir(os.path.join(self.work,
                 "there")) and not os.listdir(os.path.join(self.work,
                 "there")) else [])
              + sorted("there/" + name for name in
                       (os.listdir(os.path.join(self.work, "there"))
                        if os.path.isdir(os.path.join(self.work, "there"))
                        else []))))

    def dry(self, plan):
        """RETURN: None. The plan's dry run, printed, the scratch
                   directory taken out of its lines."""
        for line in plan.dry_line_list():
            print("    %s" % _shown(line.replace(self.work + os.sep, "<work>/")
                                        .replace(self.work, "<work>")))

    def played(self, plan, back_f=True):
        """RETURN: None. The plan shown dry, run, and -- by 'back_f' --
                   taken back; the tree shown after each."""
        self.dry(plan)
        print("    run: %s, the plan is '%s'" % (plan.run(), plan.state))
        self.state()
        if not back_f: return
        print("    undo: %s, the plan is '%s'" % (plan.undo(), plan.state))
        self.state()

    def close(self):
        """RETURN: None. The scratch directory is gone."""
        remove_tree(self.work, ignore_errors=True)


def _questions(scene):
    adapter = scene.adapter
    revision = adapter.revision()
    print("## the revision: %s"
          % ("none" if revision is None else
             "one line of %s signs" % ("40" if len(revision) == 40
                                       else "fewer than 40")))
    print("## the changed paths")
    for path in adapter.local_change_list(): print("    %s" % path)
    print("## tracked")
    for name in ("kept.txt", "to move.txt", "new.txt", "no-such.txt"):
        print("    %-14s %s" % (name, adapter.tracked_f(name)))


def _move(scene):
    print("## a tracked file")
    scene.played(scene.adapter.move("to move.txt", "there/moved.txt"))
    print("## a file the system does not hold")
    scene.played(scene.adapter.move("new.txt", "there/new.txt"))


def _add(scene):
    scene.played(scene.adapter.add("new.txt"))


def _remove(scene):
    print("## a tracked file")
    scene.played(scene.adapter.remove("to-remove.txt"))
    print("## a file the system does not hold")
    scene.played(scene.adapter.remove("new.txt"))


def _scene_choice(function, **argument_db):
    scene = CScene(**argument_db)
    try:     function(scene)
    finally: scene.close()


def composed():
    def _composed(scene):
        scene.played(scene.adapter.move("to move.txt", "there/moved.txt"))
    _scene_choice(_composed, without=("move",))


def failing():
    def _failing(scene):
        scene.written("to move.txt", "an edit not committed\n")
        print("## before")
        scene.state()
        scene.played(scene.adapter.move("to move.txt", "there/moved.txt"),
                     back_f=False)
    _scene_choice(_failing, without=("move",))


def in_the_way():
    def _in_the_way(scene):
        adapter = scene.adapter
        print("## no source")
        scene.dry(adapter.move("no-such.txt", "there/x.txt"))
        print("## a target that stands")
        plan = adapter.move("to move.txt", "kept.txt")
        scene.dry(plan)
        print("    run: %s, the plan is '%s'" % (plan.run(), plan.state))
        print("## adding what the system holds")
        scene.dry(adapter.add("kept.txt"))
        print("## a program that is not there")
        absent = revision_system.RevisionSystem(
            {"is_tracked": "$(git ls-files --error-unmatch %{file})",
             "move": "$(no-such-revision-system mv %{source} %{target})"},
            scene.work)
        plan = absent.move("to move.txt", "there/moved.txt")
        for line in plan.dry_line_list():
            print("    %s" % _shown(line.replace(scene.work, "<work>"))
                                 .split(" -- ")[0])
        print("    run: %s, the plan is '%s'" % (plan.run(), plan.state))
        scene.state()
    _scene_choice(_in_the_way)


def nothing():
    def _nothing(scene):
        adapter = scene.adapter
        print("## questions: %s, %s, %s" % (adapter.revision(),
              adapter.local_change_list(), adapter.tracked_f("kept.txt")))
        print("## move")
        scene.played(adapter.move("to move.txt", "there/moved.txt"))
        print("## add")
        scene.dry(adapter.add("new.txt"))
        print("## remove")
        scene.played(adapter.remove("to-remove.txt"))
    _scene_choice(_nothing, command_db={})


def _started_set(tree):
    """
    RETURN: set[str], the programs of revision systems that 'tree' STARTS
            by name: a call whose first argument is a list or tuple of
            words beginning with the program ('run(["git", "mv", ...])').
            A name in a table or inside a text is no call.
    """
    result = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not node.args: continue
        words = node.args[0]
        if not isinstance(words, (ast.List, ast.Tuple)) or not words.elts:
            continue
        first = words.elts[0]
        if isinstance(first, ast.Constant) and first.value in _PROGRAM_SET:
            result.add(first.value)
    return result


def bottleneck():
    base = os.path.dirname(os.path.dirname(
                               os.path.abspath(revision_system.__file__)))
    found_db = {}                # module -> programs it starts by name
    for directory, name_list, file_list in os.walk(base):
        at = os.path.relpath(directory, base).replace(os.sep, "/")
        name_list[:] = sorted(
            name for name in name_list
            if name not in ("TEST", "TMP", "__pycache__")
               and not (at == "." and name == "adm"))
        for name in sorted(file_list):
            if not name.endswith(".py"): continue
            with open(os.path.join(directory, name), encoding="utf-8") as fh:
                started = _started_set(ast.parse(fh.read()))
            if started:
                found_db[name if at == "." else "%s/%s" % (at, name)] = started
    print("## who starts a revision system's program by its name")
    for shown in sorted(found_db):
        print("    %-36s %s" % (shown, ", ".join(sorted(found_db[shown]))))
    if not found_db: print("    nobody")
    print("## who holds their commands as texts of a table")
    print("    services/lib/sanitize/revision_system.py")


def hand(name):
    for function in (_questions, _move, _add, _remove):
        print("#### %s: %s" % (name, function.__name__.lstrip("_")))
        _scene_choice(function, name=name)


if __name__ == "__main__":
    if sys.argv[1] == "hand":
        hand(sys.argv[2])
    else:
        {"questions":  lambda: _scene_choice(_questions),
         "move":       lambda: _scene_choice(_move),
         "add":        lambda: _scene_choice(_add),
         "remove":     lambda: _scene_choice(_remove),
         "composed":   composed,
         "failing":    failing,
         "in-the-way": in_the_way,
         "nothing":    nothing,
         "bottleneck": bottleneck}[sys.argv[1]]()
    print("<hwut-end>")
