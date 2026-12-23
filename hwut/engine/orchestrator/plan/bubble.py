"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: WHICH DIRECTORY RUNS WHERE (intend/45 R-1 .. R-7, 2026-11-15;
         intend/26 o-50 .. o-59; spec/42 section 3) -- decided before the
         first event, from the confs alone: nothing is run to learn it.

    D      the platforms DEFINED       the ROOT's 'HWUT_ROOT/setup.conf' -- the
                                       one root of the project (R-1) --
                                       'platform: [...]', in its order;
                                       each announces 'tools: [...]'
    R(d)   the tools directory d       'requires' inherited down the
           requires                    hwut.conf files and its own, ADDED
                                       (o-57); said once for a subtree in
                                       a non-TEST hwut.conf (R-4)
    S      the platforms specified     'Wish.specified_platform_set':
                                       every one of D and 'local' (ruled
                                       2026-11-26); '-p' names only those
                                       named; '--exclude-platform' takes
                                       one out
    C(d)   the candidates              R(d) empty: {local}; else every
                                       platform of D announcing all of
                                       R(d), in D's order
    F(d)   C(d) & S, in D's order      the FIRST is taken (o-58)

    F(d) == {}                     NOT RUN, reason 'available'
    first of F(d) is local         run here
    first of F(d) otherwise        run here -- WHETHER IT CAN BE HAD is
                                   its CHECK's, in the run (ruled
                                   2026-12-11, run O-59; NOT RUN
                                   'reachable' and the run refused
                                   before): failing, its cases are
                                   skipped, unbooked, exit 4 --
                                   its applications' tools
                                   from that platform -- a container is a
                                   TOOLBOX (U-60; plan/50 PF-C): the
                                   applications run here, the tools they
                                   call in the container

THE PLATFORM IS THE APPLICATION'S (spec/50 section 3; plan P-25): a test
application requiring tools of its own runs on the first platform, among
those specified, announcing what its directory and its header require
('application_platform'); a directory may hold applications of several.

THE DECLARATION IS THE CONTRACT (R-5, R-7, amending E-226): a tool a
platform declares whose 'probe:' line in 'HWUT_ROOT/tools.rst' finds a program
missing on 'local' stays announced; the cases of a directory requiring it are
skipped, never booked, 'tool-not-provided' ('tool_absent_reason'; run O-55). A tool without a 'probe:' line
is taken as declared (o-50) -- a tool is an informal name, not a program.

REFUSED AT THE START (PlatformRefused): a 'platform' in any hwut.conf
below the root (o-53), and -- where 'HWUT_ROOT/tools.rst' stands beside the
root (o-52) -- a tool announced or required anywhere that it does not
explain.

