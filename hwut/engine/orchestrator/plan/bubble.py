"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: WHICH DIRECTORY RUNS WHERE (intend/45 R-1 .. R-7, 2026-11-15;
         intend/26 o-50 .. o-59; spec/42 section 3) -- decided before the
         first event, from the confs alone: nothing is run to learn it.

    D      the toolboxes DEFINED       the ROOT's 'HWUT_ROOT/setup.conf' -- the
                                       one root of the project (R-1) --
                                       'toolboxes { }', in its order, each
                                       promising tools, on the host that a
                                       hosts file sends it to
    R(d)   the tools directory d       'tools' inherited down the
           needs                       hwut.conf files and its own, ADDED
                                       (o-57); said once for a subtree in
                                       a non-TEST hwut.conf (R-4)
    S      the toolboxes taken         'Wish.specified_platform_set':
                                       every one of D and 'local' (ruled
                                       2026-11-26); '--toolbox' takes only
                                       those named; '--exclude-toolbox'
                                       takes one out
    C(d)   the candidates              R(d) empty: {local}; else every
                                       platform of D announcing all of
                                       R(d), in D's order
    F(d)   C(d) & S, in D's order      the FIRST is taken (o-58)

    a tool of R(d) in no toolbox   NOT RUN, reason 'available'; what a CASE
    of S, but in one of D          needs beyond it decides for the case alone
                                   ('outside_wish_text', H-29)
    first of F(d) is local         run here
    first of F(d) otherwise        run here -- WHETHER IT CAN BE HAD is
                                   its CHECK's, in the run (ruled
                                   2026-12-11, run O-59; NOT RUN
                                   'reachable' and the run refused
                                   before): failing, its cases are
                                   skipped, unbooked, exit 4 --
                                   its applications' tools
                                   from that toolbox: the applications
                                   run here, the tools they call where
                                   'HWUT_ROOT/tools.conf' says

WHERE EACH TOOL OF A CASE COMES FROM is 'place.place_of''s to say (intend/63
H-38), which every face that starts a case asks; a directory may hold cases of
several toolboxes.

THE PROMISE IS THE CONTRACT (R-5, R-7, amending E-226): a tool that a toolbox
promises on this host and whose probe in 'HWUT_ROOT/tools.conf' does not answer
stays promised; the cases needing it are skipped, never booked,
'tool-not-provided' (run O-55).

REFUSED AT THE START (PlatformRefused): 'toolboxes' in any hwut.conf
below the root (o-53), and -- where 'HWUT_ROOT/tools.conf' stands beside the
root (o-52) -- a tool announced or required anywhere that it does not
explain; a toolbox that has one tool in two of its sources: A TOOL HAS ONE
WAY OF ACCESS (intend/80 F-5, '_two_ways_tuple').

