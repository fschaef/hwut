"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE 'hwut.remove' COMMAND LINE -- a test, or one choice of it,
         FORGOTTEN: its nominals, its candidates, its book entry and
         its register id.

    hwut.remove <test>            [--dont-ask] [--directory=<path>]
    hwut.remove <test> <choice>   [--dont-ask] [--directory=<path>]

THE WORDS ARE EVERY FACE'S (E-53): one word names a test, two name a
test and one of its choices, and a word carrying a path enters its
directory (E-47) -- as on 'hwut.rename', 'hwut.diff', 'hwut.report.details'.
'hwut.remove-choice' is gone: it existed only because this face read a
LIST OF TESTS, so 'hwut.remove a.sh one' meant two tests where every
other face means a test and a choice. MANY AT ONCE is
'hwut.remove.propose' and 'hwut.remove.apply', which is what that pair
is for.

WHAT REMOVAL IS FOR. A test whose subject has genuinely changed has no
nominal worth keeping -- the old pole is not the centre of the new
cluster, it is a fact about a program that no longer exists. And a
STAINED test (a test that switched results, and is therefore not run at
all until proven steady) sometimes cannot wait for the proof. Removal
is the urgent way out: forget everything recorded, run afresh, accept
afresh. It says 'this test has no history', which is TRUE after it,
and never 'this test is fine', which nothing here can say.

WHAT IS FORGOTTEN, in this order, each step announced:

    NOMINALS     'GOOD/<key>' per subject -- the poles themselves.
    CANDIDATES   'TMP/store/<key>' and every sidecar beside it: the
                 freshness stamp, the raw stream, the cadence, the
                 coverage record.
    THE BOOK     'BOOK/book.csv': the recorded runs, the stderr
                 note, and THE STAIN with them.
    THE REGISTER the id, retired -- never reissued, so no later test
                 inherits an old test's coverage history.

WHAT IS NOT TOUCHED: the test application itself, its 'hwut.conf', and
anything under 'OUT/'. Removal forgets what the FRAMEWORK recorded; the
author's own files are the author's.

IT ASKS FIRST. What is removed cannot be recovered from here -- a
nominal is a blessed artefact and its loss is a real loss -- so the
whole list is shown and confirmed, unless '--dont-ask' stands.

A TEST THAT IS NOT IN THE BOOK is not an error: there was nothing to
forget, and the face says so and moves on. Refusing would make removal
depend on the very history it exists to discard.

EXIT STATUS (E-1, services/_exit.py):
    0  everything named was forgotten, or had nothing to forget
    1  something named could not be removed
    2  the command line cannot be read
    3  the command line reads, and names nothing
