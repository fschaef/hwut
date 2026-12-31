#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:      "The removal faces: a test, or one choice, forgotten."
#     requirements:   ["services.remove.test"]
#     choices {
#         asking    { requirements: ["services.remove.asks"] }
#         choice    { requirements: ["services.remove.choice"] }
#         labels    { requirements: ["services.labels.follow"] }
#         refused   { requirements: ["services.face.refusal_by_name"] }
#         stain     { requirements: ["services.remove.takes_stain"] }
#         words     { requirements: ["services.remove.choice"] }
#         unknown   { requirements: ["services.remove.unknown_no_error"] }
#         untouched { requirements: ["services.remove.author_untouched"] }
#         whole     { }
#         files     { requirements: ["services.remove.test", "services.remove.choice"] }
#         unbooked  { }
#     }
# }
#
# ---------------------------------------------------------------------------
#
# THE 'hwut.remove' FACE -- a test, or one choice of it, forgotten.
# ONE WORD is a test, TWO are a test and a choice, as on every face
# (E-53); a third is refused rather than read as another test.
#
# whole       a test entire: its nominal, its candidate and every
#             sidecar, its book entry, its register id. What stood
#             before and after is listed, so the loss is on the page.
# unbooked    a test entire whose book is gone and whose application is
#             gone: its choices are read from the records lying there,
#             and none is stranded (E-127).
# choice      ONE choice gone, the test's other choice standing --
#             its nominal, its candidate, its book entry, and no more.
# untouched   the test application, the 'hwut.conf' and 'OUT/' are the
#             author's and are never touched.
# unknown     a test the book never knew: nothing to forget is not an
#             error, and the face says so.
# asking      without '--dont-ask' the whole list is shown and confirmed;
#             answering anything but yes removes nothing.
# stain       THE URGENT WAY OUT: a stained test removed, and running
#             again afterwards -- the stain went with the book entry.
# files       EVERY SUBJECT GOES, NOT stdout ALONE. A test with
#             'output: ["stdout", "result.json"]': one choice removed --
#             its nominal of 'result.json', the stamp, the book's row of
#             the file and its verdict go, the other choice's stand; then
#             the test entire. MEASURED before (2cdd8654):
#             'GOOD/<test>--<choice>.result.json' and the row
#             ';<choice>//result.json' stayed.
# refused     the doors: an unknown option, a directory that is not
#             there, an odd number of words in the choice form, and
#             the empty command line.
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)
export PYTHONPATH="$ROOT"
REMOVE="python3 -m hwut.services.remove"

RUN="python3 -m hwut.services.run"
STABILITY="python3 -m hwut.services.lib.run.stability"
unset NO_COLOR CI COLUMNS

WORK=$(mktemp -d "${TMPDIR:-/tmp}/tmp.XXXXXXXXXX")
trap 'rm -rf "$WORK"' EXIT
cd "$WORK"

#  THE TREE'S BOUNDARY. Every face ASCENDS collecting 'hwut.conf'
#  until it meets this file; a tree without one is refused, so a
#  fixture states its own. Empty says only 'the tree ends here'.
mkdir -p HWUT_ROOT
printf 'hwut {\n}\n' | python3 -m hwut.support.test_writing.python.fixture_root HWUT_ROOT/setup.conf

