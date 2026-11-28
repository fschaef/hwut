#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title      = "The launcher roof: every shim answers with its face's voice."
#     choices {
#         answer { features = ["bin.launcher_per_face", "bin.bare_hwut_is_run"] }
#         path   { features = ["bin.path_forms_agree", "bin.pype_shebang"] }
#     }
# }
#
# ---------------------------------------------------------------------------
#
# THE LAUNCHER ROOF, DRIVEN AS A TABLE: every shim in bin/ is called and
# must answer with its face's own voice. A launcher that resolves its
# location wrongly, or loses PYTHONPATH, shows as a divergent cell.
#
# answer   every launcher called by path: the exit code and the first
#          non-empty line of what it said BELOW THE PAGE'S 'NAME' -- a
#          help page opens with that heading on every face (services
#          E-32 AMENDED), and a line all faces share tells no two apart.
#          The faces answer '--help' with 0; 'hwut.pype' answers a bare
#          call with its usage, 2.
#
# path     the PATH form and the by-path form must agree byte-for-byte;
#          a '#! /usr/bin/env hwut.pype' she-bang script must run when
#          bin/ is on PATH -- the display suite's reliance, pinned.
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
BIN=$(cd "$HERE/.." && pwd)
#  COLUMNS IS PINNED, NOT MERELY UNSET (adm/DEVELOPMENT.txt: a test
#  app's output is controlled by the test app, not the machine).
#  Three of these shims wrap their usage line through argparse, and
#  where it wraps depends on the terminal width the environment
#  reports -- 'unset' alone still leaves that to whatever the
#  machine falls back on. 300 is wide enough that every one of them
#  answers on a single line regardless.
export COLUMNS=300
unset NO_COLOR

case "$1" in
    --hwut-info)
        echo "The launcher roof: every shim answers with its face's voice.;"
        echo "CHOICES: answer, path;"
        exit 0 ;;
esac

FACE_LIST="config.show plan run play accept accept.propose accept.apply renovate
           merge execute cov.run cov.formats cov.conv.to_humans cov.conv.to_lcov cov.conv.to_html cov.conv.to_cobertura cov.conv.to_jacoco cov.conv.to_json cov.conv.to_tex cov.conv.to_pdf dev.podman.build dev.podman.enter diff report.details run.stability report.list
           report help remove remove.propose remove.apply
           rename move sanitize sanitize.propose sanitize.apply pype
           labels.create labels.add labels.remove labels.list labels.query about affected
           good.link good.link.show good.isolate good.rebase"

first_line() { grep -v '^NAME$' | grep -m1 -v '^[[:space:]]*$' | sed 's/^    //'; }

# ---------------------------------------------------------------------------
if [ "$1" == "answer" ]; then
    for name in $FACE_LIST; do
        out=$("$BIN/hwut.$name" --help 2>&1); code=$?
        printf 'hwut.%-13s exit %d: %s\n' "$name" "$code" \
               "$(echo "$out" | first_line)"
    done
    out=$("$BIN/hwut" --help 2>&1); code=$?
    printf 'hwut%-13s exit %d: %s\n' "" "$code" \
           "$(echo "$out" | first_line)"
    err=$("$BIN/hwut.pype" 2>&1 >/dev/null); code=$?
    printf 'hwut.%-13s exit %d: %s\n' "pype" "$code" \
           "$(echo "$err" | first_line)"
fi

# ---------------------------------------------------------------------------
if [ "$1" == "path" ]; then
    WORK=$(mktemp -d)
    trap 'rm -rf "$WORK"' EXIT
    cd "$WORK"

#  THE TREE'S BOUNDARY. Every face ASCENDS collecting 'hwut.conf'
#  until it meets this file; a tree without one is refused, so a
#  fixture states its own. Empty says only 'the tree ends here'.
mkdir -p HWUT_ROOT
printf 'hwut {\n}\n' > HWUT_ROOT/setup.conf
    export PATH="$BIN:$PATH"

    by_path=$("$BIN/hwut.config.show" --help 2>&1)
    by_PATH=$(hwut.config.show --help 2>&1)
    [ "$by_path" == "$by_PATH" ] \
        && echo "hwut.config.show: PATH form == by-path form: True" \
        || echo "hwut.config.show: PATH form == by-path form: FALSE"

    printf '#! /usr/bin/env hwut.pype\non: "x" => flush;\non: <else> => ignore;\non: <eof> => ignore;\n' \
        > filter.pype
    chmod +x filter.pype
    printf 'l1 x\nl2\nl3 x\n' | ./filter.pype
    echo "she-bang through PATH: exit $?"
fi

echo "<hwut-end>"
