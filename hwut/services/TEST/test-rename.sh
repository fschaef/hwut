#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:      "The rename face: the boundary records follow the name."
#     requirements:   ["services.rename.follows_name"]
#     choices {
#         labels { requirements: ["services.labels.follow", "services.rename.follows_name", "services.rename.collision_refused"] }
#         across { requirements: ["services.rename.across_directories", "services.labels.follow", "services.move_is_rename"] }
#         notes  { requirements: ["services.rename.says_never_edits"] }
#         files  { requirements: ["services.rename.follows_name", "services.rename.across_directories",
#                                 "engine.bookkeeper.verdict_names_its_run"] }
#     }
#     tolerance { eq_pattern: ["-- [0-9]+ file\\(s\\)"] }
# }
#
# ---------------------------------------------------------------------------
#
# 'hwut.rename' AND 'hwut.move', ON THE BOUNDARY RECORDS
# ('services/_follow.py', disc-8 section 5) AND ACROSS A DIRECTORY
# (E-46). The directory-local mechanics -- nominals, candidates, the
# book, the register -- are exercised under the bookkeeper's own
# suites; THIS suite watches the records at the tree's boundary follow
# the new name: a label keyed by a name that has changed loses a
# member SILENTLY, and the member is not missing, it is UNLABELLED,
# which looks exactly like never having been labelled.
#
# labels     a whole test renamed: every entry re-keys; a choice
#            renamed ('<app> <choice> -to <choice'>'): its one entry
#            follows; the file stays sorted and elided. A fresh name
#            standing in the STORE is the face's own refusal; one
#            standing only in the FILE -- a stale entry -- is a FAULT,
#            not a merge, and the file is left as it stood.
# notes      READ AND SAY, NEVER EDIT (E-48): the application under
#            the old name, the '@hwut' block still declaring the old
#            choice, a 'hwut.conf' apps section naming the old name --
#            each a telegraphic NOTE before 'Proceed?'; '--no-warning'
#            drops them, '--silent' everything but a refusal; a file
#            under BOTH names is refused.
# across     a test carried into another directory: the entries
#            re-key to the new path under the same boundary; the
#            target register issues fresh ids, the source retires;
#            'hwut.move' says the same in two words. A target that is
#            no test directory ('-to ../x.sh') and a name starting with
#            '.' are refused, nothing carried (B-13, exploration R-106;
#            MEASURED before: the nominal and the book entry carried
#            into the tree's root).
# files      EVERY SUBJECT FOLLOWS, NOT stdout ALONE. A test with
#            'output: ["stdout", "result.json"]': a choice renamed, the
#            test renamed, the test carried into another directory -- each
#            time the nominal of 'result.json', its stamp, the book's row
#            of the file and its verdict go with the name; in the other
#            directory the row of a file gets no id, and the next run is
#            green. MEASURED before (2cdd8654): 'GOOD/<test>.result.json'
#            stayed under the old name; the report said ok, the gate GO,
#            the next run "no GOOD file"; and carried into another
#            directory the file's row got an id like a choice.
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)
export PYTHONPATH="$ROOT"
RUN="python3 -m hwut.services.run"
RENAME="python3 -m hwut.services.rename"
MOVE="python3 -m hwut.services.move"
unset NO_COLOR CI COLUMNS

WORK=$(mktemp -d "${TMPDIR:-/tmp}/tmp.XXXXXXXXXX")
trap 'rm -rf "$WORK"' EXIT
cd "$WORK"

mkdir -p HWUT_ROOT
printf 'hwut {\n}\n' | python3 -m hwut.support.test_writing.python.fixture_root HWUT_ROOT/setup.conf

register_of() {         # <TEST dir> -- the register, through the
                        # bookkeeper's door: the book IS the register
                        # (B-13), and nothing here reads a file of its own
    python3 -c "from hwut.engine.bookkeeper.api import Bookkeeper
print(Bookkeeper('$1').register_text(), end='')"
}

