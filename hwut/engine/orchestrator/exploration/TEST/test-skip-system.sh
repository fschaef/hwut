#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:      "What a directory does not run on this system is skipped, and said"
#     requirements:   ["engine.orchestrator.exploration.skip_on_system"]
#     choices:    ["skipped", "named", "unknown-choice", "unknown-file",
#                  "plain", "no-base", "other-system"]
#     tolerance { eq_pattern: ["(\\.( \\.){2,}|\\.{3,}) +", "@OS\\.[A-Z]+"] }
# }
#
# ---------------------------------------------------------------------------
#
# RULED 2026-12-21 (intend/59 N-26, o-12 (b), the list (a); exploration
# RATIONALE R-111): 'hwut.conf' says what is not run on one system --
# 'skip: []' in 'hwut { }', the cases in '@OS.<SYSTEM> { skip: [...] }',
# each '<file>' or '<file> <choice>'. The cases are SKIPPED -- counted in
# RESULTS, not booked -- and one NOTE per directory says so. A skip
# naming a file or a choice that does not stand is refused by name; cases
# outside every '@OS.<SYSTEM>' are a fault; a section without the base
# 'skip: []' is HWUCON's fault (H-73: a variant adapts what stands).
#
# MEASURED BEFORE (97eb4f8): a page about POSIX had no way to say so; on
# windows-latest its choices failed (signals, the execute bit, termios).
#
# CHOICES (the section is THIS system's -- '@OS.LINUX' on Linux, ...):
#   skipped         one choice and one whole file skipped    -> no case of
#                   the run: in no closing number (2026-12-28; it was '2 skip')
#   named           the skipped choice asked for by name      -> not run
#   unknown-choice  a choice the file does not declare        -> refused
#   unknown-file    a file the directory does not hold        -> refused
#   plain           cases in 'skip' outside '@OS.<SYSTEM>'     -> fault
#   no-base         the section, no 'skip: []' to adapt        -> fault
#                   A 'hwut.conf' THAT DOES NOT READ IS REFUSED BEFORE
#                   ANYTHING RUNS (intend/80 o-9, ruled 2026-12-27;
#                   spec/63 D-68), in 'plain' and here. MEASURED before
#                   (main 1fe08ac7): the fault as an ERROR line, every
#                   case under it 'spec [FAIL]', '0 ok, 4 fail'.
#   other-system    the section of a system this is not       -> all run
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../../../.." && pwd)
RUN="python3 -m hwut.services.run"
export PYTHONPATH="$ROOT"
THIS=$(python3 -c "from hwut.auxiliary.command import system_variant; print(system_variant())")
OTHER=$( [ "$THIS" = "OS.WINDOWS" ] && echo "OS.LINUX" || echo "OS.WINDOWS")

WORK=$(mktemp -d "${TMPDIR:-/tmp}/tmp.XXXXXXXXXX")
trap 'rm -rf "$WORK"' EXIT
cd "$WORK"

mkdir -p HWUT_ROOT TEST/GOOD
printf 'hwut {\n}\n' | python3 -m hwut.support.test_writing.python.fixture_root HWUT_ROOT/setup.conf
cd TEST

page() {                # name, choices: a test that prints its choice
    printf '# @hwut { choices: [%s] }\necho "$1"\necho "<hwut-end>"\n' "$2" > "$1"
    for choice in $(echo "$2" | tr -d '",'); do
        printf '%s\n<hwut-end>\n' "$choice" > "GOOD/$1--$choice.txt"
    done
}
page test-a.sh '"one", "two", "three"'
page test-b.sh '"one"'

conf() {                # variant, the section's skip list
    printf 'hwut {\n    skip: []\n    @%s { skip: [%s] }\n}\n' "$1" "$2" > hwut.conf
}

run() {
    $RUN --plain --jobs=1 --deterministic "$@" 2>&1 \
      | grep -E "^(ERROR|REFUSED|NOTE  |END |SKIP |RESULTS| {9}(CONFIGURATION:|=> ))" \
      | grep -v "^NOTE  REGISTERED" \
      | sed -E 's/, [0-9.]+ \[sec\].*$//; s/ +\|\|[0-9]+$//'
}

case "$1" in
skipped)        conf "$THIS" '"test-a.sh two", "test-b.sh"'; run ;;
named)          conf "$THIS" '"test-a.sh two"';              run test-a.sh two ;;
unknown-choice) conf "$THIS" '"test-a.sh four"';             run ;;
unknown-file)   conf "$THIS" '"test-z.sh"';                  run ;;
plain)          printf 'hwut {\n    skip: ["test-b.sh"]\n}\n' > hwut.conf
                run ;;
no-base)        printf 'hwut {\n    @%s {\n        skip: ["test-b.sh"]\n    }\n}\n' "$THIS" > hwut.conf
                run ;;
other-system)   conf "$OTHER" '"test-b.sh"';                 run ;;
esac
echo "<hwut-end>"
