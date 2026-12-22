#! /usr/bin/env python3
#
# @hwut {
#     title:      "The requirement ids of requirement_db.csv: read, reported, renamed in the links"
#     choices {
#         db       { requirements: ["services.lib.features.db_read"] }
#         report   { requirements: ["services.lib.features.report_flat"] }
#         links    { requirements: ["services.lib.features.run_hints_registration"] }
#         label    { requirements: ["services.lib.features.label_glob"] }
#         rename   { requirements: ["services.lib.features.rename_rewrites"] }
#         sanitize { requirements: ["services.lib.features.sanitize_links"] }
#         old      { requirements: ["services.lib.features.old_spellings_refused"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: WHAT hwut DOES WITH REQUIREMENT IDS (spec/47 section 2): the file of
         ids 'HWUT_ROOT/requirement_db.csv' read, the links judged against it,
         the flat 'hwut.requirements.report', 'rq/<id|glob>', and
         'hwut.requirements.rename' -- each face called as a person calls it,
         on a scratch tree.

CHOICES: db, report, links, label, rename, sanitize, old;

db        the file read: its rows 'reqif_id ; (requirement)', a link naming a
          row by either id, '~' the requirement column alone; a row out of
          order a NOTE; every fault named with file and line -- the
          header, a row without ';' or with three cells, no ReqIF id, an
          id with '"' or a leading '~', a definition, an id twice in its
          column, one text in both columns, two ids differing by case
          only -- and then the file is not used;
          'requirements { source: "..." }' names another file; an absolute
          path is a fault of the root conf; no file: None.
          'hwut.config.show --get requirements.source' prints the file's
          absolute path; another key is refused naming the one it takes.

report    the page: per row (ReqIF id, requirement id) state and verdict, its
          runs by either id, the counts, the
          block OUTSIDE (a link to no id with the nearest ids, the new id
          of an old spelling, NONSENSE?), exit 1; ids and globs cut it,
          no OUTSIDE; an id or a glob that selects nothing refused;
          '--test-to-requirement', '--requirement-to-test'; '--format json' with
          "format"; the tree's options refused naming hwurq; no file of
          ids: one line, exit 0; a faulty file: refused.

links     'hwut.run' ends with a LINK ERROR per link to no id; with 'HWUT_ROOT/REQUIREMENTS/' standing, ONE hint
          that the file may be stale; a faulty file said once, no link
          judged; no file, nothing.

label     'rq/<id>', 'rq/<glob>' ('*' crossing '.' and ':'), 'rq/"<id>"'
          with a blank; an id that names nothing refused with the nearest
          ids, an old spelling with its new id, a glob that selects
          nothing refused; no file of ids refused naming it.

rename    'hwut.requirements.rename OLD NEW --dry-run', then done -- the
          header link, a link through '$p', the application's link in
          'hwut.conf'; '--list' with a swap in one pass; a merge keeps an
          id once; refused: an OLD twice, a NEW that is no row, a line of
          another form -- and nothing written; an OLD nobody uses a NOTE;
          a 'names' value renamed, a link through it not renamed keeps
          its id, written out.

sanitize  'hwut.sanitize.propose --relations': 'rename' for an old
          spelling, SIMILAR ids commented with a commented
          'unlink_requirement', an active 'unlink_requirement' where none is near;
          'hwut.sanitize.unlink_requirement' and 'hwut.sanitize.rename' do one
          line each, judged again. THE NEAREST ARE THE RUN'S (book D-97,
          2026-11-30): a sibling renamed far ('speed' -> 'keeps_speed')
          is named by the LINK ERROR and by the proposal alike; MEASURED
          before (5e50fac): the proposal ranked the whole id and missed
          it. A '~' on a ReqIF id: the id without it.

old       EVERY OLD SPELLING REFUSED ONCE, NAMING ITS SUCCESSOR (intend/64
          T-2, ruled 2026-12-21; services E-260): the three old faces, the
          sanitize verb, the report's two options, the key of
          'hwut.config.show --get', the header key in the block and in a
          choice, the section of the root conf and of a directory's, the
          file of ids and the file of old spellings under their old
          names, the label prefix in an expression and as a label's
          name. MEASURED before: the old words were the words; no
          refusal stood. The old words come from
          'auxiliary/requirement_spelling.py' alone: the rename script
          leaves this page's words alone only where none is written.
