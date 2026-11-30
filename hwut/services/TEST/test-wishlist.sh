#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title      = "The hwut.report.list face: the list, printed and spent."
#     features   = ["services.report.list_print"]
#     choices {
#         dirs         { features = ["services.wish.dir_rules"] }
#         elided       { features = ["services.wish.wishlist_elided"] }
#         empty        { features = ["services.face.empty_said"] }
#         labels       { features = ["services.wish.label_silence"] }
#         print        { }
#         refused      { features = ["services.face.refusal_by_name"] }
#         roundtrip    { features = ["services.wish.wishlist_file"] }
#         select       { features = ["services.wish.glob"] }
#         "short-form" { features = ["services.wish.short_form"] }
#         spent        { features = ["services.wish.wishlist_file"] }
#         travels      { features = ["services.wish.wishlist_file"] }
#     }
# }
#
# ---------------------------------------------------------------------------
#
# THE 'hwut.report.list' FACE AND THE '--wishlist' KEYWORD -- the list,
# printed and spent.
#
# print       every case the wish selects, one wishlist line each, in
#             walk order; a choice-less test prints its file alone.
# short-form  the short form of HWUT 1.0: bare words are targets,
#             the first naming files, each further one a choice --
#             sugar for '--glob', so the two spell one selection.
# labels      the silence is THE WISH'S (disc-8): a bare
#             'hwut.report.list' does not print what the standard label
#             silences, so its output and 'hwut.run --wishlist' of it
#             select ONE set and the disc-5 round trip closes over
#             labels too; '--label' lifts and composes.
# elided      a SORTED list may elide (disc-8): ':/' dittos the
#             previous line's directory, ':/:' its file, a choice
#             following; the reader takes both forms, and a ditto
#             with no predecessor is refused by name.
# select      the wish narrows it: a bare name across every directory,
#             a PATH-BEARING glob across the tree, a path and a choice.
# roundtrip   THE POINT: print to a file, comment a line out, read it
#             back -- what returns is what was left standing.
# travels     a list living INSIDE the subtree it describes: its './'
#             is its OWN directory, so it reads back the same wherever
#             the run is rooted.
# spent       'hwut.run --wishlist' runs exactly the listed cases and
#             nothing else.
# dirs        '--dir' and '--exclude-dir' by grep's rule: read in order,
#             the LAST matching decides; none matching, a directory is
#             wanted unless the first rule is a '--dir'.
# refused     a wishlist that is not there; '--wishlist' with no file;
#             an unknown option; a directory that is not there.
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)
export PYTHONPATH="$ROOT"
FACE="python3 -m hwut.services.lib.report.list"
RUN="python3 -m hwut.services.run"
unset NO_COLOR CI COLUMNS

case "$1" in
    --hwut-info)
        echo "The hwut.report.list face: the list, printed and spent.;"
        echo "CHOICES: dirs, print, select, roundtrip, travels, spent, empty, elided, labels, short-form, refused;"
        exit 0 ;;
esac

WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
cd "$WORK"

#  THE TREE'S BOUNDARY. Every face ASCENDS collecting 'hwut.conf'
#  until it meets this file; a tree without one is refused, so a
#  fixture states its own. Empty says only 'the tree ends here'.
mkdir -p HWUT_ROOT
printf 'hwut {\n}\n' > HWUT_ROOT/setup.conf

face() {                # <args...> -- status and stdout
    $FACE "$@" > out.txt 2> err.txt
    echo "STATUS: $?"
    echo "STDOUT {"; sed 's/^/    /' < out.txt; echo "}"
    if [ -s err.txt ]; then
        echo "STDERR {"; sed 's/^/    /' < err.txt; echo "}"
    fi
}

fixture() {             # three directories, two apps each
    for where in messaging/queue messaging/net storage; do
        mkdir -p "tree/$where/TEST/GOOD"
        printf 'hwut {\n    on_entry = "true"\n    on_exit  = "true"\n}\n' \
            > "tree/$where/TEST/hwut.conf"
        printf '#!/bin/bash\n# @hwut { title = "A"  choices = ["one", "two"] }\necho "line $1"\necho "<hwut-end>"\n' \
            > "tree/$where/TEST/test-a.sh"
        printf '#!/bin/bash\n# @hwut { title = "B" }\necho "b"\necho "<hwut-end>"\n' \
            > "tree/$where/TEST/test-b.sh"
        chmod +x "tree/$where/TEST/"*.sh
    done
}