mask() {                # THE ELAPSED STAMP IS THE MACHINE'S. A run
                        # line carries 'hh:mm:ss' and a run that
                        # crosses a second prints a different one --
                        # which is how this suite convicted itself.
    sed -E 's/[0-9]{2}:[0-9]{2}:[0-9]{2}/hh:mm:ss/g'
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

standing() {            # <label> -- what the framework holds, sorted
    echo "$1 {"
    ( cd tree/suite/TEST \
      && find BOOK GOOD TMP/store -type f 2>/dev/null | sort \
         | sed 's/^/    /' )
    echo "    book: $(python3 -c "
from hwut.engine.bookkeeper.api import Bookkeeper
print(Bookkeeper('tree/suite/TEST').tests())")"
    echo "}"
}

fixture() {             # <choice-line...> -- one app, run and accepted
    mkdir -p tree/suite/TEST/GOOD
    printf 'hwut {\n    on_entry: "$(true)"\n    on_exit:  "$(true)"\n}\n' \
        > tree/suite/TEST/hwut.conf
    { echo '#!/bin/bash'
      printf '%s\n' "$@"
    } > tree/suite/TEST/test-app.sh
    chmod +x tree/suite/TEST/test-app.sh
    $RUN --directory=tree --silent > /dev/null 2>&1
    ( cd tree/suite/TEST && python3 -m hwut.services.lib.run.play --all --plain > /dev/null 2>&1 \
        ; python3 -m hwut.services.accept --force \
        > /dev/null 2>&1 )
    $RUN --directory=tree --timing --silent > /dev/null 2>&1
}

plain_app() { fixture '# @hwut { title: "Plain" }' \
                      'echo "steady line"' 'echo "<hwut-end>"'; }

choice_app() {
    fixture '# @hwut { title: "Two", choices: ["one", "two"] }' \
            'echo "line for $1"' 'echo "<hwut-end>"'
}

# ---------------------------------------------------------------------------
files_fixture() {       # one app, two choices, an extra output file each;
                        # accepted and run. ONE JOB: the two choices write
                        # one file name in one directory.
    mkdir -p tree/suite/TEST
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

case "$1" in


files)
    files_fixture
    echo "--- as accepted and run"
    files_state tree/suite/TEST
    echo "--- one choice removed: two"
    ( cd tree/suite/TEST && $REMOVE test-app.sh two --dont-ask ) > out.txt 2> err.txt
    echo "STATUS: $?"
    grep "forgotten" out.txt | sed 's/^/    /'
    files_state tree/suite/TEST
    echo "--- the test entire"
    ( cd tree/suite/TEST && $REMOVE test-app.sh --dont-ask ) > out.txt 2> err.txt
    echo "STATUS: $?"
    grep "forgotten" out.txt | sed 's/^/    /'
    files_state tree/suite/TEST
    ;;

labels)
    #  THE BOUNDARY RECORDS FOLLOW ('services/_follow.py', disc-8
    #  section 5): a dropped test's label entries drop with it,
    #  symmetric with the book and the register (E-12) -- a run named
    #  in 'HWUT_ROOT/labels.txt' but no longer offered would look merely
    #  unlabelled, which is the silent failure this forbids.
    choice_app
    python3 -m hwut.services.lib.labels.create concern \
        --glob "test-app.sh" --directory=tree > /dev/null
    echo "THE FILE, BEFORE {"; grep -v "^#" HWUT_ROOT/labels.txt \
        | sed 's/^/    /'; echo "}"
    echo "--- one choice forgotten: its entry alone drops"
    face $REMOVE --directory=tree/suite/TEST test-app.sh one --dont-ask
    echo "THE FILE {"; grep -v "^#" HWUT_ROOT/labels.txt \
        | sed 's/^/    /'; echo "}"
    echo "--- the whole test forgotten: the label empties, the file goes"
    face $REMOVE --directory=tree/suite/TEST test-app.sh --dont-ask
    if [ -f HWUT_ROOT/labels.txt ]; then echo "THE FILE: still stands"
    else echo "THE FILE: absent -- no label exists"; fi
    ;;

whole)
    #  Everything the framework recorded, gone.
    plain_app
    standing "BEFORE"
    face $REMOVE --directory=tree/suite/TEST test-app.sh --dont-ask
    standing "AFTER"
    ;;

unbooked)
    #  THE BOOK DOES NOT NAME THE CHOICES; the records lying there do.
    choice_app
    rm -f tree/suite/TEST/BOOK/book.csv tree/suite/TEST/test-app.sh
    standing "BEFORE"
    face $REMOVE --directory=tree/suite/TEST test-app.sh --dont-ask
    standing "AFTER"
    ;;

choice)
    #  One choice gone; the other stands, nominal and all.
    choice_app
    standing "BEFORE"
    face $REMOVE --directory=tree/suite/TEST test-app.sh one --dont-ask
    standing "AFTER"
    ;;

untouched)
    #  The author's own files are the author's.
    plain_app
    $REMOVE --directory=tree/suite/TEST test-app.sh --dont-ask > /dev/null
    echo "the application stands:  $([ -f tree/suite/TEST/test-app.sh ] \
        && echo True || echo False)"
    echo "the hwut.conf stands:    $([ -f tree/suite/TEST/hwut.conf ] \
        && echo True || echo False)"
    echo "it is still executable:  $([ -x tree/suite/TEST/test-app.sh ] \
        && echo True || echo False)"
    ;;

