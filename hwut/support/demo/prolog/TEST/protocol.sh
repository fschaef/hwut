#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:   "Demo: an order law, stated as scopes (a pype)"
#     requirements: ["$p", "$p.pype.order_law_by_pype", "$p.pype.owns_terminal_token"]
#     tools:   ["dev.swipl"]
#     execute: "%( dev.execute bash ./protocol.sh %{choice} )"
#     choices { clean  { }
#               broken { requirements: ["$p.pype.law_breach_verdict"] }
#               slow   { requirements: ["$p.pype.tick", "$p.pype.time_guard"] } }
# }
#
# Five clients talk to a service at once. The order of the lines is the
# scheduler's. 'protocol.pype' holds the LAW -- every request answered,
# once, before shutdown; nothing before its request; nothing after
# shutdown -- and prints one verdict per exchange, sorted. The producer
# reports as it happens and prints no '<hwut-end>': the pype's '<eof>'
# does (pype manual 1b).
#
# 'broken' feeds the same pype a stream that breaks the law on purpose --
# answered twice, never answered, an answer without its request, a request
# after shutdown. The pype names each breach and says 'law: BROKEN'; that
# report is the GOOD.
#
# 'slow' answers request 2 only after 3 s. The pype is fed LIVE, so its
# clock is the service's: 'tick:' wakes it while no line arrives, and a
# wait guard marks a request open for over 1 s as late. (A pype named in
# a header reads the output after the run, all at once -- time is no
# input there.)
HERE=$(cd "$(dirname "$0")" && pwd)
#  THE PYPE IS THE FACE ON PATH in an installed hwut, and a copy written
#  by 'hwut.support prolog' stands anywhere; in the clone, the module below.
#  ON WINDOWS the face is the file 'hwut.pype.exe', and a bash there does
#  not find it by the name without '.exe': both names are asked.
if command -v hwut.pype > /dev/null 2>&1; then
    pype() { hwut.pype "$@"; }
elif command -v hwut.pype.exe > /dev/null 2>&1; then
    pype() { hwut.pype.exe "$@"; }
else
    ROOT=$(cd "$HERE/../../../../.." && pwd)
    export PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}"
    pype() { python3 -m hwut.services.pype "$@"; }
fi

producer() {
    #  THE PRODUCER IS A PROLOG PROGRAM, read from this heredoc: five client
    #  threads, one lock around each line printed. 'load_files' takes the
    #  program from stdin, so no file of it stands beside the tests.
    swipl -g "load_files(producer, [stream(user_input)])" -g main -t halt <<'PL'
say(Text) :- with_mutex(say, ( format("~w~n", [Text]), flush_output )).
pause :- random(U), S is 0.02 * U, sleep(S).
client(N) :- pause, format(atom(Q), "request ~d", [N]), say(Q),
             pause, format(atom(R), "response ~d", [N]), say(R).
main :- get_time(T), Seed is truncate(T * 1.0e9), set_random(seed(Seed)),
        findall(Id, ( between(1, 5, N), thread_create(client(N), Id, []) ), Ids),
        maplist(thread_join, Ids),
        say(shutdown).
PL
}

breaking() {
    printf '%s\n' "request 1" "response 1" "response 1" "request 2" \
                   "response 3" "shutdown" "request 4"
}

slow() {
    #  THE SERVICE BEGINS WHEN ITS READER IS UP: 'protocol.pype' makes the
    #  file at its start. Its clock then times the service, and not how long
    #  a pype takes to start. After 60 s the service goes on without it.
    n=0
    until [ -e "$PROTOCOL_READER_UP" ] || [ $n -ge 1200 ]; do
        sleep 0.05; n=$((n + 1))
    done
    echo "request 1"; echo "response 1"
    echo "request 2"; echo "request 3"; echo "response 3"
    sleep 3
    echo "response 2"; echo "shutdown"
}

case "$1" in
    clean)  producer | pype "$HERE/protocol.pype" ;;
    broken) breaking | pype "$HERE/protocol.pype" ;;
    slow)   export PROTOCOL_READER_UP="${TMPDIR:-/tmp}/protocol-reader-up.$$"
            trap 'rm -f "$PROTOCOL_READER_UP"' EXIT
            slow     | pype "$HERE/protocol.pype" ;;
    *)      echo "choices: clean, broken, slow"; exit 1 ;;
esac
