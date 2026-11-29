#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title      = "hwut.report.list -l: the runs a label expression names."
#     choices {
#         doors    { features = ["services.lib.labels.query_unknown_label_refused", "services.lib.labels.unreadable_command_refused"] }
#         silence  { features = ["services.lib.labels.query_expression"] }
#         wishlist { features = ["services.lib.labels.query_wishlist"] }
#         gone     { features = ["services.lib.labels.query_gone"] }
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
# silence     naming 'meta' lifts the silence; 'all' is the universe;
#             the grammar composes ('AND', 'NOT', ',').
# doors       refused by name: a label that does not stand, an
#             expression that cannot be read.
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

case "$1" in
    --hwut-info)
        echo "hwut.report.list -l: the runs a label expression names.;"
        echo "CHOICES: wishlist, silence, doors, gone;"
        exit 0 ;;
esac

WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
cd "$WORK"

mkdir -p HWUT_ROOT
printf 'hwut {\n}\n' > HWUT_ROOT/setup.conf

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
        printf 'hwut {\n    on_entry = "true"\n    on_exit  = "true"\n}\n' \
            > "tree/$where/TEST/hwut.conf"
        printf '#!/bin/bash\n# @hwut { title = "A"  choices = ["one", "two"] }\necho "line $1"\necho "<hwut-end>"\n' \
            > "tree/$where/TEST/test-a.sh"
        printf '#!/bin/bash\n# @hwut { title = "B" }\necho "b"\necho "<hwut-end>"\n' \
            > "tree/$where/TEST/test-b.sh"
        chmod +x "tree/$where/TEST/"*.sh
    done
    $CREATE concern --glob "test-b.sh"                   > /dev/null
    $ADD    meta    --glob "tree/messaging/*/TEST/test-a.sh one" \
                                                         > /dev/null
}

# ---------------------------------------------------------------------------
case "$1" in

wishlist)
    fixture
    echo "--- sorted, ready to be read back"
    face "$LIST" -l concern
    echo "--- and it PIPES BACK: the round trip closes"
    $LIST -l "concern OR meta" > list.txt
    face "$CREATE" mixed --wishlist list.txt
    ;;

silence)
    fixture
    echo "--- naming 'meta' lifts the silence"
    face "$LIST" -l meta
    echo "--- 'all' is the universe"
    face "$LIST" -l all
    echo "--- the grammar composes"
    face "$LIST" -l "all AND NOT (concern, meta)"
    ;;

doors)
    fixture
    echo "--- a label that does not stand"
    face "$LIST" -l "concren AND meta"
    echo "--- an expression that cannot be read"
    face "$LIST" -l "concern AND"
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
