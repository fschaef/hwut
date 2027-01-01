#! /usr/bin/env python3
#
# @hwut {
#     title:   "A run that ran elsewhere, shown and booked here from its whole report"
#     choices {
#         same    { requirements: ["services.run.playback"] }
#         runners { requirements: ["services.run.playback"] }
#         moved   { requirements: ["services.run.playback_where_the_tree_moved"] }
#         changed { requirements: ["services.run.playback_where_the_tree_moved"] }
#         cut     { requirements: ["services.run.playback"] }
#         refused { requirements: ["services.run.playback_refused"] }
#         outside { requirements: ["services.run.playback_refused"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'services/lib/run/playback.py' (spec/88 4.3 to 4.7).

THE PROJECT   'red_project' of 'spread.py': two directories, two red cases. It
              stands twice: THERE it runs, 'hwut.run --whole-report'; HERE
              the report is played back. The tools of its cases are THERE
              alone: what ran here would be 'not to be had'.

CHOICES: same, runners, moved, changed, cut, refused, outside;

same      What is shown here equals what the run showed, but for the times.
          The book equals the book there, but for the times. 'OUT/' holds
          what the red cases printed, by the name that 'hwut.diff' reads, and
          'hwut.diff' reads it. What a run before had left of a case in
          'OUT/' is gone. Played again: the same book.
          A case that the register here does not know yet is entered; the
          run there said so, and it is said once.
runners   The run there was cut among two runners: the book here names them.
moved     The tree here is on another revision than the run. The lines of the
          book name that of the run. 'OUT/' is as it was; the output
          stands in a directory of its own, which is named. One case was
          judged on the files of now: its line stays. One is no longer here.
changed   The same where files differ from the revision of the run.
cut       The report ends without 'plan.done': what ended is booked, exit 4.
refused   Nothing booked, nothing shown, exit 4, the reason: no file, no
          report, another revision, another hwut, another compare, another
          form of a record, a line that is none of a report, a record that
          does not read.
outside   A name that leads out of the project, by '..', from the root, or by
          a link: as 'refused', and no file is made there.
______________________________________________________________________________
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time

import config                                                     # noqa F401

from hwut.auxiliary.remove_tree    import remove_tree
from hwut.engine.bookkeeper        import revision_record
from hwut.engine.display.console   import CRenderingWish, console_view
from hwut.engine.platforms.identity import identity
from hwut.services.lib.face        import FaceError
from hwut.services.lib.run         import playback
from hwut.services.plan            import main as plan_main
from hwut.services.run             import main as run_main
from hwut.services._launch         import face_argv, face_env

from spread import agent, red_project, run, said, tool_directory, written

SETUP = "HWUT_ROOT/setup.conf"
HWUT  = identity()               # of now: no GOOD file holds it


def there_and_here():
    """RETURN: (str, str), the roots of two projects that are alike."""
    there = red_project()
    here  = there + "_here"
    shutil.copytree(there, here)
    return there, here


def play(there, here, commit="fixture", quiet_f=False, name="whole.report"):
    """RETURN: (list of str, CPlayed or None), what the playback of the whole
    report of 'there' showed in 'here', and what it came to; None, where it
    was refused, which is printed. 'quiet_f': the lines are not printed."""
    line_list = []
    before    = os.getcwd()
    os.chdir(here)
    try:
        flow = console_view(CRenderingWish(), line_list.append,
                            line_list.append, {}, False, root=here,
                            started_at=time.monotonic())
        found = playback.played(os.path.join(there, name), here, commit, flow)
    except FaceError as error:
        print("    shown: %i line(s); exit %i; %s"
              % (len(line_list), error.code,
                 error.said.replace(there, "<there>")
                           .replace(os.path.basename(there), "<there>")
                           .replace(HWUT["version"], "<version>")
                           .replace(HWUT["compare"][:12], "<compare>")))
        return line_list, None
    finally:
        os.chdir(before)
    if not quiet_f:
        for line in line_list: print("    | %s" % timeless(line))
    print("    exit %i" % found.code)
    for line in found.note_tuple:
        print("    %s" % (line if found.out_directory is None else
                          line.replace(found.out_directory, "<directory>")))
    return line_list, found


def timeless(text):
    """RETURN: str, 'text' without a time, a duration and a job."""
    return re.sub(r"\d+[.:][\d.:]+|\|\|\d+|^TIME.*", "#", text).rstrip()


