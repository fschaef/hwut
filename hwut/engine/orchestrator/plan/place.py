"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: WHERE A CASE RUNS, OR WHY NOWHERE (spec/63 section 3; intend/63
         H-29, H-37). ONE answer, for every face that starts a case:

    the directory's decision     'bubble.py', from the confs alone
              |
              v
    place_of(decision, app_set, test)      before anything is started
              |
              |   ... the platform is set up and launched ...
              v
    place_after(place, platform, started)  what only the start can tell:
                                           it did not start; a tool is
                                           missing inside

    'hwut.run' makes a SKIP, or a configuration error, of the reason,
    'hwut.play' a REFUSED. Neither decides for itself.

PER TOOL, WHERE IT COMES FROM: 'CPlace.source_tuple'. Today every tool of a
case has the one source, its platform. intend/63 H-38 takes them from as few
places as it can; it fills the list differently, and nobody who asks for a
place is changed by it.
______________________________________________________________________________
"""
from dataclasses import dataclass, replace
from enum        import Enum

from .bubble     import (application_required_tuple, candidate_tuple,
                         missing_text, tool_absent_reason)
from .wish       import LOCAL_PLATFORM


class E_NoPlace(Enum):
    """Why a case runs nowhere (spec/63 section 3)."""
    NOT_DEFINED    = "nothing explains the tool"          # S-1a
    NOT_PROMISED   = "no platform taken announces the tools"
    PROMISE_BROKEN = "announced, and its probe finds it missing"
    PROVIDER_DOWN  = "the platform did not start"
    CALL_NOT_USED  = "there only through its call"        # S-1c


@dataclass(frozen=True, slots=True)
class CPlace:
    """Where a case runs. 'reason' decides: None, it runs on 'name'; else
    it runs nowhere, 'name' the platform it is bound to all the same."""
    name:         str                     # a platform's name, or 'local'
    source_tuple: tuple = ()              # of (tool, the name of who serves
                                          # it; None: nobody), each tool the
                                          # case requires, once
    reason:       E_NoPlace | None = None
    text:         str | None       = None # why nowhere, for a reader


def place_of(decision, app_set, test):
    """
    RETURN: CPlace of the cases of the application 'test' of 'app_set',
            as far as it is known before anything is started: the first
            defined platform, among those specified, announcing every tool
            its directory AND the application require (spec/50 section 3,
            U-72) -- the directory's own platform where the application
            requires nothing more, or where the definitions are out of
            sight (over there).

    'decision' is the CBubbleDecision of the test's directory; None, where
    no root bounds it: it runs on 'local'.
    """
    if decision is None: return CPlace(LOCAL_PLATFORM)
    here     = decision.platform or LOCAL_PLATFORM
    own      = application_required_tuple(app_set, test)
    required = tuple(dict.fromkeys(tuple(decision.platform_tuple or ())
                                   + own))
    name = here
    if own and decision.defined_tuple:
        name = next((n for n in candidate_tuple(required,
                                                decision.defined_tuple)
                     if n in decision.specified_set), None)

    broken = tool_absent_reason(decision, required, name)
    if broken is not None:
        absent_set = {tool for tool, _ in decision.absent_tuple}
        return CPlace(name or here,
                      tuple((t, None if t in absent_set else name)
                            for t in required),
                      E_NoPlace.PROMISE_BROKEN, broken)
    if name is not None:
        return CPlace(name, tuple((t, name) for t in required))

    missing = tuple(t for t in own if t not in decision.tool_tuple)
    return CPlace(here,
                  tuple((t, None if t in missing else here)
                        for t in required),
                  E_NoPlace.NOT_PROMISED,
                  "requires %s; %s does not hold it => a platform "
                  "announcing it, '-p <platform>' (intend/26 o-59)"
                  % (", ".join(missing), here))


def place_after(place, platform, started=None):
    """
    RETURN: CPlace, 'place' as it stands once its 'platform' was started:
            PROVIDER_DOWN, where 'started' (CStepResult) says it did not;
            PROMISE_BROKEN, where its own probe found a tool of the case
            missing inside -- a toolbox's image (U-43, plan/50 P-5);
            'place' itself, else.
    """
    if started is not None and not started.good_f:
        return replace(place, reason=E_NoPlace.PROVIDER_DOWN,
                       text=missing_text(((platform.name,
                                           started.remedy),)))
    lacking_db = getattr(platform, "lacking_db", None) or {}
    missing    = tuple(tool for tool, _ in place.source_tuple
                       if tool in lacking_db)
    if not missing: return place
    return replace(place,
                   source_tuple=tuple((tool, None if tool in missing
                                             else source)
                                      for tool, source in place.source_tuple),
                   reason=E_NoPlace.PROMISE_BROKEN,
                   text="platform '%s' lacks %s in its image"
                        % (platform.name,
                           "; ".join("tool %s (%s)"
                                     % (tool, ", ".join(lacking_db[tool]))
                                     for tool in missing)))