______________________________________________________________________________
"""
import os
from dataclasses import dataclass
import sys

from ..engine.bookkeeper.api import (Bookkeeper, STORE_DIRECTORY_NAME,
                                           key_parts_of, link_path_of,
                                           links_to)
from ..engine.bookkeeper.api import Store
from hwut.auxiliary.shown_path import shown_path
from   ._follow                           import labels_forgotten
from   ._subjects                         import (STDOUT, declared_file_set,
                                                  subject_tuple)
from   ._exit                             import E_ExitCode
from   ._target                           import split_words, TargetError

USAGE = ("usage: hwut.remove <test> [<choice>] [--dont-ask] "
         "[--directory=<path>]")

#  The licence line and the rule are the FILE's, not the face's.
HELP = __doc__.split("\n", 2)[2].rsplit("_" * 10, 1)[0].rstrip() \
       + "\n\n" + USAGE


def sidecar_path_tuple(store, test, choice, subject):
    """
    YIELD: [0] str  a path this key occupies, whether it stands or not

    THE STORE NAMES THEM, never this face: the candidate, its freshness
    stamp, the raw stream, the cadence. A caller filters for what
    exists; naming a path that does not stand is not an error here.
    """
    #  THE CANDIDATE STANDS IN 'OUT/'; ITS SIDECARS ON THE STORE'S
    #  GROUND. Each is asked of the bookkeeper, which is the one place
    #  a path is spelt -- a sidecar is no longer 'the candidate plus a
    #  suffix'.
    yield str(store.candidate_path(test, choice, subject))
    yield str(store.freshness_path(test, choice, subject))
    yield str(store.raw_path(test, choice, subject))
    yield str(store.timing_path(test, choice, subject))


def victim_tuple(store, test, choice, whole_test_f):
    """
    RETURN: tuple[str], every path the framework recorded for that key
            and that STANDS -- nominals, candidates, sidecars, and the
            coverage record. Sorted, so the announcement is stable.

    'whole_test_f' takes every choice of the test -- those the book
    knows AND those a record lying in 'GOOD/' or 'TMP/store/' names --
    not the one named: 'hwut.remove' forgets a test entire. A book that
    lacks a choice (a clone's first run, a book never versioned) must
    not strand that choice's nominal (services E-127).

    The subjects are read from what LIES THERE, not from what a
    configuration says: removal must reach a subject whose declaration
    has since been edited away, or it leaves an orphan. WHICH subjects to
    look for -- stdout and every extra output file of the case -- the
    book and the declarations say ('services/_subjects.py').
    """
    declared_set = declared_file_set(
        (os.path.join(str(store.directory), test),),
        os.path.join(str(store.directory), "hwut.conf"), test)
    #  THROUGH THE DOOR: 'choices()' speaks None for the choiceless
    #  case; the book's key spelling is its own.
    if whole_test_f:
        choice_set = set(store.bookkeeper.choices(test)) | {choice}
        for holder in ("GOOD", STORE_DIRECTORY_NAME):
            base = os.path.join(str(store.directory), holder)
            if not os.path.isdir(base): continue
            for name in os.listdir(base):
                parts = key_parts_of(name)
                if parts is not None and parts[0] == test:
                    choice_set.add(parts[1])
        choice_list = sorted(choice_set, key=lambda c: c or "")
    else:
        choice_list = [choice]

    found = set()
    for one in choice_list:
        witness = str(store.error_witness_path(test, one))
        if os.path.exists(witness): found.add(witness)
        for subject in subject_tuple(store.bookkeeper, test, (one,),
                                     declared_set):
            for path in sidecar_path_tuple(store, test, one, subject):
                if os.path.exists(path): found.add(path)
            nominal = str(store.nominal_path(test, one, subject))
            if os.path.exists(nominal): found.add(nominal)
            #  A '.link' IN THE NOMINAL'S PLACE goes with its case
            #  (bookkeeper B-32); the text it names stays: it is another
            #  case's. A link stands for the nominal of stdout alone.
            if subject != STDOUT: continue
            link = link_path_of(nominal)
            if link is not None: found.add(str(link))
        coverage = store.bookkeeper.coverage_path(test, one)
        if os.path.exists(coverage): found.add(str(coverage))
    #  THE SHARED NOMINAL OF A 'same' TEST (bookkeeper B-30) goes with
    #  the WHOLE test, never with one choice of it -- the others are
    #  judged by it. Read from what lies there.
    if choice is None:
        shared = str(store.nominal_path(test, None, "stdout"))
        if os.path.exists(shared): found.add(shared)
        link = link_path_of(shared)
        if link is not None: found.add(str(link))
    return tuple(sorted(found))


def linked_refusal_list(store, test, choice, whole_test_f):
    """
    RETURN: list[str], one line per GOOD the target would take that OTHER
            cases are held against by a '.link' (bookkeeper B-32) -- the
            text named, who links it, and the three ways out. Empty where
            nothing the target holds is linked from outside it.

    A LINKED TEXT IS NOT REMOVED: the cases linking it would lose their
    GOOD without a word. A link that goes with the target itself does not
    count.
    """
    from .lib.good._good import remedy_text, shown
    victim_set = set(os.path.abspath(path) for path in
                     victim_tuple(store, test, choice, whole_test_f))
    line_list = []
    for path in sorted(victim_set):
        if not path.endswith(".txt"): continue
        other_list = [link for link in links_to(path)
                      if os.path.abspath(str(link)) not in victim_set]
        if not other_list: continue
        line_list.append("REFUSED: '%s' is the GOOD of %d other case(s), by "
                         "link: %s => %s"
                         % (shown(path), len(other_list),
                            ", ".join(shown(link) for link in other_list),
                            remedy_text(path)))
    return line_list


def _shown(store, path):
    """RETURN: str, the path as it reads from the test directory --
    'GOOD/x.stdout' and 'TMP/store/x.stdout' are DIFFERENT files and
    a basename alone would print them alike."""
    try:    return shown_path(os.path.relpath(path, str(store.directory)))
    except ValueError: return path


@dataclass(frozen=True)
class Proposal:
    """WHAT WILL BE LOST (E-107): one target, its artefacts as the page
    shows them -- so the question can be asked from a record."""
    test:       str
    choice:     str | None
    path_tuple: tuple = ()


@dataclass(frozen=True)
class Forgotten:
    """WHAT BECAME OF ONE TARGET: the artefacts that went and those that
    could not, the book and the register, the boundary records."""
    test:          str
    choice:        str | None
    gone_tuple:    tuple = ()      # (shown path)
    fault_tuple:   tuple = ()      # (shown path, error)
    book_f:        bool = False    # an entry stood and was removed
    registered_f:  bool = False    # an id stood and was retired
    labels_ok_f:   bool = True


def proposal_of(store, test, choice, whole_test_f):
    """RETURN: Proposal, what forgetting the target would lose -- the
               artefacts named as the page names them."""
    return Proposal(test, choice,
                    tuple(_shown(store, path) for path in
                          victim_tuple(store, test, choice, whole_test_f)))


def forgotten(store, test, choice, whole_test_f):
    """
    RETURN: Forgotten, what became of the target -- artefacts first,
            then the book and the register in one act (B-9), then the
            boundary records (E-12). IT NEVER PRINTS (E-107): the page
            is made from the record, so a caller that is not a command
            line can forget and be told what was forgotten.
    """
    gone_list, fault_list = [], []
    for path in victim_tuple(store, test, choice, whole_test_f):
        try:
            os.unlink(path)
            gone_list.append(_shown(store, path))
        except OSError as error:
            fault_list.append((_shown(store, path), str(error)))
    registered_f = store.bookkeeper.run_id_of(
                       test, None if whole_test_f else choice) is not None
    if whole_test_f: gone = store.bookkeeper.remove_test(test)
    else:            gone = store.bookkeeper.remove_choice(test, choice)
    note_list = []
    labels_ok_f = labels_forgotten(str(store.directory), test, choice,
                                   whole_test_f, note_list.append)
    return Forgotten(test, choice, tuple(gone_list), tuple(fault_list),
                     book_f=gone is not None, registered_f=registered_f,
                     labels_ok_f=labels_ok_f), tuple(note_list)


def forget(store, test, choice, whole_test_f, write):
    """
    RETURN: bool, True where everything named was forgotten; False
            where a path stood and could not be unlinked -- announced
            by name, and the rest still attempted.

    THE PAGE, MADE FROM 'forgotten' (E-107): the sentences unchanged.
    """
    #  THE FEATURES THE REMOVAL LEAVES OPEN, read while the test's
    #  links can still be read ('feature_link.unproven_by_removal').
    from ..engine.orchestrator.exploration import feature_link
    try:
        unproven_tuple = feature_link.unproven_by_removal(
            str(store.directory), test, None if whole_test_f else choice)
    except OSError:
        unproven_tuple = ()
    refusal_list = linked_refusal_list(store, test, choice, whole_test_f)
    if refusal_list:
        for line in refusal_list: write(line)
        return False
    record, note_tuple = forgotten(store, test, choice, whole_test_f)
    for shown in record.gone_tuple:
        write("    forgotten: %s" % shown)
    for shown, error in record.fault_tuple:
        write("    FAULT: %s -- %s" % (shown, error))
    write("    book entry: %s" % ("removed" if record.book_f
                                  else "none stood"))
    write("    register: %s" % (("id retired" if whole_test_f
                                 else "choice id retired")
                                if record.registered_f else "not registered"))
    for line in note_tuple: write(line)
    for name in unproven_tuple:
        write("    NOTE  requirement '%s' is left without a linked test run"
              % name)
    return not record.fault_tuple and record.labels_ok_f


def main(argv=None, write=None, read_line=None):
    """
    RETURN: E_ExitCode, the exit status (E-1): OK where everything
            named was forgotten or had nothing to forget, FAULT where
            a path stood and could not be unlinked, REFUSED where the
            command line cannot be read, EMPTY where it names nothing.

    ONE WORD is a test, TWO are a test and one of its choices (E-53);
    a third is refused, and several tests are 'hwut.remove.propose'
    and 'hwut.remove.apply'.
    """
    if write is None:     write     = print
    asking_f = read_line is None    # a person at stdin, not a suite
    if read_line is None: read_line = sys.stdin.readline
    if argv is None:      argv      = sys.argv[1:]
    if "--help" in argv:
        from ._core import man_page
        write(man_page("hwut.remove", HELP))
        return E_ExitCode.OK

    name        = "hwut.remove"
    directory   = "."
    yes_f       = False
    word_list   = []
    unknown     = []
    for argument in argv:
        if   argument.startswith("--directory="):
            directory = argument[len("--directory="):]
        elif argument == "--dont-ask":      yes_f = True
        elif argument == "--yes":
            #  E-68: "yes to what?" -- on the command line, before the
            #  question exists, the word names an answer to nothing.
            #  Refused BY NAME so a script that still says it is told.
            write("REFUSED: '--yes' is gone (E-68) -- '--dont-ask' is "
                  "the one word for 'do not ask'")
            return E_ExitCode.REFUSED
        elif argument.startswith("-"): unknown.append(argument)
        else:                          word_list.append(argument)
    if unknown:
        write("REFUSED: '%s' does not take: %s"
              % (name, ", ".join(sorted(unknown))))
        write(USAGE)
        return E_ExitCode.REFUSED
    #  A TEST NAMED BY PATH stands in the directory the path names
    #  ('services/_target.py'): 'a/TEST/keep.sh' is 'keep.sh' in
    #  'a/TEST', on this face as on every other.
    try:
        directory, word_list = split_words(word_list, directory)
    except TargetError as error:
        write("REFUSED: %s" % error)
        return E_ExitCode.REFUSED
    if not os.path.isdir(directory):
        write("REFUSED: the directory '%s' does not exist" % shown_path(directory))
        write(USAGE)
        return E_ExitCode.REFUSED
    if not word_list:
        write("EMPTY: '%s' names nothing to remove" % name)
        return E_ExitCode.EMPTY
    #  ONE WORD IS A TEST, TWO ARE A TEST AND A CHOICE (E-53). A third
    #  is refused by name rather than read as another test: that
    #  reading is what 'hwut.remove-choice' existed to work around,
    #  and what forgot a whole test where one choice was meant.
    if len(word_list) > 2:
        write("REFUSED: 'hwut.remove' takes '<test>' or "
              "'<test> <choice>' -- %d words stand. For several tests: "
              "'hwut.remove.propose', then 'hwut.remove.apply'"
              % len(word_list))
        write(USAGE)
        return E_ExitCode.REFUSED

    choice_form_f = len(word_list) == 2
    target_list   = [(word_list[0],
                      word_list[1] if choice_form_f else None)]

    store = Store(Bookkeeper(directory))

    #  WHAT WILL BE LOST, SHOWN BEFORE IT IS. A nominal is a blessed
    #  artefact; its removal is a real loss and is never a surprise.
    write("TO BE FORGOTTEN, in '%s':" % directory)
    total_n = 0
    for test, choice in target_list:
        proposal = proposal_of(store, test, choice, not choice_form_f)
        total_n += len(proposal.path_tuple)
        write("  %s%s -- %d file(s), the book entry, the register id"
              % (test, "" if choice is None else " " + choice,
                 len(proposal.path_tuple)))
        for shown in proposal.path_tuple:
            write("      %s" % shown)
    if total_n == 0:
        write("  (no recorded artefact stands; the book and the "
              "register are still asked)")
    refusal_list = [line for test, choice in target_list
                    for line in linked_refusal_list(store, test, choice,
                                                    not choice_form_f)]
    if refusal_list:
        for line in refusal_list: write(line)
        write("NOTE: nothing was removed")
        return E_ExitCode.REFUSED

    if not yes_f and asking_f:
        from ._streams import terminal_f, no_terminal_refusal
        if not terminal_f():
            write(no_terminal_refusal("hwut.remove") + ". Nothing was removed")
            return E_ExitCode.REFUSED
    if not yes_f:
        write("")
        write("This cannot be undone here. Proceed? [y/N] ")
        said = read_line()
        if not said:
            #  NOBODY ANSWERED (B-25): the end of the input is no 'no'.
            #  Refused, so that a script sees it, with the word that
            #  does it without asking.
            write("REFUSED: no answer -- the input ended; '--dont-ask' "
                  "does it without asking. Nothing was removed")
            return E_ExitCode.REFUSED
        answer = said.strip().lower()
        if answer not in ("y", "yes"):
            write("NOTE: nothing was removed")
            return E_ExitCode.OK

    good_f = True
    for test, choice in target_list:
        write("%s%s:" % (test, "" if choice is None else " " + choice))
        if not forget(store, test, choice, not choice_form_f, write):
            good_f = False
    return E_ExitCode.OK if good_f else E_ExitCode.FAULT


if __name__ == "__main__":
    #  A TERMINAL SIGNAL IS AN ENDING, NOT A CRASH (E-55).
    from ._exit import guarded
    sys.exit(guarded("hwut.remove", main))
