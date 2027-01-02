#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:   "Defects found by a reader: each one, on the road the reader took."
#     choices {
#         affected          { requirements: ["services.affected_runs"] }
#         "constraint-name" { requirements: ["services.spec.word_fault"] }
#         "cov-eof"         { requirements: ["services.cov.run_output"] }
#         "cov-outside"     { requirements: ["services.cov.run_output"] }
#         "jobs-help"       { }
#         "refused-remedy"  { }
#         "help-outside"    { }
#         "coverage-ground" { requirements: ["services.walk_no_entry"] }
#         "frame-side"      { requirements: ["services.diff.fault_side"] }
#         "refused-band"    { requirements: ["services.run.backup_refused"] }
#         "table-sep"       { requirements: ["services.run.table_separator"] }
#         "test-directory"  { requirements: ["services.run.test_directory_name"] }
#     }
# }
#
# ---------------------------------------------------------------------------
#
# THE DEFECT REPORT OF 2026-10-10 (measured on fc3c1b6), ONE CHOICE PER
# DEFECT, each driven the way the reader drove it: a small tree, the
# faces called by their launchers.
#
# frame-side       a broken region frame names THE SIDE AT FAULT: in the
#                  output it is 'EXECUTION ... in output', in GOOD it is
#                  'NOMINAL'. 'hwut.diff' says it in one FAULT line
#                  with file and line, exit 1 -- no traceback.
# constraint-name  a constraint over a variable named like a function
#                  of the namespace ('min > 5') is REFUSED where the
#                  header is read; it used to be filed under no
#                  variable and never checked.
#                  REFUSED BY NAME, NO FAILURE (intend/80 o-9, ruled 2026-12-27; spec/63 D-68):
#                  '[REFUSED]', the closing REFUSED block, '0 ok, 0 fail,
#                  1 refused'. MEASURED before (main 1fe08ac7): 'spec
#                  [FAIL]', "@hwut header does not parse" under HINTS,
#                  '0 ok, 1 fail'.
#                  ONE TEST RUN WITHOUT A CHOICE, UNTESTED (ruled
#                  2026-12-28, 19:26; spec/63 D-81, D-84): the fault and
#                  one NOTE after RESULTS; no '[REFUSED]', no block, the
#                  directory '[UNTESTED] 0/1' (display D-53). MEASURED before
#                  (main 0c6bb8b7): as above.
# table-sep        'sep=' of a table is the GOOD file's: an output that
#                  opens '##! table' with no 'sep', or another one, is
#                  split by the nominal's.
# test-directory   'test_directory: "checks"': the same result standing
#                  above the directory and standing in it.
# refused-band     a backup-shaped file beside the tests is IGNORED
#                  (services E-159): it stands under no band at all.
# affected         'hwut.affected' after a real 'hwut.cov.run': the runs
#                  that executed a changed line, as wishlist lines that
#                  'hwut.run --wishlist' takes; an empty directory is
#                  refused by name, never answered 'NONE'.
# coverage-ground  the output of 'hwut.cov.run' MIRRORS the tree, its
#                  'TEST' directories with it: no walk enters it --
#                  under the default name, under a name '-o' gave, and
#                  when called inside it (exploration R-85). What keeps
#                  a walk out is the EMPTY 'hwut.no-entry-here.marker';
#                  a person's own directory carrying it is passed over
#                  alike, and so are a test directory's 'TMP' and 'OUT'.
#
# THE DEFECT REPORT OF 2026-10-15 (DEFECTS-hwut-78e11f7, on b2b6726):
#
# cov-eof          D-16: the question 'gather coverage data in ...?'
#                  meets the end of input: read as no -- REFUSED, nothing
#                  written; it was an EOFError traceback. The question is
#                  put only on a terminal, so the asking function is
#                  called with stdin closed.
# cov-outside      D-21: 'hwut.cov.run --dont-ask' where no
#                  'HWUT_ROOT/setup.conf' stands: REFUSED, and NOTHING written;
#                  it left an empty 'hwut.coverage/' behind.
# jobs-help        D-22: what '--jobs' says of its absence is what the
#                  run does -- the number of CPUs; it said 'unbounded'.
# help-outside     D-11: 'hwut.help' where no 'HWUT_ROOT/setup.conf' stands -- the
#                  place right after installing: INSTALLED, the version,
#                  where a tree begins; status 0. It refused, status 2.
# refused-remedy   D-6: a refusal that names its remedy (' => ') ends on
#                  it -- no usage line beneath; a command line that cannot
#                  be read is refused with the usage, as before.
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
BIN=$(cd "$HERE/../../bin" && pwd)
export PATH="$BIN:$PATH"
unset NO_COLOR CI COLUMNS
RUN="hwut.run --jobs=1 --deterministic --no-colour --plain"

