#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:      "hwut.report.list -l: the runs a label expression names."
#     choices {
#         doors    { requirements: ["services.lib.labels.query_unknown_label_refused", "services.lib.labels.unreadable_command_refused"] }
#         silence  { requirements: ["services.lib.labels.query_expression", "services.wish.label_silence"] }
#         wishlist { requirements: ["services.lib.labels.query_wishlist"] }
#         gone     { requirements: ["services.lib.labels.query_gone"] }
#     }
# }
#
# ---------------------------------------------------------------------------
#
# 'hwut.report.list -l <expr>' -- the runs an expression names. It was
# 'hwut.labels.query' until 2026-11-28 (intend/46 S-ar): the two printed
# the same runs; one way stays.
#
# wishlist    the runs, one per line, sorted -- and it PIPES BACK into
#             '--wishlist', so the round trip closes.
# silence     WHAT AN EXCLUSIVE LABEL NAMES RUNS ONLY WHERE IT IS NAMED
#             (intend/70): 'x/board' stands on one case, 'x/board' and
#             'x/release' on another. Naming another label, 'all' or 'NOT
#             x/board' lifts nothing; of two, each must be named; a
#             derived label names itself alone. MEASURED before (main
#             c6ba62bb): any label lifted the silence of 'meta', 'all' held
#             what it labelled.
# doors       refused by name: a label that does not stand, an
#             expression that cannot be read, 'meta', another prefix.
# gone        'hwut.labels.query' refuses and names the one way.
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../../../.." && pwd)
export PYTHONPATH="$ROOT"
CREATE="python3 -m hwut.services.lib.labels.create"
ADD="python3 -m hwut.services.lib.labels.add"
LIST="python3 -m hwut.services.lib.report.list"
GONE="python3 -m hwut.services.lib.labels.query"
unset NO_COLOR CI COLUMNS

WORK=$(mktemp -d "${TMPDIR:-/tmp}/tmp.XXXXXXXXXX")
trap 'rm -rf "$WORK"' EXIT
cd "$WORK"

mkdir -p HWUT_ROOT
printf 'hwut {\n}\n' | python3 -m hwut.support.test_writing.python.fixture_root HWUT_ROOT/setup.conf

face() {
    local cmd="$1"; shift
    $cmd "$@" > out.txt 2> err.txt
    echo "STATUS: $?"
    echo "STDOUT {"; sed 's/^/    /' < out.txt; echo "}"
    if [ -s err.txt ]; then
        echo "STDERR {"; sed 's/^/    /' < err.txt; echo "}"
    fi
}

fixture() {
    for where in messaging/queue messaging/net storage; do
        mkdir -p "tree/$where/TEST/GOOD"
        printf 'hwut {\n    on_entry: "$(true)"\n    on_exit:  "$(true)"\n}\n' \
            > "tree/$where/TEST/hwut.conf"
        printf '#!/bin/bash\n# @hwut { title: "A", choices: ["one", "two"] }\necho "line $1"\necho "<hwut-end>"\n' \
            > "tree/$where/TEST/test-a.sh"
        printf '#!/bin/bash\n# @hwut { title: "B" }\necho "b"\necho "<hwut-end>"\n' \
            > "tree/$where/TEST/test-b.sh"
        chmod +x "tree/$where/TEST/"*.sh
    done
    $CREATE concern --glob "test-b.sh"                   > /dev/null
    $CREATE x/board --glob "tree/messaging/*/TEST/test-a.sh one" \
                                                         > /dev/null
}

# ---------------------------------------------------------------------------
case "$1" in

wishlist)
    fixture
    echo "--- sorted, ready to be read back"
    face "$LIST" -l concern
    echo "--- and it PIPES BACK: the round trip closes"
    $LIST -l "concern OR x/board" > list.txt
    face "$CREATE" mixed --wishlist list.txt
    ;;

silence)
    fixture
    $CREATE x/release --glob "tree/messaging/net/TEST/test-a.sh one" \
                                                         > /dev/null
    $CREATE fast    --glob "tree/messaging/*/TEST/test-a.sh" \
                    --glob "tree/messaging/queue/TEST/test-a.sh one" \
                                                         > /dev/null
    printf '\n[derived]\nhardware = x/board AND fast\n' >> HWUT_ROOT/labels.txt
    asked() { echo "--- $1"; $LIST ${1:+-l "$1"} 2>&1 | sed 's/^/    /'; }
    grep "^\./\|^:" HWUT_ROOT/labels.txt | sed 's/^/    /'
    echo "--- no label asked"
    $LIST | sed 's/^/    /'
    asked "x/board"
    asked "x/release"
    asked "x/board OR x/release"
    asked "x/board AND x/release"
    asked "fast"
    asked "fast OR x/board"
    asked "hardware"
    asked "hardware AND (x/board, x/release)"
    asked "all AND NOT concern"
    asked "NOT x/board"
    ;;

doors)
    fixture
    echo "--- a label that does not stand"
    face "$LIST" -l "concren AND x/board"
    echo "--- an expression that cannot be read"
    face "$LIST" -l "concern AND"
    echo "--- the label 'meta', gone (intend/70): the remedy names the new one"
    face "$LIST" -l meta
    echo "--- no other label holds a '/'"
    face "$LIST" -l y/board
    ;;

gone)
    echo "--- 'hwut.labels.query' names the one way"
    face "$GONE" concern
    face "$GONE"
    ;;

*)
    echo "no such choice: $1"
    exit 1 ;;
esac

#  THE STREAM COMPLETED (R-70).
echo "<hwut-end>"
