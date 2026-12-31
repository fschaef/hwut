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
#         flip      { requirements: ["services.gate.answer"] }
#         flip-changes { requirements: ["services.gate.answer"] }
#         moved     { requirements: ["services.gate.changes"] }
#         accepted  { requirements: ["services.gate.changes"] }
#         two-hwuts { requirements: ["services.gate.one_hwut"] }
#         build-red { requirements: ["services.run.results_count_cases"] }
#         build-red-lenient { requirements: ["services.run.results_count_cases"] }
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
# flip      GREEN AND RED ON THE SAME CLEAN REVISION IS A STAIN (the list of
#           errors, D-124; intend/76 FS-3, ruled 2026-12-25: "ohne changes
#           ist das ein problem, das ist ein 'stain'"; green then red
#           counts as red then green). 'x' is green on r1, then red on r1
#           for a reason outside the tree: the register says '2 repeat'
#           for x. Green again: the run says 'unstable', the gate NO-GO,
#           until 'hwut.run.stability' has cleared it.
#           MEASURED before (main 62441451): no stain; red, then green,
#           and the gate GO.
# flip-changes  the same under 'r1+changes': no stain ("ein R+changes ist
#           aber immer != R+changes auch wenn das gleiche dasteht").
# moved     A SOURCE CHANGED WHILE THE RUN WENT ON (D-123; intend/76 FS-2):
#           the revision system says "clean" before the run and names a
#           file after it. The lines of the run name 'r1+changes', the run
#           says so, NO-GO.
#           MEASURED before (main 62441451): 'verdicts for revision=r1', GO.
# accepted  SETTING A NOMINAL RIGHT STAINS NOTHING: red on the clean revision
#           r1, then 'hwut.accept'. The acceptance wrote a GOOD file, so
#           its green line names 'r1+changes' -- no flip on a clean
#           revision, no stain. Committed (r2) and run: GO.
#           MEASURED before (2026-12-30, 'flip' built and this not): the
#           green line of the acceptance named r1, asked before the GOOD
#           was written; the case was stained '2 repeat' and 'unstable'.
# two-hwuts THE VERDICTS OF A REVISION ARE OF ONE hwut (the list of errors,
#           D-119; intend/75 R-8): both cases green on r1, the line of 'y'
#           given by another hwut -- the gate names both and the number
#           of lines of each, NO-GO, exit 1; '--format=json' carries the
#           item. 'hwut.verify' stays 'ok': the lines are genuine.
#           MEASURED before (main 62441451): GO.
# build-red THE RUN COUNTS WHAT EVERY LATER FACE CAN NAME (the list of errors,
#           D-141): a test whose build fails. The flow shows the build and
#           the case it stopped; RESULTS counts ONE failure, the case;
#           'hwut.report.list --fail' names it, the gate counts it.
#           MEASURED before (main 62441451): 'RESULTS: 2 ok, 2 fail' --
#           the build counted beside its case --, the list one name, the
#           gate 'failed: 1'.
# build-red-lenient  A FAILED BUILD IS UNCOUNTED ONLY WHERE A CASE IS RED FOR
#           IT (ruled 2026-12-30, 23:02). Under '--lenient=build' the case of
#           the failed build is untested, not red; beside it 'y' is red
#           for a reason of its own. The build is counted: 2 fail.
#           MEASURED before (main 5fe2b6ce): '1 ok, 1 fail, 1 untested'
#           -- the count asked whether ANY case of the directory is red,
#           and the red build was lost behind an unrelated case.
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

WORK=$(mktemp -d "${TMPDIR:-/tmp}/tmp.XXXXXXXXXX")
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
    #  The source is changed, so the revision is another: green and red on
    #  ONE clean revision would be a stain ('flip'), not this page's matter.
    conf r0; tree
    sed -i.bak 's/echo "case \$1"/echo "case \$1$([ \$1 = y ] \&\& echo ", moved")"/' TEST/test-a.sh && rm -f TEST/test-a.sh.bak
    conf r1
    (cd TEST && $RUN > /dev/null 2>&1)
    if [ "$1" = fail ]; then face; else face --format json; fi
    ;;
