#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title: "A tool in a place whose probe is a NAME: looked for where it runs, once a case is red"
#     choices {
#         missing   { requirements: ["engine.platforms.probe_name_looked_for_inside"] }
#         inside    { requirements: ["engine.platforms.probe_name_looked_for_inside"] }
#         outside   { requirements: ["engine.platforms.probe_name_looked_for_inside"] }
#         several   { requirements: ["engine.platforms.probe_name_looked_for_inside"] }
#         nearest   { requirements: ["engine.platforms.probe_name_looked_for_inside"] }
#         no-shell  { requirements: ["engine.platforms.probe_name_looked_for_inside"] }
#         library   { requirements: ["engine.platforms.probe_name_looked_for_inside"] }
#         asked     { requirements: ["engine.platforms.probe_name_looked_for_inside"] }
#     }
# }
#
# ---------------------------------------------------------------------------
#
# THE LIST OF ERRORS, D-147. A case takes 'bench.scope' and calls 'scope-ctl'.
# Where that program is missing, the case is no result: untested, exit 4,
# nothing booked -- as for a tool outside a place.
# MEASURED before (main 4f659e0b): a probe that is a name was taken to answer;
# the case was '[FAIL]', exit 1, and 'false' in the book.
#
# WHERE A NAME IS LOOKED FOR: inside the place, by its start word 'execute'; of
# a place without one, by that of the nearest place around it; where there is
# none, on this machine. 'execute' itself is the door: this machine starts it, and
# looks for its program here ('env').
#
# 'bench' is entered by 'env PATH=<inside>': it has its own programs, as a
# container has, and not those of this machine.
#
# missing   the program is nowhere: untested, the NOTE names it.
# inside    it is inside, and not on this machine's PATH: found; the case is red
#           by itself -- FAIL, exit 1, booked.
# outside   it is on this machine's PATH, and not inside: missing.
# several   a list of two names, one of them missing: that one is named.
# nearest   'lab.bench' has a 'launch' and no 'execute', 'lab' has one: looked
#           for inside 'lab'. Then 'bench' alone, without 'execute': looked
#           for on this machine, where it is.
# no-shell  a place without 'sh': the name cannot be looked for; the NOTE says
#           so, and what to write.
# library   'library:<x>' likewise (ruled 2027-01-02): what runs in a container
#           takes its library from there. Inside, and not here: found -- FAIL.
#           Here, and not inside: missing. Here is 'HWUT_LIBSCOPE', inside a
#           loader's list ('ldconfig -p') that has it or not. Last, a place whose
#           door is 'env', the form that 'hwut.support <language>-vterm'
#           writes: inside is this machine.
# asked     'hwut.tools.probe' looks for the names too.
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
export PYTHONPATH=$(cd "$HERE/../../.." && pwd)
unset NO_COLOR CI COLUMNS

WORK=$(mktemp -d "${TMPDIR:-/tmp}/tmp.XXXXXXXXXX")
trap 'rm -rf "$WORK"' EXIT
mkdir "$WORK/inside" "$WORK/outside" "$WORK/root"
cd "$WORK/root"
ENTER="env PATH=$WORK/inside"
export PATH="$WORK/outside:$PATH"

program() {             # <place> <name> <text> -- a program of it
    printf '#! /bin/sh\n%s\n' "$3" > "$WORK/$1/$2"
    chmod +x "$WORK/$1/$2"
}

project() {             # <the toolbox> -- one test that takes 'scope', red
    mkdir -p HWUT_ROOT a/TEST/GOOD
    printf 'hwut { }\n' \
        | python3 -m hwut.support.test_writing.python.fixture_root HWUT_ROOT/setup.conf
    printf 'toolbox {\n%s\n}\n' "$1" > HWUT_ROOT/toolbox.conf
    printf '#! /bin/sh\n# @hwut { title: "x", tools: ["%s"], execute: "%%( %s ./test-x.sh )" }\nscope-ctl\necho "<hwut-end>"\n' \
           "$2" "$3" > a/TEST/test-x.sh
    chmod +x a/TEST/test-x.sh
    printf 'measured\n<hwut-end>\n' > a/TEST/GOOD/test-x.sh.txt
}

