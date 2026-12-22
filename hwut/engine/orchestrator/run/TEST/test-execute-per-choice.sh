#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:        "A choice's own 'execute' is the call that runs"
#     requirements: ["engine.orchestrator.exploration.execute_stated"]
#     choices:      ["own", "root", "none", "play", "variant", "coverage"]
# }
#
# ---------------------------------------------------------------------------
#
# 'execute' is an ordinary test parameter, at the root and per choice
# (exploration RATIONALE R-68).
#
# MEASURED BEFORE (e441d02f, intend/66): every choice ran the call of the
# FIRST CHOICE BY NAME. The configuration shown was the right one, so
# nothing but the run itself could tell.
#
# THIS PAGE READS WHAT RAN. The program under test appends the words it
# was started with to 'ran.log', and only that file is printed; the last
# word is the choice, appended by hwut.
#
# CHOICES:
#   own        each choice states its call             -> each runs its own
#   root       root states one, 'b' its own            -> 'a' root's, 'b' own
#   none       'a' states a call, 'b' and no root does -> 'b' by its language
#   play       'own', through 'hwut.play'
#   variant    a selected variant states a call        -> it wins everywhere
#   coverage   'own', through 'hwut.cov.run'. The program is called by its
#              own name: coverage.py takes the first word of the call for
#              the script, and 'python3' is none.
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
export PYTHONPATH=$(cd "$HERE/../../../../.." && pwd)
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
cd "$WORK"
mkdir -p HWUT_ROOT TEST/GOOD

root() {                # words of the root's 'setup.conf'
    printf 'hwut {\n%s\n}\n' "$1" \
      | python3 -m hwut.support.test_writing.python.fixture_root HWUT_ROOT/setup.conf
}

page() {                # header words: the program that notes how it was called
    cat > TEST/test-p.py <<EOF
#! /usr/bin/env python3
# @hwut { title: "P"
$(printf '%s\n' "$1" | sed 's/^/# /')
# }
import sys
with open("ran.log", "a") as log: log.write(" ".join(sys.argv[1:]) + "\n")
print("<hwut-end>")
EOF
    chmod +x TEST/test-p.py
    for choice in a b; do echo "<hwut-end>" > "TEST/GOOD/test-p.py--$choice.txt"; done
}

face() {                # face, words: called silently in 'TEST'
    ( cd TEST; python3 -m "$@" > ../face.log 2>&1 )
}

ran() {                 # what ran, in the order of the choices
    if [ -f TEST/ran.log ]; then sed 's/^/RAN: /' TEST/ran.log
    else echo "NOTHING RAN"; cat face.log; fi
}

OWN='choices { a { execute: "$( python3 test-p.py mode=1 )" }
          b { execute: "$( python3 test-p.py mode=2 )" } }'
RUN="hwut.services.run --plain --jobs=1 --deterministic"

root ''
case "$1" in
own)       page "$OWN"; face $RUN ;;
root)      page 'execute: "$( python3 test-p.py root )"
choices { a { }
          b { execute: "$( python3 test-p.py own )" } }'
           face $RUN ;;
none)      page 'choices { a { execute: "$( python3 test-p.py own )" }
          b { } }'
           face $RUN ;;
play)      page "$OWN"
           face hwut.services.lib.run.play test-p.py a
           face hwut.services.lib.run.play test-p.py b ;;
variant)   root 'variant_group { g { v { execute: "$( python3 test-p.py variant )" } } }'
           page "$OWN"; face $RUN --variant=v ;;
coverage)  root 'language-setup { python { extensions: [".py"], interpreter: "$( python3 )", coverage: "coverage" } }'
           page "${OWN//python3 test-p.py/./test-p.py}"
           face $RUN; rm TEST/ran.log
           face hwut.services.lib.cov.run --plain --dont-ask --jobs=1 ;;
esac
ran
echo "<hwut-end>"
