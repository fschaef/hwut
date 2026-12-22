#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:    "The files of the book against their checksums: hwut.verify"
#     choices {
#         ok        { requirements: ["services.verify.checksum", "engine.bookkeeper.checksum"] }
#         changed   { requirements: ["services.verify.checksum"] }
#         crlf      { requirements: ["services.verify.checksum", "engine.bookkeeper.checksum"] }
#         copied    { requirements: ["services.verify.context"] }
#         moved     { requirements: ["services.verify.context", "services.verify.checksum"] }
#         revision  { requirements: ["services.verify.revision"] }
#         wishlist  { requirements: ["services.verify.checksum"] }
#         struck    { requirements: ["engine.bookkeeper.checksum"] }
#         rerun     { requirements: ["engine.bookkeeper.checksum"] }
#     }
# }
#
# ---------------------------------------------------------------------------
# A CHECKSUM ENDS THE FIRST LINE OF EVERY RECORD (intend/58 C-2, C-3;
# ruled 2026-12-17). MEASURED before (72e6eaf): a record carried
# 'sig=' only where the root stated 'sign { }' and a key was given; on
# every desk it was unsigned, and a row edited by hand read like any
# other. The register 'BOOK/book.csv' carries none (o-3): it holds ids.
#
# sign = sha256(path relative to the root, newline, the text without the
# 'sign=' word, CR LF read as LF), 16 hex digits.
#
# ok        a run writes 'BOOK/r1.csv' with 'sign='; hwut.verify: ok,
#           exit 0
# changed   one row's verdict edited: 'changed', exit 1
# crlf      every LF turned into CR LF (a Windows checkout): still ok
# copied    the record copied as 'BOOK/r0.csv': context differs (revision)
# moved     the record copied into another TEST directory: context
#           differs (dir); the same record with its line 1 edited to
#           the new place: changed -- the sum binds the path
# revision  ONE REVISION'S RECORDS: beside a changed record of another
#           revision, '--revision=r1' judges r1's alone: exit 0
# wishlist  the directories of a wishlist's targets are verified
# struck    a root stating 'sign { }': refused at the door, the entry
#           named and the remedy (intend/58)
# rerun     A RUN OVER A CHANGED RECORD (intend/58 o-4, ruled 2026-12-17):
#           row 0.1 edited, then a run of choice x alone. An error on the
#           console; 0.1 is untested -- the record holds x's fresh row
#           alone, with a sum that verifies. MEASURED before: 0.1 was
#           carried into the write as edited, under a fresh, valid sum
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)
export PYTHONPATH="$ROOT"
RUN="$ROOT/hwut/bin/hwut.run --jobs=1 --deterministic --no-colour --plain"
VERIFY="$ROOT/hwut/bin/hwut.verify"
ACCEPT="$ROOT/hwut/bin/hwut.accept"
PLAY="$ROOT/hwut/bin/hwut.play"
unset NO_COLOR CI COLUMNS

WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
cd "$WORK"

conf() {                # [<block>] -- the fixture root
    mkdir -p HWUT_ROOT
    {
        echo 'hwut {'
        echo '    get_data {'
        echo '        revision:             "$(echo r1)"'
        echo '        local_changes_detect: ""'
        echo '        local_changes_hint:   "commit it"'
        echo '    }'
        [ -n "$1" ] && echo "$1"
        echo '    language-setup { bash { extensions: [".sh"], interpreter: "$( bash )" } }'
        echo '}'
    } > HWUT_ROOT/setup.conf
}

tree() {                # <directory> -- a TEST directory, two cases, accepted
    mkdir -p "$1"
    cat > "$1/test-a.sh" <<'EOF'
#! /bin/bash
# @hwut { title: "a", choices: ["x", "y"] }
echo "case $1"
echo "<hwut-end>"
EOF
    (cd "$1" && for c in x y; do
                   $PLAY test-a.sh $c > /dev/null && $ACCEPT test-a.sh $c > /dev/null
               done)
}

