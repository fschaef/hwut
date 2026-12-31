#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:   "The demonstration 'protocol.sh slow': the service begins when its reader is up (spec/63 D-62)"
#     #  16 demonstrations at once, each a shell, its service and a pype
#     caps { child_process_max_n: 256 }
#     choices {
#         held  { requirements: ["services.lib.support.demo_service_waits_for_reader"] }
#         alike { requirements: ["services.lib.support.demo_service_waits_for_reader"] }
#     }
# }
#
# ---------------------------------------------------------------------------
# 'protocol.sh slow' of a demonstration answers request 2 after 3 s, and its
# pype calls a request late that it HAS WAITED FOR over 1 s.
#
# MEASURED BEFORE THE REPAIR (2026-12-25, and again 2026-12-26 on 30631eae):
# the start of the pype held back by 2 s or more -- what a busy machine does
# to the start of a Python program --, and 'slow' said
#
#     exchange 2: answered            for            answered, late (over 1 s)
#
# The service had written its request before the pype was up; the pype's
# stopwatch began when it was. RULED 2026-12-26, 12:45 (Frank-Rene): "if the
# pype-script author fails to produce determinism, it is his fault". The
# author here is hwut: the demonstration is repaired, nothing of 'hwut.pype'
# changes. 'protocol.pype' makes a file at its start; 'slow' writes its first
# line when the file stands.
#
# CHOICES: held, alike;
#
# held    the start of the pype is held back by 2 s, in every language that
#         has a 'protocol.sh', all at once: what each says of exchange 2,
#         and of the law.
# alike   'slow()' and the choice 'slow' are the same lines in every
#         'protocol.sh' (comments apart), and 'protocol.pype' is one text in
#         all its directories: a repair in one is a repair in all.
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
HWUT=$(cd "$HERE/../../../.." && pwd)
DEMO="$HWUT/support/demo"

WORK=$(mktemp -d "${TMPDIR:-/tmp}/tmp.XXXXXXXXXX")
trap 'rm -rf "$WORK"' EXIT

held() {
    #  RETURN: 0; per language what its 'slow' said, the pype started late.
    #  THE PYPE ON PATH is what a demonstration takes first: this one sleeps
    #  before it starts the real one.
    mkdir "$WORK/bin" "$WORK/tmp"
    printf '%s\n' '#!/bin/sh' 'sleep 2' \
                  'exec python3 -m hwut.services.pype "$@"' > "$WORK/bin/hwut.pype"
    chmod +x "$WORK/bin/hwut.pype"
    export PYTHONPATH="$(dirname "$HWUT")${PYTHONPATH:+:$PYTHONPATH}"
    export TMPDIR="$WORK/tmp"
    for script in "$DEMO"/*/TEST/protocol.sh; do
        language=$(basename "$(dirname "$(dirname "$script")")")
        PATH="$WORK/bin:$PATH" bash "$script" slow > "$WORK/$language.out" 2>&1 &
    done
    wait
    for out in $(ls "$WORK"/*.out | sort); do
        printf '%-12s %s; %s\n' "$(basename "$out" .out)" \
               "$(grep '^exchange 2' "$out" || echo 'exchange 2: NOT SAID')" \
               "$(grep '^law' "$out" || echo 'law: NOT SAID')"
    done
    echo "left behind in the directory of the files that say 'up': $(ls "$WORK/tmp" | wc -l | tr -d ' ')"
}

alike() {
    #  RETURN: 0; how many texts the copies are.
    count() { sort | uniq -c | wc -l | tr -d ' '; }
    echo "'protocol.sh':   $(ls "$DEMO"/*/TEST/protocol.sh   | wc -l | tr -d ' ') file(s)"
    echo "    'slow()', comments apart:  $(for f in "$DEMO"/*/TEST/protocol.sh; do
              sed -n '/^slow() {/,/^}/p' "$f" | grep -v '^ *#' | cksum; done | count) text(s)"
    echo "    the choice 'slow':         $(for f in "$DEMO"/*/TEST/protocol.sh; do
              sed -n '/^    slow)/,/;;/p' "$f" | cksum; done | count) text(s)"
    echo "'protocol.pype': $(ls "$DEMO"/*/TEST/protocol.pype | wc -l | tr -d ' ') file(s), $(for f in "$DEMO"/*/TEST/protocol.pype; do
              cksum < "$f"; done | count) text(s)"
    echo "    it says that it is up:     $(grep -l 'PROTOCOL_READER_UP' "$DEMO"/*/TEST/protocol.pype | wc -l | tr -d ' ') file(s)"
    echo "    'slow' waits for it:       $(grep -l 'PROTOCOL_READER_UP' "$DEMO"/*/TEST/protocol.sh "$DEMO"/*/TEST/protocol.cpp | wc -l | tr -d ' ') file(s)"
}

case "$1" in
    held)  held ;;
    alike) alike ;;
    *)     echo "choices: held, alike"; exit 1 ;;
esac
echo "<hwut-end>"
