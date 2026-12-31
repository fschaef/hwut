#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:    "Verdicts by revision: the verdict file, [UNTESTED], --untested, --revision"
#     choices {
#         record    { requirements: ["engine.bookkeeper.verdicts_by_revision"] }
#         changes   { requirements: ["engine.bookkeeper.verdicts_by_revision",
#                                 "services.run.revision_note"] }
#         untested  { requirements: ["services.report.untested"] }
#         revision  { requirements: ["services.wish.revision"] }
#         select    { requirements: ["services.wish.untested"] }
#         tool      { requirements: ["engine.bookkeeper.verdicts_by_revision"] }
#         commit    { requirements: ["engine.bookkeeper.verdicts_by_revision"] }
#         variant   { requirements: ["engine.bookkeeper.verdict_names_variant"] }
#         broken    { requirements: ["engine.bookkeeper.checksum"] }
#         moved     { requirements: ["engine.bookkeeper.checksum"] }
#         places    { requirements: ["auxiliary.own_records_by_exact_place",
#                                 "services.run.revision_note"] }
#         doubled   { requirements: ["engine.bookkeeper.verdict_names_its_run",
#                                 "engine.bookkeeper.register_id_twice_said"] }
#         renamed   { requirements: ["engine.bookkeeper.verdict_names_its_run"] }
#         files     { requirements: ["engine.bookkeeper.verdicts_by_revision"] }
#         unresolved { requirements: ["engine.bookkeeper.protected_base"] }
#     }
# }
#
# ---------------------------------------------------------------------------
# WHERE A VERDICT IS KEPT, AND WHICH REVISION IT SPEAKS OF (intend/53,
# RATIONALE B-35). MEASURED before (2388850): the verdicts stood in the
# register 'GOOD/book.csv', of no revision; a report of a tree never run
# on the revision of now said '[OK]'.
#
# record    a run writes 'BOOK/hwut-verdicts.csv' -- one line per test
#           and choice, by their names, with its verdict, the revision it was given on, the hwut
#           that gave it, where it ran, its report, UTC time and check;
#           the register 'BOOK/book.csv' carries no verdict. NOTE names
#           the revision.
# changes   'local_changes_detect' names a file: the lines name
#           '<revision>+changes'; NOTE adds the hint.
# untested  the file gone: the report says '[UNTESTED]' per case, the
#           RESULTS line counts them, exit 4 (INCOMPLETE).
# revision  '--revision=<R>' reads the lines that name R: a revision
#           never run is all UNTESTED; a run refuses the word.
# select    '--untested' selects what has no line; beside '--fail' the
#           two are OR'ed; beside '--pass' refused.
# tool      EVERY LINE NAMES THE TOOL THAT GAVE IT (intend/75 R-8): the
#           version of 'adm/version.py' and six signs of the
#           installation's digest ('hwut.about'). Said 'equal' or
#           'differs', never the values -- a value is the installation's.
# commit    THE RUN SETS THE REVISION (intend/75 R-6): the tree moves
#           from r1 to r2; the lines still name r1, every case is
#           UNTESTED; a run of one case gives it a line of r2, the other
#           keeps its line of r1.
# variant   A RUN UNDER A VARIANT HAS ITS OWN LINE (D-112): the plain
#           run fails, the run under '--variant' passes; both lines
#           stand, and the plain report still says FAIL.
# broken    a line changed by hand does not sum: said once on stderr,
#           its case is UNTESTED; the next run writes the line anew.
# moved     A TEST DIRECTORY MOVED WITH ITS VERDICT FILE (the list of errors,
#           D-122): the check covers the directory, so NO line sums any
#           more. Untested is right; nobody changed a line. A NOTE says
#           what is likely -- moved or copied --, the report says
#           untested, the next run writes the file anew.
#           MEASURED before (main 62441451): 'ERROR: ...: 2 line(s) do not
#           sum to their check', the word for a line somebody changed.
# places    WHAT COUNTS AS A LOCAL CHANGE (intend/76 FS-1): the files hwut
#           writes itself are no change, each by its exact place -- the
#           register, the verdict file, the roster. A source below a
#           directory named 'BOOK' is one (M-62: it was none), and so is
#           a 'BOOK/' the revision system names whole: its register was
#           never committed. NOTE names the first three changed files
#           and counts the rest.
# doubled   A REGISTER IN WHICH AN ID STANDS TWICE IS REFUSED (the list of
#           errors, D-130; ruled 2026-12-26, 12:18, on "we should not work
#           on trash. if a register is broken, we should refuse!": (a), an
#           id that stands twice is broken). Two branches each issued id 0
#           to their own test; the merge of the rows is clean. Run, report
#           and gate each end with the id and its bearers, exit 2; the
#           file stands as it stood; hwut repairs nothing. Set right by a
#           person -- the rows of one test out --, the next run registers
#           what is missing.
#           MEASURED before (main 62441451): two ERROR lines, the run went
#           on, exit 0, and WROTE THE REGISTER ANEW with a choice of one
#           test under the name of the other ('test-a.sh;k;;0;0'); the
#           next run: 'no-choice [FAIL]'. (Before 2cdd8654 the two tests
#           shared one verdict line as well: D-125.)
# renamed   THE LINES FOLLOW A RENAME (intend/79): 'hwut.rename' of a test,
#           then of a choice -- every line of the old name stands under
#           the new one, also the line of another variant; verdict,
#           revision and time as they were, the check summed anew. The
#           report still reads [OK], and the file verifies.
# files     AN EXTRA FILE OF A TEST IS NO ROW OF THE REGISTER (bookkeeper
#           B-43). MEASURED before (17bab70e): a run wrote ';x//result.json'
#           into the tracked 'BOOK/book.csv', and every census changed
#           eight registers. Now the register holds its choices alone; the
#           file's verdict stands in the verdict file, and report and gate
#           read it there -- green, and red. With the verdict file gone the
#           file is not listed: nothing says it was ever compared.
# unresolved  A REGISTER THAT IS NONE IS REFUSED (bookkeeper B-44). A merge
#           that nobody resolved left the revision system's lines in
#           'BOOK/book.csv' around the head line -- where they stand when
#           both sides wrote the register: 'generation' differs. Run,
#           report, gate and remove each end with the file and the line,
#           exit 2; the file stands as it stood. MEASURED before
#           (fdb1f5f8): each of them went on, 'hwut.gate' said GO, and
#           'hwut.remove' wrote the register anew over the marks. A row of
#           a register written before B-43 (';x//r.json') is still read.
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)
export PYTHONPATH="$ROOT"
RUN="$ROOT/hwut/bin/hwut.run --jobs=1 --deterministic --no-colour --plain"
REPORT="$ROOT/hwut/bin/hwut.report --plain"
LIST="$ROOT/hwut/bin/hwut.report.list"
ACCEPT="$ROOT/hwut/bin/hwut.accept"
PLAY="$ROOT/hwut/bin/hwut.play"
GATE="$ROOT/hwut/bin/hwut.gate"
VERIFY="$ROOT/hwut/bin/hwut.verify"
RENAME="$ROOT/hwut/bin/hwut.rename"
unset NO_COLOR CI COLUMNS

