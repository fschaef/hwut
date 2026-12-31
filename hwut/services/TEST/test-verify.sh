#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:    "The verdict files against their checks: hwut.verify"
#     choices {
#         ok        { requirements: ["services.verify.checksum", "engine.bookkeeper.checksum"] }
#         changed   { requirements: ["services.verify.checksum"] }
#         crlf      { requirements: ["services.verify.checksum", "engine.bookkeeper.checksum"] }
#         moved     { requirements: ["services.verify.context", "services.verify.checksum"] }
#         revision  { requirements: ["services.verify.revision"] }
#         wishlist  { requirements: ["services.verify.checksum"] }
#         struck    { requirements: ["engine.bookkeeper.checksum"] }
#         rerun     { requirements: ["engine.bookkeeper.checksum"] }
#         former    { requirements: ["engine.bookkeeper.verdict_names_its_run"] }
#     }
# }
#
# ---------------------------------------------------------------------------
# A CHECK ENDS EVERY LINE OF THE VERDICT FILE (intend/75 R-3; before:
# one checksum per record, intend/58 C-2). The register 'BOOK/book.csv'
# carries none (o-3): it holds ids.
#
# check = six signs of the URL-safe base64 of sha256(directory relative
# to the root, newline, the line's cells before it).
#
# ok        a run writes 'BOOK/hwut-verdicts.csv'; hwut.verify: ok, exit 0
# changed   one line's verdict edited: 'changed', the count said, exit 1
# crlf      every LF turned into CR LF (a Windows checkout): still ok
# moved     the file copied into another TEST directory: changed -- the
#           check binds the directory
# revision  ONE REVISION'S FILES: '--revision=<R>' judges the files that
#           hold a line of R alone; none: exit 3
# wishlist  the directories of a wishlist's targets are verified
# struck    a root stating 'sign { }': refused at the door, the entry
#           named and the remedy (intend/58). 'hwut.run': REFUSED before
#           anything runs, exit 2 (intend/80 o-9, ruled 2026-12-27; spec/63 D-68).
#           MEASURED before (main 1fe08ac7): the ERROR line and a HINT
#           "hwut.conf does not read (E-190)", '0 ok, 0 fail', exit 1.
# rerun     A RUN OVER A CHANGED LINE (intend/58 o-4): the line of
#           choice y edited, then a run of choice x alone. An error on
#           the console; y is untested -- the file holds x's fresh line
#           alone, and verifies. The edited line is never carried into
#           the write
# former    A FILE OF THE FORM BEFORE (intend/79): its lines name a run
#           by the register's id. hwut.verify says so, exit 1; the report
#           reads every case UNTESTED and calls no line broken; the next
#           run writes the file anew, by test and choice, and it verifies
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)
export PYTHONPATH="$ROOT"
RUN="$ROOT/hwut/bin/hwut.run --jobs=1 --deterministic --no-colour --plain"
VERIFY="$ROOT/hwut/bin/hwut.verify"
REPORT="$ROOT/hwut/bin/hwut.report --plain"
ACCEPT="$ROOT/hwut/bin/hwut.accept"
PLAY="$ROOT/hwut/bin/hwut.play"
unset NO_COLOR CI COLUMNS

WORK=$(mktemp -d "${TMPDIR:-/tmp}/tmp.XXXXXXXXXX")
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
    sed -E -e 's/^(([^;]*;){5})[^;]*;([^;]*;[^;]*);[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9:]{8}Z;[A-Za-z0-9_-]{6}\r?$/\1<hwut>;\3;<time>;<check>/' \
           -e 's/generation:[0-9]+/generation:<n>/' \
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

V=BOOK/hwut-verdicts.csv

case "$1" in
ok)
    conf; tree TEST
    (cd TEST && $RUN > /dev/null 2>&1)
    show TEST/$V
    face $VERIFY
    ;;