______________________________________________________________________________
"""
import os
import sys

import config                                                    # noqa F401
from   config import HwutRunner                                  # noqa F401,E402

import _fixture as fx                                            # noqa E402
from hwut.services.lib.features import report, rename           # noqa E402
from hwut.engine.orchestrator.exploration import feature_db      # noqa E402
from hwut.engine.orchestrator.exploration import feature_link    # noqa E402
from hwut.support.test_writing.python import fixture_root   # noqa: E402
from hwut.auxiliary.shown_path import marked_path   # noqa: E402
from hwut.services._launch import face_argv              # noqa: E402

DB_HEAD = "reqif_id ; (requirement)\n"


def db_text(entry_list):
    """RETURN: str, a 'requirement_db.csv' of the rows of 'entry_list': a pair
    (ReqIF id, requirement id) as it stands; a requirement id alone gets the
    ReqIF id 'P-<n>', counted in the sorted order of these."""
    pair_list = [each for each in entry_list if isinstance(each, tuple)]
    for n, each in enumerate(sorted(each for each in entry_list
                                    if not isinstance(each, tuple)), 1):
        pair_list.append(("P-%02d" % n, each))
    return DB_HEAD + "".join("%s ; %s\n" % each for each in sorted(pair_list))


def project(id_list=None, test_db=None, extra_db=None):
    """RETURN: str, a scratch project: 'HWUT_ROOT/requirement_db.csv' with the
    ids of 'id_list' (none where None), a shell test per entry of
    'test_db' (path -> lines of its block), the files of 'extra_db'."""
    file_db = dict(extra_db or {})
    if id_list is not None:
        file_db["HWUT_ROOT/requirement_db.csv"] = db_text(id_list)
    root = fx.tree(file_db)
    for path, body in (test_db or {}).items():
        fx.test(root, path, body)
    return root


IDS = ["play.ship", "play.ship.coast", "play.ship.damping",
       "play.ship.thrust", "play.ship.thrust:timestep", "play.sea",
       ("SR 4711", "")]
TESTS = {
    "a/TEST/test-ship.sh": ['title: "ship"',
                            'choices {',
                            '    coast  { requirements: ["play.ship.coast"] }',
                            '    thrust { requirements: ["play.ship.thrust:timestep"] }',
                            '    slip   { requirements: ["play.ship.cost"] }',
                            '    old    { requirements: ["play.ship.drag"] }',
                            '    tilde  { requirements: ["~play.ship.damping"] }',
                            '    byid   { requirements: ["P-05"] }',
                            '    mark   { requirements: ["~SR 4711"] }',
                            '    none   { }',
                            '}'],
    "b/TEST/test-sea.sh":  ['title: "sea"',
                            'requirements: ["play.sea", "SR 4711"]'],
}
OLD_TABLE = "play.ship.drag ; play.ship.damping\n"


def links_shown(root, path):
    """RETURN: None. Prints the lines of 'root/path' that hold links or
    names -- 'requirements', 'names' -- below the file's name."""
    print("    [%s]" % path)
    with open(os.path.join(root, path), encoding="utf-8") as handle:
        for line in handle.read().splitlines():
            if "requirements" in line or "names" in line:
                print("    | %s" % line)