def book_of(root):
    """RETURN: list of str, sorted: the lines of the books of 'root', each
    with its directory, without its time and its check."""
    found = []
    for directory, _, name_list in os.walk(root):
        if revision_record.VERDICT_FILE_NAME not in name_list: continue
        place = os.path.dirname(directory)
        for line in revision_record.read(
                        os.path.join(directory,
                                     revision_record.VERDICT_FILE_NAME),
                        revision_record.dir_name_of(place, root)).line_list:
            found.append("%-10s %s" % (os.path.relpath(place, root),
                                       " ".join(cell or "-" for cell in (
                                           line.test, line.choice,
                                           line.verdict, line.revision,
                                           line.env, line.report))))
    return sorted(found)


def book_shown(root):
    """RETURN: None. The lines of the books of 'root' are printed."""
    for line in book_of(root): print("    %s" % line)
    if not book_of(root): print("    the book is empty")


def out_shown(root):
    """RETURN: None. Every file of an 'OUT/' below 'root' is printed."""
    for directory, dir_list, name_list in os.walk(root):
        dir_list.sort()
        if "OUT" not in directory.split(os.sep): continue
        for name in sorted(name_list):
            path = os.path.join(directory, name)
            with open(path) as handle:
                print("    %s: %s" % (os.path.relpath(path, root),
                                      json.dumps(handle.read())))


def told(root, *word_tuple):
    """RETURN: list of str, what 'hwut.run' with 'word_tuple' writes in
    'root', the tools of the project on its PATH."""
    line_list    = []
    before, path = os.getcwd(), os.environ["PATH"]
    os.environ["PATH"] = tool_directory(root, ("far", "deep")) + os.pathsep \
                         + path
    os.chdir(root)
    try:
        run_main([*word_tuple, "--plain", "--jobs=1", "--strategy=linear"],
                 write=line_list.append, write_error=line_list.append)
    finally:
        os.chdir(before)
        os.environ["PATH"] = path
    return line_list


def test_same():
    """RETURN: None. See the head of this file."""
    there, here = there_and_here()
    os.makedirs(os.path.join(here, "two/TEST/OUT"))
    written(here, "two/TEST/OUT/test-c.sh--p.txt", "of a run before\n")
    written(here, "two/TEST/OUT/test-e.sh.txt", "of a run before\n")
    ran   = [timeless(line) for line
             in told(there, "--whole-report=whole.report")]
    shown, found = play(there, here)
    shown = [timeless(line) for line in [*shown, *found.note_tuple]]
    print("what is said here is what the run said: %s, %i lines"
          % (shown == ran, len(ran)))
    print("the book here:")
    book_shown(here)
    print("it is the book there: %s" % (book_of(here) == book_of(there)))
    print("OUT here:")
    out_shown(here)
    done = subprocess.run(face_argv("hwut.diff") + ["--plain", "test-b.sh"],
                          cwd=os.path.join(here, "one/TEST"), text=True,
                          capture_output=True, env=face_env(), timeout=600)
    print("hwut.diff reads it: %s" % ("another" in done.stdout))
    print("played again:")
    before = book_of(here)
    play(there, here, quiet_f=True)
    print("the book is as it was: %s" % (book_of(here) == before))
    remove_tree(there)
    remove_tree(here)


def test_runners():
    """RETURN: None. See the head of this file."""
    there, here = there_and_here()
    said(there, plan_main, "--runners=ci:2", "--json=plan.json")
    for host in ("ci-1", "ci-2"):
        agent(there, host, "--plan=plan.json", "--reports=reports",
              "--jobs=1")
    run(there, "--plan=plan.json", "--reports=reports",
        "--whole-report=whole.report")
    play(there, here, quiet_f=True)
    book_shown(here)
    print("it is the book there: %s" % (book_of(here) == book_of(there)))
    out_shown(here)
    remove_tree(there)
    remove_tree(here)


def moved(**word_db):
    """RETURN: None. A run that is played back where the 'get_data' of the
    tree says 'word_db' (the word there -> the word here): one case was judged
    here in the meantime, and the file of another is gone."""
    there, here = there_and_here()
    told(there, "--whole-report=whole.report")
    with open(os.path.join(here, SETUP)) as handle: text = handle.read()
    for before, now in word_db.values():
        assert before in text
        text = text.replace(before, now, 1)
    written(here, SETUP, text)
    told(here, "test-d.sh")
    os.remove(os.path.join(here, "two/TEST/test-c.sh"))
    os.makedirs(os.path.join(here, "one/TEST/OUT"), exist_ok=True)
    written(here, "one/TEST/OUT/test-b.sh.txt", "newer\n")
    _, found = play(there, here, quiet_f=True)
    book_shown(here)
    print("OUT here:")
    out_shown(here)
    print("in the directory:")
    out_shown(found.out_directory)
    remove_tree(found.out_directory)
    remove_tree(there)
    remove_tree(here)


