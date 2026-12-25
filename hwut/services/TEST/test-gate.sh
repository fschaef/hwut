#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:    "hwut.gate: may the revision be released?"
#     choices {
#         go        { requirements: ["services.gate.answer"] }
#         fail      { requirements: ["services.gate.answer"] }
#         untested  { requirements: ["services.gate.answer"] }
#         named     { requirements: ["services.gate.answer"] }
#         changed   { requirements: ["services.gate.records"] }
#         register  { requirements: ["services.gate.records"] }
#         changes   { requirements: ["services.gate.changes"] }
#         json      { requirements: ["services.gate.json"] }
#         refused   { requirements: ["services.gate.answer"] }
#     }
# }
#
# ---------------------------------------------------------------------------
# THE GATE (intend/55 o-8, ruled 2026-12-15; RATIONALE E-254). MEASURED
# before: no face answered "may R be released" by its exit -- the
# report's exit is its own work (E-252), and 'hwut.verify --revision'
# judges the records alone (E-249).
#
# go        every case passed on r1, the record ok: GO, exit 0
# fail      one case's output moved, run again: NO-GO, exit 1, the case
#           named with its reason
# untested  the revision of now is r2, never run: NO-GO, exit 4
# named     the same tree, '--revision=r1': GO, exit 0
# changed   a row of the record edited: 'changed' (its checksum,
#           intend/58 C-4), its verdicts untested (o-4), an error on
#           stderr; NO-GO, exit 1 -- not refused (o-8 (a)).
#           MEASURED before (2026-12-17): the verdict read 'signature
#           broken' only where the root stated 'sign { }'
# register  a line added to the register by hand: GO -- the register holds ids,
#           not verdicts (intend/58 C-5)
# changes   'local_changes_detect' names a file: the record is
#           'r1+changes', NO-GO, exit 1
# json      the no-go of 'fail' as one document
# refused   an unknown word, a second directory, an empty '--revision=':
#           exit 2; a directory without cases: exit 3
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)
export PYTHONPATH="$ROOT"
RUN="$ROOT/hwut/bin/hwut.run --jobs=1 --deterministic --no-colour --plain"
GATE="$ROOT/hwut/bin/hwut.gate"
ACCEPT="$ROOT/hwut/bin/hwut.accept"
PLAY="$ROOT/hwut/bin/hwut.play"
unset NO_COLOR CI COLUMNS

WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
cd "$WORK"

conf() {                # <revision> [<changes>] -- the root
    mkdir -p HWUT_ROOT
    {
        echo 'hwut {'
        echo '    get_data {'
        echo "        revision:             \"\$(echo $1)\""
        echo "        local_changes_detect: \"$2\""
        echo '        local_changes_hint:   "commit it"'
        echo '    }'
        echo '    language-setup { bash { extensions: [".sh"], interpreter: "$( bash )" } }'
        echo '}'
    } > HWUT_ROOT/setup.conf
}

tree() {                # a TEST directory, two cases, accepted, run
    mkdir -p TEST
    cat > TEST/test-a.sh <<'EOF'
#! /bin/bash
# @hwut { title: "a", choices: ["x", "y"] }
echo "case $1"
echo "<hwut-end>"
EOF
    (cd TEST && for c in x y; do
                    $PLAY test-a.sh $c > /dev/null 2>&1
                    $ACCEPT test-a.sh $c > /dev/null 2>&1
                done
                $RUN > /dev/null 2>&1)
}

face() {                # <args...> -- the gate from TEST: status, stdout,
                        # stderr apart
    (cd TEST && $GATE "$@" > "$WORK/out.txt" 2> "$WORK/err.txt"
     echo "STATUS: $?")
    sed 's/^/    /' < "$WORK/out.txt" \
        | sed -E -e 's/"hwut": "[^"]*"/"hwut": "<version>"/' \
                 -e 's/sign=[0-9a-f]{16}/sign=<sum>/g' \
                 -e 's/sums to [0-9a-f]{16}/sums to <sum>/g'
    [ -s "$WORK/err.txt" ] && sed 's/^/    stderr: /' < "$WORK/err.txt" \
        | sed -E -e 's/sign=[0-9a-f]{16}/sign=<sum>/g' \
                 -e 's/sums to [0-9a-f]{16}/sums to <sum>/g'
    return 0
}

case "$1" in
go)
    conf r1; tree
    face
    ;;
fail|json)
    conf r1; tree
    sed -i 's/echo "case \$1"/echo "case $1, moved"/' TEST/test-a.sh
    (cd TEST && $RUN test-a.sh y > /dev/null 2>&1)
    if [ "$1" = fail ]; then face; else face --format json; fi
    ;;
untested|named)
    conf r1; tree
    conf r2
    if [ "$1" = untested ]; then face; else face --revision=r1; fi
    ;;
changed)
    conf r1; tree
    sed -i '2s/;true;/;false;/' TEST/BOOK/hwut-verdicts.csv
    face
    ;;
register)
    conf r1; tree
    chmod u+w TEST/BOOK/book.csv
    printf '# a line added by hand\n' >> TEST/BOOK/book.csv
    face
    ;;
changes)
    conf r1 '$(echo M TEST/test-a.sh)'; tree
    face
    ;;
refused)
    conf r1; tree
    mkdir -p TEST/void
    face --bogus
    face . ..
    face --revision=
    face void
    ;;
esac
echo "<hwut-end>"
