#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title: "A probe that fails and speaks: the NOTE says its line -- and bash older than 4"
#     choices {
#         says      { requirements: ["engine.platforms.probe_says_why"] }
#         silent    { requirements: ["engine.platforms.probe_says_why"] }
#         older     { requirements: ["engine.platforms.probe_says_why", "test_writing_support.bash.needs_bash_4"] }
#         newer     { requirements: ["test_writing_support.bash.needs_bash_4"] }
#     }
# }
#
# ---------------------------------------------------------------------------
#
# A TOOL OF THIS MACHINE WHOSE PROBE IS A CALL may say WHY it does not answer:
# a version that is too old, and how a newer one is had. The first line that
# a failing probe prints is what the NOTE says of the tool; a probe that
# fails without a word is named by its call, as before.
#
# RULED 2026-12-31 (intend/59): the bash runner and its demonstration need
# bash 4 or newer; nothing is ported to 3.2, which macOS ships. Where only an
# older bash is found, their cases are untested, and ONE NOTE says the
# version found, the version needed and how to get it.
#
# says      a probe that prints a line and ends 1: the line stands in the NOTE.
#           MEASURED before: the NOTE named the call, 'not found: sh -c ...'.
# silent    a probe that ends 1 without a word: named by its call.
# older     the entry 'bash' of this tree's 'HWUT_ROOT/toolbox.conf', word for
#           word but for the version it asks, 99: no bash is that new. The
#           case is untested, exit 4, and the NOTE says what was found (the
#           version of this machine's bash shown as '<version>').
# newer     the entry as it stands: the bash of this machine answers, the case
#           runs.
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
export PYTHONPATH=$(cd "$HERE/../../.." && pwd)
TREE=$(cd "$HERE/../.." && pwd)
unset NO_COLOR CI COLUMNS

WORK=$(mktemp -d "${TMPDIR:-/tmp}/tmp.XXXXXXXXXX")
trap 'rm -rf "$WORK"' EXIT
cd "$WORK"

root() {                # <entry of the toolbox> -- the project, one test of it
    mkdir -p HWUT_ROOT a/TEST/GOOD
    printf 'hwut { }\n' \
        | python3 -m hwut.support.test_writing.python.fixture_root HWUT_ROOT/setup.conf
    printf 'toolbox {\n%s\n}\n' "$1" > HWUT_ROOT/toolbox.conf
    printf 'hwut { tools: ["%s"] }\n' "$2" > a/hwut.conf
    printf '#! /bin/sh\n# @hwut { title: "x" }\necho hello\necho "<hwut-end>"\n' \
           > a/TEST/test-x.sh
    printf 'hello\n<hwut-end>\n' > a/TEST/GOOD/test-x.sh.txt
}

run() {                 # -- the run: its exit, its count, its NOTE
    python3 -m hwut.services.run --plain --jobs=1 \
        > "$WORK/out.txt" 2>&1
    echo "EXIT: $?"
    grep -E "^(NOTE|REFUSED|ERROR|RESULTS)" "$WORK/out.txt" \
        | grep -v "^NOTE: verdicts for" \
        | sed -e 's/, [0-9.]* \[sec\].*//' -e "s#$WORK#<root>#g" \
              -e 's/bash [0-9][^ ]* is found/bash <version> is found/'
}

entry() {               # <tool> -- its entry in this tree's toolbox, as it stands
    python3 - "$TREE/HWUT_ROOT/toolbox.conf" "$1" <<'PY'
import re, sys
text  = open(sys.argv[1], encoding="utf-8").read()
match = re.search(r"\n    %s \{.*?\n    \}\n" % sys.argv[2], text, re.S)
sys.stdout.write(match.group(0).strip("\n") + "\n")
PY
}
bash_entry() { entry bash; }

case "$1" in
    says)
        root 'rig { doc: "a rig"
              probe: "$( sh -c '"'"'echo \"rig 3 is found, 4 or newer is needed => ask the lab\"; exit 1'"'"' )" }' rig
        run ;;
    silent)
        root 'rig { doc: "a rig", probe: "$( sh -c '"'"'exit 1'"'"' )" }' rig
        run ;;
    older)
        root "$(bash_entry | sed 's/-ge 4/-ge 99/')" bash
        run ;;
    newer)
        root "$(bash_entry)" bash
        run ;;
esac
echo "<hwut-end>"