def test_moved():
    """RETURN: None. See the head of this file."""
    moved(revision=('"fixture"', '"later"'))


def test_changed():
    """RETURN: None. See the head of this file."""
    moved(changes=('local_changes_detect: ""',
                   'local_changes_detect: " M src/a.c"'))


def report_changed(there, name, change):
    """RETURN: None. The whole report of 'there' stands as 'name', its lines
    (list of dict) what 'change' answers for them."""
    with open(os.path.join(there, "whole.report")) as handle:
        message_list = [json.loads(line) for line in handle]
    written(there, name, "".join(json.dumps(message) + "\n"
                                 for message in change(message_list)))


def test_cut():
    """RETURN: None. See the head of this file."""
    there, here = there_and_here()
    told(there, "--whole-report=whole.report")

    def cut(message_list):
        """RETURN: list, the lines up to the end of 'test-b.sh', and the
        beginning of the next case."""
        end = next(index for index, message in enumerate(message_list)
                   if message["kind"] == "platform.record"
                   and message["test"] == "test-b.sh")
        return message_list[:end + 2]
    report_changed(there, "cut.report", cut)
    play(there, here, name="cut.report")
    book_shown(here)
    remove_tree(there)
    remove_tree(here)


def test_refused():
    """RETURN: None. See the head of this file."""
    there, here = there_and_here()
    told(there, "--whole-report=whole.report")

    def head(**key_db):
        """RETURN: callable, that says 'key_db' in the head of a report."""
        return lambda message_list: [dict(message_list[0], **key_db)] \
                                    + message_list[1:]

    def record(**key_db):
        """RETURN: callable, that says 'key_db' in every record."""
        return lambda message_list: [
            dict(message, **key_db) if message["kind"] == "platform.record"
            else message for message in message_list]
    written(there, "none.report", "my own words\n")
    print("no file:")
    play(there, here, name="absent.report")
    print("no report:")
    play(there, here, name="none.report")
    print("the run was of another revision:")
    play(there, here, commit="0a1b2c3")
    for title, change in (
            ("files differed there",   head(revision="fixture+changes")),
            ("another hwut",           head(version="1.0")),
            ("another compare",        head(compare="0" * 64)),
            ("another form",           head(record=1)),
            ("a line that is none",    lambda message_list: message_list[:3]
                                       + [{"kind": "exec", "what": "rm"}]
                                       + message_list[3:]),
            ("a verdict of no bool",   record(subjects={"stdout": "true"})),
            ("an event of no object",  lambda message_list: [
                dict(message, event="x") if message["kind"] == "run.event"
                else message for message in message_list])):
        report_changed(there, "other.report", change)
        print("%s:" % title)
        play(there, here, name="other.report")
    book_shown(here)
    remove_tree(there)
    remove_tree(here)


def test_outside():
    """RETURN: None. See the head of this file."""
    there, here = there_and_here()
    told(there, "--whole-report=whole.report")
    beside = here + "_beside"
    os.makedirs(os.path.join(beside, "TEST", "OUT"))
    os.symlink(beside, os.path.join(here, "link"))

    def output(**key_db):
        """RETURN: callable, that says 'key_db' in every output."""
        return lambda message_list: [
            dict(message, **key_db) if message["kind"] == "case.output"
            else message for message in message_list]

    def record(**key_db):
        """RETURN: callable, that says 'key_db' in every record."""
        return lambda message_list: [
            dict(message, **key_db) if message["kind"] == "platform.record"
            else message for message in message_list]
    name = os.path.basename(beside)
    for title, change in (
            ("a directory above",     output(directory="../%s/TEST" % name)),
            ("a directory from the root", output(directory="/tmp/TEST")),
            ("a directory by a link", output(directory="link/TEST")),
            ("a test",                output(test="../../x.sh")),
            ("a choice",              output(choice="/../../../x")),
            ("a file",                output(subject="/../../../x")),
            ("a record's directory",  record(directory="../%s/TEST" % name)),
            ("a null byte",           output(subject="x\0"))):
        report_changed(there, "other.report", change)
        print("%s:" % title)
        play(there, here, name="other.report")
    book_shown(here)
    print("beside the project: %s"
          % [name for _, _, name_list in os.walk(beside)
             for name in name_list])
    os.remove(os.path.join(here, "link"))
    for root in (beside, there, here): remove_tree(root)


{"same": test_same, "runners": test_runners, "moved": test_moved,
 "changed": test_changed, "cut": test_cut, "refused": test_refused,
 "outside": test_outside}[sys.argv[1]]()
print("<hwut-end>")
