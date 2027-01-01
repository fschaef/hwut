#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:   "hwut.run: a cap that cannot be enforced fails the test, not run."
#     requirements: ["services.run.cap_refused"]
#     choices {
#         ignored      { }
#         doors        { requirements: ["services.run.cap_refused_every_door"] }
#         struck       { }
#         help         { requirements: ["services.help.explains_cap_refusal"] }
#         misspelt     { }
#         plan         { requirements: ["services.run.cap_refused_every_door", "services.plan.agrees_with_run"] }
#         refused      { }
#         utility      { requirements: ["services.run.cap_refused", "services.help.explains_cap_refusal"] }
#     }
# }
#
# ---------------------------------------------------------------------------
#
# A page stating 'caps { network: false }' FAILS, not run, where the
# procsitter cannot deny the network (exploration R-48, ruled again
# 2026-12-01; services E-159): a NOTE at the run's start names the cap and
# the ways out -- delete the cap, or '--ignore=<cap>' --, 'uncapped [FAIL]'
# in the flow, counted, the same beside it in HINTS. The other tests run.
#
# THE PLATFORM'S WORD IS THE MACHINE'S FACT: it is shown as '<platform>'.
#
# refused       two choices fail 'uncapped', one test runs; the run exits 1.
# ignored       '--ignore=network': all run; the NOTE at the start says the
#               cap is not enforced. '--ignore=memory_mb', enforced here:
#               "nothing is ignored".
# struck        the root's acknowledgement 'procsitter { <platform> {
#               network = false } }' (R-80) is STRUCK: a fault naming
#               '--ignore'; the root file does not read, so every case
#               fails by name (E-190). MEASURED before (c062cd47): it
#               lifted the refusal for the whole tree.
#               REFUSED BEFORE ANYTHING RUNS, exit 2
#               (intend/80 o-9, ruled 2026-12-27; spec/63 D-68). MEASURED
#               before (main 1fe08ac7): the ERROR line, 'spec [FAIL]' for
#               each of the three cases, exit 1.
# misspelt      '--ignore=netwerk': refused by name, the caps listed.
# doors         the face that runs WITHOUT a plan, 'hwut.play', refuses
#               the same case by the same reason ('--ignore=network'
#               plays it), and 'hwut.report.details' says it; 'hwut.accept' and 'hwut.merge' run nothing
#               (E-165), so no cap concerns them. MEASURED 2026-10-22
#               before: accept and merge refused too -- they ran.
# plan          'hwut.plan' names the same cases 'UNCAPPED [FAIL]', by the
#               same reason.
# help          'hwut.help' explains the failure: the cap, the ways out,
#               the cases concerned.
# utility       'psutil' taken away: EVERY case fails uncapped -- the default
#               memory cap is a cap -- and run and 'hwut.help' both name
#               'psutil' as missing, and how it is installed.
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)
export PYTHONPATH="$ROOT"
RUN="python3 -m hwut.services.run --jobs=1 --deterministic --no-colour"
PLAN="python3 -m hwut.services.plan"
HELP="python3 -m hwut.services.help"
accepted() {            # play every case the words select, then bless (E-165)
    python3 -m hwut.services.lib.run.play --all --ignore=network "$@" --plain \
            > /dev/null 2>&1
    python3 -m hwut.services.accept --whole "$@"
}
ACCEPT=accepted
unset NO_COLOR CI COLUMNS

PLATFORM=$(python3 -c \
   'from hwut.engine.procsitter.api import platform_name; print(platform_name())')

WORK=$(mktemp -d "${TMPDIR:-/tmp}/tmp.XXXXXXXXXX")
trap 'rm -rf "$WORK"' EXIT
mkdir "$WORK/TEST"
cd "$WORK/TEST"

conf() {                # <line of the root conf's own>
    mkdir -p ../HWUT_ROOT
    printf 'hwut {\n    language-setup { bash { extensions: [".sh"], interpreter: "$( bash )" } }\n%s}\n' \
           "$1" | python3 -m hwut.support.test_writing.python.fixture_root ../HWUT_ROOT/setup.conf
}
shown() {               # stdin -> stdout: no machine-chosen word
    sed "s|$WORK|\$WORK|g; s/$PLATFORM/<platform>/g; \
         s/[0-9]*\.[0-9]* \[sec\]/<t> [sec]/g; s/, [0-9:]*$/, <t>/"
}