WORK=$(mktemp -d "${TMPDIR:-/tmp}/tmp.XXXXXXXXXX")
trap 'rm -rf "$WORK"' EXIT
cd "$WORK"
mkdir -p HWUT_ROOT
printf 'hwut {\n}\n' | python3 -m hwut.support.test_writing.python.fixture_root HWUT_ROOT/setup.conf

page() {            # <path> <choices block> ; body on stdin
    mkdir -p "$(dirname "$1")"
    { printf '#! /usr/bin/env python3\n#\n# @hwut {\n#     title:   "t"\n'
      printf '#     choices { %s }\n# }\n#\n' "$2"
      cat; printf 'print("<hwut-end>")\n'; } > "$1"
    chmod +x "$1"
}
#  The flow without what the machine chose: timings.
flow() { grep -v '^RESULTS:' | sed 's/, [0-9:]*$//'; }
said() { "$@" 2>&1; echo "exit $?"; }
#  STDOUT ALONE, and the exit status. Where a face writes its answer to
#  stdout and a note to stderr, the ORDER of the two in one pipe is the
#  machine's (who flushes first), not the face's: a page that shows both
#  through 'said' differs between machines.
#  SINCE intend/55 o-1 talk goes to stderr, and the face's splitter
#  flushes stdout before each talk line: '$RUN 2>&1' keeps the face's
#  own order.
said_out() { "$@" 2> /dev/null; echo "exit $?"; }

case "$1" in

frame-side)
    page a/TEST/test-t.py 'table { }' <<'EOF'
import os
print("##! %s" % os.environ.get("H", "table"))
print("a  1")
print("####")
EOF
    cd a/TEST
    hwut.play --all test-t.py table --plain > /dev/null 2>&1; hwut.accept --force test-t.py table > /dev/null 2>&1
    echo "--- the OUTPUT opens '##! tabel'; GOOD is intact"
    H=tabel $RUN 2>&1 | flow
    echo "--- hwut.diff"
    H=tabel said hwut.diff test-t.py table < /dev/null
    echo "--- GOOD opens '##! tabel'; the output is intact"
    $RUN > /dev/null 2>&1
    chmod u+w GOOD/*.txt
    sed -i.bak 's/##! table/##! tabel/' GOOD/test-t.py--table.txt && rm -f GOOD/test-t.py--table.txt.bak
    $RUN 2>&1 | flow
    echo "--- hwut.diff"
    said hwut.diff test-t.py table < /dev/null
    ;;

constraint-name)
    page a/TEST/test-c.py \
         'fn { tolerance { constraints: ["min > 5"] } }, var { tolerance { constraints: ["k > 5"] } }' <<'EOF'
import sys
print("v ((%s: 1))" % ("min" if sys.argv[1] == "fn" else "k"))
EOF
    cd a/TEST
    $RUN 2>&1 | flow
    ;;

cov-eof)
    PYTHONPATH="$BIN/../.." python3 -c '
from hwut.services.lib.cov.run import output_directory_of, _terminal_ask
print("answer: %s" % output_directory_of(None, False, _terminal_ask))
' < /dev/null 2>&1 | sed "s|in '.*/hwut.coverage'|in '<here>/hwut.coverage'|; s/ *$//"
    ls -A | grep -c '^hwut.coverage$' | sed 's/^/hwut.coverage written: /'
    ;;

cov-outside)
    OUTSIDE=$(mktemp -d "${TMPDIR:-/tmp}/tmp.XXXXXXXXXX")
    ( cd "$OUTSIDE" && said hwut.cov.run --dont-ask ) \
        | python3 -m hwut.auxiliary.shown_path '<outside>' "$OUTSIDE"
    echo "entries written: $(ls -A "$OUTSIDE" | wc -l)"
    rm -rf "$OUTSIDE"
    ;;

jobs-help)
    help=$(hwut.run --help 2>&1 | sed -n '/--jobs=/,/--strategy=/p' | tr -s ' \n' ' ')
    echo "help of '--jobs' says 'unbounded':      $(echo "$help" | grep -c unbounded)"
    echo "help of '--jobs' names the CPU count:   $(echo "$help" | grep -c 'number of CPUs')"
    ;;