WORK=$(mktemp -d "${TMPDIR:-/tmp}/tmp.XXXXXXXXXX")
trap 'rm -rf "$WORK"' EXIT
cd "$WORK"

conf() {                # <detect> -- the fixture root, 'get_data' stated
    mkdir -p HWUT_ROOT
    printf 'hwut {\n    get_data {\n        revision:             "r1"\n        local_changes_detect: "%s"\n        local_changes_hint:   "commit it"\n    }\n    language-setup { bash { extensions: [".sh"], interpreter: "$( bash )" } }\n}\n' \
           "$1" > HWUT_ROOT/setup.conf
}

tree() {                # a TEST directory, two cases, both accepted
    mkdir -p TEST
    cat > TEST/test-a.sh <<'EOF'
#! /bin/bash
# @hwut { title: "a", choices: ["x", "y"] }
echo "case $1"
echo "<hwut-end>"
EOF
    (cd TEST && for c in x y; do
                    $PLAY test-a.sh $c > /dev/null && $ACCEPT test-a.sh $c > /dev/null
                done)
}

mask() {                # the record's time and the run's seconds are the
                        # machine's; the version is the installation's
    sed -E -e 's/^(([^;]*;){5})[^;]*;([^;]*;[^;]*);[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9:]{8}Z;[A-Za-z0-9_-]{6}$/\1<hwut>;\3;<time>;<check>/' \
           -e 's/[0-9]+\.[0-9]+ \[sec\]/<s> [sec]/g' \
           -e 's/\|\|[0-9]+//' \
           -e 's/[0-9]{4}y[0-9]{2}m[0-9]{2}d [0-9]{2}h[0-9]{2}/<date>/' \
           -e 's/[0-9]{2}:[0-9]{2}:[0-9]{2}/hh:mm:ss/g'
}

