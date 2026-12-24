#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:      "The platform words '--toolbox' and '--exclude-local': who takes them"
#     choices {
#         takes   { requirements: ["services.platform.words_taken"] }
#         refused { requirements: ["services.platform.words_refused"] }
#     }
# }
#
# ---------------------------------------------------------------------------
#
# THE PLATFORM WORDS OF THE WISH (adm/WORK/spec/42-platforms.txt section 2;
# plan/42 P-3; ruled 2026-11-26): every defined toolbox is taken;
# '--toolbox <name>' NARROWS to those named, '--exclude-toolbox <name>'
# takes one out, '--exclude-local' this machine. Which bubble then runs where
# is P-4's decision (engine/orchestrator/run/TEST test-bubble.py); this
# page is about who takes the words.
#
# takes     the faces that run a test, and 'hwut.sanitize.propose', which
#           names every platform and runs nothing (intend/42 ruling 12):
#           'hwut.run --toolbox linux' on a tree whose bubble needs none
#           and that defines no linux -- a NOTE, and nothing runs: the
#           one bubble needs 'local' (exit 3, EMPTY); '--toolbox local' says
#           what no '--toolbox' says here, no NOTE; '--exclude-local --toolbox linux'
#           -- as '--toolbox linux'; '--exclude-local' alone -- refused, it
#           leaves no platform of those defined; '--exclude-toolbox
#           linux' -- nothing of the defined taken out, the same RESULTS
#           as without; 'hwut.play --toolbox linux' -- the NOTE, nothing played.
#           MEASURED before: '--toolbox linux' ADDED, '1 ok' and the case
#           recorded.
# refused   every other face that reads the whole wish, by name and with
#           the faces that take them; a face that takes only some wish
#           words ('hwut.execute') does not know '--toolbox' at all.
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)
export PYTHONPATH="$ROOT"
unset NO_COLOR CI COLUMNS

WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
cd "$WORK"

#  A TREE WHOSE BUBBLE REQUIRES NO PLATFORM: 'local' alone (ruling 10).
mkdir -p HWUT_ROOT
printf 'hwut {\n}\n' | python3 -m hwut.support.test_writing.python.fixture_root HWUT_ROOT/setup.conf
mkdir -p TEST/GOOD
printf '#! /bin/sh\n# @hwut { title: "A" }\necho hello\necho "<hwut-end>"\n' \
       > TEST/test-a.sh
chmod +x TEST/test-a.sh
printf 'hello\n<hwut-end>\n' > TEST/GOOD/test-a.sh.txt

face() {                # <module> <args...> -- status, the lines that matter
    module=$1; shift
    echo "\$ $module $*"
    python3 -m "hwut.services.$module" "$@" > out.txt 2>&1
    echo "    STATUS: $?"
    #  THE MACHINE'S WORDS LEAVE THE PAGE: the seconds of RESULTS.
    grep -E "^(NOTE  --toolbox|REFUSED|RESULTS|RECORDED|NOT RECORDED|nothing played)" out.txt \
        | sed -e 's/, [0-9.]* \[sec\].*//' -e 's/(digest: [^)]*)/(digest)/' \
        | sed 's/^/    /'
}

case "$1" in
    takes)
        face run --plain
        face run --toolbox linux --plain
        face run --toolbox local --plain
        face run --exclude-local --toolbox linux --plain
        face run --exclude-local --plain
        face run --exclude-toolbox linux --plain
        (cd TEST && face lib.run.play --toolbox linux test-a.sh)
        face lib.sanitize.propose --toolbox linux --toolbox local -o proposal.txt
        echo "SUCCESS: the faces that run take them."
        ;;
    refused)
        for module in report lib.report.list accept lib.run.diff \
                      lib.accept.interactive plan lib.run.stability \
                      lib.cov.run lib.labels.create; do
            face "$module" --toolbox linux
        done
        face lib.report.list --exclude-local --toolbox linux
        #  'hwut.help' says first what this machine lacks -- a machine
        #  fact; its own reading is asked directly.
        echo "\$ help --toolbox linux"
        python3 -c "from hwut.services import help as h; h.main(['--toolbox', 'linux'])" \
            2>&1 | grep "^REFUSED" | sed 's/^/    /'
        face execute --toolbox linux build
        echo "SUCCESS: refused by name where the face does not run."
        ;;
esac
echo "<hwut-end>"