def run_db():
    """RETURN: None. The file read."""
    fx.banner("a file, read")
    root = project(None, extra_db={"HWUT_ROOT/requirement_db.csv":
        "# the projection\n" + DB_HEAD
        + "b.two ;\nR-1 ; a.one\n\nc.three ; c.three:label\n"})
    db = feature_db.feature_db_of(root)
    print("    rows:  %s" % ", ".join(db.shown(each) for each in db.id_tuple))
    for link in ("R-1", "a.one", "~a.one", "~R-1", "b.two", "~b.two"):
        print("    link %-8s -> %s" % (link, db.row_of(link)))
    for line in db.note_tuple: print("    " + line)
    print("    path:  %s" % marked_path(fx.masked(db.path)))
    print("    glob 'a.*':  %s" % (db.glob_tuple("a.*"),))
    print("    glob '*:*':  %s" % (db.glob_tuple("*:*"),))
    print("    glob '[a]*': %s" % (db.glob_tuple("[a]*"),))

    fx.banner("faults, each with file and line")
    root = project(None, extra_db={"HWUT_ROOT/requirement_db.csv":
        "reqif_id ; feature\nno-semicolon\n ; orphan\nq\"uote ;\n+G.m ;\n"
        "x ; a\nx ; b\ny ; x\nz ; a\nCase ;\ncase ;\n~t ;\nw ; b ; c\n"})
    try:
        feature_db.feature_db_of(root)
    except feature_db.FeatureDbFault as fault:
        print("    " + fx.masked(str(fault)).replace("\n", "\n    "))

    fx.banner("'requirements { source }' names another file")
    root = project(None, extra_db={
        "HWUT_ROOT/setup.conf": fixture_root.text_of(
            'hwut {\n    requirements { source: "ids/req.csv" }\n}\n'),
        "HWUT_ROOT/ids/req.csv": db_text([("DOORS.1", ""), ("DOORS.2", "")])})
    db = feature_db.feature_db_of(root)
    print("    %s: %s" % (marked_path(fx.masked(db.path)), ", ".join(db.id_tuple)))

    from hwut.services.lib.config import show
    fx.call("hwut.config.show --get requirements.source", show,
            ["--get", "requirements.source"], root)
    fx.call("hwut.config.show --get requirements.names", show,
            ["--get", "requirements.names"], root)

    fx.banner("an absolute 'source' is a fault of the root conf")
    from hwut.engine.orchestrator.exploration import reader
    _, _, fault_list = reader.read_conf(
        'hwut {\n    requirements { source: "/etc/ids.csv" }\n}\n',
        "HWUT_ROOT/setup.conf")
    for each in fault_list: print("    %s" % each.message)

    fx.banner("no file")
    print("    %s" % feature_db.feature_db_of(project(None)))


def run_report():
    """RETURN: None. 'hwut.requirements.report'."""
    root = project(IDS, TESTS, {"HWUT_ROOT/requirement-old-to-new.csv": OLD_TABLE})
    fx.call("hwut.requirements.report", report, [], root)
    fx.call("hwut.requirements.report 'play.ship.*' play.sea", report,
            ["play.ship.*", "play.sea"], root)
    fx.call("hwut.requirements.report play.ship.cost", report,
            ["play.ship.cost"], root)
    fx.call("hwut.requirements.report play.ship.drag", report,
            ["play.ship.drag"], root)
    fx.call("hwut.requirements.report 'nowhere.*'", report, ["nowhere.*"], root)
    fx.call("hwut.requirements.report --test-to-requirement --directory=a", report,
            ["--test-to-requirement", "--directory=a"], root)
    fx.call("hwut.requirements.report --requirement-to-test 'play.ship.t*'",
            report, ["--requirement-to-test", "play.ship.t*"], root)
    json_path = os.path.join(root, "f.json")
    fx.call("hwut.requirements.report --format json --out=f.json", report,
            ["--format", "json", "--out=f.json"], root)
    with open(json_path, encoding="utf-8") as handle:
        text = handle.read()
    import re
    text = re.sub(r'"hwut": "[^"]*"', '"hwut": "<version>"', text)
    print("    " + "\n    ".join(fx.masked(text).splitlines()[:14]))
    print("    ...")
    for option in ("--html=x.html", "--code", "+G"):
        fx.call("hwut.requirements.report %s" % option, report, [option], root)
    fx.call("hwut.requirements.report (no requirement_db.csv)", report, [],
            project(None, TESTS))
    fx.call("hwut.requirements.report (a faulty one)", report, [],
            project(None, TESTS, {"HWUT_ROOT/requirement_db.csv": "id ; x\n"}))


def _run(root, directory):
    """RETURN: None. 'hwut.run' in 'directory' of 'root', the run's own
    lines dropped: what it ends with, after its RESULTS."""
    import subprocess
    done = subprocess.run(
        [sys.executable, "-m", "hwut.services.run", "--plain", "--jobs=1"],
        #  THE RUN'S TALK (LINK ERROR, NOTE) IS ON STDERR (intend/55 o-1):
        #  merged, in the face's own order.
        cwd=os.path.join(root, directory), stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, text=True,
        env=dict(os.environ, PYTHONPATH=os.path.dirname(
            config.HWUT_DIRECTORY)))
    keep = False
    for line in done.stdout.splitlines():
        if line.startswith("RESULTS"): keep = True; continue
        if keep and line.strip() and not line.startswith("|"):
            print("    " + fx.masked(line))
    print("    (end)")