mask() {                # what is the machine's or the installation's
    sed -E -e 's/sources=[0-9a-f]{16}/sources=<digest>/' \
           -e 's/sign=[0-9a-f]{16}/sign=<sum>/g' \
           -e 's/sums to [0-9a-f]{16}/sums to <sum>/' \
           -e 's/generation:[0-9]+/generation:<n>/' \
           -e 's/# hwut=[^ ]*/# hwut=<version>/' \
           -e 's/;[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9:]{8}Z$/;<time>/' \
           -e 's/[0-9]+\.[0-9]+ \[sec\]/<s> [sec]/g' \
           -e 's/[0-9]{2}:[0-9]{2}:[0-9]{2}/hh:mm:ss/g' \
           -e 's/\|\|[0-9]+//'
}

face() {                # <command> <args...> -- status and stdout
    local command="$1"; shift
    $command "$@" > "$WORK/out.txt" 2> "$WORK/err.txt"
    echo "STATUS: $?"
    sed 's/^/    /' < "$WORK/out.txt" | mask
    [ -s "$WORK/err.txt" ] && sed 's/^/    stderr: /' < "$WORK/err.txt" | mask
    return 0
}

show() {                # <file>
    echo "## $1"
    if [ -f "$1" ]; then sed 's/^/    | /' < "$1" | mask
    else echo "    (none)"; fi
}

case "$1" in
ok)
    conf; tree TEST
    (cd TEST && $RUN > /dev/null 2>&1)
    show TEST/BOOK/r1.csv
    face $VERIFY
    ;;
changed)
    conf; tree TEST
    (cd TEST && $RUN > /dev/null 2>&1)
    sed -i 's/^0\.1;true;ok;/0.1;false;ok;/' TEST/BOOK/r1.csv
    face $VERIFY TEST
    ;;
crlf)
    conf; tree TEST
    (cd TEST && $RUN > /dev/null 2>&1)
    sed -i 's/$/\r/' TEST/BOOK/r1.csv
    echo "## CR LF: $(grep -c $'\r$' TEST/BOOK/r1.csv) lines of the record"
    face $VERIFY
    ;;
copied)
    conf; tree TEST
    (cd TEST && $RUN > /dev/null 2>&1)
    cp TEST/BOOK/r1.csv TEST/BOOK/r0.csv
    face $VERIFY --revision=r0
    ;;
moved)
    conf; tree TEST; tree other/TEST
    (cd TEST && $RUN > /dev/null 2>&1)
    cp TEST/BOOK/r1.csv other/TEST/BOOK/r1.csv
    echo "## copied as it is"
    face $VERIFY --revision=r1
    echo "## its line 1 edited to the new place"
    sed -i '1s/ dir=TEST / dir=other\/TEST /' other/TEST/BOOK/r1.csv
    face $VERIFY --revision=r1
    ;;
wishlist)
    conf; tree a/TEST; tree b/TEST
    (cd a/TEST && $RUN > /dev/null 2>&1)
    (cd b/TEST && $RUN > /dev/null 2>&1)
    sed -i 's/^0\.0;true;ok;/0.0;false;ok;/' b/TEST/BOOK/r1.csv
    printf '# the release\n./a/TEST/test-a.sh x\n' > release.txt
    echo "## --wishlist release.txt: only a/"
    face $VERIFY --wishlist release.txt
    echo "## a/ b/"
    face $VERIFY a b
    ;;
revision)
    conf; tree TEST
    (cd TEST && $RUN > /dev/null 2>&1)
    printf '# hwut=2.0.0a1 sources=0000000000000000 revision=r0 dir=TEST\nrun;verdict;report;time\n' \
           > TEST/BOOK/r0.csv
    echo "## every file"
    face $VERIFY
    echo "## --revision=r1"
    face $VERIFY --revision=r1
    echo "## --revision=r9"
    face $VERIFY --revision=r9
    ;;
rerun)
    conf; tree TEST
    (cd TEST && $RUN > /dev/null 2>&1)
    sed -i 's/^0\.1;true;ok;/0.1;false;deviation;/' TEST/BOOK/r1.csv
    (cd TEST && face $RUN test-a.sh x) | grep -E 'STATUS|stderr|RESULTS'
    show TEST/BOOK/r1.csv
    face $VERIFY
    ;;
struck)
    conf '    sign { record: "$(true)", verify: "$(true)" }'
    mkdir -p TEST
    (cd TEST && face $RUN)
    ;;
esac
echo "<hwut-end>"
