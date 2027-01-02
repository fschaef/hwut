#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:      "hwut.labels.add: grow a STANDING label."
#     choices {
#         doors    { requirements: ["services.lib.labels.reserved_names_refused", "services.lib.labels.stateless_wish_refused", "services.lib.labels.add_refuses_absent"] }
#         grow     { requirements: ["services.lib.labels.add_grows"] }
#         exclusive { requirements: ["services.lib.labels.add_refuses_absent", "services.lib.labels.accumulate"] }
#     }
# }
#
# ---------------------------------------------------------------------------
#
# 'hwut.labels.add <label> <wish>' -- grow a STANDING label (disc-8).
#
# grow        '+' enrolled, '=' already carrying: the report states
#             which half of the selection was news; nothing rewritten
#             where nothing was news.
# exclusive   'x/<name>' is a label as every other (intend/70): created,
#             then grown. Labels ACCUMULATE -- an application's entry and
#             a choice's own entry unite. 'meta' in the labels file is a
#             FAULT that names 'x/meta'.
# doors       refused by name: a label that does not stand (naming
#             'create'), the universe, a wish that states nothing.
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../../../.." && pwd)
export PYTHONPATH="$ROOT"
CREATE="python3 -m hwut.services.lib.labels.create"
ADD="python3 -m hwut.services.lib.labels.add"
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

the_file() {
    if [ -f HWUT_ROOT/labels.txt ]; then
        echo "THE FILE {"; sed 's/^/    /' < HWUT_ROOT/labels.txt; echo "}"
    else
        echo "THE FILE: absent -- no label exists"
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
}

# ---------------------------------------------------------------------------
case "$1" in

grow)
    fixture
    $CREATE concern --glob "tree/messaging/*/TEST/test-b.sh" > /dev/null
    echo "--- half news, half already carrying"
    face "$ADD" concern --glob "test-b.sh"
    the_file
    ;;

exclusive)
    fixture
    echo "--- it does not stand before its create"
    face "$ADD" x/board --glob "tree/storage/TEST/test-a.sh"
    $CREATE x/board --glob "tree/storage/TEST/test-a.sh" > /dev/null
    echo "--- grown; a glob that meets what it labels alone warns"
    face "$ADD" x/board --glob "tree/storage/TEST/test-b.sh"
    face "$ADD" x/board --glob "tree/storage/TEST/test-?.sh"
    echo "--- labels accumulate: the choice's own entry adds to it"
    $CREATE concern --glob "tree/storage/TEST/test-a.sh one" > /dev/null
    the_file
    echo "--- 'meta' in the file"
    sed 's#x/board#meta#' HWUT_ROOT/labels.txt > changed.txt && mv changed.txt HWUT_ROOT/labels.txt
    face "$ADD" concern --glob "tree/storage/TEST/test-b.sh" | sed "s#$WORK/##g; s#$(pwd -P)/##g"
    ;;

doors)
    fixture
    $CREATE concern --glob "test-b.sh" > /dev/null
    echo "--- a label that does not stand, 'create' named"
    face "$ADD" cocnern --glob "test-b.sh"
    echo "--- the universe"
    face "$ADD" all --glob "test-b.sh"
    echo "--- a wish that states nothing"
    face "$ADD" concern
    ;;

*)
    echo "no such choice: $1"
    exit 1 ;;
esac

#  THE STREAM COMPLETED (R-70).
echo "<hwut-end>"