face() {                # <command> <args...> -- status and stdout
    local command="$1"; shift
    $command "$@" > out.txt 2> err.txt
    echo "STATUS: $?"
    echo "STDOUT {"
    sed 's/^/    /' < out.txt
    echo "}"
    if [ -s err.txt ]; then
        echo "STDERR {"; sed 's/^/    /' < err.txt; echo "}"
    fi
}

the_file() {
    if [ -f HWUT_ROOT/labels.txt ]; then
        echo "THE FILE {"; grep -v "^#" HWUT_ROOT/labels.txt \
            | sed 's/^/    /'; echo "}"
    else
        echo "THE FILE: absent -- no label exists"
    fi
}

fixture() {             # one app with two choices, run and accepted
    mkdir -p tree/suite/TEST/GOOD
    printf 'hwut {\n    on_entry: "$(true)"\n    on_exit:  "$(true)"\n}\n' \
        > tree/suite/TEST/hwut.conf
    { echo '#!/bin/bash'
      echo '# @hwut { title: "Two", choices: ["one", "two"] }'
      echo 'echo "line for $1"'
      echo 'echo "<hwut-end>"'
    } > tree/suite/TEST/test-app.sh
    chmod +x tree/suite/TEST/test-app.sh
    $RUN --directory=tree --silent > /dev/null 2>&1
    ( cd tree/suite/TEST && python3 -m hwut.services.lib.run.play --all --plain > /dev/null 2>&1 \
        ; python3 -m hwut.services.accept --force \
        > /dev/null 2>&1 )
}


files_fixture() {       # one app, two choices, an extra output file each;
                        # accepted and run. ONE JOB: the two choices write
                        # one file name in one directory.
    mkdir -p tree/suite/TEST tree/other/TEST
    { echo '#!/bin/bash'
      echo '# @hwut { title: "Files", choices: ["one", "two"], output: ["stdout", "result.json"] }'
      echo "printf '{\"n\": 1}' > result.json"
      echo 'echo "line"'               # NOT its choice's name: a choice is
      echo 'echo "<hwut-end>"'         # renamed below, the nominal stays true
    } > tree/suite/TEST/test-app.sh
    chmod +x tree/suite/TEST/test-app.sh
    ( cd tree/suite/TEST \
      && for choice in one two; do
             "$ROOT/hwut/bin/hwut.play" test-app.sh $choice > /dev/null 2>&1
             "$ROOT/hwut/bin/hwut.accept" test-app.sh $choice > /dev/null 2>&1
         done
      $RUN --jobs=1 --silent > /dev/null 2>&1 )
}

files_state() {         # <TEST dir> -- the nominals, the candidates' stamps,
                        # the book's rows, the verdicts by name
    echo "    $1 {"
    echo "        GOOD:     $(cd $1 && ls GOOD 2> /dev/null | tr '\n' ' ')"
    echo "        stamps:   $(cd $1 && ls TMP/store 2> /dev/null | grep '\.when$' | tr '\n' ' ')"
    echo "        book:     $(grep -v '^#' $1/BOOK/book.csv 2> /dev/null | tail -n +2 | tr '\n' ' ')"
    echo "        verdicts: $(cut -d';' -f1,2,4 $1/BOOK/hwut-verdicts.csv 2> /dev/null | tail -n +2 | tr '\n' ' ')"
    echo "    }"
}

# ---------------------------------------------------------------------------
case "$1" in