help-outside)
    OUTSIDE=$(mktemp -d "${TMPDIR:-/tmp}/tmp.XXXXXXXXXX")
    #  whether libvterm stands on this machine is no word of this page
    ( cd "$OUTSIDE" && said hwut.help ) \
        | awk '/^OPTIONAL: the shared library .vterm./ { skip = 1; next } skip && /^    / { next } { skip = 0; print }' \
        | python3 -m hwut.auxiliary.shown_path '<outside>' "$OUTSIDE" \
        | sed "s/hwut [0-9][0-9a-z.]* --/hwut <version> --/"
    rm -rf "$OUTSIDE"
    ;;

refused-remedy)
    echo "--- no 'HWUT_ROOT/REQUIREMENTS/': the remedy is another command"
    said hwut.requirements.report | python3 -m hwut.auxiliary.shown_path '<tree>' "$WORK"
    page a/TEST/test-r.py 'one { }' <<'EOF2'
print("x")
EOF2
    echo "--- the same, asked of 'hwut.run -l rq/shot'"
    said hwut.run -l rq/shot | python3 -m hwut.auxiliary.shown_path '<tree>' "$WORK"
    echo "--- a misspelt option: the usage names the spelling"
    said hwut.requirements.report --test-to-featre
    ;;

table-sep)
    page a/TEST/test-s.py 'run { }' <<'EOF'
import os
print("##! table%s" % os.environ.get("SEP", " sep={;}"))
print("a;1")
print("b;2")
print("####")
EOF
    cd a/TEST
    hwut.play --all test-s.py run --plain > /dev/null 2>&1; hwut.accept --force test-s.py run > /dev/null 2>&1
    echo "--- the output opens '##! table', no 'sep'"
    SEP= $RUN 2>&1 | grep -E '^(END|SKIP)'
    echo "--- the output opens '##! table sep={,}'"
    SEP=" sep={,}" $RUN 2>&1 | grep -E '^(END|SKIP)'
    echo "--- a row differs: still a failure"
    sed -i.bak 's/b;2/b;3/' test-s.py && rm -f test-s.py.bak
    SEP= $RUN 2>&1 | grep -E '^(END|SKIP)'
    ;;

test-directory)
    mkdir -p lib
    printf 'hwut {\n    test_directory: "checks"\n}\n' > lib/hwut.conf
    page lib/alpha/checks/test-x.py 'one { }' <<'EOF'
print("hello")
EOF
    echo "--- standing in 'lib/alpha/checks'"
    ( cd lib/alpha/checks
      hwut.play --all test-x.py one --plain > /dev/null 2>&1; hwut.accept --force test-x.py one 2>&1 | grep -E 'ACCEPTED|blessed|NOTE'
      $RUN 2>&1 | grep -E '^(DIR |END|SKIP|NOTE)|no directory' )
    echo "--- standing at the root"
    $RUN 2>&1 | grep -E '^(DIR |END|SKIP|NOTE)|no directory'
    ;;

coverage-ground)
    mkdir -p HWUT_ROOT
    python3 -m hwut.support.test_writing.python.fixture_root HWUT_ROOT/setup.conf < "$BIN/../HWUT_ROOT/setup.conf"
    cp "$BIN/../HWUT_ROOT/toolbox.conf" HWUT_ROOT/
    page a/TEST/test-m.py 'one { }' <<'EOF'
print("hello")
EOF
    ( cd a/TEST; hwut.play --all test-m.py one --plain > /dev/null 2>&1; hwut.accept --force test-m.py one > /dev/null 2>&1 )
    hwut.cov.run --dont-ask --plain --jobs=1 > /dev/null 2>&1
    hwut.cov.run -o measured --dont-ask --plain --jobs=1 > /dev/null 2>&1
    echo "--- the outputs mirror the tree"
    find hwut.coverage measured -type d -name TEST | sort
    echo "--- hwut.run at the root"
    $RUN 2>&1 | grep -E '^(DIR |END|SKIP|NOTE)|no directory|TEST \\.'
    echo "--- hwut.report.list at the root"
    hwut.report.list
    echo "--- hwut.run inside the mirror"
    ( cd hwut.coverage/a/TEST; $RUN 2>&1 | grep -E '^(DIR |END|SKIP|NOTE)|no directory' )
    echo "--- nothing was made there"
    find hwut.coverage measured -name TMP -o -name OUT -o -name GOOD | sort
    echo "--- the marker that keeps a walk out: empty"
    for d in hwut.coverage measured; do
        echo "$d/hwut.no-entry-here.marker: $(wc -c < $d/hwut.no-entry-here.marker) byte(s)"
    done
    echo "--- a person's own directory, entered; then marked"
    page vendor/lib/TEST/test-v.py 'one { }' <<'EOF'
