"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE
       THE DIFF SERVICE -- 'hwut.diff': display how two streams
       compare, how the store's candidates compare to their nominals,
       or how compare READS one stream.

DESCRIPTION
       THE SIBLING OF 'hwut.merge' (lib/accept/interactive.py),
       deliberately homogeneous:
       the same TUI renderer, the same rows, marks, notes and banner --
       an author moves between the two without relearning the picture.
       What differs is the QUESTION asked:

           hwut.diff SUBJECT NOMINAL      how do these two FILES
                                          compare? (the VERDICT view:
                                          marks say what DID differ)
           hwut.diff FILE                 how does compare READ this
                                          stream? (the READING view:
                                          marks say what CAN vary --
                                          '{numeric}', '~analogy~',
                                          '<pattern>', '!binding!',
                                          '|nothing|')
           hwut.diff [<wish>] [<test> [<choice>]] ...
                                          THE STORE FORM (E-50): every
                                          case the wish selects whose
                                          stdout candidate differs from
                                          its nominal -- every case it
                                          selects where a test or a
                                          '--glob' NAMES it (E-227),
                                          equivalent ones headed so --
                                          judged NOW by
                                          compare's engine under the
                                          choice's own setup, not by the
                                          book's memory. More than one:
                                          a CHECKLIST first, in the
                                          terminal; '--all' skips it.
                                          One: straight to the view.
                                          None: EMPTY.

       WHICH FORM. Two words that both name existing files are the
       file form. One word naming an existing file WITHOUT an '@hwut'
       block is the reading form. Anything else -- a test application,
       a test and a choice, a wish option, '--directory' -- is the
       store form, in the directory entered by a path word (E-47) or
       said by '--directory', the tree below the cwd otherwise.

       THE READING IS THE INTERPRETATION MADE VISIBLE: which elements
       the reading (compare's 'reading/') lexed as numerics, analogies,
       patterns, bindings, visible nothings, and which regions frame
       them. It is produced by feeding the stream against ITSELF --
       every pair equivalent BY CONSTRUCTION, so nothing but the
       interpretation shows. No second feeder, no second door: the one
       association serves both questions.

       DISPLAY ONLY. This service never merges and never writes an
       artifact. WHERE A PERSON SITS AT A TERMINAL it opens the keyed
       SCREEN of 'hwut.merge' for looking only: the same
       panes and element colours, moving and searching, 'q' to go on
       (services E-79). '--console' -- and a pipe, or a machine without
       'prompt_toolkit', where one NOTE says so -- gives the TEXT
       display on STDOUT instead, where the rendering IS the product.
       Editing and accepting belong to 'hwut.merge'.

       EXIT CODES (intend/55 o-6 -- the face's own, not what it shows;
                   POSIX 'diff' says 1 for 'differs', hwut does not):
                    0 shown -- equivalent or differing alike;
                    1 a case could not be read;
                    2 the request itself was unusable;
                    3 the store form selected no case.
______________________________________________________________________________
"""
import io
import sys
import asyncio
import argparse

from ..._exit import E_ExitCode

from ....engine.operations.interaction.port import deliver
from ..viewers.tui import TuiDisplay
from ..cmdline import parse_or_refuse
from ..viewers import (driver_for,
                                                      E_DisplayTarget,
                                                      keyed_absent_reason,
                                                      fallback_note)
from ....engine.compare.api import feeder_ui as compare_feeder
from ..._core import (read_source,
                                  add_setup_arguments,
                                  setup_from_arguments)
from ..._cases import select, differing_keys
from ..checklist import Checklist
from ....engine.orchestrator.plan.wish import parse_wish, WishError


async def compare_view(subject_text, nominal_text, adapter,
                       subject_name="compare", compare_options=None):
    """
    RETURN: int, the count of DIFFERING pairs the display carried --
            0 is equivalence, by the Lawyer/Judge agreement law.

    ONE ALIGNMENT, obtained at compare's own door and handed to the
    port's delivery loop; the adapter renders it. The verdict is read
    off the rendering's own count, not derived a second way.
    """
    from ....engine.compare.api import Configuration
    if compare_options is None: compare_options = Configuration()
    #  A BROKEN CONSTRAINT IS DRAWN UNDER ITS LINE (D-41). The run left
    #  its finding in the recording as a '##! constraint-violation'
    #  region; that region is the RUN'S remark, not the subject's
    #  output, and aligned as output it shifted every line after it.
    #  The comparison judges the stream as the subject printed it, and
    #  its own findings -- complete only at the end -- mark the line.
    subject_text = without_violation_region(subject_text)
    finding_list = []
    item_list = [item async for item in
                 compare_feeder.feed(compare_options,
                                     io.StringIO(subject_text),
                                     io.StringIO(nominal_text),
                                     finding_list)]

    async def marked():
        """YIELD: every item, a pair whose binding broke a constraint
                  with that binding marked BAD and the finding attached."""
        for item in with_findings(item_list, finding_list):
            yield item

    await deliver(marked(), adapter, subject_name)
    await _viewed(adapter, subject_name, subject_text, nominal_text)
    return adapter.bad_pair_n


async def compare_structure(subject_text, nominal_text, name,
                            compare_options=None):
    """
    RETURN: dict, one comparison as the structure of 'hwut.diff --format
            json' (intend/55 o-2) -- what the text display shows: the
            sections, and in each its line pairs -- the line numbers,
            both lines as read, whether the pair stands, and the cells
            that do not, each with its relation word.
    """
    from ....engine.compare.api import Configuration
    if compare_options is None: compare_options = Configuration()
    subject_text = without_violation_region(subject_text)
    section_list, differing_n = [], 0
    async for item in compare_feeder.feed(compare_options,
                                          io.StringIO(subject_text),
                                          io.StringIO(nominal_text), []):
        kind = type(item).__name__
        if kind == "SectionBeginInst":
            section_list.append({"title": item.title, "pairs": []})
        elif kind == "LinePairInst":
            if not section_list:
                section_list.append({"title": None, "pairs": []})
            bad_list = []
            for cell in item.cells_s or ():
                if cell.relation_id.name.startswith("BAD"):
                    bad_list.append({"side": "subject",
                                     "text": cell.subject,
                                     "relation": cell.relation_id.name
                                                 .lower()})
            for cell in item.cells_n or ():
                if cell.relation_id.name.startswith("BAD"):
                    bad_list.append({"side": "nominal",
                                     "text": cell.nominal,
                                     "relation": cell.relation_id.name
                                                 .lower()})
            if bad_list: differing_n += 1
            section_list[-1]["pairs"].append({
                "subject_line": item.line_n_s, "nominal_line": item.line_n_n,
                "subject": None if item.cells_s is None
                           else "".join(c.subject or ""
                                        for c in item.cells_s),
                "nominal": None if item.cells_n is None
                           else "".join(c.nominal or ""
                                        for c in item.cells_n),
                "good": not bad_list, "differing": bad_list})
    return {"name": name, "equivalent": differing_n == 0,
            "differing_n": differing_n, "sections": section_list}


def without_violation_region(text):
    """
    RETURN: str, 'text' without every '##! constraint-violation' region
            a run wrote into the recording (services E-123) -- the
            stream as the subject printed it.
    """
    out_list, inside_f = [], False
    for line in text.splitlines(keepends=True):
        if not inside_f and line.rstrip("\r\n") == "##! constraint-violation":
            inside_f = True
            continue
        if inside_f:
            if line.rstrip("\r\n") == "####": inside_f = False
            continue
        out_list.append(line)
    return "".join(out_list)


def with_findings(item_list, finding_list):
    """
    RETURN: list, 'item_list' with every line pair that carries a
            VIOLATED binding replaced by one whose constraint-binding
            cells on that side are BAD (drawn as broken, counted as a
            difference) and which carries 'broken_list' -- the findings'
            sentences, for the display's note under the line. An
            'unbound' finding is attached to the last line pair.
    """
    import dataclasses
    from ....engine.compare.core.line_pair import (E_SubjectRelationId,
                                                   E_NominalRelationId)
    from ....engine.compare.feeder.ui import LinePairInst
    at_db, unbound_list = {}, []
    for finding in finding_list:
        if finding.kind in ("violated", "misnamed", "unreadable") \
           and finding.line_n is not None:
            side = "s" if finding.side == "OUTPUT" else "n"
            at_db.setdefault((side, finding.line_n), []).append(finding)
        else:
            unbound_list.append(finding)
    if not at_db and not unbound_list: return item_list

    def broken(cell_list, bad, name_set):
        """RETURN: list, the cells, each binding of a broken variable BAD."""
        result = []
        for cell in cell_list:
            if cell.tolerance_id.name == "CONSTRAINT_BINDING" \
               and any("((%s:" % n in (getattr(cell, "subject", None)
                                       or getattr(cell, "nominal", None)
                                       or "").replace(" ", "")
                       for n in name_set):
                cell = dataclasses.replace(cell, relation_id=bad)
            result.append(cell)
        return result

    pair_i_list = [i for i, item in enumerate(item_list)
                   if isinstance(item, LinePairInst)]
    out_list = list(item_list)
    for i in pair_i_list:
        item = out_list[i]
        found_s = at_db.get(("s", item.line_n_s), []) \
                  if item.line_n_s != -1 else []
        found_n = at_db.get(("n", item.line_n_n), []) \
                  if item.line_n_n != -1 else []
        extra   = unbound_list if i == pair_i_list[-1] else []
        if not (found_s or found_n or extra): continue
        item = dataclasses.replace(
            item,
            cells_s=broken(item.cells_s,
                           E_SubjectRelationId.BAD_NOMINAL_DIFFERS,
                           {f.variable for f in found_s}),
            cells_n=broken(item.cells_n,
                           E_NominalRelationId.BAD_SUBJECT_DIFFERS,
                           {f.variable for f in found_n}))
        object.__setattr__(item, "broken_list",
                           [f.text() for f in found_s + found_n + extra])
        out_list[i] = item
    return out_list


async def _viewed(adapter, subject_name, subject_text, nominal_text):
    """RETURN: None. Where the adapter is a SCREEN (the keyed view), it
               is opened now on what was delivered; a text display has
               already written everything."""
    view = getattr(adapter, "view", None)
    if view is not None: await view(subject_name, subject_text, nominal_text)


async def reading_view(text, adapter, subject_name="reading",
                       compare_options=None, write=None):
    """
    RETURN: True,  the reading was displayed.
            False, the text's REGION FRAMING is broken and could not be
                   read; the reason is written, naming the line.

    Self-feeding makes every pair equivalent by construction, so the
    rendering shows pure interpretation: what was lexed as what, and
    which regions frame it. (The adapter should be a reading-marking
    one; this function does not police it.)

    THE ONE FAULT A CALLER MUST CATCH ('compare/api.py') IS CAUGHT
    HERE, for every road that shows a reading -- 'hwut.diff' and
    'hwut.play' alike. A text whose framing does not parse is a text
    this face cannot show, and saying so IS the answer; raised
    through, it reaches the person as a traceback, which tells them
    the framework broke when it was their text that could not be
    read. The VERDICT road states the same law in its own words
    ('consume/equivalence_check.py').
    """
    from ....engine.compare.api import Configuration, RegionSyntaxError
    if write is None: write = print
    if compare_options is None: compare_options = Configuration()
    try:
        await deliver(compare_feeder.feed(compare_options,
                                          io.StringIO(text),
                                          io.StringIO(text)),
                      adapter, subject_name)
    except RegionSyntaxError as error:
        write("REFUSED: the region framing of this text is broken --")
        write("    %s" % error)
        write("Region framing ('##! <handler>', '####') is read in every")
        write("text. A text that CONTAINS such lines as content cannot")
        write("be shown under the reading until it can be switched off.")
        return False
    await _viewed(adapter, subject_name, text, text)
    return True


def main(argv=None):
    """
    RETURN: int, the exit code -- 0 shown (equivalent or differing);
            1 a case unread; 141 the reader left early; 2 unusable
            request.

    THE PIPE IS THE DESIGN ('hwut.diff A B | head'), so a reader
    that leaves early is an ORDINARY ending, not a crash: the unix
    answer, quietly, with the shell's own SIGPIPE code.
    """
    import os
    try:
        return _main(argv)
    except BrokenPipeError:
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return E_ExitCode.SIGPIPE


def _main(argv):
    """
    RETURN: int, the exit code -- 'main' without the pipe guard.

    Two file words ask the comparison question; one file word without
    an '@hwut' block asks the reading question; anything else asks
    the STORE. The rendering goes to STDOUT -- it is the product.
    """
    if argv is None: argv = sys.argv[1:]
    try:
        wish, rest_list = parse_wish(list(argv))
    except WishError as error:
        sys.stderr.write("REFUSED: %s\n" % error)
        return E_ExitCode.REFUSED
    wish_said_f = rest_list != list(argv)

    parser = argparse.ArgumentParser(
        prog="hwut.diff",
        #  NO ABBREVIATION (E-81): '--forc' was measured to RUN as
        #  '--force'; a word not in the table is refused, and suggested.
        allow_abbrev=False,
        description="Display how two streams compare, how the store's "
                    "candidates compare to their nominals, or -- with "
                    "one file -- how compare READS a stream. Rendering "
                    "on stdout; exit 0 where shown, whatever differs.")
    parser.add_argument("word", nargs="*",
                        help="SUBJECT NOMINAL (two files, '-' for stdin "
                             "once); FILE (its reading); or a test, a "
                             "test and a choice, and any wish word")
    parser.add_argument("--reading", action="store_true",
                        help="mark by tolerance kind (the reading view) "
                             "even in a two-stream comparison")
    parser.add_argument("--plain", action="store_true",
                        help="no colors, even on a tty")
    parser.add_argument("--console", action="store_true",
                        help="the text display on stdout, not the "
                             "screen")
    parser.add_argument("-y", "--side-by-side", action="store_true",
                        help="two columns: subject LEFT, nominal RIGHT")
    parser.add_argument("--width", type=int, default=None,
                        help="the two-column rendering's width "
                             "(default: the terminal's)")
    parser.add_argument("--directory", default=None,
                        help="store form: ONE test directory (default: "
                             "the tree below the cwd)")
    parser.add_argument("--all", action="store_true",
                        help="store form: every differing case, no "
                             "checklist")
    parser.add_argument("--format", default="text",
                        choices=("text", "json"),
                        help="'json': every selected case as one "
                             "structure, no checklist (intend/55 o-2)")
    parser.add_argument("--subject", default=None,
                        help="store form, a named case: this FILE ('-' "
                             "stdin) judged as the case's output, under "
                             "its GOOD and its tolerance (E-227)")
    add_setup_arguments(parser)
    if "--yes" in rest_list:
        #  E-57: one word for 'do not ask'. Refused BY NAME so a script
        #  that still says it is told, not silently given the default.
        sys.stderr.write("REFUSED: '--yes' is gone (E-57) -- '--all' is "
                         "the one word for 'no checklist'\n")
        return E_ExitCode.REFUSED
    #  THE VOCABULARY IS THE PARSER'S (E-81): the refusal's suggestion
    #  and the completion table are read off it; 'ARG_DB' says what a
    #  value is.
    if "--help" in argv or "-h" in argv:
        from ..._core import man_page
        print(man_page(parser.prog, parser.format_help(), usage=USAGE))
        return E_ExitCode.OK
    arguments, completion_f = parse_or_refuse(
        parser, rest_list, lambda t: sys.stderr.write(t + "\n"), ARG_DB)
    if completion_f:      return E_ExitCode.OK
    if arguments is None: return E_ExitCode.REFUSED
    setup     = setup_from_arguments(arguments)
    word_list = arguments.word

    if arguments.subject is not None and not word_list \
       and not wish.glob_tuple:
        sys.stderr.write("REFUSED: '--subject' judges a file as a NAMED "
                         "case => name the test and its choice\n")
        sys.stderr.write(USAGE + "\n")
        return E_ExitCode.REFUSED

    json_f = arguments.format == "json"
    #  THE STRUCTURE NEEDS NO DISPLAY, and says nothing about one.
    #  THE DISPLAY'S NOTE WAITS for the first line the face says: where
    #  the face refuses to ask (o-7) nothing is displayed, and a note
    #  about a display would contradict the refusal.
    note_list = []
    adapter = None if json_f else display_for(arguments, note_list.append)

    def note_said():
        """RETURN: None. The display's note, once, before what follows."""
        while note_list: sys.stderr.write(note_list.pop(0) + "\n")

    if arguments.subject is None \
       and _file_form_f(word_list, wish_said_f, arguments.directory):
        note_said()
        if word_list.count("-") > 1:
            parser.error("only one of SUBJECT and NOMINAL may be '-': "
                         "stdin is one stream, not two")
        if json_f and len(word_list) == 1:
            sys.stderr.write("REFUSED: '--format json' compares two "
                             "streams, or the store's cases -- the "
                             "reading of one file is a display\n")
            return E_ExitCode.REFUSED
        if json_f and len(word_list) == 2:
            from ..machine import envelope, dumped
            case = asyncio.run(compare_structure(
                read_source(word_list[0]), read_source(word_list[1]),
                "%s %s" % (word_list[0], word_list[1]), setup))
            print(dumped(envelope("hwut.diff", {"case_list": [case]})))
            return E_ExitCode.OK
        if len(word_list) == 1:
            adapter.reading_f = True
            shown_f = asyncio.run(
                reading_view(read_source(word_list[0]), adapter,
                             subject_name=word_list[0],
                             compare_options=setup,
                             write=lambda line: sys.stderr.write(line + "\n")))
            return E_ExitCode.OK if shown_f else E_ExitCode.FAULT
        from ....engine.compare.api import RegionSyntaxError
        from ..._cases import region_fault_line
        try:
            asyncio.run(compare_view(
                read_source(word_list[0]), read_source(word_list[1]),
                adapter, subject_name=word_list[0], compare_options=setup))
        except RegionSyntaxError as error:
            #  THE FILE FORM'S TWO STREAMS: the first word is the
            #  subject, the second the nominal.
            sys.stderr.write(region_fault_line(
                "%s %s" % (word_list[0], word_list[1]), error,
                word_list[0], word_list[1]) + "\n")
            return E_ExitCode.FAULT
        #  A QUERY'S EXIT IS ITS OWN (intend/55 o-6): shown is done,
        #  whatever differs.
        return E_ExitCode.OK

    #  THE STORE FORM. The selection is the same block every
    #  store-reading face runs ('services/_cases.py'); the verdict per
    #  case is compare's, measured now.
    def err(text):
        note_said()
        sys.stderr.write(text + "\n")
    selected, code = select(wish, word_list,
                            arguments.directory or ".",
                            arguments.directory is not None, err, USAGE)
    if selected is None: return code
    if not selected.where_list:
        err("EMPTY: the wish selects no case")
        return E_ExitCode.EMPTY
    stained_list = []
    from ..._cases import named_f
    given_text = None
    if arguments.subject is not None:
        try:
            given_text = read_source(arguments.subject)
        except OSError as error:
            err("REFUSED: '--subject %s' cannot be read: %s"
                % (arguments.subject, error.strerror))
            return E_ExitCode.REFUSED
    key_list, judged_n, unread_n = keys_of(selected, err, stained_list,
                                           named_f(wish, word_list),
                                           given_text)
    #  A CASE THAT FAILS ON STDERR ALONE HAS NO DIFFERENCE TO SHOW
    #  (E-141): it is said, with the text, and the face does not
    #  answer 'nothing differs' over a case the run calls failed.
    from ..._accept_common import stain_line_list
    for label, stain, witness, shown in stained_list:
        for line in stain_line_list(label, stain, witness, shown): err(line)
    if json_f:
        #  EVERY SELECTED CASE, NO MENU (o-2, o-7): a machine asks for
        #  all of them; what stood is said by "equivalent".
        from ..machine import envelope, dumped
        case_list = [asyncio.run(compare_structure(
                         key.subject_text, key.nominal_text, key.label,
                         key.setup if not _setup_said_f(arguments)
                         else setup))
                     for key in key_list]
        print(dumped(envelope("hwut.diff", {
            "case_list": case_list, "judged_n": judged_n,
            "stained": [label for label, _, _, _ in stained_list]})))
        return E_ExitCode.FAULT if unread_n else E_ExitCode.OK
    if not key_list and unread_n:
        return E_ExitCode.FAULT
    if not key_list and stained_list:
        err("no stdout differs: %d case(s) judged; %d stained"
            % (judged_n, len(stained_list)))
        return E_ExitCode.OK                  # answered (o-6)
    if not key_list:
        err("nothing differs: %d case(s) judged, every candidate "
            "equivalent to its nominal" % judged_n)
        return E_ExitCode.OK
    #  THE SAME MENU AND THE SAME LOOP as 'hwut.merge'
    #  (E-67). Here 'handled' means VIEWED: the face that shows a case
    #  has done with it what this face does.
    from ..._streams import terminal_f, no_terminal_refusal
    if len(key_list) > 1 and not arguments.all and not terminal_f():
        del note_list[:]                          # nothing is displayed
        err(no_terminal_refusal("hwut.diff"))     # the menu would ask
        return E_ExitCode.REFUSED
    note_said()
    checklist = Checklist(key_list, err, sys.stdin.readline,
                          label_of=lambda key: key.label,
                          all_f=arguments.all)
    shown_n, differing_n = 0, 0
    while True:
        key = checklist.pick()
        if key is None: break
        shown_n += 1
        if key.equivalent_f:
            err("NOTE  %s: equivalent to its nominal -- shown, as it was "
                "named (E-227)" % key.label)
        else:
            differing_n += 1
        options = key.setup if not _setup_said_f(arguments) else setup
        #  THE STDERR STAIN IS MENTIONED (E-136): in words, and on the
        #  screen's foot where there is one.
        from ...accept import stderr_spoke_db
        from ..._accept_common import stderr_mention_of
        class _Case:
            source_file = key.test
            choice      = key.choice
        spoke_f = bool(stderr_spoke_db(selected.store_of(key.where),
                                       [_Case()]))
        mention = stderr_mention_of(key.label, spoke_f,
                                    key.stderr_ignored_f)
        if mention is not None: err(mention)
        from ..._accept_common import stain_mention_list
        for line in stain_mention_list(key.label, key.stain): err(line)
        note = getattr(adapter, "note_stderr", None)
        if note is not None: note(spoke_f, key.stderr_ignored_f)
        asyncio.run(compare_view(key.subject_text, key.nominal_text,
                                 adapter, subject_name=key.label,
                                 compare_options=options))
    if not shown_n:
        err("NOTE: nothing shown")
        return E_ExitCode.FAULT if unread_n else E_ExitCode.OK
    #  WHAT DIFFERS IS THE ANSWER (o-6); a case that could not be read
    #  is the face's own failure.
    return E_ExitCode.FAULT if unread_n else E_ExitCode.OK


def keys_of(selected, write, stained_list=None, named_f=False,
            subject_text=None):
    """
    RETURN: (list[DifferingKey], int), THIS FACE'S ENGINE FOR ITS CASES:
            'differing_keys' over the RECORDINGS as they stand -- nothing
            is run (services E-165) -- and how many were judged.

    A face that shows or merges a candidate works on the recording that
    'hwut.run' or 'hwut.play' made, so what is merged is what was seen.

    'stained_list' receives the cases that are equivalent and whose
    stderr spoke untolerated ('differing_keys'). 'named_f': equivalent
    cases are keys too (E-227); 'subject_text', where given, stands in
    for every recording ('--subject').
    """
    return differing_keys(selected, write,
                          stained_list=stained_list, named_f=named_f,
                          subject_text=subject_text)


USAGE = ("usage: hwut.diff SUBJECT NOMINAL | FILE | [<wish>] "
         "[<test> [<choice>]] [--subject FILE] [--directory D] [--all] "
         "[--console] [-y] "
         "[--width N] [--plain] [--format=text|json]")


#  What a value IS (E-81): True, a path follows; a tuple, the words.
ARG_DB = {"--directory": True, "--subject": True, "--format": True}


def display_for(arguments, err):
    """
    RETURN: DisplayAdapter, where the comparison is shown -- the keyed
            SCREEN, for looking only, where a person sits at a terminal;
            the TEXT display on stdout under '--console', or where the
            screen cannot run, which ONE note on 'err' then says
            (services E-79).
    """
    color_f = False if arguments.plain else None
    if not arguments.console:
        reason = keyed_absent_reason((sys.stdin, sys.stdout))
        if reason is None:
            return driver_for(E_DisplayTarget.KEYS, color_f=color_f,
                              view_only_f=True)
        err(fallback_note(reason))
    return TuiDisplay(out            = sys.stdout,
                      color_f        = color_f,
                      merge_f        = False,
                      reading_f      = arguments.reading,
                      side_by_side_f = arguments.side_by_side,
                      width          = arguments.width)


def _file_form_f(word_list, wish_said_f, directory):
    """
    RETURN: True,  the words name FILES to compare or to read: two
                   existing files, or one existing file without an
                   '@hwut' block; no wish word, no '--directory'.
            False, the words are the store's.
    """
    import os
    if wish_said_f or directory is not None: return False
    if len(word_list) == 2:
        return all(w == "-" or os.path.isfile(w) for w in word_list)
    if len(word_list) == 1:
        word = word_list[0]
        if word == "-": return True
        if not os.path.isfile(word): return False
        from ....engine.orchestrator.exploration.reader import read_header
        try:
            spec, _ = read_header(io.open(word, encoding="utf-8").read(),
                                  word, os.path.dirname(word))
        except (OSError, UnicodeDecodeError):
            return True
        return spec is None
    return False


def _setup_said_f(arguments):
    """RETURN: bool, True where a compare setup flag was given on the
    line -- it then overrides the choice's own setup in the store
    form."""
    return any(getattr(arguments, name, None) is not None
               for name in ("numeric", "pattern", "nothing"))


if __name__ == "__main__":
    #  A TERMINAL SIGNAL IS AN ENDING, NOT A CRASH (E-55).
    from ..._exit import guarded
    sys.exit(guarded("hwut.diff", main))