untested|named)
    conf r1; tree
    conf r2
    if [ "$1" = untested ]; then face; else face --revision=r1; fi
    ;;
changed)
    conf r1; tree
    sed -i.bak '2s/;true;/;false;/' TEST/BOOK/hwut-verdicts.csv && rm -f TEST/BOOK/hwut-verdicts.csv.bak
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
flip|flip-changes)
    if [ "$1" = flip ]; then conf r1; else conf r1 '$(echo M lib/m.c)'; fi
    tree
    sed -i.bak 's|echo "case \$1"|echo "case $1$(cat '"$WORK"'/mood 2> /dev/null)"|' TEST/test-a.sh && rm -f TEST/test-a.sh.bak
    (cd TEST && $RUN > /dev/null 2>&1)
    echo ", red" > "$WORK/mood"
    (cd TEST && $RUN test-a.sh x 2>&1 | grep "^RESULTS" | sed 's/, [0-9.]* \[sec\].*//')
    rm "$WORK/mood"
    (cd TEST && $RUN test-a.sh x 2>&1 | grep "^RESULTS\|^NOTE.*stain\|^NOTE.*unstable" | sed 's/, [0-9.]* \[sec\].*//')
    echo "the register:"; sed 's/^/    /' TEST/BOOK/book.csv | grep -v "^    #"
    face
    (cd TEST && $RUN test-a.sh x 2>&1 | grep "^END\|^SKIP\|^RESULTS" | sed 's/, [0-9.]* \[sec\].*//; s/ *||[0-9]*$//')
    ;;
moved)
    conf r1 '$(cat '"$WORK"'/changed.txt)'; : > "$WORK/changed.txt"; tree
    sed -i.bak 's|echo "case \$1"|echo "case $1"; echo " M lib/m.c" > '"$WORK"'/changed.txt|' TEST/test-a.sh && rm -f TEST/test-a.sh.bak
    : > "$WORK/changed.txt"
    (cd TEST && $RUN 2>&1 | grep "^RESULTS\|^NOTE\|^      " | sed 's/, [0-9.]* \[sec\].*//')
    echo "the lines name:"; cut -d';' -f1,2,4,5 TEST/BOOK/hwut-verdicts.csv | sed 's/^/    /'
    face
    echo "the change taken back after the run:"
    : > "$WORK/changed.txt"
    face
    ;;
accepted)
    #  A revision system that sees the GOOD file of 'x': changed, or not.
    printf 'cmp -s TEST/GOOD/test-a.sh--x.txt "%s/committed.txt" || echo " M TEST/GOOD/test-a.sh--x.txt"\n' "$WORK" > "$WORK/detect.sh"
    conf r0 '$(sh '"$WORK"'/detect.sh)'; tree
    cp TEST/GOOD/test-a.sh--x.txt "$WORK/committed.txt"
    sed -i.bak 's/echo "case \$1"/echo "case $1, new"/' TEST/test-a.sh && rm -f TEST/test-a.sh.bak
    conf r1 '$(sh '"$WORK"'/detect.sh)'
    (cd TEST && $RUN test-a.sh x 2>&1 | grep "^RESULTS" | sed 's/, [0-9.]* \[sec\].*//')
    (cd TEST && for c in x y; do
                    $PLAY test-a.sh $c > /dev/null 2>&1
                    $ACCEPT --whole test-a.sh $c > /dev/null 2>&1
                done)
    echo "the line of x:"; grep "^test-a.sh;x" TEST/BOOK/hwut-verdicts.csv | cut -d';' -f1,2,4,5 | sed 's/^/    /'
    echo "the register:"; sed 's/^/    /' TEST/BOOK/book.csv | grep -v "^    #"
    echo "committed as r2, run:"
    cp TEST/GOOD/test-a.sh--x.txt "$WORK/committed.txt"
    conf r2 '$(sh '"$WORK"'/detect.sh)'
    (cd TEST && $RUN 2>&1 | grep "^RESULTS" | sed 's/, [0-9.]* \[sec\].*//')
    face
    ;;