unknown)
    #  Nothing to forget is not an error.
    plain_app
    face $REMOVE --directory=tree/suite/TEST test-nobody.sh --dont-ask
    ;;

asking)
    #  Without '--dont-ask' it asks, and 'n' removes nothing.
    plain_app
    python3 -m hwut.support.test_writing.python.terminal_stdin 'n\n' $REMOVE --directory=tree/suite/TEST test-app.sh > out.txt 2>&1
    echo "STATUS: $?"
    echo "STDOUT {"; sed 's/^/    /' < out.txt; echo "}"
    standing "AFTER a refusal"
    ;;

stain)
    #  The urgent way out of a stain.
    fixture '# @hwut { title: "Flip" }' \
            'n=0' \
            '[ -f count.txt ] && n=$(cat count.txt)' \
            'echo $((n + 1)) > count.txt' \
            'if [ $((n % 2)) -eq 0 ]; then echo "steady line";' \
            'else echo "other line"; fi' \
            'echo "<hwut-end>"'
    $STABILITY --directory=tree --repeat=4 > /dev/null 2>&1
    echo "stained, so not run:"
    $RUN --directory=tree --plain > run.txt 2>&1
    echo "STATUS: $?"
    grep -E "UNSTABLE" run.txt | mask | sed 's/^/    /'
    echo "removed:"
    $REMOVE --directory=tree/suite/TEST test-app.sh --dont-ask > /dev/null 2>&1
    echo "    the stain went with the book: $(python3 -c "
from hwut.engine.bookkeeper.api import Bookkeeper
print(Bookkeeper('tree/suite/TEST').tests() == [])")"
    echo "runs again, with no history:"
    $RUN --directory=tree --plain > run.txt 2>&1
    echo "STATUS: $?"
    #  THE GOOD WENT WITH IT (E-41): no nominal, so the case is not
    #  run, and fails by name -- 'no GOOD file' (display D-32) -- rather
    #  than running into "GOOD missing".
    grep -E "no GOOD file" run.txt | mask | sed 's/^/    /'
    ;;

refused)
    #  Every door, by name.
    plain_app
    face $REMOVE --directory=tree/suite/TEST --sideways test-app.sh
    face $REMOVE --directory=nowhere test-app.sh
    face $REMOVE --directory=tree/suite/TEST
    face $REMOVE --directory=tree/suite/TEST test-app.sh one two
    ;;

words)
    #  THE WORD LAW (E-53): one is a test, two are a test and a
    #  choice, three are refused -- the reading that once forgot a
    #  whole test where one choice was meant.
    #
    #  WHAT IS SHOWN IS THE LAW, NOT THE STORE: the sidecars a run
    #  leaves differ between machines (a cadence is measured where the
    #  platform allows it), so this choice reads the BOOK's and the
    #  REGISTER's words and the nominals that stand, and never a file
    #  count.
    fixture '# @hwut { title: "Two", choices: ["one", "two"] }' \
            'echo "line $1"' 'echo "<hwut-end>"'
    echo "--- two words: the test and ITS CHOICE"
    $REMOVE --directory=tree/suite/TEST test-app.sh one --dont-ask \
        > out.txt 2> err.txt
    echo "STATUS: $?"
    grep -E "^  *(book entry|register):" out.txt | sed 's/^/    /'
    echo "--- the nominals that stand"
    ls tree/suite/TEST/GOOD | grep -v -e book.csv \
        | sed 's/^/    /'
    echo "--- three words: refused, and the way out named"
    $REMOVE --directory=tree/suite/TEST test-app.sh two extra --dont-ask \
        > out.txt 2> err.txt
    echo "STATUS: $?"
    grep -hE "REFUSED|usage:" out.txt err.txt | sed 's/^/    /'
    echo "--- the nominals that stand"
    ls tree/suite/TEST/GOOD | grep -v -e book.csv \
        | sed 's/^/    /'
    ;;

*)
    echo "no such choice: $1"
    exit 1 ;;
esac

#  THE CLOSING TOKEN, PRINTED BY THE SCRIPT ITSELF -- without it
#  'hwut.accept' refuses every candidate this suite ever produces.
echo "<hwut-end>"