bench() {               # <probe of 'scope'> -- the place with its start word
    project "bench { doc: \"a bench\", toolbox {
        scope   { probe: $1 }
        execute { probe: \"env\", call: \"$ENTER\" } } }" \
        bench.scope bench.execute
}

run() {                 # -- the run: its exit, its count, its NOTE, its book
    echo "\$ hwut.run"
    python3 -m hwut.services.run --plain --jobs=1 > "$WORK/out.txt" 2>&1
    echo "    EXIT: $?"
    shown
    echo "    BOOK: $(cat a/TEST/BOOK/*.csv 2>/dev/null | grep -c ';false;')"
}

shown() {               # -- the lines that matter, without facts of the day
    grep -E "^(NOTE|REFUSED|ERROR|RESULTS| +=> )|\[(FAIL|UNTESTED)\]|tool '|NO ANSWER|  ready|  a tool" "$WORK/out.txt" \
        | grep -v "^NOTE: verdicts for" \
        | sed -e 's/, [0-9.]* \[sec\].*//' -e 's/ *||[0-9]*$//' \
              -e "s#$WORK#<work>#g" -e 's/^/    /'
}

program inside sh 'exec /bin/sh "$@"'
case "$1" in
    missing)
        bench '"scope-ctl"'
        run ;;
    inside)
        program inside scope-ctl 'echo another'
        bench '"scope-ctl"'
        echo "on this machine: $(command -v scope-ctl || echo no)"
        run ;;
    outside)
        program outside scope-ctl 'echo measured'
        bench '"scope-ctl"'
        echo "on this machine: $(command -v scope-ctl > /dev/null && echo yes)"
        run ;;
    several)
        program inside scope-id 'echo 7'
        bench '[ "scope-id", "scope-ctl" ]'
        run ;;
    nearest)
        project "lab { doc: \"a lab\", toolbox {
            execute { probe: \"env\", call: \"$ENTER\" }
            bench   { probe: \"env\", launch: \"\$( true )\", alive: \"\$( true )\"
                      toolbox { scope { probe: \"scope-ctl\", call: \"$ENTER\" } } } } }" \
            lab.bench.scope lab.bench.scope
        program outside scope-ctl 'echo another'
        run
        rm -r a
        project "bench { doc: \"a bench\", probe: \"env\"
            launch: \"\$( true )\", alive: \"\$( true )\"
            toolbox { scope { probe: \"scope-ctl\", call: \"env\" } } }" \
            bench.scope bench.scope
        run ;;
    no-shell)
        rm "$WORK/inside/sh"
        bench '"scope-ctl"'
        run ;;
    library)
        ln -s "$(command -v grep)" "$WORK/inside/grep"
        printf '#! /bin/sh\nexit 1\n' > "$WORK/inside/printenv"
        chmod +x "$WORK/inside/printenv"
        bench '"library:scope"'
        program inside ldconfig 'echo "libscope.so.0 => /lib/libscope.so.0"'
        echo "-- inside, and not here"
        run
        rm -r a/TEST/BOOK
        program inside ldconfig 'echo "libother.so.0 => /lib/libother.so.0"'
        export HWUT_LIBSCOPE=/lib/libscope.so.0
        echo "-- here, and not inside"
        run
        rm -r a
        ENTER=env
        bench '"library:scope"'
        echo "-- the door is 'env': inside is this machine, and it is here"
        run ;;
    asked)
        program inside scope-id 'echo 7'
        bench '[ "scope-id", "scope-ctl" ]'
        echo "\$ hwut.tools.probe"
        python3 -m hwut.services._launch hwut.services.lib.tools.probe > "$WORK/out.txt" 2>&1
        echo "    EXIT: $?"
        sed -e "s#$WORK#<work>#g" -e 's/^/    /' "$WORK/out.txt" ;;
esac
echo "<hwut-end>"
