#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:      "The hwut.play face: run one test, show the reading"
#     requirements:   ["services.play.reading"]
#     choices {
#         build   { requirements: ["services.play.build_failure"] }
#         pyped   { requirements: ["services.play.views"] }
#         reading { }
#         refused { requirements: ["services.face.refusal_by_name", "services.face.choice_roster"] }
#         session { requirements: ["services.play.one_choice"] }
#         silent  { requirements: ["services.play.empty_explained"] }
#         solo    { requirements: ["services.play.one_choice", "services.face.choice_roster"] }
#         stderr  { requirements: ["services.play.stderr_view"] }
#         why     { requirements: ["services.play.empty_explained"] }
#     }
# }
#
# ---------------------------------------------------------------------------
#
# 'hwut.play <test-app> [<choice>]' -- run one test and display the
# READING of what it produced, under the TEST'S OWN setup (disc-4).
#
# pyped     THE THREE VIEWS. The default shows THE SUBJECT -- what
#           enters the comparator; '--raw' what the application
#           produced; '--pyped' what the pype made of it. Each is a
#           named region. A test WITH a pype shows three different
#           pictures; the middle one is what the filter did.
# session   ONE CHOICE OF AN APPLICATION THAT SERVES ITS CHOICES IN A SESSION
#           ('interactive: true'), its call stated for the directory
#           ('app_defaults { execute: ... }'): the call names no choice --
#           a run hands the choices over the session's port --, so a play
#           of ONE choice hands it over as the application's argument.
#           MEASURED before (main 5fe2b6ce; found by the agent of
#           intend/67 on 'haskell/TEST/test-space-iterator.hs product'):
#           the program was started without the choice, said 'a choice is
#           required' and nothing was recorded. 'hwut.run' was fine.
# reading   the test's declared tolerance governs, not the command
#           line's: a number is marked '{numeric}' where the
#           application declares a tolerance, and stands plain where
#           it declares none. THIS IS THE WHOLE POINT of the face.
# solo      an application offering ONE choice plays it unasked; one
#           offering SEVERAL and given none is REFUSED -- playing 'the
#           first' would run the author's program under a choice
#           nobody asked for.
# stderr    '--stderr' shows the error stream, MARKED as never tested
#           (E-5): seeing is not judging.
# build     a build that fails is the reason there is nothing to play;
#           its log is shown plainly and the face stops; nothing is
#           recorded. MEASURED 2026-10-22 before: play never built --
#           'EMPTY', a launch of the absent 'app' (E-165 made it build).
# silent    a choice producing nothing to read answers EMPTY -- and
#           says why (operations todo-21, C-1): the call, what PATH
#           resolved, containment, exit, the report, the channels.
# why       the two empties a person cannot tell apart from the word
#           alone: everything said on STDERR, exit 3 (the wrong-channel
#           hint), and a call whose first word PATH does not know.
# refused   by name: no such application, no such choice, an option
#           the face does not take, two words too many.
#
# PLAY RECORDS NOTHING, and the 'reading' choice proves it: the
# directory holds afterwards exactly what it held before.
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)
export PYTHONPATH="$ROOT"
export PATH="$ROOT/hwut/bin:$PATH"    # '#! /usr/bin/env hwut.pype'
FACE="python3 -m hwut.services.lib.run.play"
unset NO_COLOR CI COLUMNS
#  'sort' IN ONE ORDER on every system (macOS: 'hwut.conf' before 'TMP',
#  measured 2027-01-01, the choice 'reading').
export LC_ALL=C

WORK=$(mktemp -d "${TMPDIR:-/tmp}/tmp.XXXXXXXXXX")
trap 'rm -rf "$WORK"' EXIT
cd "$WORK"

mkdir -p HWUT_ROOT
printf 'hwut {\n}\n' | python3 -m hwut.support.test_writing.python.fixture_root HWUT_ROOT/setup.conf