two-hwuts)
    conf r1; tree
    #  What another hwut would have written: the line of 'y' with that
    #  hwut's name, its check summed as a line's is.
    (cd TEST && python3 - << 'END'
from hwut.engine.bookkeeper import revision_record as record
path    = record.path_of(".")
line_db = record.line_db_of(record.read(path, "TEST").line_list)
for key, line in list(line_db.items()):
    if line.choice != "y": continue
    cell_list = line.cell_list()
    cell_list[record.RECORD_COLUMN_TUPLE.index("hwut")] = "2.0.0a0-OTHER0"
    line_db[key] = record.CLine(*cell_list, record.check_of("TEST", cell_list))
record.write(path, line_db)
END
    )
    face | sed 's/2\.0\.0a0-OTHER0 (/<another hwut> (/; s/[0-9][0-9.a-z]*-[A-Za-z0-9_-]\{6\} (/<this hwut> (/'
    python3 -m hwut.services.verify 2>&1 | sed 's/^/    /'
    python3 -m hwut.services.gate --format=json | python3 -c '
import json, sys
for item in json.load(sys.stdin)["blocking"]: print("    json:", item["kind"])'
    ;;
build-red)
    conf r0; tree
    printf '#! /bin/bash\n# @hwut { title: "b", build { framework: "make", target: "%%.exe" } }\necho built\necho "<hwut-end>"\n' > TEST/test-b.sh
    printf 'test-b.exe: test-b.sh\n\tcp test-b.sh test-b.exe; chmod +x test-b.exe\n' > TEST/Makefile
    (cd TEST && $PLAY test-b.sh > /dev/null 2>&1; $ACCEPT test-b.sh > /dev/null 2>&1)
    #  The build is broken, so the revision is another.
    printf 'test-b.exe:\n\tfalse\n' > TEST/Makefile; rm -f TEST/test-b.exe
    conf r1
    (cd TEST && $RUN 2>&1 | grep "FAIL\]\|^RESULTS" | grep -v "^START" \
        | sed 's/, [0-9.]* \[sec\].*//; s/ *||[0-9]*$//; s/  *\([a-z-]* \[FAIL\]\)/ ... \1/')
    echo "hwut.report.list --fail:"
    (cd TEST && "$ROOT/hwut/bin/hwut.report.list" --fail 2>&1 | sed 's/^/    /')
    face
    ;;
build-red-lenient)
    conf r0; tree
    printf '#! /bin/bash\n# @hwut { title: "b", build { framework: "make", target: "%%.exe" } }\necho built\necho "<hwut-end>"\n' > TEST/test-b.sh
    printf 'test-b.exe: test-b.sh\n\tcp test-b.sh test-b.exe; chmod +x test-b.exe\n' > TEST/Makefile
    (cd TEST && $PLAY test-b.sh > /dev/null 2>&1; $ACCEPT test-b.sh > /dev/null 2>&1)
    #  The build is broken and 'y' says another thing: another revision.
    printf 'test-b.exe:\n\tfalse\n' > TEST/Makefile; rm -f TEST/test-b.exe
    sed -i.bak 's/echo "case \$1"/echo "case \$1$([ \$1 = y ] \&\& echo ", moved")"/' TEST/test-a.sh && rm -f TEST/test-a.sh.bak
    conf r1
    (cd TEST && $RUN --lenient=build 2>&1 | grep "FAIL\]\|^RESULTS" | grep -v "^START" \
        | sed 's/, [0-9.]* \[sec\].*//; s/ *||[0-9]*$//; s/  *\([a-z-]* \[FAIL\]\)/ ... \1/')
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