def run_links():
    """RETURN: None. What 'hwut.run' ends with."""
    for label, extra_db in (
            ("no REQUIREMENTS/", {}),
            ("HWUT_ROOT/REQUIREMENTS/ stands",
             {"HWUT_ROOT/REQUIREMENTS/play/this.txt": "Play\n"})):
        fx.banner("links, %s" % label)
        extra_db = dict(extra_db,
                        **{"HWUT_ROOT/requirement-old-to-new.csv": OLD_TABLE})
        _run(project(IDS, TESTS, extra_db), "a/TEST")
    fx.banner("a faulty file, said once")
    _run(project(None, TESTS, {"HWUT_ROOT/requirement_db.csv":
                               DB_HEAD + "x ;\nx ;\n"}), "a/TEST")
    fx.banner("no file, nothing")
    _run(project(None, TESTS), "a/TEST")


def run_label():
    """RETURN: None. 'rq/<id>' and 'rq/<glob>'."""
    from hwut.engine.orchestrator.exploration.task_list import SelectionError
    from hwut.engine.orchestrator.plan.label import parse_expression
    root = project(IDS, TESTS, {"HWUT_ROOT/requirement-old-to-new.csv": OLD_TABLE})
    for name in ("rq/play.ship.coast", "rq/play.ship.*", "rq/*:*",
                 'rq/"SR 4711"', "rq/P-05", "rq/P-0*", "rq/~play.ship.d*",
                 "rq/play.ship.cost", "rq/play.ship.drag",
                 "rq/nowhere.*"):
        feature_link.forget_labels()
        try:
            found = feature_link.feature_label_case_set(root, name)
            print("    %-20s %s" % (name, ", ".join(sorted(
                "%s [%s]" % (os.path.relpath(test, root).replace(os.sep, "/"),
                              choice)
                for test, choice in found)) or "(none)"))
        except SelectionError as error:
            print("    %-20s REFUSED: %s" % (name, error))
    print("    tokens: %s" % (parse_expression('rq/"SR 4711" OR rq/a.*'),))
    for text in ('rq/"SR 4711', "rq/+G.m", "rq/"):
        try:
            parse_expression(text)
        except Exception as error:                      # noqa: BLE001
            print("    %-12s %s" % (text, error))
    feature_link.forget_labels()
    try:
        feature_link.feature_label_case_set(project(None, TESTS),
                                            "rq/play.sea")
    except SelectionError as error:
        print("    no file:  %s" % fx.masked(str(error)))


