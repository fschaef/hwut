#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:      "hwut.help: the subtle failures of the last results, explained"
#     requirements:   ["services.help.explains_failures"]
#     choices {
#         explain  { requirements: ["services.help.explains_failures", "services.run.points_to_help", "services.run.stderr_fails"] }
#         empty    { requirements: ["services.help.explains_failures", "services.run.points_to_help"] }
#         nonsense { requirements: ["services.help.explains_nonsense", "services.run.ignores_features", "services.report.features_nonsense"] }
#         refused  { requirements: ["services.face.refusal_by_name"] }
#     }
# }
#
# ---------------------------------------------------------------------------
#
# 'hwut.help' (display D-34) reads the books below the directory and
# explains every failure that is not a plain deviation from GOOD -- once,
# with how many cases it struck and one of them as the example.
#
# explain   a run with a deviation, two cases without '<hwut-end>' and
#           one with unexpected stderr: the run ends HINTS with the
#           pointer to 'hwut.help'; 'hwut.help' explains the two subtle
#           failures, once each, and not the deviation.
# empty     a run whose only failure is a deviation: no pointer in the
#           run; 'hwut.help' has nothing to explain (exit 3).
# nonsense  one test of the TEST directory links a requirement and the other
#           links none: no failure, the run says nothing of it; 'hwut.help'
#           explains 'NONSENSE?' and names the test run (exit 0). Once
#           the test links to a feature there is nothing to explain.
# refused   an unknown option; a directory that does not exist.
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)
export PYTHONPATH="$ROOT"
HELP="python3 -m hwut.services.help"
RUN="python3 -m hwut.services.run"
unset NO_COLOR CI COLUMNS

WORK=$(mktemp -d "${TMPDIR:-/tmp}/tmp.XXXXXXXXXX")
trap 'rm -rf "$WORK"' EXIT
cd "$WORK"
mkdir -p HWUT_ROOT
printf 'hwut {\n}\n' | python3 -m hwut.support.test_writing.python.fixture_root HWUT_ROOT/setup.conf

face() {                  #  <face> <argument>...: status and output
    $1 "${@:2}" > out.txt 2>&1
    echo "STATUS: $?"
    #  WHETHER libvterm STANDS ON THIS MACHINE is no word of this page: the
    #  line 'OPTIONAL: the shared library 'vterm' (absent)' is taken out
    #  (measured on macOS, intend/59 cut 5).
    awk '/^OPTIONAL: the shared library .vterm./ { skip = 1; next } skip && /^    / { next } { skip = 0; print }' out.txt \
        | sed 's|'"$WORK"'|<work>|g; s/^/    /'
}

app() {                   #  <name> <body line>...: a test, booked by a run
    { echo '#! /bin/bash'
      echo "# @hwut { title: \"$1\" }"
      shift
      printf '%s\n' "$@"
    } > "tree/TEST/$name"
    chmod +x "tree/TEST/$name"
}

tree() {
    mkdir -p tree/TEST/GOOD
    mkdir -p tree/HWUT_ROOT
    printf 'hwut {\n}\n' | python3 -m hwut.support.test_writing.python.fixture_root tree/HWUT_ROOT/setup.conf
    printf 'hwut {\n}\n' > tree/TEST/hwut.conf
    name=test-dev.sh; app "Dev" 'echo "what the run says"' 'echo "<hwut-end>"'
    printf 'what GOOD expects\n<hwut-end>\n' > tree/TEST/GOOD/test-dev.sh.txt
}

case "$1" in

explain)
    tree
    for stem in a b; do
        name=test-noend-$stem.sh; app "No end" 'echo "line"'
        printf 'line\n' > tree/TEST/GOOD/$name.txt
    done
    name=test-err.sh; app "Err" 'echo "line"' 'echo "noise" >&2' 'echo "<hwut-end>"'
    printf 'line\n<hwut-end>\n' > tree/TEST/GOOD/test-err.sh.txt
    ( cd tree/TEST && $RUN --jobs=1 > ../run.txt 2>&1 )
    echo "--- the run's HINTS end with the pointer:"
    sed -n -E '/^HINTS/,/^REFUSED|^={20,}$/p' tree/run.txt \
        | grep -v '^[=-]*$' | sed 's/^/    /'
    echo "--- hwut.help:"
    face "$HELP" --directory=tree
    ;;

empty)
    tree
    ( cd tree/TEST && $RUN --jobs=1 > ../run.txt 2>&1 )
    echo "--- the run names no pointer: $(grep -c "hwut.help" tree/run.txt)"
    echo "--- hwut.help:"
    face "$HELP" --directory=tree
    ;;

nonsense)
    tree
    printf 'what the run says\n<hwut-end>\n' > tree/TEST/GOOD/test-dev.sh.txt
    #  THE DIRECTORY TAKES PART: another of its runs links a requirement.
    name=test-proof.sh; app "Proof" 'echo "proven"' 'echo "<hwut-end>"'
    sed -i.bak 's|title: "Proof"|title: "Proof", requirements: ["says"]|' \
        tree/TEST/test-proof.sh && rm -f tree/TEST/test-proof.sh.bak
    printf 'proven\n<hwut-end>\n' > tree/TEST/GOOD/test-proof.sh.txt
    ( cd tree/TEST && $RUN --jobs=1 > ../run.txt 2>&1 )
    echo "--- the run: $(grep '^RESULTS' tree/run.txt | cut -d, -f1-2)"
    echo "--- hwut.help:"
    face "$HELP" --directory=tree
    echo "--- the test links to the feature:"
    sed -i.bak 's|title: "Dev"|title: "Dev", requirements: ["says"]|' \
        tree/TEST/test-dev.sh && rm -f tree/TEST/test-dev.sh.bak
    face "$HELP" --directory=tree
    ;;

refused)
    tree
    face "$HELP" --sideways
    face "$HELP" --directory=nowhere
    ;;

*)
    echo "no such choice: $1"
    exit 1 ;;
esac

echo "<hwut-end>"