face() {                # <args...> -- status, stdout, stderr
    $FACE "$@" --plain > out.txt 2> err.txt
    echo "STATUS: $?"
    #  THE MACHINE'S WORDS LEAVE THE PAGE: the work directory, a
    #  call's wall clock, and where PATH found an interpreter. The
    #  recording's tag (E-168) is a hash, said on its own page.
    echo "STDOUT {"; python3 -m hwut.auxiliary.shown_path '<work>' "$WORK" < out.txt \
                     | sed -E 's/wall [0-9.]+s/wall <t>s/;
                               s/\(digest: [A-Za-z0-9_-]+\)/(digest: <tag>)/;
                               s/^(  RESOLVED   [^ ]+ -> ).*/\1<path>/;
                               /^  RESOLVED +-> /d;
                               /^ +-> /d' \
                     | sed 's/^/    /'; echo "}"
    if [ -s err.txt ]; then
        #  THE SAME MASKS: a FAULT's process lines are talk (intend/55).
        echo "STDERR {"; python3 -m hwut.auxiliary.shown_path '<work>' "$WORK" < err.txt \
                         | sed -E 's/wall [0-9.]+s/wall <t>s/' \
                         | sed 's/^/    /'; echo "}"
    fi
}

standing() {            # what the directory holds -- play writes none of it
    echo "STANDING {"
    ( cd suite/TEST && find . -not -name "." | sed 's|^\./||' | sort \
      | sed 's/^/    /' )
    echo "}"
}

fixture() {             # one directory, applications written per choice
    mkdir -p suite/TEST/GOOD
    printf 'hwut {\n    on_entry: "$(true)"\n    on_exit:  "$(true)"\n}\n' \
        > suite/TEST/hwut.conf
}

app() {                 # <name> <header-tail> <body>
    printf '#! /bin/bash\n# @hwut { %s }\n%s\necho "<hwut-end>"\n' \
        "$2" "$3" > "suite/TEST/$1"
    chmod +x "suite/TEST/$1"
}

# ---------------------------------------------------------------------------
case "$1" in

reading)
    #  THE TEST'S OWN SETUP GOVERNS.
    fixture
    app test-loose.sh 'title: "L", tolerance { numeric_ratio: 0.01 }' \
        'echo "value 3.14159 done"'
    app test-exact.sh 'title: "E"' \
        'echo "value 3.14159 done"'
    echo "--- the application declares a tolerance: the number is marked"
    face --directory=suite/TEST test-loose.sh
    echo "--- the application declares none: it stands plain"
    face --directory=suite/TEST test-exact.sh
    echo "--- and PLAY RECORDED WHAT IT RAN, and nothing else (E-165):"
    standing
    ;;

pyped)
    #  THE VIEW THAT EARNS ITS KEEP: a pype is part of the test
    #  application, an artifact that may contain errors, and therefore
    #  part of the oracle. An author debugging one must see what it
    #  did to the stream.
    fixture
    printf '#! /bin/bash\n# @hwut { title: "P", pype: "./tidy.pype" }\necho "pid 41288 started"\necho "value 7"\necho "<hwut-end>"\n' \
        > suite/TEST/test-pyped.sh
    chmod +x suite/TEST/test-pyped.sh
    {
      echo '#! /usr/bin/env hwut.pype'
      echo 'on: <bol> "pid" <int> => {'
      echo '    print("pid <n> started")'
      echo '}'
      echo 'on: <else> => {'
      echo '    print(pype.line())'
      echo '}'
      echo 'on: <eof> => ignore;'
    } > suite/TEST/tidy.pype
    chmod +x suite/TEST/tidy.pype
    echo "--- all three views of a pyped test"
    face --directory=suite/TEST test-pyped.sh --raw --pyped
    echo "--- and where NO pype stands, the view says so"
    app test-plainly.sh 'title: "N"' 'echo "nothing filters me"'
    face --directory=suite/TEST test-plainly.sh --pyped
    ;;