A 'HWUT_ROOT/setup.conf' BELOW THE ROOT is another project, never walked from
above (R-3). A directory is named by its path from the top, '.' for the
top itself.
______________________________________________________________________________
"""
from hwut.auxiliary.shown_path import shown_path
import os
import platform as platform_module
import re
import shutil
from dataclasses import dataclass

from ..exploration.task_list     import SelectionError
from ..exploration.tree_explorer import (ROOT_CONF_NAME, ascended_spec,
                                         root_conf_directory)
from ...                         import platforms
from .wish                       import LOCAL_PLATFORM

RUN       = "run"
NOT_RUN   = "not-run"

@dataclass(frozen=True, slots=True)
class CBubbleDecision:
    """What one bubble comes to under one command (spec/42 section 3)."""
    path:           str          # absolute: the directory of its root conf
    name:           str          # from the top, '/'-separated
    platform_tuple: tuple        # its 'requires' as read; None: none
    required_tuple: tuple        # C(B), the candidates, D's order
    feasible_tuple: tuple        # F(B), D's order
    state:          str          # RUN, NOT_RUN
    platform:       str = ""     # the platform taken; '' where none
    spec:           dict = None  # that platform's entry, 'recipe' absolute
    reason:         str = ""     # 'available', 'reachable' (NOT_RUN)
    text:           str = ""     # the NOTE's text (NOT_RUN)
    why:            str = ""     # why the platform is not ready
                                 # (NOT_RUN 'reachable')
    tool_tuple:     tuple = ()   # what the platform taken announces
    absent_tuple:   tuple = ()   # of (tool, programs): 'local' declares
                                 # it, its probe finds not (E-226)
    defined_tuple:  tuple = ()   # D: (name, entry) as decided over
    specified_set:  frozenset = frozenset()     # S


class PlatformRefused(SelectionError):
    """The confs refused at the start (intend/26 o-52, o-53): a 'platform'
    in an inner root, or a tool 'HWUT_ROOT/tools.rst' does not explain."""


class PlatformMissing(SelectionError):
    """A platform a directory of the run needs cannot be made ready (ruled
    2026-11-26): the run stops before it begins; 'missing_text' says it."""


def missing_text(pair_iterable, detail_list=()):
    """
    RETURN: str, the refusal for the platforms missing -- one line per
            '(name, why)' of 'pair_iterable', each name once, the lines
            of 'detail_list' (what a failed build said), then the remedy:
            the words that take them out, and where the help says more.
    """
    why_db = {}
    for name, why in pair_iterable: why_db.setdefault(name, why)
    line_list = ["PLATFORM missing: %s -- %s" % (name, why)
                 for name, why in why_db.items()] + list(detail_list)
    line_list.append("=> %s, or a label: 'hwut.help'"
                     % " ".join("--exclude-platform %s" % name
                                for name in why_db))
    return ("\n" + " " * 9).join(line_list)


from hwut.auxiliary.no_entry import TOOLS_FILE_NAME       # noqa: E402


def decision_tuple(top, wish):
    """
    RETURN: tuple of CBubbleDecision, one: the ROOT's own -- the nearest
            'HWUT_ROOT/setup.conf' at or above 'top', the project (intend/45
            R-1, R-2). Every directory below it is decided by the walk
            ('decider', R-4).

    Raises PlatformRefused where a hwut.conf below the root says
    'platform' (o-53) or a tool announced or required anywhere in the
    project is not explained by 'HWUT_ROOT/tools.rst' (o-52), each named;
    RootConfMissing where no root bounds 'top'.
    """
    top       = os.path.abspath(top)
    #  THE NEAREST ROOT IS THE PROJECT (intend/45 R-1, R-2): the climb
    #  stops at it; a root above it is beyond the radar, one below it a
    #  project of its own, never walked from here (R-3).
    outermost = root_conf_directory(top)
    declared  = ascended_spec(outermost)[0].platform_tuple or ()
    defined, absent = probed(declared, outermost)
    specified, shown = _specified(wish, defined)
    #  THE PLATFORM WORDS LEAVE NOTHING (ruled 2026-11-26): every defined
    #  platform excluded is no run.
    if not specified:
        raise PlatformRefused("the platform words leave no platform: "
                              "defined %s; excluded %s"
                              % (", ".join(_defined_name_tuple(defined)),
                                 ", ".join(wish.excluded_name_tuple())))

    #  A FILE AT ITS OLD PLACE IS REFUSED FIRST (CR-4), by name, with the
    #  remedy: read silently or not at all, it would be a set, a feature
    #  or a tool nobody sees.
    from hwut.auxiliary.no_entry import old_place_refusal_list
    refusal_list = list(old_place_refusal_list(outermost))
    read_list    = [(outermost, _name_of(outermost, top),
                     ascended_spec(outermost)[0].requires_tuple or ())]
    #  EVERY hwut.conf OF THE PROJECT IS ASKED (intend/45 R-1): 'platform'
    #  stands in the root alone (o-53); every tool required is explained
    #  (o-52) -- below the root, wherever it is said.
    for path, conf_spec in _conf_spec_tuple(outermost):
        name = _name_of(path, top)
        if conf_spec.platform_tuple:
            refusal_list.append(
                "%s/hwut.conf: 'platform' stands in the root alone (%s); "
                "here say 'requires: [ <tool> ... ]' (intend/26 o-53)"
                % (name, shown_path(os.path.join(outermost, ROOT_CONF_NAME))))
        if conf_spec.requires_tuple:
            read_list.append((path, name, conf_spec.requires_tuple))
    refusal_list.extend(_unexplained_tuple(outermost, declared, read_list))
    if refusal_list:
        raise PlatformRefused(("\n" + " " * 9).join(refusal_list))

    #  THE ROOT'S OWN DECISION; every directory below is decided by the
    #  walk ('decider', intend/45 R-4).
    path, name, required = read_list[0]
    return (_decided(path, name, required, defined, specified, shown,
                     outermost, absent),)


def _conf_spec_tuple(outermost):
    """
    RETURN: tuple of (str, DirectorySpec): every directory below the root
            'outermost' -- a project of its own (a 'HWUT_ROOT/setup.conf')
            excluded, and what no walk enters -- whose 'hwut.conf' reads,
            with what it says; walk order.
    """
    from ..exploration import finder, reader
    from ....auxiliary.no_entry import entered
    found = []
    for here, name_list, _ in os.walk(outermost):
        name_list[:] = entered(here, name_list, boundary_f=True)
        if here == outermost: continue
        text = finder.conf_text(here)
        if text is None: continue
        spec, _app_db, _fault_list = reader.read_conf(text, finder.CONF_NAME,
                                                   here)
        if spec is not None: found.append((here, spec))
    return tuple(found)


def decider(top, wish):
    """
    RETURN: function 'decide(directory, required)', the CBubbleDecision of
            the ABSOLUTE 'directory' requiring the tools 'required' (what
            it inherits and states, o-57) under 'wish' (intend/45 R-4):
            RUN where the first defined platform announcing all of it,
            among those specified, is 'local' or passes its check; NOT_RUN
            'reachable' where it does not; NOT_RUN 'available' where none
            is.

    Raises RootConfMissing where no root bounds 'top'.
    """
    top       = os.path.abspath(top)
    outermost = root_conf_directory(top)
    defined, absent = probed(ascended_spec(outermost)[0].platform_tuple
                             or (), outermost)
    specified, shown = _specified(wish, defined)

    def decide(directory, required):
        """RETURN: CBubbleDecision of 'directory' requiring 'required'."""
        return _decided(directory, _name_of(directory, top),
                        tuple(dict.fromkeys(required or ())), defined,
                        specified, shown, outermost, absent)
    return decide


def governing_decision(directory, wish):
    """
    RETURN: CBubbleDecision of 'directory' for 'wish' (intend/45 R-4): what
            it requires -- inherited down the hwut.conf files and its own
            -- decided as 'hwut.run' decides it: a face that runs one
            directory ('hwut.play') runs it where the run would.

    Raises PlatformRefused as 'decision_tuple'; RootConfMissing where no
    root bounds it.
    """
    from ..exploration.tree_explorer import own_requires
    decision_tuple(directory, wish)          # the refusals, said first
    required = tuple(ascended_spec(directory)[0].requires_tuple or ()) \
               + own_requires(directory)
    return decider(root_conf_directory(directory), wish)(
               os.path.abspath(directory), required)


def case_required_tuple(app_set, test, choice):
    """
    RETURN: tuple of str, the tools the case 'test' 'choice' of 'app_set'
            requires in its own header: its APPLICATION's 'requires' -- a
            choice states none (ruled 2026-12-08); empty where it says
            none, or is no application of 'app_set'.
    """
    return application_required_tuple(app_set, test)


#  THE OPENER OF A REFUSAL THAT FAILS (intend/45 R-5): 'orchestrate' counts
#  such a case as a FAIL, 'tool-not-provided', not as a refusal.
TOOL_ABSENT_OPENER = "does not provide tool"


def tool_absent_refusal_f(reason):
    """RETURN: bool, the refusal 'reason' is a platform's breach of what it
    declares (R-5) -- the case is skipped, not booked (run O-55)."""
    return (" %s " % TOOL_ABSENT_OPENER) in (reason or "")


def tool_absent_reason(decision, required, platform=None):
    """
    RETURN: str, 'platform local does not provide tool iverilog (not on
            PATH: iverilog, vvp; HWUT_ROOT/tools.rst probe)' where the
            platform that runs it -- 'platform', else that of 'decision' --
            is 'local' and declares a tool of 'required' its probe finds
            missing on this machine (intend/45 R-5, R-7) -- or, in a remote
            host's daemon, is that host (D-12); None, else: a container's
            tools are probed in the container, not here.
    """
    platform = platform or decision.platform or LOCAL_PLATFORM
    if platform not in (LOCAL_PLATFORM,) \
                       + here_platform_tuple(decision.defined_tuple):
        return None
    pair_list = [(tool, lacking) for tool, lacking in decision.absent_tuple
                 if tool in required]
    if not pair_list: return None
    program_list = list(dict.fromkeys(p for _, lacking in pair_list
                                      for p in lacking))
    #  A LIBRARY is not looked for on PATH: the words say so.
    where = "not found" if any(LIBRARY_MARK in p for p in program_list) \
            else "not on PATH"
    return "platform %s does not provide tool %s (%s: %s; %s probe)" \
           % (platform, ", ".join(t for t, _ in pair_list), where,
              ", ".join(program_list), TOOLS_FILE_NAME)


def application_required_tuple(app_set, test):
    """
    RETURN: tuple of str, the tools the APPLICATION 'test' of 'app_set'
            requires in its header, its choices' own left out; empty
            where it says none, or is no application of 'app_set'.
    """
    app = app_set.app_db.get(test)
    if app is None: return ()
    return tuple(dict.fromkeys(getattr(app.root, "requires", None) or ()))


def application_platform(decision, app_set, test):
    """
    RETURN: str, the platform of the test application 'test' (spec/50
            section 3; U-72): the first defined platform, among those
            specified, announcing every tool its directory AND the
            application require -- the directory's own platform where the
            application requires nothing more, or where the definitions
            are out of sight (over there).
            None, where no specified platform announces them all.
    """
    here = decision.platform or LOCAL_PLATFORM
    own  = application_required_tuple(app_set, test)
    if not own or not decision.defined_tuple: return here
    required = tuple(dict.fromkeys(tuple(decision.platform_tuple or ())
                                   + own))
    for name in candidate_tuple(required, decision.defined_tuple):
        if name in decision.specified_set: return name
    return None


def declared_platform_of(directory, app_set, test):
    """
    RETURN: str, the platform the test application 'test' of 'directory'
            runs on BY THE DEFINITIONS ALONE -- the first platform the
            root defines announcing every tool its directory (inherited
            down the hwut.conf files) and its header require; 'local'
            where nothing is required. What 'hwut.run' binds it to with
            every platform specified, on any machine: no probe, no
            reachability is asked.
            None, where no definition announces them all.
    """
    return required_platform_of(directory,
                                application_required_tuple(app_set, test))


def required_platform_of(directory, own_required=()):
    """
    RETURN: str, the first platform the root defines announcing every tool
            the directory requires (inherited down the hwut.conf files)
            and 'own_required' -- an application's header's, read by
            whoever has it; 'local' where nothing is required.
            None, where no definition announces them all.
    """
    from ..exploration.tree_explorer import own_requires
    outermost = root_conf_directory(directory)
    defined   = ascended_spec(outermost)[0].platform_tuple or ()
    required  = tuple(dict.fromkeys(
                    tuple(ascended_spec(directory)[0].requires_tuple or ())
                    + tuple(own_requires(directory))
                    + tuple(own_required or ())))
    found = candidate_tuple(required, defined)
    return found[0] if found else None


def case_refusal(decision, app_set, test, choice):
    """
    RETURN: str, why the case may not run, one of
              - 'platform local does not provide tool ...': a tool its
                platform declares and its probe finds missing (R-5);
              - 'requires ghdl; local does not hold it ...': no specified
                platform holds what the application requires (o-59).
            None, where it may, or where 'decision' is None.
    """
    if decision is None: return None
    own      = application_required_tuple(app_set, test)
    required = tuple(decision.platform_tuple or ()) + own
    platform = application_platform(decision, app_set, test)
    absent = tool_absent_reason(decision, required, platform)
    if absent is not None: return absent
    if platform is not None: return None
    missing = tuple(t for t in own if t not in decision.tool_tuple)
    return "requires %s; %s does not hold it => a platform " \
           "announcing it, '-p <platform>' (intend/26 o-59)" \
           % (", ".join(missing), decision.platform or LOCAL_PLATFORM)


#  A CONFIGURATION ERROR (platforms P-2, P-4, P-5, P-8; ruled 2026-12-01):
#  refused before the run, attributed to no test run -- nothing enters a
#  book, no case fails.
CONFIGURATION_OPENER = "CONFIGURATION:"


def configuration_refusal_f(reason):
    """RETURN: bool, the refusal 'reason' is a configuration error -- the
    run is refused before it begins (P-5), no case is attributed it."""
    return (reason or "").startswith(CONFIGURATION_OPENER)


def requiring_conf_name(directory, tool, top):
    """
    RETURN: str, where 'tool' is REQUIRED for the absolute 'directory',
            named from 'top': the nearest 'hwut.conf' at or above it that
            states it ('<dir>/hwut.conf'), else the root's setup.conf.
    """
    from ..exploration.tree_explorer import own_requires
    outermost = root_conf_directory(directory)
    here = os.path.abspath(directory)
    while True:
        if tool in own_requires(here):
            return "%s/hwut.conf" % _name_of(here, top)
        if here == outermost or os.path.dirname(here) == here: break
        here = os.path.dirname(here)
    return "%s/%s" % (_name_of(outermost, top), ROOT_CONF_NAME)


def unoffered_tuple(required, defined):
    """RETURN: tuple of str, the tools of 'required' NO platform of
    'defined' announces (P-1: only a platform's explicit 'tools'
    answers a 'requires')."""
    offered = {t for _, spec in defined for t in spec.get("tools", ())}
    return tuple(t for t in dict.fromkeys(required) if t not in offered)


def configuration_text(where, tool_tuple, out_text, fault_list=()):
    """
    RETURN: str, the refusal of a configuration error: what -- the tools
            '<where>' requires that no defined platform offers --, where
            they are declared, and the way past: a platform announcing
            them, or the wishlist ('out_text'). Where a platform entry of
            the root conf has a fault ('fault_list', the root's own), it
            is not defined: the refusal names each such fault, for the
            entry may be the one that offers the tool (plan/50 P-7).
    """
    text = "%s %s requires %s; no platform of %s offers %s => a platform " \
           "announcing %s, or leave it out of the wish (%s)" \
           % (CONFIGURATION_OPENER, where,
              ", ".join("'%s'" % t for t in tool_tuple), ROOT_CONF_NAME,
              "it" if len(tool_tuple) == 1 else "them",
              "it" if len(tool_tuple) == 1 else "them", out_text)
    dropped = platform_fault_tuple(fault_list)
    if dropped:
        text += "; an entry with a fault is not defined -- %s" \
                % "; ".join(dropped)
    return text


def platform_fault_tuple(fault_list):
    """RETURN: tuple of str, each fault of 'fault_list' at a platform
    entry ('platform ...'), as it prints: 'file:line:column: KIND: ...'."""
    return tuple(str(fault) for fault in fault_list
                 if getattr(fault, "message", "").startswith("platform '"))


def unexplained_case_tuple(outermost, required):
    """RETURN: tuple of str, the tools of 'required' 'HWUT_ROOT/tools.rst'
    does not explain (P-8: it binds every 'requires', a test's header and
    a choice included); empty where the file does not stand."""
    explained = explained_tool_set(outermost)
    if explained is None: return ()
    return tuple(t for t in dict.fromkeys(required) if t not in explained)


def owner_of(decision_db, directory):
    """
    RETURN: CBubbleDecision of the deepest bubble of 'decision_db' at or
            above the absolute 'directory'; None where none is.
    """
    owner = None
    for path, decision in decision_db.items():
        if directory == path or directory.startswith(path + os.sep):
            if owner is None or len(path) > len(owner.path):
                owner = decision
    return owner


def candidates_of(directory):
    """
    RETURN: tuple of str, C of 'directory' (intend/45 R-4) -- the
            platforms announcing all it requires, inherited down the
            hwut.conf files and its own, definitions' order; ('local',)
            where it requires nothing.
    """
    from ..exploration.tree_explorer import own_requires
    outermost = root_conf_directory(directory)
    defined   = ascended_spec(outermost)[0].platform_tuple or ()
    required  = tuple(dict.fromkeys(
                    tuple(ascended_spec(directory)[0].requires_tuple or ())
                    + own_requires(directory)))
    return candidate_tuple(required, defined)


def tools_of(defined, platform):
    """
    RETURN: tuple of str, the tools platform 'platform' announces among
            the definitions 'defined' -- empty where it is not defined.
    """
    for name, spec in defined:
        if name == platform: return tuple(spec.get("tools", ()))
    return ()


def candidate_tuple(required, defined):
    """
    RETURN: tuple of str, C(B): ('local',) where 'required' is empty --
            a subtree requiring nothing runs here; else every platform of
            'defined' announcing every tool of 'required', in the
            definitions' order (intend/26 o-51, o-58).
    """
    if not required: return (LOCAL_PLATFORM,)
    return tuple(name for name, spec in defined
                 if set(required) <= set(spec.get("tools", ())))


def _decided(path, name, required, defined, specified, shown, outermost,
             absent=()):
    """
    RETURN: CBubbleDecision of one directory: RUN where a candidate is
            specified -- the first, its 'spec' the entry the platform
            object is made from; NOT_RUN 'available' where none is.
            Whether the platform can be had is not asked here: its
            CHECK task says it in the run (run O-59).
    """
    candidates = candidate_tuple(required, defined)
    feasible   = tuple(c for c in candidates if c in specified)
    here = LOCAL_PLATFORM
    common = dict(path=path, name=name, platform_tuple=required or None,
                  required_tuple=candidates, feasible_tuple=feasible,
                  absent_tuple=absent, defined_tuple=tuple(defined),
                  specified_set=frozenset(specified))
    if not feasible:
        if not required:
            text = "%s/: requires no tool -- runs on local; specified %s" \
                   % (name, shown)
        elif not candidates:
            text = "%s/: requires %s; no platform holds it" \
                   % (name, ", ".join(required))
        else:
            text = "%s/: requires %s, held by %s; specified %s" \
                   % (name, ", ".join(required), ", ".join(candidates),
                      shown)
        return CBubbleDecision(state=NOT_RUN, reason="available",
                               text=text, **common)
    platform   = feasible[0]
    tool_tuple = tools_of(defined, here if platform == LOCAL_PLATFORM
                                   else platform)
    if platform == LOCAL_PLATFORM:
        return CBubbleDecision(state=RUN, platform=platform,
                               tool_tuple=tool_tuple, **common)
    spec = _resolved(dict(defined)[platform], outermost)
    return CBubbleDecision(state=RUN, platform=platform, spec=spec,
                           tool_tuple=tool_tuple, **common)


def platform_of(defined, name, outermost):
    """
    RETURN: Platform, the platform 'name' of the definitions 'defined', at
            stage UNPREPARED: its entry resolved ('_resolved'), the
            programs of its tools -- each tool's 'probe:' programs in
            'HWUT_ROOT/tools.rst', the tool's own name where it has none --
            and the project's root 'outermost' below which its
            applications run.
    """
    spec     = dict(defined).get(name, {})
    db       = probe_db(outermost)
    #  A TOOLBOX IS A LINUX IMAGE (D-12): its programs are linux's.
    programs = tuple(dict.fromkeys(
                   program
                   for tool in spec.get("tools", ())
                   for program in (db[tool].name_tuple("linux")
                                   if tool in db else ()) or (tool,)))
    platform = platforms.of(name, _resolved(spec, outermost), programs,
                            outermost)
    #  A TOOLBOX PROBES ITS TOOLS IN ITS IMAGE AT LAUNCH (U-43, P-5): the
    #  'linux' names of each tool's 'probe:' line.
    if hasattr(platform, "probe_item_db"):
        platform.probe_item_db = {tool: tuple(
                                      item for item in
                                      db[tool].program_tuple("linux")
                                      if not item[0].startswith(LIBRARY_MARK))
                                  for tool in spec.get("tools", ())
                                  if tool in db}
    return platform


def _resolved(spec, path):
    """
    RETURN: dict, 'spec' without hwut's own 'tools' and with a relative
            'recipe' made absolute against the directory 'path' of the
            outermost root, where it is defined -- a path the platform
            opens from anywhere (engine/platforms RATIONALE PL-1).
    """
    spec   = {k: v for k, v in spec.items() if k != "tools"}
    recipe = spec.get("recipe")
    if not recipe or os.path.isabs(recipe): return spec
    return dict(spec, recipe=os.path.normpath(os.path.join(path, recipe)))


def explained_tool_set(outermost):
    """
    RETURN: frozenset of str, the tools 'HWUT_ROOT/tools.rst' beside the
            outermost root explains -- one '[[tool]]' each (intend/26
            o-52). None where the file does not stand: nothing is bound.
    """
    path = os.path.join(outermost, TOOLS_FILE_NAME)
    if not os.path.isfile(path): return None
    with open(path, encoding="utf-8") as fh:
        return frozenset(_TOOL_MARK_RE.findall(fh.read()))


_TOOL_MARK_RE = re.compile(r"\[\[([^\[\]\s]+)\]\]")
_PROBE_RE     = re.compile(r"^\s+probe:[ \t]*(.*?)\s*$")


def probe_db(outermost):
    """
    RETURN: dict, tool -> CProbe: the 'probe:' line under its '[[tool]]'
            in 'HWUT_ROOT/tools.rst' beside the outermost root ('probe:
            iverilog vvp'; 'probe: pwsh | windows: pwsh, powershell');
            empty where the file does not stand or names none (E-226).
    """
    path = os.path.join(outermost, TOOLS_FILE_NAME)
    if not os.path.isfile(path): return {}
    db, tool = {}, None
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            mark = _TOOL_MARK_RE.match(line)
            if mark is not None:
                tool = mark.group(1); continue
            probe = _PROBE_RE.match(line)
            if probe is not None and tool is not None:
                db[tool] = CProbe.of(probe.group(1))
    return db


#  THE SYSTEM A PROBE IS RESOLVED FOR (D-12): the one this process runs
#  on -- 'linux', 'windows', 'darwin'.
SYSTEM = platform_module.system().lower()

#  THE PLATFORM THIS PROCESS STANDS ON (D-12, spec/50 s.9): 'local'; in a
#  remote host's daemon, the host's name -- its tools are probed there,
#  where they run.
PROBE_HERE = LOCAL_PLATFORM


@dataclass(frozen=True)
class CProbe:
    """
    A tool's 'probe:' line (D-12): the programs it needs, in general and
    per system. A program is one name, or ALTERNATIVES joined by commas,
    any one of which is enough ('pwsh, powershell').

        probe: <programs> [| <system>: <programs>] ...
    """
    general:   tuple = ()          # of tuples of alternatives
    system_db: tuple = ()          # of (system, tuple of alternatives)
    fault:     str   = None        # what is wrong with the line, or None

    @staticmethod
    def of(text):
        """
        RETURN: CProbe, the line's 'text' after 'probe:' read: the part
                before the first '|' in general, each further part
                '<system>: <programs>' for that system alone.
        """
        def programs(part):
            part = re.sub(r"\s*,\s*", ",", part.strip())
            return tuple(tuple(name for name in item.split(",") if name)
                         for item in part.split())
        head, *rest = text.split("|")
        system_list, fault = [], None
        for part in rest:
            system, colon, names = part.partition(":")
            system = system.strip().lower()
            if not colon or not re.fullmatch(r"[a-z0-9_]+", system) \
               or not programs(names):
                fault = ("'|%s' is not '| <system>: <programs>'"
                         % part.rstrip()); continue
            if system in dict(system_list):
                fault = "system '%s' named twice" % system; continue
            system_list.append((system, programs(names)))
        if not programs(head):
            fault = fault or "no program before the first '|'"
        return CProbe(general=programs(head), system_db=tuple(system_list),
                      fault=fault)

    def program_tuple(self, system=None):
        """
        RETURN: tuple of tuples of str, the programs for 'system' (this
                process's where None): its own part where the line has
                one, else the general part.
        """
        return dict(self.system_db).get(system or SYSTEM, self.general)

    def lacking(self, system=None, which=None):
        """
        RETURN: tuple of str, each program for 'system' none of whose
                alternatives 'which' (shutil.which) finds, alternatives
                said as 'pwsh or powershell'; empty where all are found.
        """
        which = which or shutil.which
        return tuple(" or ".join(item)
                     for item in self.program_tuple(system)
                     if all(_found(name, which) is None for name in item))

    def name_tuple(self, system=None):
        """
        RETURN: tuple of str, every program name for 'system', each
                alternative included -- what a toolbox lays a stand-in
                for.
        """
        return tuple(name for item in self.program_tuple(system)
                     for name in item if not name.startswith(LIBRARY_MARK))


#  A SHARED LIBRARY IN A 'probe:' LINE: 'library:vterm' -- found by the
#  system's loader (ctypes.util.find_library), or named by the variable
#  'HWUT_LIB<NAME>' ('HWUT_LIBVTERM'), as the test writing support names it.
LIBRARY_MARK = "library:"


def _found(name, which):
    """
    RETURN: str, where the program or library 'name' of a 'probe:' line
            stands -- a program by 'which', a 'library:<x>' by the
            variable 'HWUT_LIB<X>' or the system's loader;
            None, where it is not found.
    """
    if not name.startswith(LIBRARY_MARK): return which(name)
    library = name[len(LIBRARY_MARK):]
    named   = os.environ.get("HWUT_LIB" + library.upper())
    if named: return named
    import ctypes.util
    return ctypes.util.find_library(library)


def here_platform_tuple(defined, here=None):
    """
    RETURN: tuple of str, the platforms whose tools run on THIS machine:
            'here' (PROBE_HERE where None) and every board of 'defined'
            (LISTS 3.1) -- their tools are probed here and a breach skips
            their cases here (run O-55).
    """
    return (here or PROBE_HERE,) + tuple(
               name for name, spec in defined
               if spec.get("kind") == platforms.Board.KIND)


def probed(defined, outermost, here=None):
    """
    RETURN: (defined, absent): 'defined' AS DECLARED -- the declaration is
            the contract (intend/45 R-5) -- and 'absent', a tuple of
            (tool, programs not on PATH), one pair per tool the platform
            'here' (PROBE_HERE where None: 'local', or the host a daemon
            serves) or a board declares whose 'probe:' line in 'HWUT_ROOT/tools.rst'
            finds a program missing ON THIS MACHINE, for its system
            (D-12). A tool without a 'probe:' line is taken as declared
            (o-50).
    """
    db = probe_db(outermost) if defined else {}
    if not db: return defined, ()
    absent = []
    #  A BOARD'S TOOLS ARE THIS MACHINE'S (LISTS 3.1): probed here too.
    tool_list = list(tools_of(defined, here or PROBE_HERE))
    for name in here_platform_tuple(defined, here):
        tool_list += [t for t in tools_of(defined, name) if t not in tool_list]
    for tool in tool_list:
        probe   = db.get(tool)
        lacking = () if probe is None else probe.lacking()
        if lacking: absent.append((tool, lacking))
    return defined, tuple(absent)


def _unexplained_tuple(outermost, defined, read_list):
    """
    RETURN: tuple of str, one refusal line per tool announced in 'defined'
            or required by a bubble of 'read_list' that 'HWUT_ROOT/tools.rst'
            does not explain; empty where the file does not stand or
            explains them all (o-52: optional, but binding).
    """
    explained = explained_tool_set(outermost)
    if explained is None: return ()
    #  A 'probe:' LINE THAT DOES NOT READ (D-12) is refused by its tool:
    #  read halfway, it would probe a program nobody named.
    line_list = ["%s: [[%s]] 'probe:' %s" % (TOOLS_FILE_NAME, tool, probe.fault)
                 for tool, probe in probe_db(outermost).items()
                 if probe.fault is not None]
    for name, spec in defined:
        for tool in spec.get("tools", ()):
            if tool not in explained:
                line_list.append("platform '%s' announces '%s'; %s does "
                                 "not explain it -- add '[[%s]]'"
                                 % (name, tool, TOOLS_FILE_NAME, tool))
    for _path, name, required in read_list:
        for tool in required:
            if tool not in explained:
                line_list.append("%s/ requires '%s'; %s does not explain "
                                 "it -- add '[[%s]]'"
                                 % (name, tool, TOOLS_FILE_NAME, tool))
    return tuple(line_list)


def _defined_name_tuple(defined):
    """
    RETURN: tuple of str, 'local' and the names of 'defined', in D's
            order, each once.
    """
    return tuple(dict.fromkeys((LOCAL_PLATFORM,)
                               + tuple(name for name, _ in defined)))


def _specified(wish, defined):
    """
    RETURN: (frozenset, str), S for 'wish' over the platforms 'defined'
            (ruled 2026-11-26), and S as the NOTE says it: in D's order,
            'local' first, then the '-p' names D does not define.
    """
    name_tuple = _defined_name_tuple(defined)
    specified  = wish.specified_platform_set(name_tuple)
    name_list  = [n for n in name_tuple if n in specified]
    name_list += [n for n in wish.platform_tuple
                  if n in specified and n not in name_list]
    return specified, ", ".join(name_list) or "none"


def _name_of(path, top):
    """
    RETURN: str, the bubble at 'path' named from 'top', '/'-separated:
            '.' for 'top' itself, '..' and up for a bubble above it.
    """
    return os.path.relpath(path, top).replace(os.sep, "/")