changed)
    conf; tree TEST
    (cd TEST && $RUN > /dev/null 2>&1)
    sed -i.bak 's/^test-a\.sh;y;;true;/test-a.sh;y;;false;/' TEST/$V && rm -f TEST/$V.bak
    face $VERIFY TEST
    ;;
crlf)
    conf; tree TEST
    (cd TEST && $RUN > /dev/null 2>&1)
    sed -i.bak "s/\$/$(printf '\r')/" TEST/$V && rm -f TEST/$V.bak
    echo "## CR LF: $(grep -c $'\r$' TEST/$V) lines of the file"
    face $VERIFY
    ;;
moved)
    conf; tree TEST; tree other/TEST
    (cd TEST && $RUN > /dev/null 2>&1)
    mkdir -p other/TEST/TMP
    cp TEST/$V other/TEST/$V
    face $VERIFY
    ;;
wishlist)
    conf; tree a/TEST; tree b/TEST
    (cd a/TEST && $RUN > /dev/null 2>&1)
    (cd b/TEST && $RUN > /dev/null 2>&1)
    sed -i.bak 's/^test-a\.sh;x;;true;/test-a.sh;x;;false;/' b/TEST/$V && rm -f b/TEST/$V.bak
    printf '# the release\n./a/TEST/test-a.sh x\n' > release.txt
    echo "## --wishlist release.txt: only a/"
    face $VERIFY --wishlist release.txt
    echo "## a/ b/"
    face $VERIFY a b
    ;;
revision)
    conf; tree a/TEST; tree b/TEST
    (cd a/TEST && $RUN > /dev/null 2>&1)
    (cd b/TEST && $RUN > /dev/null 2>&1)
    #  b's LINES ARE GIVEN ON ANOTHER REVISION, r0 -- made as hwut makes
    #  them, so that they sum.
    python3 - <<'EOF'
from hwut.engine.bookkeeper import revision_record as record
path, here = "b/TEST/BOOK/hwut-verdicts.csv", "b/TEST"
line_db = {key: record.line_made(here, line.run, line.variant, line.verdict,
                                 "r0", line.env, line.report, line.time)
           for key, line in record.line_db_of(
                                record.read(path, here).line_list).items()}
record.write(path, line_db)
EOF
    echo "## every file"
    face $VERIFY
    echo "## --revision=r1"
    face $VERIFY --revision=r1
    echo "## --revision=r0"
    face $VERIFY --revision=r0
    echo "## --revision=r9"
    face $VERIFY --revision=r9
    ;;
rerun)
    conf; tree TEST
    (cd TEST && $RUN > /dev/null 2>&1)
    sed -i.bak 's/^test-a\.sh;y;;true;/test-a.sh;y;;false;/' TEST/$V && rm -f TEST/$V.bak
    (cd TEST && face $RUN test-a.sh x) | grep -E 'STATUS|stderr|RESULTS'
    show TEST/$V
    face $VERIFY
    ;;
former)
    conf; tree TEST
    printf '%s\n%s\n%s\n' \
        "run;variant;verdict;revision;hwut;env;report;time;check" \
        "0.0;;true;r1;2.0.0a3-AAAAAA;local,local;ok;2026-12-24T10:00:00Z;AAAAAA" \
        "0.1;;false;r1;2.0.0a3-AAAAAA;local,local;not-equivalent;2026-12-24T10:00:00Z;AAAAAA" \
        > TEST/$V
    echo "## a verdict file of the form before: a run by its id"
    face $VERIFY
    (cd TEST && face $REPORT) | grep -E 'STATUS|stderr|UNTESTED|RESULTS'
    echo "## the next run writes it anew"
    (cd TEST && $RUN > /dev/null 2>&1)
    show TEST/$V
    face $VERIFY
    ;;
struck)
    conf '    sign { record: "$(true)", verify: "$(true)" }'
    mkdir -p TEST
    (cd TEST && face $RUN)
    ;;
esac
echo "<hwut-end>"