session)
    fixture
    printf 'toolbox { starter { doc: "starts", probe: "$( true )", call: "env" } }\n' > HWUT_ROOT/toolbox.conf
    printf 'hwut {\n    app_defaults { execute: "%%( starter python3 ./%%.py )" }\n}\n' > suite/TEST/hwut.conf
    cat > suite/TEST/test-s.py <<'END'
#! /usr/bin/env python3
# @hwut { title: "S", choices: ["one", "two"], interactive: true }
import sys
from hwut.support.test_writing.python.hwut_runner import HwutRunner
HwutRunner(argv=sys.argv, title="S",
           choice_map={"one": lambda: print("the first"),
                       "two": lambda: print("the second")}).run()
END
    face --directory=suite/TEST test-s.py two \
        | grep -E "^STATUS|REQUEST|^         1 \||RECORDED|^ST[A-Z]* \{|^\}"
    ;;
solo)
    fixture
    app test-one.sh   'title: "One"'                  'echo "only"'
    app test-many.sh  'title: "Many", choices: ["a", "b"]' \
                      'echo "choice $1"'
    echo "--- one choice: played unasked"
    face --directory=suite/TEST test-one.sh
    echo "--- several, none named: refused, and they are listed"
    face --directory=suite/TEST test-many.sh
    echo "--- the selection is the WISH'S, so a glob works too"
    face --directory=suite/TEST "test-o*.sh"
    echo "--- named: played"
    face --directory=suite/TEST test-many.sh b
    ;;

stderr)
    fixture
    app test-noisy.sh 'title: "N"' \
        'echo "out"; echo "a warning" >&2'
    echo "--- by default the error stream is not shown"
    face --directory=suite/TEST test-noisy.sh
    echo "--- '--stderr' shows it, marked as never tested"
    face --directory=suite/TEST test-noisy.sh --stderr
    ;;

build)
    fixture
    printf '#! /bin/bash\n# @hwut { title: "B", build { framework: "make", target: "app" } }\necho "never reached"\necho "<hwut-end>"\n' \
        > suite/TEST/test-built.sh
    chmod +x suite/TEST/test-built.sh
    mkdir -p suite/TEST/BUILD/test-built.sh
    printf 'app:\n\t@echo "compiling"; echo "error: no such header" >&2; exit 1\n' \
        > suite/TEST/BUILD/test-built.sh/Makefile
    face --directory=suite/TEST test-built.sh
    ;;

silent)
    fixture
    printf '#! /bin/bash\n# @hwut { title: "S" }\nexit 0\n' \
        > suite/TEST/test-mute.sh
    chmod +x suite/TEST/test-mute.sh
    face --directory=suite/TEST test-mute.sh
    ;;

why)
    fixture
    printf '#! /bin/bash\n# @hwut { title: "W" }\necho "all of it on stderr" >&2\nexit 3\n' \
        > suite/TEST/test-wrong.sh
    printf '# @hwut {\n#     title:   "G"\n#     execute: "$( no-such-tool-xyz test-gone.sh )"\n# }\necho hi\n' \
        > suite/TEST/test-gone.sh
    chmod +x suite/TEST/test-wrong.sh
    face --directory=suite/TEST test-wrong.sh
    face --directory=suite/TEST test-gone.sh
    ;;

refused)
    fixture
    app test-here.sh 'title: "H"' 'echo "hi"'
    echo "--- no such application"
    face --directory=suite/TEST test-nowhere.sh
    echo "--- no such choice"
    face --directory=suite/TEST test-here.sh nochoice
    echo "--- an option the face does not take"
    face --directory=suite/TEST test-here.sh --sideways
    echo "--- two words too many"
    face --directory=suite/TEST test-here.sh a b
    echo "--- no application named at all"
    face --directory=suite/TEST
    ;;

*)
    echo "no such choice: $1"
    exit 1 ;;
esac

#  THE CLOSING TOKEN, PRINTED BY THE SCRIPT ITSELF -- without it
#  'hwut.accept' refuses every candidate this suite ever produces.
echo "<hwut-end>"
