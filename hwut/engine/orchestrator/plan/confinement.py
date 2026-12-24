"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: AN UNENFORCEABLE CAP REFUSES THE TEST (exploration R-48, ruled
         again 2026-12-01) -- judged BEFORE the run, per case, against
         the procsitter's capability board.

    procsitter's board ------.
                             +--> uncapped_tuple() --> the refusal,
    the case's caps ---------'        minus what          by cap name,
                                  '--ignore=<cap>'        with the ways
                                    tolerates             out

WHAT A CASE REQUIRES. The five caps that carry a default are in force
for EVERY case, stated or not: the default is a cap. The three the
procsitter has no field for are required only where they are stated to
confine -- 'network: false', a 'file_handle_max_n', a
'write_directory_list'.

THE TOLERANCE is the user's alone, per run: '--ignore=<cap>' on a face
that runs. A cap protects the HOST, not the verdict -- OK judges the
output against GOOD and nothing else -- so a cap not enforced falsifies
no OK; the risk lies with the machine, and only who runs may take it.
The root conf's 'procsitter { <platform> { <cap> = false } }' (R-80)
is struck.
______________________________________________________________________________
"""
from ...bookkeeper.api  import CAPS_FIELD_DB
from ...procsitter.api  import (INSTALL_DB, capability_db,
                                platform_name, utility_of)


#  The opening of every refusal made here: the display groups by reason,
#  and 'hwut.help' may recognise the kind by it.
REASON_OPENER  = "not enforceable on"

#  The author's word -> whether the stated value confines at all.
_UNFIELDED_DB = {
    "file_handle_max_n":    lambda value: value is not None,
    "network":              lambda value: value is False,
    "write_directory_list": lambda value: value is not None,
}

#  EVERY CAP IN THE AUTHOR'S WORDS: what '--ignore=<cap>' may name.
CAP_NAME_TUPLE = tuple(sorted(tuple(CAPS_FIELD_DB) + tuple(_UNFIELDED_DB)))


def required_tuple(*caps_tuple):
    """
    RETURN: tuple[str], the caps in force for a case, in the author's
            words, sorted: every cap carrying a default, and each
            unfielded cap the folded 'caps_tuple' states to confine.

    'caps_tuple' is the 'Caps' records from the outermost to the
    innermost word (application, then choice); None where nothing is
    stated. The innermost statement wins.
    """
    name_list = list(CAPS_FIELD_DB)
    for name, confines_f in _UNFIELDED_DB.items():
        value = None
        for caps in caps_tuple:
            if caps is None: continue
            stated = getattr(caps, name)
            if stated is not None: value = stated
        if confines_f(value): name_list.append(name)
    return tuple(sorted(name_list))


def uncapped_tuple(required, tolerated=(), board=None):
    """
    RETURN: tuple[str], those of 'required' the procsitter cannot watch
            on this platform and 'tolerated' ('--ignore') does not cover;
            empty where the case may run.

    'board' is the procsitter's capability board; its own where None.
    """
    if board is None: board = capability_db()
    return tuple(name for name in required
                 if not board[CAPS_FIELD_DB.get(name, name)]
                 and name not in tolerated)


def missing_utility_tuple(uncapped, platform):
    """
    RETURN: tuple[str], the utilities whose absence leaves caps of
            'uncapped' unwatched on 'platform', sorted -- read from the
            procsitter's 'UTILITY_DB'; empty where no utility would
            help (nothing denies the network, on any platform).
    """
    return tuple(sorted({utility for utility in
                         (utility_of(CAPS_FIELD_DB.get(name, name), platform)
                          for name in uncapped)
                         if utility is not None}))


def ignore_words_of(uncapped):
    """
    RETURN: str, the words that tolerate the caps 'uncapped' on a face
            that runs: '--ignore=<cap>' each.
    """
    return " ".join("--ignore=%s" % name for name in uncapped)


def reason_of(uncapped, platform, stated=()):
    """
    RETURN: str, the one-line refusal for the caps 'uncapped': what is
            not enforceable where, the utility whose absence is the
            cause where one is, and behind ' => ' the ways out -- the
            install, deleting the caps the test STATES ('stated'; a cap
            in force by its default cannot be deleted), or running with
            '--ignore=<cap>'.
    """
    utility_tuple = missing_utility_tuple(uncapped, platform)
    head = "%s %s %s '%s'" % (
        "cap" if len(uncapped) == 1 else "caps",
        ", ".join("'%s'" % name for name in uncapped),
        REASON_OPENER, platform)
    if utility_tuple:
        head += ": %s missing" % ", ".join("'%s'" % u for u in utility_tuple)
    remedy_list = [INSTALL_DB[u] for u in utility_tuple if u in INSTALL_DB]
    deletable = [name for name in uncapped if name in stated]
    if deletable:
        remedy_list.append("delete %s from the test's caps"
                           % ", ".join("'%s'" % name for name in deletable))
    remedy_list.append("run with %s" % ignore_words_of(uncapped))
    return "%s => %s" % (head, ", or ".join(remedy_list))


def uncapped_of(app_set, test, choice, board=None, platform=None,
                tolerated=(), caps_platform=None):
    """
    RETURN: tuple[str], the caps in force for the case that are neither
            watched on 'platform' nor tolerated ('--ignore'), in the
            author's words; empty where the case may run -- or is no case
            of 'app_set'.
    """
    if platform is None: platform = platform_name()
    caps_tuple = _caps_tuple_of(app_set, test, choice, caps_platform)
    if caps_tuple is None: return ()
    return uncapped_tuple(required_tuple(*caps_tuple), tolerated, board)


def _caps_tuple_of(app_set, test, choice, caps_platform=None):
    """RETURN: tuple, the case's 'Caps' records, application then choice
    (None where unstated), each read for the hwut platform
    'caps_platform' ('local' where None; plan/50 PF-5); None where
    'test' is no application here."""
    app = app_set.app_db.get(test)
    if app is None: return None
    parameters = app.choice_db.get(choice)
    def read(caps):
        if caps is None: return None
        return caps.for_platform(caps_platform or "local") \
               if hasattr(caps, "for_platform") else caps
    return (None if app.root   is None else read(app.root.caps),
            None if parameters is None else read(parameters.caps))


def stated_tuple(caps_tuple):
    """RETURN: tuple[str], the caps the records 'caps_tuple' STATE, in
    the author's words -- those a test could delete."""
    return tuple(sorted({name for caps in caps_tuple if caps is not None
                         for name in CAP_NAME_TUPLE
                         if getattr(caps, name, None) is not None}))


