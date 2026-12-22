#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:    "Verdicts by revision: the record, [UNTESTED], --untested, --revision"
#     choices {
#         record    { requirements: ["engine.bookkeeper.verdicts_by_revision"] }
#         changes   { requirements: ["engine.bookkeeper.verdicts_by_revision",
#                                 "services.run.revision_note"] }
#         untested  { requirements: ["services.report.untested"] }
#         revision  { requirements: ["services.wish.revision"] }
#         select    { requirements: ["services.wish.untested"] }
#         tool      { requirements: ["engine.bookkeeper.verdicts_by_revision"] }
#     }
# }
#
# ---------------------------------------------------------------------------
# WHERE A VERDICT IS KEPT, AND WHICH REVISION IT SPEAKS OF (intend/53,
# RATIONALE B-35). MEASURED before (2388850): the verdicts stood in the
# register 'GOOD/book.csv', of no revision; a report of a tree never run
# on the revision of now said '[OK]'.
#
# record    a run writes 'BOOK/<revision>.csv' -- '# hwut=<version>', one
#           row per run id with its verdict, report and UTC time; the
#           register 'BOOK/book.csv' carries no verdict. NOTE names the
#           revision.
# changes   'local_changes_detect' names a file: the record goes to
#           'TMP/BOOK/<revision>+changes.csv'; NOTE adds the hint.
# untested  the record gone: the report says '[UNTESTED]' per case, the
#           RESULTS line counts them, exit 4 (INCOMPLETE).
# revision  '--revision=<R>' reads R's record: a revision never run is
#           all UNTESTED; a run refuses the word.
# select    '--untested' selects what has no row; beside '--fail' the two
#           are OR'ed; beside '--pass' refused.
# tool      THE RECORD NAMES THE TOOL THAT WROTE IT (2026-12-15, TRUST.md
#           section 5): its 'hwut=' equals 'adm/version.py', its 'sources='
#           the installation's digest ('hwut.about'). Said 'equal' or
#           'differs', never the values -- a value is the installation's.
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
    sed -E -e 's/;[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9:]{8}Z$/;<time>/' \
           -e 's/[0-9]+\.[0-9]+ \[sec\]/<s> [sec]/g' \
           -e 's/# hwut=[^ ]*/# hwut=<version>/' \
           -e 's/sources=[0-9a-f]{16}/sources=<digest>/' \
           -e 's/sign=[0-9a-f]{16}/sign=<sum>/' \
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

case "$1" in
record)
    conf ""; tree; cd TEST
    face $RUN
    show BOOK/book.csv
    show BOOK/r1.csv
    show TMP/BOOK/r1+changes.csv
    ;;
changes)
    conf '$(echo M TEST/test-a.sh)'; tree; cd TEST
    face $RUN
    show BOOK/r1.csv
    show TMP/BOOK/r1+changes.csv
    ;;
untested)
    conf ""; tree; cd TEST
    $RUN > /dev/null 2>&1
    rm BOOK/r1.csv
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
import re
p = "BOOK/r1.csv"
s = open(p).read()
s = re.sub(r"^0\.1;true;ok;", "0.1;false;not-equivalent;", s, flags=re.M)
s = re.sub(r"^0\.0;.*\n", "", s, flags=re.M)
#  A RECORD MADE BY HAND IS SEALED BY HAND (intend/58 C-2): else the
#  run reads it as changed, and its verdicts as untested (o-4).
from hwut.engine.bookkeeper import checksum
open(p, "w").write(checksum.sealed("..", p, s))
EOF
    echo "## the record: 0.0 gone, 0.1 FAIL"
    show BOOK/r1.csv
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
from hwut.adm import version
from hwut.auxiliary.installation import source_digest
from hwut.engine.bookkeeper.api import record_header_db_of
with open("BOOK/r1.csv") as handle:
    header_db = record_header_db_of(handle.readline())
for word, installed in (("hwut", version.string),
                        ("sources", source_digest()[1])):
    print("%-8s %s" % (word + "=", "equal to the installed"
                       if header_db.get(word) == installed
                       else "DIFFERS from the installed"))
EOF
    ;;
esac
echo "<hwut-end>"