face() {                # <command> <args...> -- status and stdout
    local command="$1"; shift
    $command "$@" > "$WORK/out.txt" 2> "$WORK/err.txt"
    echo "STATUS: $?"
    sed 's/^/    /' < "$WORK/out.txt" | mask
    [ -s "$WORK/err.txt" ] && sed 's/^/    stderr: /' < "$WORK/err.txt"
    return 0
}

show() {                # <file>
    echo "## $1"
    if [ -f "$1" ]; then sed 's/^/    | /' < "$1" | mask
    else echo "    (none)"; fi
}

V=BOOK/hwut-verdicts.csv

case "$1" in
record)
    conf ""; tree; cd TEST
    face $RUN
    show BOOK/book.csv
    show $V
    ls BOOK
    ;;
changes)
    conf '$(echo M TEST/test-a.sh)'; tree; cd TEST
    face $RUN
    show $V
    ;;
places)
    place() {           # <what the revision system says, '\n' between lines>
        n=$((${n:-0} + 1)); mkdir "$WORK/p$n"; cd "$WORK/p$n"
        echo "-- the revision system says: $(echo "$1" | sed 's/\\\\n/ | /g')"
        conf "\$(printf '$1')"; tree; cd TEST
        $RUN 2>&1 > /dev/null | sed 's/^/    /'
        cut -d';' -f5 $V | sed -n '2p' | sed 's/^/    the lines name: /'
    }
    place '?? TEST/BOOK/hwut-verdicts.csv\\n M TEST/BOOK/book.csv\\n M HWUT_ROOT/directories.txt'
    place '?? lib/BOOK/m.py'
    place '?? TEST/BOOK/'
    place ' M TEST/BOOK/book.csv\\n M src/a.c\\n?? src/b.c\\n M src/c.c\\n M src/d.c\\n?? src/e.c'
    ;;
untested)
    conf ""; tree; cd TEST
    $RUN > /dev/null 2>&1
    rm $V
    face $REPORT
    ;;
revision)
    conf ""; tree; cd TEST
    $RUN > /dev/null 2>&1
    echo "## --revision=r1"
    face $REPORT --revision=r1
    echo "## --revision=r0"
    face $REPORT --revision=r0
    echo "## hwut.run --revision=r1"
    face $RUN --revision=r1
    ;;
select)
    conf ""; tree; cd TEST
    $RUN > /dev/null 2>&1
    python3 - <<'EOF'
#  A LINE MADE BY HAND IS SUMMED BY HAND: else the run reads it as no
#  verdict, and its case as untested.
from hwut.engine.bookkeeper import revision_record as record
path, here = "BOOK/hwut-verdicts.csv", "TEST"
line_db = record.line_db_of(record.read(path, here).line_list)
del line_db[(("test-a.sh", "x"), "")]
old = line_db[(("test-a.sh", "y"), "")]
line_db[(("test-a.sh", "y"), "")] = record.line_made(
                                        here, ("test-a.sh", "y"), "", "false",
                                        old.revision, old.env,
                                        "not-equivalent", old.time)
record.write(path, line_db)
EOF
    echo "## the verdict file: x gone, y FAIL"
    show $V
    echo "## --untested"
    face $LIST --untested
    echo "## --fail"
    face $LIST --fail
    echo "## --fail --untested"
    face $LIST --fail --untested
    echo "## --pass --untested"
    face $LIST --pass --untested
    ;;
tool)
    conf ""; tree; cd TEST
    $RUN > /dev/null 2>&1
    python3 - <<'EOF'