# ---------------------------------------------------------------------------
case "$1" in

print)
    #  Everything, in walk order; the choice-less test prints bare.
    fixture
    face --directory=tree
    ;;

select)
    #  The wish narrows it, three ways.
    fixture
    echo "--- a bare name, matched in every directory"
    face --directory=tree --glob "test-b.sh"
    echo "--- a PATH-BEARING glob, across the tree"
    face --directory=tree --glob "messaging/**/test-a.sh"
    echo "--- a path AND a choice"
    face --directory=tree --glob "messaging/queue/TEST/test-a.sh one"
    ;;

roundtrip)
    #  Print, comment a line out, read it back. The list is kept where
    #  it was printed: its './' is the caller's directory (E-239).
    fixture
    $FACE --directory=tree --glob "messaging/**/test-a.sh" \
        > messaging.txt
    sed -i '1i # the messaging quick check -- kept by hand' \
        messaging.txt
    sed -i 's|^\./tree/messaging/net/TEST/test-a.sh two|# ./tree/messaging/net/TEST/test-a.sh two   -- too slow|' \
        messaging.txt
    echo "THE FILE {"; sed 's/^/    /' < messaging.txt; echo "}"
    echo "READ BACK:"
    face --directory=tree --wishlist messaging.txt
    ;;

travels)
    #  A list inside the subtree it describes: './' is its OWN ground.
    fixture
    $FACE --directory=tree --glob "messaging/queue/**" \
        | sed 's|^\./tree/messaging/queue/|./|' > tree/messaging/queue/list.txt
    echo "THE FILE, beside the tests it names {"
    sed 's/^/    /' < tree/messaging/queue/list.txt
    echo "}"
    echo "READ BACK from the root:"
    face --directory=tree --wishlist tree/messaging/queue/list.txt
    ;;

spent)
    #  'hwut.run --wishlist' runs exactly those, and nothing else.
    #  EVERY case gets its nominal, so every case COULD run: what does
    #  not run stays out because the list leaves it out, not because
    #  it has nothing to run against.
    fixture
    for where in messaging/queue messaging/net storage; do
        printf 'line one\n<hwut-end>\n' > "tree/$where/TEST/GOOD/test-a.sh--one.txt"
        printf 'line two\n<hwut-end>\n' > "tree/$where/TEST/GOOD/test-a.sh--two.txt"
        printf 'b\n<hwut-end>\n'        > "tree/$where/TEST/GOOD/test-b.sh.txt"
    done
    $FACE --directory=tree --glob "messaging/**/test-a.sh one" \
        > quick.txt
    echo "THE LIST {"; sed 's/^/    /' < quick.txt; echo "}"
    echo "WHAT RAN:"
    $RUN --directory=tree --wishlist quick.txt --plain --brief \
         --deterministic --jobs=1 > run.txt 2>&1
    echo "STATUS: $?"
    #  directory, test, choice of every case that RAN -- read off the
    #  brief flow's three line forms ('DONE test choice', ': choice'
    #  for the same test, a bare next test), never off its layout
    awk '/^DIRECTORIES/                { exit }
         /^DIR /                       { d = $2; next }
         d != "" && /\[[A-Z]+\]/       { line = $0; sub(/^DONE/, "", line)
                                         split(line, w, " ")
                                         t = w[1]
                                         c = (w[2] ~ /^\./) ? "" : " " w[2]
                                         if (t == ":") t = last; else last = t
                                         print "    " d ": " t c }' run.txt
    ;;

empty)
    #  AN ENUMERATION'S EMPTINESS IS A STATEMENT. A list narrowed by
    #  commenting lines out must not, at the last line, explode into
    #  the whole tree -- which is the opposite of what the file says.
    #  The ABSENCE of any wish is not a statement and still means
    #  everything: the two are different questions.
    fixture

    echo "--- no wish at all: everything"
    $FACE --directory=tree | wc -l | sed 's/^/    cases: /'

    echo "--- a list with one line: that one"
    printf './storage/TEST/test-b.sh\n' > tree/one.txt
    face --directory=tree --wishlist tree/one.txt

    echo "--- the same list, its one line commented out"
    printf '# ./storage/TEST/test-b.sh   -- not today\n' > tree/none.txt
    face --directory=tree --wishlist tree/none.txt

    echo "--- a wholly empty file"
    : > tree/blank.txt
    face --directory=tree --wishlist tree/blank.txt

    echo "--- and a run over an empty list runs nothing"
    $RUN --directory=tree --wishlist tree/blank.txt --plain \
        > run.txt 2>&1
    echo "STATUS: $?"
    grep -cE "\[START\]" run.txt | sed 's/^/    started: /'
    ;;