def admit_of(app_set, board=None, platform=None, tolerated=(),
             caps_platform_of=None):
    """
    RETURN: callable, 'admit(test, choice)': None where every cap in
            force for the case is watched or tolerated ('--ignore'), the
            refusal reason else.

    'board' and 'platform' stand in for the procsitter's own answers --
    for a test of this gate; None asks the procsitter.
    'caps_platform_of(test, choice)' answers the hwut platform the application
    runs on, for which its caps are read (plan/50 PF-5); 'local' where
    None.
    """
    if platform is None: platform = platform_name()

    def admit(test, choice):
        here = None if caps_platform_of is None else caps_platform_of(test, choice)
        uncapped = uncapped_of(app_set, test, choice, board, platform,
                               tolerated, here)
        if not uncapped: return None
        return reason_of(uncapped, platform,
                         stated_tuple(_caps_tuple_of(app_set, test, choice,
                                                     here)))
    return admit


def uncapped_refusal_f(reason):
    """
    RETURN: bool, whether the refusal text 'reason' is one of this
            gate's -- a case not run for want of an enforceable cap.
    """
    return (" %s " % REASON_OPENER) in (reason or "")


def refusal_of(app_set, test, choice, tolerated=()):
    """
    RETURN: str, why the case may not be RUN on this platform -- the
                 gate's own reason, as the plan states it;
            None, where it may.

    THE DOOR FOR A FACE THAT RUNS WITHOUT A PLAN (R-80): 'hwut.accept',
    'hwut.merge', 'hwut.diff', 'hwut.play',
    'hwut.report.details' provision a candidate themselves, and ask
    here before they do.
    """
    return admit_of(app_set, tolerated=tolerated)(test, choice)


def refusal_line_list(name, reason):
    """
    RETURN: list[str], a face's two lines for one refused case 'name':
            'REFUSED: <name> -- <what is not enforceable>', and the
            remedy beneath it.
    """
    head, _, remedy = reason.partition(" => ")
    return ["REFUSED: %s -- %s" % (name, head), "    => %s" % remedy]


def start_note_tuple(reason_iterable, tolerated=(), board=None,
                     platform=None):
    """
    RETURN: tuple of str, what the run says BEFORE its first case (R-48,
            2026-12-01):

            - per set of caps refused, one NOTE: the caps, how many cases
              they keep from running, and the ways out;
            - per '--ignore=<cap>', one NOTE: the cap runs unenforced on
              'platform' -- or there is nothing to ignore, the procsitter
              enforces it here.

    'reason_iterable' holds the refusal reasons of the plan, any kind;
    this gate's own are counted.
    """
    if platform is None: platform = platform_name()
    if board    is None: board    = capability_db()
    count_db = {}
    for reason in reason_iterable:
        if not uncapped_refusal_f(reason): continue
        count_db[reason] = count_db.get(reason, 0) + 1
    note_list = ["NOTE: %d case(s) refused -- %s" % (n, reason)
                 for reason, n in sorted(count_db.items())]
    for name in tolerated:
        if board[CAPS_FIELD_DB.get(name, name)]:
            note_list.append("NOTE: '--ignore=%s': '%s' is enforced on '%s'; "
                             "nothing is ignored" % (name, name, platform))
        else:
            note_list.append("NOTE: '--ignore=%s': '%s' is NOT enforced on "
                             "'%s'; the cases stating it run without it"
                             % (name, name, platform))
    return tuple(note_list)
