"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: WHERE A CASE RUNS, OR WHY NOWHERE (spec/63 sections 3, 5): the one
         answer for every face that starts a case, 'hwut.run' and 'hwut.play'.

    place_of(decision, app_set, test, choice)   before anything is started
    place_of_tools(decision, tools)             the same for who is no case: a
                                                target of 'hwut.execute'
    place_after(place, unit_iterable, started)  what only the start tells:
                                                it did not start, or a held
                                                tool does not answer in it
    configuration_f(place)                      nowhere, by a fault of the
                                                configuration: refused

ONE TOOLBOX SERVES A CASE (intend/80 F-3; ruled 2026-12-26). The tools of a
case are taken from the sources of one toolbox ('toolbox.box_of'). Tools that
no single toolbox promises together (NO_ONE_TOOLBOX), and a tool that no
toolbox promises at all (NOT_PROMISED), are faults of the configuration.

A tool that is reached THROUGH ANOTHER -- held by a container -- is of use to
a case only where the case calls it: in 'execute' or in the interpreter of its
language. One that does neither, and is not built, runs here, where the tool
is not (CALL_NOT_USED).

BUILT THERE, STARTED THERE (intend/85 laws 1, 2, 7). What was built through a
tool that holds others is started through THE SAME one, by a call that its
author writes: '%{call.execute} ./x.exe', or any other call of that tool. hwut
puts nothing before a command; it refuses with the line to write
(STARTED_ELSEWHERE). A holder without the start word 'execute' is no exception:
the line to write is then that entry, in 'HWUT_ROOT/tools.conf'. The same for a
handler's command that starts a file, where its holder has the start word.