def run_rename():
    """RETURN: None. 'hwut.requirements.rename'."""
    ids = IDS + ["play.boat", "play.boat.coast", "play.ocean",
                 "play.raft.coast"]
    test_db = dict(TESTS)
    test_db["c/TEST/test-p.sh"] = ['title: "p"',
                                   'requirements: ["$p.coast", "$p.thrust", "play.sea"]']
    extra_db = {"c/TEST/hwut.conf":
                'hwut {\n    requirements { names: { p: "play.ship" } }\n'
                '    apps { "test-q.sh" { requirements: ["play.ship.coast"] } }\n}\n'}
    root = project(ids, test_db, extra_db)
    fx.call("hwut.requirements.rename play.ship.coast play.boat.coast --dry-run",
            rename, ["play.ship.coast", "play.boat.coast", "--dry-run"], root)
    fx.call("hwut.requirements.rename play.ship.coast play.boat.coast",
            rename, ["play.ship.coast", "play.boat.coast"], root)
    links_shown(root, "a/TEST/test-ship.sh")
    links_shown(root, "c/TEST/test-p.sh")
    links_shown(root, "c/TEST/hwut.conf")

    fx.banner("a list: a swap in one pass, a merge")
    fx.write(root, "swap.txt", "# a swap\nrename play.sea play.ocean\n"
             "rename play.ocean play.sea   # back\n"
             "rename play.boat.coast play.raft.coast\n"
             "rename play.ship.thrust:timestep play.raft.coast\n")
    fx.write(root, "c/TEST/test-m.sh", "#! /bin/sh\n# @hwut {\n"
             '#     requirements: ["play.boat.coast", "play.ship.thrust:timestep"]\n'
             "# }\necho x\n")
    fx.call("hwut.requirements.rename --list swap.txt", rename,
            ["--list", "swap.txt"], root)
    links_shown(root, "c/TEST/test-m.sh")
    links_shown(root, "b/TEST/test-sea.sh")

    fx.banner("refused, nothing written")
    fx.write(root, "bad.txt", "rename play.sea play.ocean\n"
             "rename play.sea play.boat\nrename play.boat no.such\n")
    fx.call("hwut.requirements.rename --list bad.txt", rename,
            ["--list", "bad.txt"], root)
    fx.write(root, "form.txt", "move play.sea play.ocean\n")
    fx.call("hwut.requirements.rename --list form.txt", rename,
            ["--list", "form.txt"], root)
    fx.call("hwut.requirements.rename play.sea", rename, ["play.sea"], root)
    links_shown(root, "b/TEST/test-sea.sh")

    fx.banner("an old id nobody uses")
    fx.call("hwut.requirements.rename P-02 play.boat", rename,
            ["P-02", "play.boat"], root)

    fx.banner("a link marked '~' keeps its mark")
    fx.call("hwut.requirements.rename play.ship.damping play.ocean", rename,
            ["play.ship.damping", "play.ocean"], root)
    links_shown(root, "a/TEST/test-ship.sh")

    fx.banner("a 'names' value renamed")
    fx.call("hwut.requirements.rename play.ship play.boat", rename,
            ["play.ship", "play.boat"], root)
    links_shown(root, "c/TEST/hwut.conf")
    links_shown(root, "c/TEST/test-p.sh")


def run_sanitize():
    """RETURN: None. The links to no id, proposed and healed."""
    import subprocess
    root = project(IDS, TESTS, {"HWUT_ROOT/requirement-old-to-new.csv": OLD_TABLE,
                                "b/TEST/test-gone.sh": ""})
    fx.test(root, "b/TEST/test-gone.sh", ['requirements: ["retired.long.ago"]'])
    env = dict(os.environ, PYTHONPATH=os.path.dirname(config.HWUT_DIRECTORY))

    def face(*argv):
        done = subprocess.run(face_argv(argv[0]) + list(argv[1:]),
                              cwd=root, capture_output=True, text=True,
                              env=env)
        print(">>> %s" % " ".join(argv))
        for line in (done.stdout + done.stderr).splitlines():
            print("    " + fx.masked(line))
        print("    exit %d" % done.returncode)

    face("hwut.sanitize.propose", "--relations", "-o", "p.txt")
    with open(os.path.join(root, "p.txt"), encoding="utf-8") as handle:
        print("    [p.txt]")
        for line in handle.read().splitlines(): print("    | %s" % line)
    face("hwut.sanitize.rename", "play.ship.drag", "play.ship.damping")
    face("hwut.sanitize.unlink_requirement", "b/TEST/test-gone.sh",
         "retired.long.ago")
    face("hwut.sanitize.unlink_requirement", "b/TEST/test-sea.sh", "play.sea")
    face("hwut.sanitize.rename", "play.ship.drag", "play.ship.damping")
    links_shown(root, "a/TEST/test-ship.sh")
    links_shown(root, "b/TEST/test-gone.sh")

    fx.banner("a sibling renamed far: the run and the proposal name the same")
    root = project(["fields.shield", "fields.shield.bend",
                    "fields.shield.reload", "fields.shield.keeps_speed"],
                   {"p/TEST/test-field.sh": ['title: "field"',
                                             'choices {',
                                             '    speed { requirements: '
                                             '["fields.shield.speed"] }',
                                             '}']})
    print("    run: %s" % fx.masked(feature_db.nearest_text(
        feature_db.feature_db_of(root), "fields.shield.speed")))
    face("hwut.sanitize.propose", "--relations", "-o", "p.txt")
    with open(os.path.join(root, "p.txt"), encoding="utf-8") as handle:
        for line in handle.read().splitlines():
            if line.startswith(("# rename", "# unlink", "rename",
                                "unlink")):
                print("    | %s" % line)