files)
    files_fixture
    echo "--- as accepted and run"
    files_state tree/suite/TEST
    echo "--- a choice renamed: two -> second"
    sed -i.bak 's/"one", "two"/"one", "second"/' tree/suite/TEST/test-app.sh && rm -f tree/suite/TEST/test-app.sh.bak
    ( cd tree/suite/TEST && $RENAME test-app.sh two -to second --dont-ask ) \
        > out.txt 2> err.txt
    echo "STATUS: $?"
    sed -n '/^test-app.sh two -> /,$p' out.txt | grep "result.json" | sed 's/^/    /'
    files_state tree/suite/TEST
    echo "--- the test renamed: test-app.sh -> test-fresh.sh"
    mv tree/suite/TEST/test-app.sh tree/suite/TEST/test-fresh.sh
    ( cd tree/suite/TEST && $RENAME test-app.sh -to test-fresh.sh --dont-ask ) \
        > out.txt 2> err.txt
    echo "STATUS: $?"
    files_state tree/suite/TEST
    echo "--- the test carried into another directory"
    mv tree/suite/TEST/test-fresh.sh tree/other/TEST/test-fresh.sh
    ( cd tree/suite/TEST \
      && $RENAME test-fresh.sh -to ../../other/TEST/test-fresh.sh --dont-ask ) \
        > out.txt 2> err.txt
    echo "STATUS: $?"
    files_state tree/suite/TEST
    files_state tree/other/TEST
    echo "--- the next run there"
    ( cd tree/other/TEST && $RUN --jobs=1 --plain --no-colour 2>&1 ) \
        | grep "^RESULTS" | sed -E 's/, [0-9.]+ \[sec\].*//'
    files_state tree/other/TEST
    ;;

labels)
    fixture
    python3 -m hwut.services.lib.labels.create concern \
        --glob "test-app.sh" --directory=tree > /dev/null
    python3 -m hwut.services.lib.labels.create x/slow \
        --glob "test-app.sh one" --directory=tree > /dev/null
    the_file
    echo "--- the whole test renamed: every entry follows"
    ( cd tree/suite/TEST \
      && python3 -m hwut.support.test_writing.python.terminal_stdin 'y\n' $RENAME test-app.sh -to test-fresh.sh ) \
        > out.txt 2> err.txt
    echo "STATUS: $?"
    grep -E "labels|book entry" out.txt | sed 's/^/    /'
    the_file
    echo "--- one choice renamed: its one entry follows"
    ( cd tree/suite/TEST \
      && python3 -m hwut.support.test_writing.python.terminal_stdin 'y\n' $RENAME test-fresh.sh one -to first ) \
        > out.txt 2> err.txt
    echo "STATUS: $?"
    grep -E "labels" out.txt | sed 's/^/    /'
    the_file
    echo "--- a fresh name that stands in the STORE: the face's own door"
    ( cd tree/suite/TEST \
      && python3 -m hwut.support.test_writing.python.terminal_stdin 'y\n' $RENAME test-fresh.sh first -to two ) \
        > out.txt 2> err.txt
    echo "STATUS: $?"
    grep -hE "labels|REFUSED" out.txt err.txt | sed 's/^/    /'
    echo "--- a fresh name that stands only in the FILE: a fault, not a merge"
    mkdir -p HWUT_ROOT
    echo "./tree/suite/TEST/test-fresh.sh stale : concern" \
        >> HWUT_ROOT/labels.txt
    ( cd tree/suite/TEST \
      && python3 -m hwut.support.test_writing.python.terminal_stdin 'y\n' $RENAME test-fresh.sh first -to stale ) \
        > out.txt 2> err.txt
    echo "STATUS: $?"
    grep -E "labels" out.txt | sed 's/^/    /'
    the_file
    ;;