WHERE 'HWUT_ROOT/toolbox.conf' STANDS a tool is named by its path, and the
path says the place: nothing is searched (intend/85 laws 6, 20). All tool
calls of an application, and all tools that a case states, are of ONE place
('_places_text'); else it is a fault of the configuration. THE BUILD FOLLOWS:
it is made by the 'make' that stands in that place ('_with_build_tool').
______________________________________________________________________________
"""
from dataclasses import dataclass, replace
from enum        import Enum

from .           import bubble
from .bubble     import undefined_tuple
from .need       import (built_f, call_text_list, case_required_tuple,
                         line_text_of, path_tuple_of)
from .toolbox    import (box_of, host_of, lack_tuple_of, source_list_of,
                         taken_from)
from .wish       import LOCAL_PLATFORM
from ..exploration            import variables
from ..exploration.toolbox_tree import START_WORD, CToolTree, file_name_of
from ..exploration.tools_conf import HERE, TOOLBOX_CONF_NAME, tool_db_of
from ....auxiliary.hwucon_facade import call_line, call_text


class E_NoPlace(Enum):
    """Why a case runs nowhere (spec/63 section 3)."""
    NOT_DEFINED    = "tools.conf does not know the tool"
    NOT_PROMISED   = "no toolbox promises the tool"
    PROMISE_BROKEN = "promised, and its probe does not answer"
    NO_ONE_TOOLBOX = "no toolbox promises all its tools"
    PROVIDER_DOWN  = "the tool that holds it did not start"
    CALL_NOT_USED  = "there only through its call"
    STARTED_ELSEWHERE = "built inside a tool, started outside of it"


@dataclass(frozen=True, slots=True)
class CPlace:
    """Where a case runs. 'reason' decides: None, it runs; else it runs
    nowhere."""
    name:         str                     # the ONE toolbox that serves it
                                          # ('toolbox.box_of') -- that
                                          # promises its first tool, where
                                          # none serves it; 'local' where it
                                          # needs none
    source_tuple: tuple = ()              # of (tool, the name of its source:
                                          # HERE, or the tool that holds it;
                                          # None: nobody), each tool the case
                                          # needs, once
    reason:       E_NoPlace | None = None
    text:         str | None       = None # why nowhere, for a reader
    unit_tuple:   tuple = ()              # the names of the tools that must
                                          # be launched for the case
    nobody_f:     bool = False            # no toolbox at all promises a tool
                                          # of it
    host:         str  = LOCAL_PLATFORM   # where it runs

    def source_name_tuple(self):
        """RETURN: tuple of str, the names of the sources, each once."""
        return tuple(dict.fromkeys(source for _, source in self.source_tuple
                                   if source is not None))


class CNoPlaceText(str):
    """Why a case is not run: it has no place. 'toolbox' is the toolbox the
    fault is counted under; '', where no toolbox is concerned: nobody promises
    the tool."""
    toolbox = LOCAL_PLATFORM

    @classmethod
    def of(cls, place):
        """RETURN: CNoPlaceText, the text of the CPlace 'place'; None, where
        the case runs."""
        if place.reason is None: return None
        text = cls(place.text)
        text.toolbox = "" if place.nobody_f else place.name
        return text


def with_units_of(place, app, build_place):
    """RETURN: CPlace, 'place' of a case of 'app' with what its build needs
    launched too: 'build_place()' answers the place of the application.
    'place' itself, where nothing is built."""
    if app is None or not built_f(app): return place
    return replace(place, unit_tuple=tuple(dict.fromkeys(
               place.unit_tuple + build_place().unit_tuple)))


def handler_place_of(decision, directory_spec, role, case_place_iterable,
                     silent_set=frozenset()):
    """
    RETURN: CPlace of the handler 'role' of a directory: its own tools and
            the directory's, from the sources that the cases of the directory
            use ('case_place_iterable' of CPlace), where these have them; from
            the others by the rule, else; its name the toolbox that they
            are of. 'silent_set' as in 'place_of'.
            It has none, where a command of it starts outside what it was
            built in (STARTED_ELSEWHERE).
    """
    handler = (directory_spec.handler_db or {}).get(role)
    command = getattr(directory_spec, role, None)
    if isinstance(command, str): command = (command,)
    needed  = tuple(dict.fromkeys(
                  tuple((decision.platform_tuple if decision else None) or ())
                  + (() if handler is None else handler.tools)
                  + path_tuple_of(map(line_text_of, command or ()))))
    if decision is None or not needed: return CPlace(LOCAL_PLATFORM)
    tool_db = tool_db_of(decision.root)[0]
    fault   = _places_text(tool_db, needed)
    if fault is not None: return _no_one_place(needed, fault)
    used_list   = [name for place in case_place_iterable
                   for name in place.source_name_tuple()]
    #  A HANDLER RUNS WHERE ITS CASES RUN: on the host that decides.
    here        = decision.here
    source_list = [source for source in source_list_of(
                       decision.defined_tuple, decision.specified_set,
                       {here: frozenset(dict(decision.absent_tuple))},
                       silent_set) if source.host == here]
    source_list.sort(key=lambda s: used_list.index(s.name)
                                   if s.name in used_list
                                   else len(used_list))
    found = taken_from(needed, source_list)
    reason, text = _no_place(decision, found, dict(decision.absent_tuple))
    box_set = {source.toolbox for _, source in found if source is not None}
    place   = CPlace(box_set.pop() if len(box_set) == 1 else LOCAL_PLATFORM,
                     tuple((tool, None if source is None else source.name)
                           for tool, source in found),
                     reason, text, _unit_tuple(found, tool_db, here),
                     host=here)
    if reason is not None: return place
    reason, text = _handler_started_elsewhere(place, tool_db, command)
    return replace(place, reason=reason, text=text)


def place_of(decision, app_set, test, choice=None, silent_set=frozenset()):
    """
    RETURN: CPlace of the case 'test' 'choice' of 'app_set' -- choice None:
            of the application itself, its build --, as far as it is known
            before anything is started: every tool that its directory and it
            need, each from its source ('toolbox.taken_from').

    'decision' is the CBubbleDecision of the test's directory; None, where
    no root bounds it: it runs on 'local'. 'silent_set' is of (tool, source),
    the tools that did not answer in what was launched: no source has them.
    """
    if decision is None: return CPlace(LOCAL_PLATFORM)
    app     = app_set.app_db.get(test)
    needed  = case_required_tuple(app_set, test, choice)
    tool_db = tool_db_of(decision.root)[0]
    if isinstance(tool_db, CToolTree):
        needed, fault = _with_build_tool(
            tool_db, needed, app,
            tuple(decision.platform_tuple or ())
            + case_required_tuple(app_set, test, None))
        if fault is not None: return _no_one_place(needed, fault)
    place = place_of_tools(decision, needed, silent_set)
    if place.reason is not None or not place.source_tuple: return place
    reason, text = _call_not_used(place, tool_db, app_set, test, choice)
    if reason is None:
        reason, text = _started_elsewhere(place, tool_db, app, choice)
    return replace(place, reason=reason, text=text)


def _with_build_tool(tree, needed, app, app_needed):
    """
    RETURN: [0] tuple of str, the paths 'needed' of a case of 'app' and, where
                it is built, the tool of its framework that stands in its
                place: THE BUILD FOLLOWS the place (spec/85 3.6). At this
                machine nothing is added where the outer toolbox has none:
                the framework's bare word starts it.
            [1] str, why they are of no one place -- asked together with
                'app_needed', what its application needs with the tool calls
                of all its choices --, or that the place has no such tool;
                None, else.
    """
    every = tuple(dict.fromkeys(needed + app_needed))
    fault = _places_text(tree, every)
    if fault is not None or not built_f(app): return needed, fault
    framework = app.root.build.framework.raw \
                if app.root is not None and app.root.build is not None \
                   and app.root.build.framework is not None \
                else next(p.build.framework.raw for p in app.choice_db.values()
                          if p.build is not None
                          and p.build.framework is not None)
    place = next(filter(None, map(tree.place, every)), HERE)
    path  = framework if place == HERE else "%s.%s" % (place, framework)
    if tree.tool(path) is not None:
        return tuple(dict.fromkeys(needed + (path,))), None
    if place == HERE: return needed, None
    return needed, "is built in '%s', which has no '%s' => write '%s { " \
                   "probe: \"$( ... )\", call: \"...\" }' in its 'toolbox' " \
                   "in %s" % (place, framework, framework, TOOLBOX_CONF_NAME)


def _places_text(tool_db, path_iterable):
    """
    RETURN: str, that the tools 'path_iterable' are of two places: the first
                 of each, and the one of the first place to take in place of
                 the second, where there is one;
            None, where they are of one; where 'tool_db' is no CToolTree: its
                 tools have no path. A path that is no tool's is not judged
                 here.
    """
    if not isinstance(tool_db, CToolTree): return None
    place_db = {}
    for path in path_iterable:
        place = tool_db.place(path)
        if place is not None: place_db.setdefault(place, path)
    if len(place_db) < 2: return None
    #  A NAMESPACE IS THE PLACE THAT WAS CHOSEN; this machine is what is left.
    (one, path), (other, wrong) = sorted(
        list(place_db.items()), key=lambda pair: pair[0] == HERE)[:2]
    instead = "%s.%s" % (one, wrong.rpartition(".")[2])
    return "takes '%s' and '%s': '%s' is one place, %s another => %s" \
           % (path, wrong, one,
              "this machine" if other == HERE else "'%s'" % other,
              "'%s'" % instead if tool_db.tool(instead) is not None
              else "one place for all of it")


def _no_one_place(needed, text):
    """RETURN: CPlace, nowhere: 'text' says why the tools 'needed' are of no
    one place. A fault of the configuration."""
    return CPlace(LOCAL_PLATFORM, tuple((tool, None) for tool in needed),
                  E_NoPlace.NO_ONE_TOOLBOX, text)


def place_of_tools(decision, tool_iterable, silent_set=frozenset()):
    """
    RETURN: CPlace that serves the tools 'tool_iterable' beside those of the
            directory that 'decision' (CBubbleDecision) is of, each from its
            source; 'reason' says why nowhere. 'silent_set' as in 'place_of'.
            Whether who asks calls what a tool holds is not asked here.
    """
    defined, specified = decision.defined_tuple, decision.specified_set
    needed = tuple(dict.fromkeys(tuple(decision.platform_tuple or ())
                                 + tuple(tool_iterable)))
    if not needed:
        return CPlace(LOCAL_PLATFORM, host=host_of(defined, LOCAL_PLATFORM))
    fault = _places_text(tool_db_of(decision.root)[0], needed)
    if fault is not None: return _no_one_place(needed, fault)
    absent_db = dict(decision.absent_tuple)
    lack_db   = bubble.absent_db_of(decision)
    #  ONE TOOLBOX SERVES A CASE (intend/80 F-3): its sources alone are
    #  asked. Where no toolbox promises all the tools, nobody serves any.
    source_list = source_list_of(defined, specified, lack_db, silent_set)
    box         = box_of(needed, defined, source_list)
    found = taken_from(needed, [source for source in source_list
                                if source.toolbox == box])
    host  = next((source.host for _, source in found if source is not None),
                 LOCAL_PLATFORM)
    if host == decision.here != LOCAL_PLATFORM \
       and _no_place(decision, found, absent_db, box)[0] is None:
        #  THE HOST IS CHOSEN as the other side chose it; what it lacks is
        #  this side's to say.
        found = taken_from(needed, [
                    source for source in source_list_of(
                        defined, specified, {host: frozenset(absent_db)},
                        silent_set)
                    if source.host == host and source.toolbox == box])
    reason, text = _no_place(decision, found, absent_db, box)
    return CPlace(_promising(decision, needed[0]) if box is None else box,
                  tuple((tool, None if source is None else source.name)
                        for tool, source in found),
                  reason, text,
                  _unit_tuple(found, tool_db_of(decision.root)[0],
                              decision.here),
                  bool(_unpromised(decision, found)), host)


def _unpromised(decision, found):
    """RETURN: list of str, the tools of the pairs (tool, CSource) 'found'
    that no toolbox defined promises."""
    promised = {tool for _, spec in decision.defined_tuple
                for tool in spec.get("tools", ())}
    return [tool for tool, source in found
            if source is None and tool not in promised]


def _unit_tuple(found, tool_db, here):
    """RETURN: tuple of str, the names of the tools to be launched on the
    host 'here' for the pairs (tool, CSource) 'found': who holds others, and
    a tool of the host that '_unit_f' names."""
    name_list = []
    for name, source in found:
        if source is None: continue
        if source.host != here: continue                 # started over there
        unit = name if source.name == HERE else source.name
        if unit not in tool_db: continue
        #  A PLACE INSIDE ANOTHER stands on it: the outer one first.
        name_list += [each for each in tool_db[unit].outer_tuple + (unit,)
                      if _unit_f(tool_db[each])]
    return tuple(dict.fromkeys(name_list))


def _unit_f(tool):
    """RETURN: bool, True where the CTool 'tool' is more to a run than a
    program: it has a script; its 'jobs' bound it; its probe is a '$( )', which
    is asked again where a case ends red (H-14)."""
    return bool(tool.script_db) or tool.jobs is not None \
           or tool.probe_call is not None


def _no_place(decision, found, absent_db, box=None):
    """RETURN: (E_NoPlace, str), why the first tool of 'found' without a
    source has none; (None, None), where each has one. 'box' is the toolbox
    that serves the case, where the caller knows it."""
    missing = [tool for tool, source in found if source is None]
    if not missing: return None, None
    undefined = undefined_tuple(decision.root, missing)
    if undefined:
        return (E_NoPlace.NOT_DEFINED,
                "needs the tool %s; %s does not define it"
                % (_quoted(undefined),
                   file_name_of(tool_db_of(decision.root)[0])))
    unknown = _unpromised(decision, found)
    if unknown:
        one_f = len(unknown) == 1
        return (E_NoPlace.NOT_PROMISED,
                "needs the tool%s %s; no toolbox promises %s => name %s in "
                "'toolboxes { }' of '%s'"
                % ("" if one_f else "s", _quoted(unknown),
                   "it" if one_f else "them", "it" if one_f else "them",
                   bubble.ROOT_CONF_NAME))
    needed = [tool for tool, _ in found]
    if box_of(needed, decision.defined_tuple, ()) is None:
        return E_NoPlace.NO_ONE_TOOLBOX, _no_one_toolbox_text(decision, needed)
    out = _out_list(decision, missing, absent_db)
    if out:
        name, spec = next(pair for pair in decision.defined_tuple
                          if pair[0] == box or box is None
                          and set(needed) <= set(pair[1].get("tools", ())))
        return (E_NoPlace.NOT_PROMISED,
                "toolbox %s does not provide tool %s; '%s' promises it, and "
                "is %s"
                % (LOCAL_PLATFORM, out[0], name,
                   "not taken" if name not in decision.specified_set
                   else "provided by no host of the hosts file"
                        if not spec.get("provided", True)
                   else "on host '%s'" % spec["host"]))
    #  A LIBRARY is not looked for on PATH: the words say so.
    lacking = list(dict.fromkeys(each for tool in missing
                                 for each in absent_db.get(tool, ())))
    where = "not on PATH" if not any(" " in each or ":" in each
                                     for each in lacking) else "not found"
    return (E_NoPlace.PROMISE_BROKEN,
            "toolbox %s does not provide tool %s (%s: %s; %s probe)"
            % (_promising(decision, missing[0]), ", ".join(missing), where,
               ", ".join(lacking), file_name_of(tool_db_of(decision.root)[0])))


def _out_list(decision, missing, absent_db):
    """RETURN: list of str, the tools 'missing' that are out of reach and not
    for a probe that is silent ('absent_db'): first those that no toolbox
    taken promises -- the toolbox that serves the case is not taken, or on
    another host --, then the others."""
    taken = {tool for name, spec in decision.defined_tuple
             if name in decision.specified_set
             for tool in spec.get("tools", ())}
    out = [tool for tool in missing if tool not in absent_db]
    return [tool for tool in out if tool not in taken] \
           + [tool for tool in out if tool in taken]


def _no_one_toolbox_text(decision, needed):
    """RETURN: str, that no toolbox promises all of the tools 'needed' of a
    case: every toolbox that promises one of them, with what it lacks, and
    the remedy."""
    return "needs the tools %s; no toolbox promises %s: %s => one toolbox " \
           "for all tools of a case, in 'toolboxes { }' of '%s'" \
           % (_quoted(needed), "both" if len(needed) == 2 else "them all",
              ", ".join("'%s' lacks %s" % (name, _quoted(lack_tuple))
                        for name, lack_tuple
                        in lack_tuple_of(needed, decision.defined_tuple)),
              bubble.ROOT_CONF_NAME)


def configuration_f(place):
    """RETURN: bool, True where the CPlace 'place' has no place by a fault of
    the configuration: a tool of it that no toolbox promises at all, or tools
    that no single toolbox promises together (ruled 2026-12-26, 22:22: "a
    tool that no one holds is a failed dependency"); or by a start outside
    what built it (intend/85). Refused before anything runs; nothing is
    attributed to a test run."""
    return place.reason in (E_NoPlace.NO_ONE_TOOLBOX,
                            E_NoPlace.STARTED_ELSEWHERE) \
           or (place.reason is E_NoPlace.NOT_PROMISED and place.nobody_f)


def _quoted(name_iterable):
    """RETURN: str, the names, each in quotes, between commas."""
    return ", ".join("'%s'" % name for name in name_iterable)


def _promising(decision, tool):
    """RETURN: str, the first toolbox taken that promises 'tool'."""
    return next((name for name, spec in decision.defined_tuple
                 if name in decision.specified_set
                 and tool in spec.get("tools", ())), LOCAL_PLATFORM)


def _call_not_used(place, tool_db, app_set, test, choice):
    """
    RETURN: (E_NoPlace, str), CALL_NOT_USED where a tool of 'place' is held
                              by another, and the case, which is not built,
                              names neither its call nor that of a tool
                              beside it: 'erl' is reached through the shell
                              of the container that holds both;
            (None, None), else. What a build uses, hwut cannot see (D-12).
    """
    app = app_set.app_db.get(test)
    if app is None or built_f(app): return None, None
    entered = {source for source in place.source_name_tuple()
               if source in tool_db
               and any(_entered_f(text, source, tool_db)
                       for text in call_text_list(app_set, app, choice))}
    for tool, source in place.source_tuple:
        if source not in tool_db or source in entered: continue
        held = tool_db[source].held(tool)
        if held is None: continue
        if held.call is None:
            return (E_NoPlace.CALL_NOT_USED,
                    "'%s' is here only inside '%s', and has no call"
                    % (tool, source))
        return (E_NoPlace.CALL_NOT_USED,
                "'%s' is here only through its call => write '%s' for '%s'"
                % (tool, _call_word(tool_db, source, tool),
                   held.call.raw.split()[-1]))
    return None, None


def _started_elsewhere(place, tool_db, app, choice):
    """
    RETURN: (E_NoPlace, str), STARTED_ELSEWHERE where the case 'choice' of
                              'app' is built through a tool that holds others,
                              and its start names no call of that tool; the
                              text says both and the line to write -- or,
                              where that tool has no start word, the entry
                              that gives it one;
            (None, None), else -- also for the application of choices, which
                              is built and not started.
    """
    parameters = None if app is None else app.choice_db.get(choice)
    build      = getattr(parameters, "build", None)
    if build is None or build.framework is None: return None, None
    framework  = build.framework.raw
    holder     = next((source for tool, source in place.source_tuple
                       if source in tool_db
                       and tool_db[source].held(framework) is not None
                       and tool_db[source].held(framework)
                           is tool_db[source].held(tool)), None)
    if holder is None \
       or parameters.execute is not None \
          and _entered_f(parameters.execute, holder, tool_db): return None, None
    bare   = _bare_start_of(parameters, choice)
    tree_f = isinstance(tool_db, CToolTree)
    if not _start_word_f(tool_db, holder):
        remedy = "'%s' has no word to start it inside: write '%s' %s in %s" \
                 % (holder, _start_entry(tool_db[holder].held(framework)),
                    "in its 'toolbox'" if tree_f else "among its 'tools'",
                    file_name_of(tool_db))
    else:
        remedy = "write %s'execute: \"%s\"'" \
                 % ("" if tree_f or START_WORD in dict(place.source_tuple)
                    else "'tools: [ \"%s\" ]' and " % START_WORD,
                    _start_line(tool_db, holder, bare))
    return (E_NoPlace.STARTED_ELSEWHERE,
            "is built inside '%s' (through '%s') and started on the "
            "host ('%s') => %s"
            % (holder, _call_word(tool_db, holder, framework), bare, remedy))


def _start_entry(tool):
    """
    RETURN: str, the entry of the start word for the holder of the CTool
            'tool', as 'tools.conf' writes it: its call is that of 'tool'
            without its last word, the tool's name -- 'podman exec dev make'
            -> 'podman exec dev'. '...' stands for it, where the call of
            'tool' does not end so: it does not say what enters the holder.
    """
    word_list = [] if tool.call is None else tool.call.raw.split()
    if word_list[-1:] != [tool.name.rpartition(".")[2]]: word_list = []
    enter = " ".join(word_list[:-1]).replace("\\", "\\\\") \
                                    .replace('"', '\\"') or "..."
    return '%s { probe: "$( %s true )", call: "%s" }' \
           % (START_WORD, enter, enter)


def _bare_start_of(parameters, choice):
    """RETURN: str, the command line that starts a built case as its
    parameters state it: its 'execute'; else what the build makes, and the
    choice, where the runner is not told it over stdin."""
    if parameters.execute is not None: return parameters.execute.raw
    target = "%" if parameters.build.target is None \
             else parameters.build.target.raw
    return "./%s%s" % (target, "" if choice is None or parameters.interactive
                                  else " %{choice}")


def _handler_started_elsewhere(place, tool_db, command):
    """
    RETURN: (E_NoPlace, str), STARTED_ELSEWHERE where a call of the handler
                              'command' (tuple of '$( )', None: none) of a
                              directory starts a file -- its first word is
                              a path from the directory -- and a tool of
                              'place' is one of a holder that has the start
                              word; the text says the line to write;
            (None, None), else. That the file is one the holder built, hwut
                              cannot see: a path is what it goes by.
    """
    holder = next((source for _, source in place.source_tuple
                   if _start_word_f(tool_db, source)), None)
    if holder is None: return None, None
    for call in command or ():
        line = call_line(call)
        if line is None: continue
        program = line.split()[0]
        if "/" not in program or program.startswith("/"): continue
        return (E_NoPlace.STARTED_ELSEWHERE,
                "'%s' starts on the host, and the handler's tools are those "
                "of '%s' => write '%s'"
                % (line, holder, _start_line(tool_db, holder, line)))
    return None, None


def _start_word_f(tool_db, name):
    """RETURN: bool, True where the tool 'name' of 'tool_db' holds the start
    word, with a call."""
    held = tool_db[name].held(START_WORD) if name in tool_db else None
    return held is not None and held.call is not None


def _call_word(tool_db, holder, tool):
    """RETURN: str, the call of the 'tool' that 'holder' holds, as a
    configuration names it: '%{call.gcc}'; where the tools have paths,
    '%( dev.gcc ... )'."""
    return "%%( %s ... )" % tool_db[holder].held(tool).name \
           if isinstance(tool_db, CToolTree) else "%%{call.%s}" % tool


def _start_line(tool_db, holder, line):
    """RETURN: str, the call that starts 'line' inside the holder, as a
    configuration writes it."""
    if isinstance(tool_db, CToolTree):
        return "%%( %s.%s %s )" % (holder, START_WORD, line)
    return call_text("%%{call.%s} %s" % (START_WORD, line))


def _entered_f(text, holder, tool_db):
    """RETURN: bool, True where the CText 'text' names the call of a tool that
    'holder' holds: it goes into the holder."""
    return any(tool_db[holder].held(tool) is not None
               for name, _ in text.name_tuple()
               for tool in [variables.called(name)] if tool is not None)


def place_after(place, unit_iterable, started=None):
    """
    RETURN: CPlace, 'place' as it stands once its tools 'unit_iterable'
            (LaunchedTool, each with a 'name' and a 'lacking_db') were
            launched: PROVIDER_DOWN, where 'started' (CStepResult) says that
            the last of them did not start; PROMISE_BROKEN, where the probe of
            a tool it takes from one of them did not answer in it;
            'place' itself, else.
    """
    unit_list = list(unit_iterable)
    if started is not None and not started.good_f:
        return replace(place, reason=E_NoPlace.PROVIDER_DOWN,
                       text="'%s' did not start: %s"
                            % (unit_list[-1].name, started.remedy))
    lacking_db = {(tool, unit.name): probe
                  for unit in unit_list
                  for tool, probe in (getattr(unit, "lacking_db", None)
                                      or {}).items()}
    missing = tuple(pair for pair in place.source_tuple if pair in lacking_db)
    if not missing: return place
    return replace(place,
                   source_tuple=tuple((tool, None if (tool, source) in missing
                                             else source)
                                      for tool, source in place.source_tuple),
                   reason=E_NoPlace.PROMISE_BROKEN,
                   text="; ".join("'%s' lacks the tool '%s' (%s)"
                                  % (source, tool,
                                     ", ".join(lacking_db[(tool, source)]))
                                  for tool, source in missing))
