"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: WHERE A CASE RUNS, OR WHY NOWHERE (spec/63 sections 3, 5): the one
         answer for every face that starts a case, 'hwut.run' and 'hwut.play'.

    place_of(decision, app_set, test, choice)   before anything is started
    place_after(place, unit_iterable, started)  what only the start tells:
                                                it did not start, or a held
                                                tool does not answer in it

A tool that is reached THROUGH ANOTHER -- held by a container -- is of use to
a case only where the case calls it: in 'execute' or in the interpreter of its
language. One that does neither, and is not built, runs here, where the tool
is not (CALL_NOT_USED).
______________________________________________________________________________
"""
from dataclasses import dataclass, replace
from enum        import Enum

from .           import bubble
from .bubble     import case_required_tuple, undefined_tuple
from .toolbox    import host_of, source_list_of, taken_from
from .wish       import LOCAL_PLATFORM
from ..exploration.tools_conf import HERE, TOOLS_CONF_NAME, tool_db_of
from ....auxiliary.hwucon_facade import CText


class E_NoPlace(Enum):
    """Why a case runs nowhere (spec/63 section 3)."""
    NOT_DEFINED    = "tools.conf does not know the tool"
    NOT_PROMISED   = "no toolbox promises the tool"
    PROMISE_BROKEN = "promised, and its probe does not answer"
    NO_COMMON_HOST = "its toolboxes are on different hosts"
    PROVIDER_DOWN  = "the tool that holds it did not start"
    CALL_NOT_USED  = "there only through its call"


@dataclass(frozen=True, slots=True)
class CPlace:
    """Where a case runs. 'reason' decides: None, it runs; else it runs
    nowhere."""
    name:         str                     # the toolbox that serves the most
                                          # of its tools -- that promises the
                                          # first, where none does; 'local'
                                          # where it needs none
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
    toolbox_tuple: tuple = ()             # the toolboxes that its tools are
                                          # taken from, each once; none: it
                                          # needs no tool, 'name' is its box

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
    if app is None or not _built_f(app): return place
    return replace(place, unit_tuple=tuple(dict.fromkeys(
               place.unit_tuple + build_place().unit_tuple)))


def handler_place_of(decision, directory_spec, role, case_place_iterable,
                     silent_set=frozenset()):
    """
    RETURN: CPlace of the handler 'role' of a directory: its own tools and
            the directory's, from the sources that the cases of the directory
            use ('case_place_iterable' of CPlace), where these have them; from
            the others by the rule, else. 'silent_set' as in 'place_of'.
    """
    handler = (directory_spec.handler_db or {}).get(role)
    needed  = tuple(dict.fromkeys(
                  tuple((decision.platform_tuple if decision else None) or ())
                  + (() if handler is None else handler.tools)))
    if decision is None or not needed: return CPlace(LOCAL_PLATFORM)
    used_list   = [name for place in case_place_iterable
                   for name in place.source_name_tuple()]
    #  A HANDLER RUNS WHERE ITS CASES RUN: on this host.
    here        = bubble.PROBE_HERE
    source_list = [source for source in source_list_of(
                       decision.defined_tuple, decision.specified_set,
                       {here: frozenset(dict(decision.absent_tuple))},
                       silent_set) if source.host == here]
    source_list.sort(key=lambda s: used_list.index(s.name)
                                   if s.name in used_list
                                   else len(used_list))
    found = taken_from(needed, source_list)
    reason, text = _no_place(decision, found, dict(decision.absent_tuple))
    return CPlace(LOCAL_PLATFORM,
                  tuple((tool, None if source is None else source.name)
                        for tool, source in found),
                  reason, text,
                  _unit_tuple(found, tool_db_of(decision.root)[0]), host=here)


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
    defined, specified = decision.defined_tuple, decision.specified_set
    needed = tuple(dict.fromkeys(tuple(decision.platform_tuple or ())
                                 + case_required_tuple(app_set, test,
                                                       choice)))
    if not needed:
        return CPlace(LOCAL_PLATFORM, host=host_of(defined, LOCAL_PLATFORM))
    absent_db = dict(decision.absent_tuple)
    lack_db   = bubble.absent_db_of(decision.absent_tuple)
    found = taken_from(needed, source_list_of(defined, specified, lack_db,
                                              silent_set))
    host  = next((source.host for _, source in found if source is not None),
                 LOCAL_PLATFORM)
    if host == bubble.PROBE_HERE != LOCAL_PLATFORM \
       and _no_place(decision, found, absent_db)[0] is None:
        #  THE HOST IS CHOSEN as the other side chose it; what it lacks is
        #  this side's to say.
        found = taken_from(needed, [
                    source for source in source_list_of(
                        defined, specified, {host: frozenset(absent_db)},
                        silent_set) if source.host == host])
    tool_db = tool_db_of(decision.root)[0]
    first   = next((source for _, source in found if source is not None),
                   None)
    count_db = {}
    for _, source in found:
        if source is not None:
            count_db[source.toolbox] = count_db.get(source.toolbox, 0) + 1
    place = CPlace(_promising(decision, needed[0]) if first is None
                   else max(count_db, key=count_db.get),
                   tuple((tool, None if source is None else source.name)
                         for tool, source in found),
                   unit_tuple=_unit_tuple(found, tool_db), host=host,
                   toolbox_tuple=tuple(count_db))
    reason, text = _no_place(decision, found, absent_db)
    if reason is None:
        reason, text = _call_not_used(place, tool_db, app_set, test, choice)
    return replace(place, reason=reason, text=text,
                   nobody_f=bool(_unpromised(decision, found)))


def _unpromised(decision, found):
    """RETURN: list of str, the tools of the pairs (tool, CSource) 'found'
    that no toolbox defined promises."""
    promised = {tool for _, spec in decision.defined_tuple
                for tool in spec.get("tools", ())}
    return [tool for tool, source in found
            if source is None and tool not in promised]


def _unit_tuple(found, tool_db):
    """RETURN: tuple of str, the names of the tools to be launched for the
    pairs (tool, CSource) 'found': who holds others, and a tool of the host
    that '_unit_f' names."""
    name_list = []
    for name, source in found:
        if source is None: continue
        if source.host != bubble.PROBE_HERE: continue    # started over there
        unit = name if source.name == HERE else source.name
        if unit in tool_db:
            if _unit_f(tool_db[unit]): name_list.append(unit)
    return tuple(dict.fromkeys(name_list))


def _unit_f(tool):
    """RETURN: bool, True where the CTool 'tool' is more to a run than a
    program: it has a script; its 'jobs' bound it; its probe is a '$( )', which
    is asked again where a case ends red (H-14)."""
    return bool(tool.script_db) or tool.jobs is not None \
           or tool.probe_call is not None


def _no_place(decision, found, absent_db):
    """RETURN: (E_NoPlace, str), why the first tool of 'found' without a
    source has none; (None, None), where each has one."""
    missing = [tool for tool, source in found if source is None]
    if not missing: return _no_common_host(found)
    undefined = undefined_tuple(decision.root, missing)
    if undefined:
        return (E_NoPlace.NOT_DEFINED,
                "needs the tool %s; %s does not define it"
                % (_quoted(undefined), TOOLS_CONF_NAME))
    unknown = _unpromised(decision, found)
    if unknown:
        return (E_NoPlace.NOT_PROMISED,
                "no toolbox promises %s => name %s in 'toolboxes { }' of "
                "'%s'" % (_quoted(unknown),
                          "it" if len(unknown) == 1 else "them",
                          bubble.ROOT_CONF_NAME))
    out = [tool for tool in missing if tool not in absent_db]
    if out:
        name, spec = next(pair for pair in decision.defined_tuple
                          if out[0] in pair[1].get("tools", ()))
        return (E_NoPlace.NOT_PROMISED,
                "toolbox %s does not provide tool %s; '%s' promises it, and "
                "is %s"
                % (LOCAL_PLATFORM, out[0], name,
                   "not taken" if name not in decision.specified_set
                   else "on host '%s'" % spec["host"]))
    #  A LIBRARY is not looked for on PATH: the words say so.
    lacking = list(dict.fromkeys(each for tool in missing
                                 for each in absent_db.get(tool, ())))
    where = "not on PATH" if not any(" " in each or ":" in each
                                     for each in lacking) else "not found"
    return (E_NoPlace.PROMISE_BROKEN,
            "toolbox %s does not provide tool %s (%s: %s; %s probe)"
            % (_promising(decision, missing[0]), ", ".join(missing), where,
               ", ".join(lacking), TOOLS_CONF_NAME))


def _no_common_host(found):
    """RETURN: (E_NoPlace, str), the toolboxes that serve the pairs (tool,
    CSource) 'found' are on more hosts than one; (None, None), else."""
    host_db = {source.toolbox: source.host for _, source in found}
    if len(set(host_db.values())) < 2: return None, None
    return (E_NoPlace.NO_COMMON_HOST,
            "toolbox %s; no host has %s"
            % (", ".join("'%s' is on '%s'" % pair for pair in host_db.items()),
               "both" if len(host_db) == 2 else "them all"))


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
    if app is None or _built_f(app): return None, None
    called  = _called_name_set(app_set, app, choice)
    entered = {source for tool, source in place.source_tuple
               if tool in called}
    for tool, source in place.source_tuple:
        if source not in tool_db or source in entered: continue
        held = tool_db[source].held(tool)
        if held is None: continue
        if held.call is None:
            return (E_NoPlace.CALL_NOT_USED,
                    "'%s' is here only inside '%s', and has no call"
                    % (tool, source))
        return (E_NoPlace.CALL_NOT_USED,
                "'%s' is here only through its call => write '%%{call.%s}' "
                "for '%s'" % (tool, tool, held.call.raw.split()[-1]))
    return None, None


def _built_f(app):
    """RETURN: bool, True where the application 'app' states a build."""
    return any(p is not None and p.build is not None
               and p.build.framework is not None
               for p in (app.root, *app.choice_db.values()))


def _called_name_set(app_set, app, choice):
    """RETURN: set of str, the tools whose '%{call.<tool>}' the case names:
    in its 'execute', else in the interpreter of its language. Asked for the
    application itself (choice None beside choices): in any of them."""
    setup = (getattr(app_set.directory_spec, "language_setup", None)
             or {}).get(app.language)
    interpreter = None if setup is None else setup.interpreter
    if choice is None and None not in app.choice_db:
        parameters_list = list(app.choice_db.values())
    else:
        parameters_list = [app.choice_db.get(choice) or app.root]
    called = set()
    for parameters in parameters_list:
        text = parameters.execute if parameters.execute is not None \
               else None if interpreter is None else CText(interpreter)
        if text is None: continue
        called |= {name.partition(".")[2] for name, _ in text.name_tuple()
                   if name.startswith("call.")}
    return called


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