across)
    fixture
    mkdir -p tree/other/TEST
    cp tree/suite/TEST/hwut.conf tree/other/TEST/
    python3 -m hwut.services.lib.labels.create concern \
        --glob "test-app.sh" --directory=tree > /dev/null
    the_file
    echo "--- carried into another directory: the entries follow the path"
    ( cd tree && python3 -m hwut.support.test_writing.python.terminal_stdin \
          'y\n' $RENAME suite/TEST/test-app.sh -to other/TEST/test-moved.sh ) \
        > out.txt 2> err.txt
    echo "STATUS: $?"
    grep -E "labels|book entry|register|coverage" out.txt | sed 's/^/    /'
    the_file
    echo "--- the source register retired the id; the target issued afresh"
    register_of tree/suite/TEST | sed -n '/^A:/p;/^C:/p' | sed 's/^/    suite: /'
    register_of tree/other/TEST | sed -n '/^A:/p;/^C:/p' | sed 's/^/    other: /'
    echo "--- 'hwut.move' INTO a directory, two words"
    ( cd tree && python3 -m hwut.support.test_writing.python.terminal_stdin 'y\n' $MOVE other/TEST/test-moved.sh suite/TEST/ ) \
        > out.txt 2> err.txt
    echo "STATUS: $?"
    grep -E "labels|register" out.txt | sed 's/^/    /'
    the_file
    echo "--- a choice never crosses"
    ( cd tree && $RENAME suite/TEST/test-moved.sh one -to other/TEST/x ) \
        > out.txt 2> err.txt
    echo "STATUS: $?"
    grep -hE "REFUSED" out.txt err.txt | sed 's/^/    /'
    echo "--- no test directory, a hidden name: refused, nothing carried"
    for to in ../x.sh .hidden.sh; do
        ( cd tree/suite/TEST && $RENAME test-moved.sh -to $to --dont-ask ) \
            > out.txt 2> err.txt
        echo "STATUS: $?"
        grep -hE "REFUSED" out.txt err.txt | sed 's/^/    /'
    done
    #  NOT 'ls' OF WHAT IS ABSENT: its words and their order are the
    #  system's (macOS: "ls: tree/GOOD: No such ...", that one first).
    for directory in tree/suite/GOOD tree/GOOD; do
        [ -e $directory ] && ls $directory | sed 's/^/    /' \
            || echo "    $directory: absent"
    done
    ;;

notes)
    fixture
    printf 'hwut {\n    on_entry: "$(true)"\n    on_exit:  "$(true)"\n    apps {\n        "test-app.sh" { title: "T", choices: ["one", "two"] }\n    }\n}\n' \
        > tree/suite/TEST/hwut.conf
    echo "--- the application under the OLD name, a conf section naming it"
    ( cd tree/suite/TEST && $RENAME test-app.sh -to test-fresh.sh --dont-ask ) \
        > out.txt 2> err.txt
    echo "STATUS: $?"
    grep -hE "^NOTE" out.txt err.txt | sed 's/^/    /'
    echo "--- the author moved the file; a choice renamed: the block still declares 'one'"
    ( cd tree/suite/TEST && mv test-app.sh test-fresh.sh \
      && $RENAME test-fresh.sh one -to first --dont-ask ) > out.txt 2> err.txt
    echo "STATUS: $?"
    grep -hE "^NOTE" out.txt err.txt | sed 's/^/    /'
    echo "--- --no-warning: the same disagreement, unsaid"
    ( cd tree/suite/TEST && $RENAME test-fresh.sh -to test-final.sh --dont-ask --no-warning ) \
        > out.txt 2> err.txt
    echo "STATUS: $?  NOTE lines: $(cat out.txt err.txt | grep -c '^NOTE')"
    echo "--- --silent: nothing but a refusal"
    ( cd tree/suite/TEST && $RENAME test-final.sh -to test-quiet.sh --dont-ask --silent ) \
        > out.txt 2> err.txt
    echo "STATUS: $?  lines: $(wc -l < out.txt)"
    echo "--- under BOTH names: refused before anything moves"
    ( cd tree/suite/TEST && cp test-fresh.sh test-quiet.sh \
      && $RENAME test-fresh.sh -to test-quiet.sh --dont-ask ) > out.txt 2> err.txt
    echo "STATUS: $?"
    grep -hE "REFUSED" out.txt err.txt | sed 's/^/    /'
    ;;

*)
    echo "no such choice: $1"
    exit 1 ;;
esac
echo "<hwut-end>"