print("vendor")
EOF
    hwut.report.list
    : > vendor/hwut.no-entry-here.marker
    echo "marked:"
    hwut.report.list
    echo "--- 'TMP' and 'OUT' of a test directory: a tree left there is not entered"
    mkdir -p a/TEST/TMP/left/TEST a/TEST/OUT/left/TEST
    cp a/TEST/test-m.py a/TEST/TMP/left/TEST/
    cp a/TEST/test-m.py a/TEST/OUT/left/TEST/
    printf 'hwut {\n    target { say: "$( bash say.sh )" }\n}\n' > a/TEST/hwut.conf
    printf '#! /bin/sh\necho "said here"\n' > a/TEST/say.sh; chmod +x a/TEST/say.sh
    for d in a/TEST/TMP/left/TEST a/TEST/OUT/left/TEST; do
        cp a/TEST/hwut.conf a/TEST/say.sh $d/
    done
    echo "hwut.execute say: said $(hwut.execute say 2>&1 | grep -c 'said here') time(s)"
    ;;

refused-band)
    for d in most router; do
        page $d/TEST/test-r.py 'one { }' <<'EOF'
print("hello")
EOF
        ( cd $d/TEST; hwut.play --all test-r.py one --plain > /dev/null 2>&1; hwut.accept --force test-r.py one > /dev/null 2>&1 )
    done
    cp router/TEST/test-r.py router/TEST/test-r.py.orig
    $RUN 2>&1 | grep -E '^(DIR |START|END|DONE)'
    ;;

affected)
    cat > a_TEST_body <<'EOF'
import sys
def one():
    print("one")
def two():
    print("two")
def both():
    print("both")
both()
if sys.argv[1] == "first": one()
else:                      two()
EOF
    #  THE TREE'S OWN ROOT CONF: it names the coverage tool of python.
    mkdir -p HWUT_ROOT
    python3 -m hwut.support.test_writing.python.fixture_root HWUT_ROOT/setup.conf < "$BIN/../HWUT_ROOT/setup.conf"
    cp "$BIN/../HWUT_ROOT/toolbox.conf" HWUT_ROOT/
    page a/TEST/test-m.py 'first { }, second { }' < a_TEST_body
    rm a_TEST_body
    cd a/TEST
    hwut.play --all test-m.py first --plain > /dev/null 2>&1; hwut.accept --force test-m.py first  > /dev/null 2>&1
    hwut.play --all test-m.py second --plain > /dev/null 2>&1; hwut.accept --force test-m.py second > /dev/null 2>&1
    echo "--- hwut.cov.run"
    hwut.cov.run --dont-ask --plain --jobs=1 2>&1 | grep -E 'rec\]|^COVERAGE DATA' \
        | sed 's|: .*hwut.coverage|: <dir>/hwut.coverage|'
    #  The lines of 'one', 'two' and 'both' in the page, by content.
    line_of() { grep -n "print(\"$1\")" test-m.py | cut -d: -f1; }
    change() { printf -- '--- a/test-m.py\n+++ b/test-m.py\n@@ -%s,1 +%s,1 @@\n-x\n+y\n' "$1" "$1"; }
    echo "--- a change in 'one': the first run alone"
    change "$(line_of one)"  | said_out hwut.affected --bare
    echo "--- a change in 'both': both runs, framed"
    change "$(line_of both)" | said hwut.affected
    echo "--- a change in a line nobody executes"
    change 2 | said_out hwut.affected --bare
    echo "--- the answer is a wishlist"
    change "$(line_of two)" | hwut.affected --bare > w.txt 2> /dev/null
    $RUN --wishlist w.txt 2>&1 | grep -E '^(START|END|      :)'
    rm w.txt
    echo "--- a directory that holds no coverage: refused by name"
    mkdir empty
    change 2 | said hwut.affected --cov-dir empty
    ;;

*)
    echo "no such choice: $1" >&2
    exit 1 ;;
esac
echo "<hwut-end>"