A 'HWUT_ROOT/setup.conf' BELOW THE ROOT is another project, never walked from
above (R-3). A directory is named by its path from the top, '.' for the
top itself.
______________________________________________________________________________
"""
from hwut.auxiliary.shown_path import shown_path
import os
from dataclasses import dataclass

from ..exploration.task_list     import SelectionError
from ..exploration.tree_explorer import (ROOT_CONF_NAME, ascended_spec,
                                         root_conf_directory)
from ..exploration.toolbox_conf  import CToolTree
from ..exploration.tools_conf    import (HERE, TOOLBOX_CONF_NAME,
                                         TOOLS_CONF_NAME, tool_db_of)
from .toolbox                    import (absent_tuple_of, defined_of,
                                         source_list_of, taken_from)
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
    root:           str = ""     # the project's, where the tools are defined
    #  THE HOST THAT DECIDED (D-12, spec/50 s.9): 'local'; where the daemon
    #  of another host decides, that host's name -- its tools are probed
    #  there, where they run.
    here:           str = LOCAL_PLATFORM
    #  WHAT THE HOST 'local' LACKS, as far as the host that decided knows:
    #  on 'local' the tools of 'absent_tuple'; on another host what it was
    #  handed with its part ('CHosts.local_absent').
    local_absent:   frozenset = frozenset()


class PlatformRefused(SelectionError):
    """The confs refused at the start (intend/26 o-52, o-53): 'toolboxes'
    below the root, or a tool 'HWUT_ROOT/tools.conf' does not define."""


def decision_tuple(top, wish, here=LOCAL_PLATFORM, absent=None):
    """
    RETURN: tuple of CBubbleDecision, one: the ROOT's own -- the nearest
            'HWUT_ROOT/setup.conf' at or above 'top', the project (intend/45
            R-1, R-2). Every directory below it is decided by the walk
            ('decider', R-4). 'here' is the host that decides; 'absent' as
            in 'decider'.

    Raises PlatformRefused where a hwut.conf below the root says
    'toolboxes' (o-53) or a tool announced or required anywhere in the
    project is not defined by 'HWUT_ROOT/tools.conf' (o-52), each named;
    RootConfMissing where no root bounds 'top'.
    """
    top       = os.path.abspath(top)
    #  THE NEAREST ROOT IS THE PROJECT (intend/45 R-1, R-2): the climb
    #  stops at it; a root above it is beyond the radar, one below it a
    #  project of its own, never walked from here (R-3).
    outermost = root_conf_directory(top)
    defined   = defined_of(outermost, wish.hosts)
    if absent is None: absent = absent_tuple_of(defined, outermost, here)
    lacking   = local_absent_of(absent, here, wish.hosts)
    specified, shown = _specified(wish, defined)
    #  THE PLATFORM WORDS LEAVE NOTHING (ruled 2026-11-26): every defined
    #  platform excluded is no run.
    if not specified:
        raise PlatformRefused("the words of the wish leave no toolbox: "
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
    #  EVERY hwut.conf OF THE PROJECT IS ASKED (intend/45 R-1): 'toolboxes'
    #  stands in the root alone (o-53); every tool required is explained
    #  (o-52) -- below the root, wherever it is said.
    for path, conf_spec in _conf_spec_tuple(outermost):
        name = _name_of(path, top)
        if conf_spec.toolbox_tuple is not None:
            refusal_list.append(
                "%s/hwut.conf: 'toolboxes' stands in the root alone (%s); "
                "here say 'tools: [ <tool> ... ]' (intend/26 o-53)"
                % (name,
                   shown_path(os.path.join(outermost, ROOT_CONF_NAME))))
        if conf_spec.requires_tuple:
            read_list.append((path, name, conf_spec.requires_tuple))
    refusal_list.extend(_unexplained_tuple(outermost, defined, read_list))
    if refusal_list:
        raise PlatformRefused(("\n" + " " * 9).join(refusal_list))

    #  THE ROOT'S OWN DECISION; every directory below is decided by the
    #  walk ('decider', intend/45 R-4).
    path, name, required = read_list[0]
    return (_decided(path, name, required, defined, specified, shown,
                     outermost, absent, here, lacking),)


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


def decider(top, wish, here=LOCAL_PLATFORM, absent=None):
    """
    RETURN: function 'decide(directory, required)', the CBubbleDecision of
            the ABSOLUTE 'directory' requiring the tools 'required' (what
            it inherits and states, o-57) under 'wish', decided on the host
            'here' (intend/45 R-4). 'absent' is of (tool, what its probe
            misses): what 'here' promises and lacks -- None: this process
            stands on 'here' and probes; given, where the plan of another
            host is made from elsewhere and nothing of it can be probed.
            The decision:
            RUN where the first defined platform announcing all of it,
            among those specified, is 'local' or passes its check; NOT_RUN
            'reachable' where it does not; NOT_RUN 'available' where none
            is.

    Raises RootConfMissing where no root bounds 'top'.
    """
    top       = os.path.abspath(top)
    outermost = root_conf_directory(top)
    defined   = defined_of(outermost, wish.hosts)
    if absent is None: absent = absent_tuple_of(defined, outermost, here)
    lacking   = local_absent_of(absent, here, wish.hosts)
    specified, shown = _specified(wish, defined)

    def decide(directory, required):
        """RETURN: CBubbleDecision of 'directory' requiring 'required'."""
        return _decided(directory, _name_of(directory, top),
                        tuple(dict.fromkeys(required or ())), defined,
                        specified, shown, outermost, absent, here, lacking)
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
    decision_tuple(directory, wish)          # the refusals, said first
    return decider(root_conf_directory(directory), wish)(
               os.path.abspath(directory),
               _directory_required_tuple(directory))


def case_required_tuple(app_set, test, choice):
    """
    RETURN: tuple of str, the tools the case 'test' 'choice' of 'app_set'
            needs beyond its directory's: its application's, and those the
            choice states itself (intend/63 H-25); empty where there are
            none, or 'test' is no application of 'app_set'.
    """
    own = application_required_tuple(app_set, test)
    app = app_set.app_db.get(test)
    parameters = None if app is None else app.choice_db.get(choice)
    return tuple(dict.fromkeys(own + (getattr(parameters, "requires", None)
                                      or ())))


def application_required_tuple(app_set, test):
    """
    RETURN: tuple of str, the tools the APPLICATION 'test' of 'app_set'
            needs: those of its language ('language-setup') and those of
            its header, its choices' own left out; empty where there are
            none, or 'test' is no application of 'app_set'.
    """
    app = app_set.app_db.get(test)
    if app is None: return ()
    language_db = getattr(getattr(app_set, "directory_spec", None),
                          "language_setup", None) or {}
    setup = language_db.get(app.language)
    return tuple(dict.fromkeys((() if setup is None else setup.tools)
                               + tuple(getattr(app.root, "requires", None)
                                       or ())))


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
    RETURN: str, the toolbox that serves the tools which the directory needs
            (inherited down the hwut.conf files) and 'own_required', by the
            definitions alone; 'local' where nothing is needed.
            None, where nobody promises one of them.
    """
    root     = root_conf_directory(directory)
    defined  = defined_of(root)
    required = _directory_required_tuple(directory) + tuple(own_required or ())
    if not required: return LOCAL_PLATFORM
    found = taken_from(required, source_list_of(
                                     defined, {name for name, _ in defined}))
    if any(source is None for _, source in found): return None
    return found[0][1].toolbox


