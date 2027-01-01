#! /usr/bin/env python3
#
# @hwut {
#     title:      "The keyed merge's editing panes: GOOD typed into, the tolerance tried."
#     choices {
#         discard        { requirements: ["services.lib.keyed.pane_discard"] }
#         f6             { requirements: ["services.lib.keyed.good_edited_in_place", "services.lib.keyed.tolerance_pane"] }
#         fault          { requirements: ["services.lib.keyed.pane_fault_kept_open"] }
#         foot           { requirements: ["services.lib.keyed.foot_keys"] }
#         from-report    { requirements: ["services.lib.keyed.tolerance_pane"] }
#         good-cc        { requirements: ["services.lib.keyed.good_edited_in_place"] }
#         good-editor    { requirements: ["services.lib.keyed.good_edited_in_place"] }
#         good-type      { requirements: ["services.lib.keyed.good_edited_in_place"] }
#         good-unchanged { requirements: ["services.lib.keyed.realign_on_change_only"] }
#         good-undo      { requirements: ["services.lib.keyed.edit_undo_apart"] }
#         leave          { requirements: ["services.lib.keyed.leave_asks"] }
#         main-keys      { requirements: ["services.lib.keyed.undo_redo_reset"] }
#         pane           { requirements: ["services.lib.keyed.tolerance_pane"] }
#         try            { requirements: ["services.lib.keyed.tolerance_pane", "services.lib.keyed.pane_lower_line_stands"] }
#         view           { requirements: ["services.lib.keyed.viewing_screen"] }
#     }
#     tolerance { comment: [], analogy: [] }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE EDITING PANES (intend 21) driven by REAL KEYS: the screen runs
         on 'prompt_toolkit''s pipe input and a dummy output, so every
         byte below passes the key bindings a terminal's would -- no
         terminal needed, and nothing drawn is recorded.

    good-type       'e', the cursor down, a character replaced, <F5>: the
                    edit becomes the nominal, and a round realigns
    good-undo       the same, undone with 'c-z' before <F5>: no round
    leave           'q' and 's' ask at the foot and only 'y' lets them act;
                    'Q' and 'S' do the same unasked (r-11c)
    good-unchanged  'e' then <F5>: no round, the merge goes on
    good-editor     'e', then 'c-e': $EDITOR's exit ends the edit
    good-cc         'c-c' inside the edit means nothing; outside it cancels
    pane            <F5>: the tolerance pane as it opens -- every key, the
                    proposals below
    try             <F5>, 'c-e' uncommenting the numeric proposal: the next
                    round aligns under it (the id still differs); every
                    proposal -- both eq_pattern lines, the lower (by edit
                    operations) standing: nothing differs. The memory
                    differs from the test's own
    fault           a text the header's reader refuses keeps the pane open
                    with the fault; a readable one closes it
    from-report     <F5> while the 't' report is up opens the pane
    main-keys       'c-z'/'c-y' beside 'u'/'r' in the merge itself
    discard         <Esc> closes an editing pane as if never opened: GOOD
                    typed into, the tolerance pane changed -- no round,
                    nothing kept
    f6              <F6> is $EDITOR: on GOOD from the merge, on the pane
                    from the tolerance pane
    foot            the status bar, left-aligned, the function keys first;
                    undo and redo lit where their stack holds something,
                    grey where it does not
    view            the viewing table: neither 'e' nor <F5> acts