cat > test-net.sh <<'PAGE'
#! /bin/bash
# @hwut {
#     title:   "network denied"
#     choices: ["a", "b"]
#     caps { network: false }
# }
echo "choice $1"
echo "<hwut-end>"
PAGE
cat > test-free.sh <<'PAGE'
#! /bin/bash
# @hwut { title: "no cap stated" }
echo "free"
echo "<hwut-end>"
PAGE
chmod +x test-net.sh test-free.sh

#  THE NOMINALS ARE RECORDED UNDER '--ignore=network': a refused case is
#  never run, and so never accepted either.
conf ""
$ACCEPT test-net.sh a > /dev/null 2>&1
$ACCEPT test-net.sh b > /dev/null 2>&1
$ACCEPT test-free.sh  > /dev/null 2>&1

case "$1" in
    refused)
        conf ""
        $RUN 2>&1 | shown; echo "STATUS: ${PIPESTATUS[0]}" ;;
    ignored)
        $RUN --ignore=network 2>&1 | shown; echo "STATUS: ${PIPESTATUS[0]}"
        echo "--- --ignore=memory_mb, enforced here"
        $RUN --ignore=network --ignore=memory_mb 2>&1 | grep "^NOTE" | shown ;;
    struck)
        conf "    procsitter { $PLATFORM { network: false } }
"
        $RUN 2>&1 | shown; echo "STATUS: ${PIPESTATUS[0]}" ;;
    misspelt)
        $RUN --ignore=netwerk 2>&1 | shown; echo "STATUS: ${PIPESTATUS[0]}" ;;
    doors)
        conf ""
        touch test-net.sh           # the source is younger than its recording
        echo "== hwut.play test-net.sh a"
        python3 -m hwut.services.lib.run.play test-net.sh a --plain 2>&1 | shown
        echo "STATUS: ${PIPESTATUS[0]}"
        echo "== hwut.accept test-net.sh a: it runs nothing, no cap concerns it"
        python3 -m hwut.services.accept test-net.sh a 2>&1 \
            | grep -c "^REFUSED" | sed 's/^/REFUSED lines: /'
        echo "== hwut.merge test-net.sh a --force: the same"
        python3 -m hwut.services.lib.accept.interactive test-net.sh a \
                --force --plain < /dev/null 2>&1 \
            | grep -c "^REFUSED" | sed 's/^/REFUSED lines: /'
        echo "== hwut.report.details test-net.sh a"
        python3 -m hwut.services.lib.report.details test-net.sh a 2>&1 \
            | grep -i "not run\|REFUSED\|provision" | shown
        echo "== nothing ran: the candidates are the fixture's own"
        ls OUT | grep -c "test-net" | sed 's/^/candidate files: /'
        echo "== hwut.play test-net.sh a --ignore=network: it plays"
        python3 -m hwut.services.lib.run.play test-net.sh a --ignore=network \
                --plain 2>&1 | grep "^choice\|^RECORDED\|^REFUSED" | shown
        echo "STATUS: ${PIPESTATUS[0]}"
        ;;
    plan)
        conf ""
        $PLAN 2>&1 | shown; echo "STATUS: ${PIPESTATUS[0]}" ;;
    help)
        conf ""
        #  whether libvterm stands on this machine is no word of this page
        $HELP 2>&1 | awk '/^OPTIONAL: the shared library .vterm./ { skip = 1; next } skip && /^    / { next } { skip = 0; print }' | shown
        echo "STATUS: ${PIPESTATUS[0]}" ;;
    utility)
        conf ""
        #  'psutil' TAKEN AWAY for hwut alone: a module of that name
        #  that refuses to import, ahead of the real one.
        mkdir "$WORK/shim"
        echo 'raise ImportError("psutil taken away by the test")' \
             > "$WORK/shim/psutil.py"
        export PYTHONPATH="$WORK/shim:$ROOT"
        $RUN 2>&1 | shown; echo "STATUS: ${PIPESTATUS[0]}"
        echo "--- hwut.help"
        #  What is optional and absent on this machine is not the subject.
        $HELP 2>&1 | awk '/^OPTIONAL: the shared library .vterm./ { skip = 1; next } skip && /^    / { next } { skip = 0; print }' | shown; echo "STATUS: ${PIPESTATUS[0]}" ;;
esac
echo "<hwut-end>"
