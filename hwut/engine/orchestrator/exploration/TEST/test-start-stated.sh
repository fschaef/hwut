#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:      "A test starts as its configuration says, never by its '#!' line"
#     requirements:   ["engine.orchestrator.exploration.start_stated"]
#     choices:    ["language", "derived", "none", "header-executable",
#                  "apps-executable", "apps-plain", "execute"]
#     tolerance { eq_pattern: ["(\\.( \\.){2,}|\\.{3,}) +"] }
# }
#
# ---------------------------------------------------------------------------
#
# RULED 2026-12-20 (intend/59 N-16, exploration RATIONALE R-110): hwut
# reads no '#!' line, on any system. A test starts by an interpreter
# ('language', or its extension in 'language-setup'), by its 'build', by
# its 'execute' command, or -- marked 'executable: true' in its 'apps'
# entry of 'hwut.conf' -- as it stands. Anything else is refused when
# the directory is read, the remedy named.
#
# MEASURED BEFORE (cf6ab4b): a file of no known language was EXECUTABLE;
# its '#!' line decided, read by the POSIX kernel and, on Windows, by
# hwut (operations O-40, struck by O-41).
#
# CHOICES:
#   language           the header states 'language: "bash"'  -> runs
#   derived            '.sh' claimed by 'language-setup'      -> runs
#   none               '.zz', no language                     -> refused
#   header-executable  'executable' in a header               -> refused
#   apps-executable    'apps' entry, 'executable: true'       -> runs
#   apps-plain         'apps' entry, no language, no mark     -> refused
#   execute            '.zz' with 'execute'                   -> runs
#
# WHAT IS REFUSED IS AN ERROR OF THE CONFIGURATION (intend/80 o-9, ruled
# 2026-12-27; spec/63 D-68), no failure of a test: a header ('none',
# 'header-executable') is refused by name, '[REFUSED]', '0 fail, 1
# refused'; a 'hwut.conf' ('apps-plain') refuses the run before anything
# runs. MEASURED before (main 1fe08ac7): 'spec [FAIL]', '0 ok, 1 fail';
# for 'apps-plain' the ERROR line and '0 ok, 0 fail'.
# A FILE THAT IS NO TEST APPLICATION, AND OF WHICH 'BOOK/book.csv' HOLDS
# NOTHING, IS ONE TEST RUN WITHOUT A CHOICE, UNTESTED (ruled 2026-12-28,
# 19:26: "we cannot claim a choice, so we note the test run as without
# choice"; spec/63 D-81, D-84): the fault, one NOTE with the remedy, '0 ok,
# 0 fail, 1 untested' -- no '[REFUSED]' row. MEASURED before (main
# 0c6bb8b7): '[REFUSED]', the block 'REFUSED -- not run', '0 ok, 0 fail, 1
# refused'.
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../../../.." && pwd)
RUN="python3 -m hwut.services.run"
export PYTHONPATH="$ROOT"

WORK=$(mktemp -d "${TMPDIR:-/tmp}/tmp.XXXXXXXXXX")
trap 'rm -rf "$WORK"' EXIT
cd "$WORK"

#  THE ROOT names '.sh' as bash ('fixture_root', R-110).
mkdir -p HWUT_ROOT TEST/GOOD
printf 'hwut {\n}\n' | python3 -m hwut.support.test_writing.python.fixture_root HWUT_ROOT/setup.conf
cd TEST

page() {                # name, header words: a test that prints 'hi'
    printf '#! /bin/sh\n# @hwut { %s }\necho hi\necho "<hwut-end>"\n' "$2" > "$1"
    chmod +x "$1"
    printf 'hi\n<hwut-end>\n' > "GOOD/$1.txt"
}

bare() {                # name: a file without a header
    printf '#! /bin/sh\necho hi\necho "<hwut-end>"\n' > "$1"
    chmod +x "$1"
    printf 'hi\n<hwut-end>\n' > "GOOD/$1.txt"
}

run() {
    $RUN --plain --jobs=1 --deterministic 2>&1 \
      | grep -E "^(ERROR|END |SKIP |DONE |RESULTS|REFUSED|NOTE: [0-9]+ test file|CONFIGURATION:|=> | {9}(CONFIGURATION:|=> ))" \
      | sed -E 's/, [0-9.]+ \[sec\].*$//; s/ +\|\|[0-9]+$//'
}

case "$1" in
language)          page test-l.zz 'language: "bash"' ;;
derived)           page test-d.sh '' ;;
none)              page test-n.zz '' ;;
header-executable) page test-h.zz 'executable: true' ;;
apps-executable)   bare test-a
                   printf 'hwut { apps { "test-a" { executable: true } } }\n' > hwut.conf ;;
apps-plain)        bare test-p
                   printf 'hwut { apps { "test-p" { } } }\n' > hwut.conf ;;
execute)           page test-e.zz 'execute: "$( sh test-e.zz )"' ;;
esac
run
echo "<hwut-end>"