'comment' and 'analogy' are OFF for this page: the pane holds '##' and
'((' as data.
______________________________________________________________________________
"""
import asyncio
import sys

from prompt_toolkit.input  import create_pipe_input
from prompt_toolkit.output import DummyOutput

from hwut.services.lib.viewers.keyed.driver import KeyedDisplay
from hwut.services.lib.viewers.keyed.act import E_Act
from hwut.services.lib.accept.engine import merge_text

F5, DOWN, END, BACKSPACE = "\x1b[15~", "\x1b[B", "\x1b[F", "\x7f"
C_C, C_E, C_Y, C_Z       = "\x03", "\x05", "\x19", "\x1a"
ESC, F6                  = "\x1b", "\x1b[17~"

SUBJECT = "head\ntime: 12.51 ms  id=ab12;\nb\n<hwut-end>\n"
NOMINAL = "head\ntime: 12.00 ms  id=zz7;\nc\n<hwut-end>\n"


class Watched(KeyedDisplay):
    """The keyed driver, telling what each round aligned."""
    def __init__(self, **argument_db):
        super().__init__(**argument_db)
        self.round_n = 0
    async def resolve(self, *argument_list):
        self.round_n += 1
        print("     round %i: %i pair(s) differ, numeric ratio %s"
              % (self.round_n, self.bad_pair_n, self.numeric_ratio))
        return await super().resolve(*argument_list)
    def _close_edit(self):
        super()._close_edit()
        if self.edit_fault is not None:
            print("     pane stays open: %s" % self.edit_fault)


def editor_argv_of(pattern, replacement):
    """RETURN: list of str, an editor for '$EDITOR <file>' that replaces
    every match of the regular expression 'pattern' in the file by
    'replacement' -- this interpreter, on every system. ('sed -i' is GNU's:
    the sed of macOS and BSD takes its next word as a suffix; MEASURED
    2027-01-01, five red cases.)"""
    return [sys.executable, "-c",
            "import re, sys\n"
            "text = open(sys.argv[-1], encoding='utf-8').read()\n"
            "open(sys.argv[-1], 'w', encoding='utf-8', newline='\\n')"
            ".write(re.sub(%r, %r, text, flags=re.M))\n"
            % (pattern, replacement)]


def session(key_list, editor_argv=None):
    """RETURN: Watched, the driver after a merge of SUBJECT against
               NOMINAL driven by 'key_list' -- each sent as one chunk, as
               a terminal delivers a key; the outcome printed.

    <Esc> IS A PREFIX to a terminal: an escape byte followed at once by
    another reads as Alt and that key. A key after ESC is therefore sent
    only once the escape was taken alone ('prompt_toolkit' waits
    'ttimeoutlen', 0.5 s): the keys are fed in time, not at once."""
    with create_pipe_input() as pipe:
        display = Watched(pt_input=pipe, pt_output=DummyOutput(),
                          color_f=False, editor_argv=editor_argv)
        async def run():
            """RETURN: (str, E_Intent), the merge, its keys fed alongside."""
            async def feed():
                for key in key_list:
                    pipe.send_text(key)
                    await asyncio.sleep(1.0 if key == ESC else 0)
            task = asyncio.ensure_future(feed())
            try:
                return await merge_text(SUBJECT, NOMINAL, display, "t.sh one",
                                        None)
            finally:
                task.cancel()
        text, intent = asyncio.run(asyncio.wait_for(run(), 30))
    print("     -> %s %s" % (intent.name, None if text is None else text.split("\n")))
    print("     tolerance changed in memory: %s" % display.tolerance_changed_f())
    return display


def test_good_type():
    print("-- 'e', down, end, backspace, 'b', <F5>, 'S'")
    session(["e", DOWN, DOWN, END, BACKSPACE, "b", F5, "S"])


def test_good_undo():
    print("-- the same, 'c-z' twice before <F5>: nothing changed, no round")
    session(["e", DOWN, DOWN, END, BACKSPACE, "b", C_Z, C_Z, F5, "S"])


def test_good_unchanged():
    print("-- 'e', <F5>, 'S'")
    session(["e", F5, "S"])


def test_good_editor():
    print("-- 'e', 'c-e' under an editor replacing 'c' by 'b', 'S'")
    session(["e", C_E, "S"], editor_argv=editor_argv_of("^c$", "b"))


def test_good_cc():
    print("-- 'e', 'c-c', <F5>, 'c-c'")
    session(["e", C_C, F5, C_C])


def test_pane():
    print("-- <F5>: the pane as it opens")
    display = session([F5, "\x1b[B", F5, "S"])
    print("\n   the text it showed:")
    display.editing = None
    for line in display._tolerance_pane_text().splitlines():
        print("     | %s" % line)


def test_try():
    print("-- <F5>, 'c-e' uncommenting the numeric proposal, 'S'")
    display = session([F5, C_E, "S"], editor_argv=editor_argv_of(
                          "# numeric_ratio: ", "numeric_ratio: "))
    print("     in memory: numeric ratio %s"
          % display.tolerance_options.pattern_finder.numeric_tolerance_ratio)
    print("\n-- <F5>, 'c-e' uncommenting every proposal, 'S'")
    display = session([F5, C_E, "S"], editor_argv=editor_argv_of(
                          "# (numeric_ratio|eq_pattern): ", "\\1: "))
    print("     in memory: numeric ratio %s"
          % display.tolerance_options.pattern_finder.numeric_tolerance_ratio)


def test_fault():
    print("-- <F5>, 'c-e' writing an unknown key, 'c-e' taking it out, 'S'")
    #  ONE EDITOR FOR BOTH CALLS: the line with 'bogus' goes where it
    #  stands; where none stands, it is written under 'tolerance {'.
    editor = [sys.executable, "-c",
              "import re, sys\n"
              "text = open(sys.argv[-1], encoding='utf-8').read()\n"
              "text = re.sub(r'(?m)^.*bogus.*\\n', '', text) "
              "if 'bogus' in text else "
              "re.sub(r'(?m)^tolerance \\{', 'tolerance {\\n    bogus: 1', text)\n"
              "open(sys.argv[-1], 'w', encoding='utf-8', newline='\\n')"
              ".write(text)\n"]
    session([F5, C_E, C_E, "S"], editor_argv=editor)


def test_from_report():
    print("-- 't', <F5>: the report closes, the pane opens; <F5>, 'S'")
    display = Watched(act_script=[E_Act.REPORT, E_Act.TOLERANCE])
    display.pair_db = []
    for act in display.act_script: display._apply(act)
    print("     report up: %s, editing: %s" % (display.reporting_f, display.editing))


def test_main_keys():
    print("-- 'A' takes all; 'c-z' undoes it, 'c-y' redoes it; 'S'")
    session(["A", C_Z, C_Y, "S"])
    print("-- 'A', 'c-z', 'S'")
    session(["A", C_Z, "S"])


def test_view():
    print("-- the viewing table binds neither 'e' nor <F5>")
    from hwut.services.lib.viewers.keyed import keymap
    for key in ("e", "f5", "c-e", "c-z"):
        print("     %-4s -> %s" % (key, keymap.act_of(key, keymap.VIEW_KEYMAP)))
    display = KeyedDisplay(view_only_f=True, act_script=[])
    display._apply(E_Act.EDIT_HERE)
    display._apply(E_Act.TOLERANCE)
    print("     scripted 'e' and <F5> in a view: editing = %s" % display.editing)


def test_leave():
    print("-- 'A', 'q', 'y': asked, yes -- left, nothing written")
    session(["A", "q", "y"])
    print("-- 'A', 'q', 'j' (any key but 'y' is no), 's', 'y': saved")
    session(["A", "q", "j", "s", "y"])
    print("-- 'A', 's', 'n', 'Q': not saved, then left unasked")
    session(["A", "s", "n", "Q"])
    print("-- 'A', 'S': saved unasked")
    session(["A", "S"])
    print("-- the question at the foot")
    display = KeyedDisplay(act_script=[])
    for act in (E_Act.ASK_QUIT, E_Act.ASK_SAVE):
        display._apply(act)
        print("     %-9s %s" % (act.name, display._status()[0][1].strip()))
        display._apply(E_Act.NO)


def test_discard():
    print("-- 'e', a character typed, <Esc>, 'S': GOOD as it stood")
    session(["e", "x", ESC, "S"])
    print("-- <F5>, a character typed into the pane, <Esc>, 'S': the memory")
    print("   as it was -- the text would not even have read")
    session([F5, "x", ESC, "S"])


def test_f6():
    print("-- <F6> on GOOD: an editor replacing 'c' by 'b', 'S'")
    session([F6, "S"], editor_argv=editor_argv_of("^c$", "b"))
    print("-- <F5>, <F6> on the pane: the numeric proposal uncommented, 'S'")
    display = session([F5, F6, "S"], editor_argv=editor_argv_of(
                          "# numeric_ratio: ", "numeric_ratio: "))
    print("     in memory: numeric ratio %s"
          % display.tolerance_options.pattern_finder.numeric_tolerance_ratio)


def test_foot():
    from hwut.services.lib.viewers.keyed.state import MergeState
    def show(tag, display):
        """RETURN: None. The foot's hints, each with its state."""
        item_list = display._foot_item_list()
        print("   %-26s %s" % (tag, "  ".join(
            text + ("" if act not in (E_Act.UNDO, E_Act.REDO)
                    else "(lit)" if display._can_f(act) else "(grey)")
            for text, act in item_list)))
    display = KeyedDisplay(act_script=[])
    display.state = MergeState(subject_line_list=("a", "<hwut-end>"),
                               nominal_line_list=("b", "<hwut-end>"),
                               pairing={0: 0, 1: 1})
    show("fresh", display)
    display._apply(E_Act.TAKE_ALL);  show("after a take", display)
    display._apply(E_Act.UNDO);      show("after its undo", display)
    display._apply(E_Act.REDO);      show("after its redo", display)
    display._apply(E_Act.REPORT);    show("the report", display)
    display._apply(E_Act.REPORT)
    display.help_f = True;           show("help", display)
    display.help_f = False
    display.editing = "good";        show("editing GOOD", display)
    display.editing = "tolerance";   show("the tolerance pane", display)
    display.editing = None
    view = KeyedDisplay(view_only_f=True, act_script=[])
    show("the view", view)


CHOICE_DB = {
    "discard":        test_discard,
    "f6":             test_f6,
    "foot":           test_foot,
    "good-type":      test_good_type,
    "good-undo":      test_good_undo,
    "leave":          test_leave,
    "good-unchanged": test_good_unchanged,
    "good-editor":    test_good_editor,
    "good-cc":        test_good_cc,
    "pane":           test_pane,
    "try":            test_try,
    "fault":          test_fault,
    "from-report":    test_from_report,
    "main-keys":      test_main_keys,
    "view":           test_view,
}

choice = sys.argv[1] if len(sys.argv) > 1 else "good-type"
CHOICE_DB[choice]()
print("<hwut-end>")