import base64
from hwut.adm import version
from hwut.auxiliary.installation import source_digest
from hwut.engine.bookkeeper import revision_record as record
signs = base64.urlsafe_b64encode(bytes.fromhex(source_digest()[1])).decode()[:6]
for line in record.read("BOOK/hwut-verdicts.csv", "TEST").line_list:
    #  THE SIGNS ARE THE LAST SIX; '-' may stand among them.
    named_version, named_signs = line.hwut[:-7], line.hwut[-6:]
    for word, named, installed in (("version", named_version, version.string),
                                   ("sources", named_signs, signs)):
        print("%s %s %-8s %s" % (line.test, line.choice, word,
                                 "equal to the installed"
                                 if named == installed
                                 else "DIFFERS from the installed"))
EOF
    ;;
commit)
    conf ""; tree; cd TEST
    $RUN > /dev/null 2>&1
    sed -i.bak 's/"r1"/"r2"/' ../HWUT_ROOT/setup.conf && rm -f ../HWUT_ROOT/setup.conf.bak
    echo "## the tree is on r2 now; the file names r1"
    show $V
    face $REPORT
    echo "## one case run on r2"
    $RUN test-a.sh x > /dev/null 2>&1
    show $V
    face $REPORT
    ;;
variant)
    conf ""
    printf 'variants [ @OPT [ O0, O3 ] ]\n' >> HWUT_ROOT/setup.conf
    tree; cd TEST
    #  THE PLAIN RUN FAILS: the program says another word than its GOOD.
    sed -i.bak 's/echo "case $1"/echo "case $1 ${WORD:-moved}"/' test-a.sh && rm -f test-a.sh.bak
    $RUN test-a.sh x > /dev/null 2>&1
    echo "## the plain run"
    show $V
    #  UNDER THE VARIANT THE SAME CASE PASSES.
    sed -i.bak 's/ ${WORD:-moved}//' test-a.sh && rm -f test-a.sh.bak
    echo "## the run under --variant=OPT.O3"
    face $RUN test-a.sh x --variant=OPT.O3
    show $V
    echo "## the plain report: the plain run's verdict stands"
    face $REPORT
    ;;
unresolved)
    conf ""; tree; cd TEST
    $RUN > /dev/null 2>&1
    cp BOOK/book.csv "$WORK/register"
    chmod u+w BOOK/book.csv
    echo "## the marks above the head"
    { echo "<<<<<<< HEAD"; head -1 "$WORK/register"
      echo "======="; head -1 "$WORK/register"; echo ">>>>>>> other"
      tail -n +2 "$WORK/register"; } > BOOK/book.csv
    cp BOOK/book.csv "$WORK/marked"
    for word in "$RUN" "$REPORT" "$GATE" "$ROOT/hwut/bin/hwut.remove test-a.sh x --dont-ask"; do
        echo "## ${word##*/bin/}" | sed "s|$ROOT|<root>|g"
        face $word
    done
    echo "## the file: $(cmp -s BOOK/book.csv "$WORK/marked" && echo as it stood || echo CHANGED)"
    echo "## both sides kept, the marks taken out: a second head line"
    { head -1 "$WORK/register"; cat "$WORK/register"; } > BOOK/book.csv
    face $REPORT
    echo "## a row of before B-43"
    { cat "$WORK/register"; echo ";x//r.json"; } > BOOK/book.csv
    face $REPORT | grep -E "STATUS|RESULTS|REFUSED"
    ;;
files)
    conf ""; mkdir TEST
    cat > TEST/test-w.sh <<'EOF'
#! /bin/bash
# @hwut { title: "w", choices: ["x"], output: ["stdout", "result.json"] }
printf '%s' "{\"n\": 1}" > result.json
echo "ok"
echo "<hwut-end>"
EOF
    cd TEST
    $PLAY test-w.sh x > /dev/null && $ACCEPT test-w.sh x > /dev/null
    $RUN > /dev/null 2>&1
    show BOOK/book.csv
    show $V
    face $REPORT
    echo "## the file's content moves"
    sed -i.bak 's/: 1}/: 2}/' test-w.sh && rm -f test-w.sh.bak
    $RUN > /dev/null 2>&1
    show BOOK/book.csv
    show $V
    echo "## hwut.gate"
    (cd .. && face $GATE)
    echo "## the case fails too: two lines block, ONE case failed (E-268)"
    sed -i.bak 's/echo "ok"/echo "no"/' test-w.sh && rm -f test-w.sh.bak
    $RUN > /dev/null 2>&1
    (cd .. && face $GATE)
    echo "## hwut.sanitize.propose: the file's row is no orphaned choice"
    $ROOT/hwut/bin/hwut.sanitize.propose 2>&1 | grep -c "result.json"
    echo "## the verdict file gone"
    rm $V
    face $REPORT
    ;;
