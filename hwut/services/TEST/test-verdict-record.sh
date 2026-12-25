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
#         places    { requirements: ["auxiliary.own_records_by_exact_place",
#                                 "services.run.revision_note"] }
#     }
# }
#
# ---------------------------------------------------------------------------
# WHERE A VERDICT IS KEPT, AND WHICH REVISION IT SPEAKS OF (intend/53,
# RATIONALE B-35). MEASURED before (2388850): the verdicts stood in the
# register 'GOOD/book.csv', of no revision; a report of a tree never run
# on the revision of now said '[OK]'.
#
# record    a run writes 'BOOK/hwut-verdicts.csv' -- one line per run id
#           with its verdict, the revision it was given on, the hwut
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
# places    WHAT COUNTS AS A LOCAL CHANGE (intend/76 FS-1): the files hwut
#           writes itself are no change, each by its exact place -- the
#           register, the verdict file, the roster. A source below a
#           directory named 'BOOK' is one (M-62: it was none), and so is
#           a 'BOOK/' the revision system names whole: its register was
#           never committed. NOTE names the first three changed files
#           and counts the rest.
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)
export PYTHONPATH="$ROOT"
RUN="$ROOT/hwut/bin/hwut.run --jobs=1 --deterministic --no-colour --plain"
REPORT="$ROOT/hwut/bin/hwut.report --plain"
LIST="$ROOT/hwut/bin/hwut.report.list"
ACCEPT="$ROOT/hwut/bin/hwut.accept"
PLAY="$ROOT/hwut/bin/hwut.play"
unset NO_COLOR CI COLUMNS

WORK=$(mktemp -d)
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
    sed -E -e 's/^(([^;]*;){4})[^;]*;([^;]*;[^;]*);[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9:]{8}Z;[A-Za-z0-9_-]{6}$/\1<hwut>;\3;<time>;<check>/' \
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
        cut -d';' -f4 $V | sed -n '2p' | sed 's/^/    the lines name: /'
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
del line_db[("0.0", "")]
old = line_db[("0.1", "")]
line_db[("0.1", "")] = record.line_made(here, "0.1", "", "false",
                                        old.revision, old.env,
                                        "not-equivalent", old.time)
record.write(path, line_db)
EOF
    echo "## the verdict file: 0.0 gone, 0.1 FAIL"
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
        print("%s %-8s %s" % (line.run, word, "equal to the installed"
                              if named == installed
                              else "DIFFERS from the installed"))
EOF
    ;;
commit)
    conf ""; tree; cd TEST
    $RUN > /dev/null 2>&1
    sed -i 's/"r1"/"r2"/' ../HWUT_ROOT/setup.conf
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
    sed -i 's/echo "case $1"/echo "case $1 ${WORD:-moved}"/' test-a.sh
    $RUN test-a.sh x > /dev/null 2>&1
    echo "## the plain run"
    show $V
    #  UNDER THE VARIANT THE SAME CASE PASSES.
    sed -i 's/ ${WORD:-moved}//' test-a.sh
    echo "## the run under --variant=OPT.O3"
    face $RUN test-a.sh x --variant=OPT.O3
    show $V
    echo "## the plain report: the plain run's verdict stands"
    face $REPORT
    ;;
broken)
    conf ""; tree; cd TEST
    $RUN > /dev/null 2>&1
    sed -i 's/^0\.1;;true;/0.1;;false;/' $V
    echo "## a line changed by hand"
    show $V
    face $REPORT
    echo "## the next run writes it anew"
    $RUN > /dev/null 2>&1
    show $V
    ;;
esac
echo "<hwut-end>"