short-form)
    #  Sugar and long form must select the same runs.
    fixture
    echo "--- 'test-a.sh one': app and choice"
    face --directory=tree test-a.sh one
    echo "--- the same as '--glob'"
    face --directory=tree --glob "test-a.sh one"
    echo "--- one app, every choice of it"
    face --directory=tree test-a.sh
    echo "--- two choices of one app"
    face --directory=tree test-a.sh one two
    ;;

labels)
    #  One set, both directions: what a bare wishlist prints is what
    #  a bare run takes -- the silence lives in the wish they share.
    fixture
    python3 -m hwut.services.lib.labels.add meta \
        --glob "tree/messaging/*/TEST/test-a.sh one" > /dev/null
    echo "--- bare: the silenced runs are not printed"
    face --directory=tree
    echo "--- '--label meta': the silence lifted, the two alone"
    face --directory=tree --label meta
    echo "--- '--label all AND NOT meta' spells the bare wish"
    face --directory=tree --label "all AND NOT meta"
    echo "--- a LITERAL target overrides the silence"
    face --directory=tree messaging/net/TEST/test-a.sh one
    echo "--- a GLOB does not; wholly swallowed, it warns"
    face --directory=tree "messaging/net/TEST/test-a.s?" one
    echo "--- a label that does not stand, refused by name"
    face --directory=tree --label cocnern
    ;;

elided)
    #  The reader takes the elided forms; only a SORTED writer emits
    #  them, which 'hwut.report.list' is not: its walk order would make
    #  the ditto fire almost never and suggest an adjacency the file
    #  does not have.
    fixture
    cat > tree/short.txt <<'LIST'
./messaging/net/TEST/test-a.sh one
:/: two
:/test-b.sh
./storage/TEST/test-a.sh one
LIST
    echo "THE FILE {"; sed 's/^/    /' < tree/short.txt; echo "}"
    echo "READ BACK, expanded:"
    face --directory=tree --wishlist tree/short.txt

    echo "--- a ditto with no predecessor, refused by name"
    printf ':/test-b.sh\n' > tree/first.txt
    face --directory=tree --wishlist tree/first.txt

    echo "--- ':/:' without a choice, refused by name"
    printf './storage/TEST/test-a.sh one\n:/:\n' > tree/bare.txt
    face --directory=tree --wishlist tree/bare.txt

    echo "--- a lone ':' is no elision mark"
    printf './storage/TEST/test-a.sh one\n:sideways\n' > tree/lone.txt
    face --directory=tree --wishlist tree/lone.txt
    ;;

dirs)
    #  a/TEST, a/keep/TEST, b/TEST -- five orders of the two rules
    mkdir -p HWUT_ROOT
    printf 'hwut {\n}\n' > HWUT_ROOT/setup.conf
    for where in a a/keep b; do
        mkdir -p "tree/$where/TEST"
        printf '#!/bin/bash\n# @hwut { title = "T" }\necho x\necho "<hwut-end>"\n' \
            > "tree/$where/TEST/test-x.sh"
        chmod +x "tree/$where/TEST/test-x.sh"
    done
    for rule in "--dir a" "--exclude-dir a" "--exclude-dir a --dir a/keep" \
                "--dir a/keep --exclude-dir a" "--dir a --exclude-dir keep"; do
        echo "--- $rule"
        $FACE --directory=tree $rule | sed 's/^/    /'
    done
    ;;
refused)
    #  Every door, by name.
    fixture
    face --directory=tree --wishlist tree/nowhere.txt
    face --directory=tree --wishlist
    face --directory=tree --sideways
    face --directory=nowhere
    ;;

*)
    echo "no such choice: $1"
    exit 1 ;;
esac

echo "<hwut-end>"
