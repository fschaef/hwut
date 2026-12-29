#! /usr/bin/env python3
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: A TREE NAMES ITS TOOLS BY PATHS (intend/85 laws 17 to 28; spec/85 S-6,
         S-7), in 'hwut.conf' files and in the heads of test files:

    --tools   while 'HWUT_ROOT/tools.conf' stands:
                  tools: ["gcc", "make"]     ->  tools: ["dev.gcc", "dev.make"]
              and, in a target of 'hwut.execute', which states no tools,
                  "$( %{call.sh} ./x )"      ->  "%( dev.sh ./x )"
    --calls   once 'HWUT_ROOT/toolbox.conf' stands: every other call
                  "$( %{call.gcc} -c a.c )"  ->  "%( dev.gcc -c a.c )"

USAGE:   python3 move_to_toolbox_conf.py --tools|--calls <holder>=<namespace>
                 <directory or file>...

WHERE A TOOL IS, HWUT SAYS: a file is asked for the places that its cases have
in hwut's own plan, a 'hwut.conf' for those of the cases and handlers at and
below it. One place: a tool that the <holder> holds gets the path of the
<namespace>, a tool of this machine keeps its name. Two places: the file is
left and named. 'HWUT_ROOT/setup.conf' speaks of languages: what the <holder>
holds is the <namespace>'s there.

EXIT: 0; 1 where a file is left.
______________________________________________________________________________
"""
import os
import re
import sys

HWUT_DIRECTORY = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(HWUT_DIRECTORY))

from move_to_toolboxes import extent_of, file_iterable            # noqa: E402

_TOOLS_RE  = re.compile(r"(\btools\s*[:=]\s*\[)([^\]]*)(\])")
_NAME_RE   = re.compile(r'"([A-Za-z0-9_+-]+)"')
_CALL_RE   = re.compile(r"\$\(\s*%\{call\.([A-Za-z0-9_+-]+)\}")
_TARGET_RE = re.compile(r"\btarget\s*\{")


def main(argv):
    """RETURN: int, the exit status, as the head of this file says."""
    mode, (holder, namespace) = argv[0], argv[1].split("=")
    place_db, tool_db = _place_db(), _tool_db()
    held = {tool.name.rpartition(".")[2]
            for name in (holder, namespace) if name in tool_db
            for tool in tool_db[name].held_tuple}
    status = 0
    for top in argv[2:]:
        for path in [top] if os.path.isfile(top) else file_iterable(top):
            if os.path.islink(path): continue
            try:
                with open(path, encoding="utf-8", newline="") as handle:
                    text = handle.read()
            except (UnicodeDecodeError, OSError):
                continue
            #  'setup.conf' IS READ AS ANY 'hwut.conf': the whole of it.
            begin, end = extent_of("hwut.conf" if path.endswith("setup.conf")
                                   else os.path.basename(path), text)
            inside     = text[begin:end]
            if not _TOOLS_RE.search(inside) and not _CALL_RE.search(inside):
                continue
            place = _place_of(path, place_db, holder)
            if len(place) > 1:
                print("LEFT: %s: %s" % (path, ", ".join(sorted(place))))
                status = 1
                continue
            prefix = "" if place == {"local"} else namespace + "."
            moved  = _moved(inside, mode, prefix, held)
            if moved == inside: continue
            with open(path, "w", encoding="utf-8", newline="") as handle:
                handle.write(text[:begin] + moved + text[end:])
            print("%-12s %s" % (prefix or "(here)", path))
    return status


def _tool_db():
    """RETURN: dict, name -> CTool, the tools of this tree."""
    from hwut.engine.orchestrator.exploration.tools_conf import tool_db_of
    return tool_db_of(HWUT_DIRECTORY)[0]


def _place_db():
    """RETURN: dict, path of a test file or of a directory -> set of str, the
    sources that the tools of its cases, or of its handlers, come from."""
    from hwut.engine.orchestrator.plan.bubble import governing_decision
    from hwut.engine.orchestrator.plan.place  import (handler_place_of,
                                                      place_of)
    from hwut.engine.orchestrator.plan.wish   import Wish
    from hwut.services.lib.tools.dependencies import _tree_plan
    os.chdir(HWUT_DIRECTORY)
    answer = {}

    def said(path, place):
        """RETURN: None. The sources of 'place' are those of 'path'."""
        answer.setdefault(os.path.normpath(path), set()).update(
            source for _tool, source in place.source_tuple if source)

    for plan in _tree_plan():
        decision = governing_decision(os.path.abspath(plan.directory), Wish())
        spec     = plan.app_set.directory_spec
        for test, app in plan.app_set.app_db.items():
            for choice in (None, *app.choice_db):
                said(os.path.join(plan.directory, test),
                     place_of(decision, plan.app_set, test, choice))
        for role in ("on_entry", "on_exit", "on_before_test",
                     "on_after_test"):
            if getattr(spec, role, None):
                said(plan.directory, handler_place_of(decision, spec, role,
                                                      ()))
    return answer


def _place_of(path, place_db, holder):
    """RETURN: set of str, the sources that the file 'path' speaks of."""
    path = os.path.normpath(os.path.relpath(path, HWUT_DIRECTORY))
    if path == os.path.join("HWUT_ROOT", "setup.conf"): return {holder}
    if not path.endswith(".conf"): return place_db.get(path, set()) or {holder}
    below = os.path.dirname(path) + os.sep
    return set().union(*(source_set for name, source_set in place_db.items()
                         if (name + os.sep).startswith(below)))


def _moved(text, mode, prefix, held):
    """RETURN: str, the specification 'text' as 'mode' writes it, each tool of
    'held' under 'prefix'."""
    def path_of(name):
        """RETURN: str, the path of the tool 'name'."""
        return prefix + name if name in held else name

    if mode == "--calls":
        return _CALL_RE.sub(lambda m: "%%( %s" % path_of(m.group(1)), text)
    text = _TOOLS_RE.sub(
        lambda m: m.group(1)
                  + _NAME_RE.sub(lambda n: '"%s"' % path_of(n.group(1)),
                                 m.group(2)) + m.group(3), text)
    match = _TARGET_RE.search(text)
    if match is None: return text
    end = _closed(text, match.end() - 1)
    return text[:match.end()] \
           + _moved(text[match.end():end], "--calls", prefix, held) + text[end:]


def _closed(text, begin):
    """RETURN: int, the place behind the '}' that closes the '{' at 'begin'."""
    depth = 0
    for i in range(begin, len(text)):
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        if depth == 0: return i + 1
    return len(text)


if __name__ == "__main__":
    sys.exit(main([os.path.abspath(each) if os.path.exists(each) else each
                   for each in sys.argv[1:]]))