doubled)
    conf ""; mkdir TEST; cd TEST
    printf '#! /bin/bash\n# @hwut { title: "a", choices: ["p", "q"] }\necho "a $1"\necho "<hwut-end>"\n' > test-a.sh
    printf '#! /bin/bash\n# @hwut { title: "z", choices: ["k"] }\necho "z $1"\necho "<hwut-end>"\n' > test-z.sh
    for word in "test-a.sh p" "test-a.sh q" "test-z.sh k"; do
        $PLAY $word > /dev/null && $ACCEPT $word > /dev/null
    done
    #  WHAT A MERGE LEAVES: each branch issued id 0 to its own test. git
    #  merges the rows by itself; the conflict stands in the head line
    #  alone, and whoever resolves it has a register that reads.
    chmod u+w BOOK/book.csv
    sed -i.bak -e 's/^test-z\.sh;k;;1;0$/test-z.sh;k;;0;0/' BOOK/book.csv && rm -f BOOK/book.csv.bak
    cp BOOK/book.csv "$WORK/doubled"
    show BOOK/book.csv
    for word in "$RUN" "$REPORT" "$GATE"; do
        echo "## ${word##*/bin/}" | sed "s|$ROOT|<root>|g"
        face $word
    done
    echo "## the file: $(cmp -s BOOK/book.csv "$WORK/doubled" && echo as it stood || echo CHANGED)"
    echo "## set right by a person: the rows of one of the two tests out; the next run registers it"
    sed -i.bak -e '/^test-z\.sh;/d' BOOK/book.csv && rm -f BOOK/book.csv.bak
    face $RUN | grep -E "STATUS|RESULTS|REGISTERED|REFUSED"
    show BOOK/book.csv
    ;;
renamed)
    conf ""
    printf 'variants [ @OPT [ O0, O3 ] ]\n' >> HWUT_ROOT/setup.conf
    tree; cd TEST
    $RUN > /dev/null 2>&1
    $RUN test-a.sh x --variant=OPT.O3 > /dev/null 2>&1
    #  THE TIME A LINE NAMES IS KEPT: shown as 'kept' where the line of
    #  the new name bears the time of the old one's.
    times() { cut -d';' -f1,2,3,9 $V | tail -n +2 | sort > "$WORK/$1"; }
    times before
    show $V
    echo "## hwut.rename test-a.sh -to test-b.sh"
    mv test-a.sh test-b.sh
    $RENAME test-a.sh -to test-b.sh --dont-ask > /dev/null 2>&1
    show $V
    echo "## hwut.rename test-b.sh y -to z"
    sed -i.bak 's/"x", "y"/"x", "z"/' test-b.sh && rm -f test-b.sh.bak
    $RENAME test-b.sh y -to z --dont-ask > /dev/null 2>&1
    show $V
    times after
    echo "## the times: $(sed -e 's/^test-a/test-b/' -e 's/;y;/;z;/' "$WORK/before" \
                         | diff -q - "$WORK/after" > /dev/null && echo kept || echo CHANGED)"
    face $REPORT
    (cd .. && face $VERIFY)
    ;;
moved)
    conf ""; tree; (cd TEST && $RUN > /dev/null 2>&1)
    mkdir d && mv TEST d/TEST
    printf './d/TEST\n' > HWUT_ROOT/directories.txt
    cd d/TEST
    face $REPORT | grep -E "STATUS|RESULTS|stderr|UNTESTED|\[OK\]"
    echo "## the next run writes it anew"
    face $RUN | grep -E "STATUS|RESULTS|stderr: (ERROR|NOTE:.*check|   )"
    ;;
broken)
    conf ""; tree; cd TEST
    $RUN > /dev/null 2>&1
    sed -i.bak 's/^test-a\.sh;y;;true;/test-a.sh;y;;false;/' $V && rm -f $V.bak
    echo "## a line changed by hand"
    show $V
    face $REPORT
    echo "## the next run writes it anew"
    $RUN > /dev/null 2>&1
    show $V
    ;;
esac
echo "<hwut-end>"