#  A CONFIGURATION ERROR (platforms P-2, P-4, P-5, P-8; ruled 2026-12-01):
#  refused before the run, attributed to no test run -- nothing enters a
#  book, no case fails.
CONFIGURATION_OPENER = "CONFIGURATION:"


def configuration_refusal_f(reason):
    """RETURN: bool, the refusal 'reason' is a configuration error -- the
    run is refused before it begins (P-5), no case is attributed it."""
    return (reason or "").startswith(CONFIGURATION_OPENER)


def undefined_tuple(outermost, required):
    """RETURN: tuple of str, the tools of 'required' that
    'HWUT_ROOT/tools.conf' does not define (NOT_DEFINED)."""
    known = defined_tool_set(outermost) or frozenset()
    return tuple(t for t in dict.fromkeys(required) if t not in known)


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


def candidates_of(directory, app_set):
    """
    RETURN: set of str, the toolboxes that promise a tool of a case of
            'directory', whose tests are 'app_set'; 'local' where a case
            needs none.
    """
    return case_candidate_set(_directory_required_tuple(directory), app_set,
                              defined_of(root_conf_directory(directory)))


def _directory_required_tuple(directory):
    """RETURN: tuple of str, the tools 'directory' requires: inherited down
    the hwut.conf files, then its own; a tool said twice stands twice."""
    from ..exploration.tree_explorer import own_requires
    return tuple(ascended_spec(directory)[0].requires_tuple or ()) \
           + tuple(own_requires(directory))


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
    RETURN: tuple of str, the toolboxes that promise one of the tools
            'required', in the definitions' order; ('local',) where nothing
            is required.
    """
    if not required: return (LOCAL_PLATFORM,)
    return tuple(name for name, spec in defined
                 if set(required) & set(spec.get("tools", ())))


def tool_outside_wish(required, defined, specified):
    """RETURN: str, the first tool of 'required' that is promised, but by no
    toolbox that is taken ('specified'); None, where there is none. What
    NOBODY promises is no question of the wish."""
    taken = {tool for name, spec in defined if name in specified
             for tool in spec.get("tools", ())}
    every = {tool for _, spec in defined for tool in spec.get("tools", ())}
    return next((tool for tool in required
                 if tool in every and tool not in taken), None)


def outside_wish_text(required, defined, specified):
    """
    RETURN: str, why a case that needs the tools 'required' is outside the
                 wish (P-6), for a reader: a tool of it stands only in
                 toolboxes that are not taken; or it needs none and runs on
                 this host, which is not taken;
            None, where the case is inside. THE CASE IS ASKED, all it needs
            in 'required' (spec/63 H-29) -- its directory cannot answer.
    """
    taken = ", ".join([n for n in _defined_name_tuple(defined)
                       if n in specified]) or "none"
    if not required:
        return None if LOCAL_PLATFORM in specified else \
               "needs no tool -- runs on local; taken %s" % taken
    tool = tool_outside_wish(required, defined, specified)
    return None if tool is None else \
           "needs %s, held by %s; taken %s" \
           % (tool, ", ".join(candidate_tuple((tool,), defined)), taken)


def case_candidate_set(directory_required, app_set, defined):
    """RETURN: set of str, the toolboxes that promise a tool of a case of
    'app_set' -- 'local' for a case that needs none --, whose directory needs
    the tools 'directory_required' for each of them."""
    return {name for test, app in app_set.app_db.items()
            for choice in app.choice_db
            for name in candidate_tuple(
                            tuple(directory_required or ())
                            + case_required_tuple(app_set, test, choice),
                            defined)}


def _decided(path, name, required, defined, specified, shown, outermost,
             absent=(), here=LOCAL_PLATFORM, local_absent=None):
    """
    RETURN: CBubbleDecision of one directory: RUN where the toolboxes taken
            promise what it needs, 'platform' the one that serves most of it
            -- also where nobody promises a tool of it: its cases say so
            ('place.place_of'); NOT_RUN 'available' where only toolboxes that
            are not taken do. What only its CASES need is theirs to say
            ('outside_wish_text').
    """
    candidates = candidate_tuple(required, defined)
    common = dict(path=path, name=name, platform_tuple=required or None,
                  required_tuple=candidates,
                  feasible_tuple=tuple(c for c in candidates
                                       if c in specified),
                  absent_tuple=absent, defined_tuple=tuple(defined),
                  specified_set=frozenset(specified), root=outermost,
                  here=here,
                  local_absent=local_absent_of(absent, here, None)
                               if local_absent is None else local_absent)
    if tool_outside_wish(required, defined, specified) is not None:
        return CBubbleDecision(
            state=NOT_RUN, reason="available",
            text="%s/: needs %s, held by %s; taken %s"
                 % (name, ", ".join(required), ", ".join(candidates), shown),
            **common)
    source = _first_source(required, defined, specified)
    platform = LOCAL_PLATFORM if source is None else source.toolbox
    return CBubbleDecision(state=RUN, platform=platform,
                           tool_tuple=tools_of(defined, platform), **common)


def _first_source(required, defined, specified):
    """RETURN: CSource, the one that serves the first of the tools 'required',
    by the promise alone; None, where nobody promises one."""
    return next((source for _, source in taken_from(
                     required, source_list_of(defined, specified))
                 if source is not None), None)


def defined_tool_set(outermost):
    """
    RETURN: frozenset of str, the tools that 'HWUT_ROOT/tools.conf' defines,
            at its top level or in one that holds others; the paths of those
            that 'HWUT_ROOT/toolbox.conf' defines, where that stands.
            None, where the file does not stand: nothing is bound.
    """
    tool_db = tool_db_of(outermost)[0]
    if isinstance(tool_db, CToolTree): return frozenset(tool_db.path_tuple())
    if not os.path.isfile(os.path.join(outermost, TOOLS_CONF_NAME)):
        return None
    return frozenset(tool_db) | frozenset(
        held.name for tool in tool_db.values() for held in tool.held_tuple)


def local_absent_of(absent, here, hosts):
    """RETURN: frozenset of str, the tools that the host 'local' lacks, as
    the host 'here' knows it: on 'local' those of 'absent', of (tool, what
    its probe misses); on another host what the CHosts 'hosts' was handed
    with -- nothing, where none was."""
    if here == LOCAL_PLATFORM: return frozenset(tool for tool, _ in absent)
    return frozenset(getattr(hosts, "local_absent", ()) or ())


def absent_db_of(decision):
    """RETURN: dict, host -> frozenset of the tools that it lacks, as far as
    BOTH sides of a wire know: those of 'local', as the CBubbleDecision
    'decision' holds them."""
    return {LOCAL_PLATFORM: decision.local_absent}


def _unexplained_tuple(outermost, defined, read_list):
    """
    RETURN: tuple of str, one refusal line per fault of 'tools.conf', and
            per tool named in 'defined' or needed by a directory of
            'read_list' that it does not define (NOT_DEFINED).
    """
    tool_db, fault_list = tool_db_of(outermost)
    line_list = [str(fault) for fault in fault_list]
    if isinstance(tool_db, CToolTree):
        return tuple(line_list) \
               + _outside_tree_tuple(outermost, tool_db, read_list)
    explained = defined_tool_set(outermost) or frozenset()
    line_list += ["toolbox '%s' names '%s'; %s does not define it"
                  % (name, tool, TOOLS_CONF_NAME)
                  for name, spec in defined for tool in spec.get("tools", ())
                  if tool not in explained]
    line_list += ["%s/ needs the tool '%s'; %s does not define it"
                  % (name, tool, TOOLS_CONF_NAME)
                  for _path, name, required in read_list for tool in required
                  if tool not in explained]
    return tuple(line_list) + _two_ways_tuple(defined)


def _outside_tree_tuple(outermost, tree, read_list):
    """
    RETURN: tuple of str, one refusal line where 'HWUT_ROOT/setup.conf' states
            'toolboxes' beside 'HWUT_ROOT/toolbox.conf', and one per tool that
            a directory of 'read_list' needs and the CToolTree 'tree' has not:
            with what stands there.
    """
    line_list = []
    if ascended_spec(outermost)[0].toolbox_tuple is not None:
        line_list.append("%s: 'toolboxes' is gone: '%s' says what there is, "
                         "and where => remove it"
                         % (ROOT_CONF_NAME, TOOLBOX_CONF_NAME))
    line_list += ["%s/ needs the tool '%s': %s"
                  % (name, tool, tree.fault_text(tool))
                  for _path, name, required in read_list for tool in required
                  if tree.fault_text(tool) is not None]
    return tuple(line_list)


def _two_ways_tuple(defined):
    """
    RETURN: tuple of str, one refusal line per tool that a toolbox of
            'defined' has in more than one of its sources -- named there for
            the host itself and held by a tool of it, or held by two.

    A TOOL HAS ONE WAY OF ACCESS (ruled 2026-12-26, 22:22: "it cannot be that
    two holders down the tree provide the same tool"; intend/80 F-5). Which of
    two a case would get is decided by the order of a list, and a failure of
    the tool would have two roots. Two toolboxes may each have the tool: a
    case is served by one of them.
    """
    line_list = []
    for name, spec in defined:
        way_db = {}
        for source, tool_tuple in spec.get("source_tuple", ()):
            for tool in dict.fromkeys(tool_tuple):
                way_db.setdefault(tool, []).append(source)
        for tool, source_list in way_db.items():
            if len(source_list) < 2: continue
            holder_list = ["'%s'" % source for source in source_list
                           if source != HERE]
            holders     = " and ".join(holder_list)
            said = "toolbox '%s': %s hold '%s'" % (name, holders, tool) \
                   if source_list[0] != HERE else \
                   "toolbox '%s' names '%s', and its %s hold%s it too" \
                   % (name, tool, holders, "s" * (len(holder_list) == 1))
            line_list.append(
                "%s; a tool has one way of access => '%s' in one of them "
                "alone, or in two toolboxes" % (said, tool))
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
