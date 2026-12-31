#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:      "hwut.config.show: what a conf states, where it states it."
#     choices {
#         app_defaults { requirements: ["services.lib.config.show_defaults_merged"] }
#         provenance   { requirements: ["services.lib.config.show_provenance"] }
#         variant      { requirements: ["engine.orchestrator.exploration.variant_selected"] }
#         stray        { requirements: ["services.lib.config.stray_parameter_refused"] }
#     }
# }
#
# ---------------------------------------------------------------------------
#
# A root conf and a directory's own 'hwut.conf' each carry a 'app_defaults'
# scope of test parameters; the directory's word wins, leaf by leaf, and
# what neither states is compare's default.
#
# app_defaults  the directory's own 'app_defaults' is SHOWN, merged over the
#              root's: 'b' shows the root's numeric_ratio and its own
#              whitespace; 'a', with no conf of its own, the root's alone.
# provenance   every value names the file it stands in: the root's as
#              'HWUT_ROOT/setup.conf:<n>', the directory's as 'hwut.conf:<n>'.
# variant      '--variant=OPT.O3' shows the configuration as it reads for
#              that variant, each value naming its place, the section's
#              included; a name nobody declares is refused, one that
#              applies nowhere is noted.
# stray        a test parameter written directly under 'hwut { }' in a
#              conf -- outside 'app_defaults' -- is REFUSED by name, not
#              silently dropped.
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../../../.." && pwd)
export PYTHONPATH="$ROOT"
SHOW="python3 -m hwut.services.lib.config.show"
unset NO_COLOR CI COLUMNS

WORK=$(mktemp -d "${TMPDIR:-/tmp}/tmp.XXXXXXXXXX")
trap 'rm -rf "$WORK"' EXIT
cd "$WORK"
mkdir -p HWUT_ROOT
printf 'hwut {\n    app_defaults {\n        tolerance { numeric_ratio: 0.2 }\n    }\n}\n' | python3 -m hwut.support.test_writing.python.fixture_root HWUT_ROOT/setup.conf
for where in a b; do
    mkdir -p "$where/TEST"
    printf '#!/bin/bash\n# @hwut { title: "T" }\necho x\necho "<hwut-end>"\n' \
        > "$where/TEST/test-x.sh"
    chmod +x "$where/TEST/test-x.sh"
done
printf 'hwut {\n    app_defaults {\n        tolerance { whitespace: false }\n    }\n}\n' > b/TEST/hwut.conf

leaves() {              # <file> <option...> -- the two tolerances, and status
    $SHOW "$@" > out.txt 2>&1; status=$?
    grep -E "numeric_ratio|whitespace" out.txt | sed 's/^ */    /'
    echo "    STATUS: $status"
}
case "$1" in
app_defaults)
    echo "--- a: the root's app_defaults alone"
    leaves a/TEST/test-x.sh
    echo "--- b: its own app_defaults over the root's"
    leaves b/TEST/test-x.sh
    ;;
provenance)
    echo "--- b, each value naming its file"
    leaves b/TEST/test-x.sh --provenance
    ;;
variant)
    sed -i.old '1i\
variants [ @OPT [ O0, O3 ] ]
' HWUT_ROOT/setup.conf
    cat > a/TEST/test-v.c <<'EOF'
/* @hwut { title: "V"
 *     build { framework: "make", target: "%.exe"
 *             @OPT.O3 { target: "%-O3.exe" } }
 *     choices { a { execute: $"$( ./{build.target} 1 )" } } } */
EOF
    for option in "" --variant=OPT.O3 --variant=OPT.O0 --variant=OPT.O9; do
        echo "--- $option"
        $SHOW a/TEST/test-v.c --no-default --provenance $option 2>&1 \
            | grep -E "target|execute|NOTE|REFUSED" | sed 's/^ */    /'
    done
    ;;
stray)
    printf 'hwut {\n    tolerance { whitespace: false }\n}\n' > a/TEST/hwut.conf
    echo "--- a test parameter directly under 'hwut { }' in a conf"
    $SHOW a/TEST/test-x.sh > out.txt 2>&1; echo "STATUS: $?"
    grep -vE "^ " out.txt | sed "s|$WORK|\$WORK|g"
    mkdir -p HWUT_ROOT
    printf 'hwut {\n    tolerance { whitespace: false }\n}\n' | python3 -m hwut.support.test_writing.python.fixture_root HWUT_ROOT/setup.conf
    rm a/TEST/hwut.conf
    echo "--- the same in the root conf"
    $SHOW a/TEST/test-x.sh > out.txt 2>&1; echo "STATUS: $?"
    grep -vE "^ " out.txt | sed "s|$WORK|\$WORK|g"
    ;;
esac
echo "<hwut-end>"