def run_old():
    """RETURN: None. Every old spelling refused, naming its successor."""
    import subprocess
    from hwut.auxiliary import requirement_spelling as spelling
    from hwut.engine.orchestrator.plan.label import (parse_expression,
                                                     reserved_reason)
    old_of = {new: old for old, new in spelling.OLD_SPELLING_DB.items()}
    key    = old_of["requirements"]
    root   = project(IDS, TESTS)
    env    = dict(os.environ, PYTHONPATH=os.path.dirname(config.HWUT_DIRECTORY))
    bin_directory = os.path.join(config.HWUT_DIRECTORY, "bin")

    def shown(argv, done):
        print(">>> %s" % " ".join(argv))
        for line in (done.stdout + done.stderr).splitlines():
            print("    " + fx.masked(line))
        print("    exit %d" % done.returncode)

    def face(*argv):
        shown(argv, subprocess.run(face_argv(argv[0]) + list(argv[1:]),
                                   cwd=root, capture_output=True,
                                   text=True, env=env))

    fx.banner("the old faces")
    for old in sorted(each for each in spelling.OLD_SPELLING_DB
                      if each.startswith("hwut.")):
        argv = ("sh", os.path.join(bin_directory, old), "--help")
        done = subprocess.run(argv, cwd=root, capture_output=True,
                              text=True, env=env)
        shown((old, "--help"), done)

    fx.banner("the old words of the faces")
    face("hwut.sanitize", spelling.OLD_UNLINK_VERB, "b/TEST/test-sea.sh",
         "play.sea")
    for option in (old_of["--test-to-requirement"],
                   old_of["--requirement-to-test"]):
        face("hwut.requirements.report", option)
    face("hwut.config.show", "--get", old_of["requirements.source"])

    fx.banner("the old key and sections")
    fx.test(root, "a/TEST/test-old.sh",
            ['title: "old"', '%s: ["play.sea"]' % key,
             'choices { c { %s: ["play.ship"] } }' % key])
    fx.write(root, "a/TEST/hwut.conf",
             "hwut { %s { names { p: \"play\" } } }\n" % key)
    fx.write(root, "HWUT_ROOT/setup.conf", fixture_root.text_of(
        "hwut {\n    %s { source: \"%s\" }\n}\n"
        % (key, feature_db.FEATURE_DB_NAME)))
    done = subprocess.run(face_argv("hwut.config.show"),
                          cwd=os.path.join(root, "a", "TEST"),
                          capture_output=True, text=True, env=env)
    for line in sorted(set((done.stdout + done.stderr).splitlines())):
        if "intend/64" in line: print("    " + fx.masked(line))

    fx.banner("the old file names")
    for old, text in ((spelling.OLD_DB_NAME, db_text(IDS)),
                      (spelling.OLD_TABLE_NAME, OLD_TABLE)):
        root = project(None if old == spelling.OLD_DB_NAME else IDS, None,
                       {"HWUT_ROOT/" + old: text})
        try:
            feature_db.feature_db_of(root)
            print("    %s: read" % old)
        except feature_db.FeatureDbFault as fault:
            print("    " + fx.masked(str(fault)))

    fx.banner("the old label prefix")
    old_prefix = spelling.OLD_LABEL_PREFIX
    for text in (old_prefix + "play.ship.*",
                 "a OR %splay.sea" % old_prefix):
        try:
            parse_expression(text)
            print("    %-20s parsed" % text)
        except Exception as error:                      # noqa: BLE001
            print("    %-20s %s" % (text, error))
    print("    %-20s %s" % (old_prefix + "x", reserved_reason(old_prefix + "x")))


if __name__ == "__main__":
    try:
        HwutRunner(
            argv       = sys.argv,
            title      = "The requirement ids of requirement_db.csv: read, "
                         "reported, renamed in the links",
            choice_map = {"db": run_db, "report": run_report,
                          "links": run_links, "label": run_label,
                          "rename": run_rename, "sanitize": run_sanitize,
                          "old": run_old},
        ).run()
    finally:
        fx.removed()
