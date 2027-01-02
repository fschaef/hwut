#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:   "'--help' of every face: one manual page shape, examples that run."
#     requirements: ["services.face.help_page"]
#     choices: {
#         examples      {}
#         shape         {}
#         optional-last { requirements: ["services.help.optional_said_last"] }
#     }
# }
#
# ---------------------------------------------------------------------------
#
# EVERY FACE'S '--help' IS A MANUAL PAGE (services E-32, AMENDED r-11b):
# NAME first, USAGE in capitals right below it, then the DESCRIPTION, and
# an EXAMPLE at the end where the face has one ('_core.EXAMPLE_DB').
#
# shape     every launcher in 'bin/', asked '--help': the exit, the line
#           each section stands on being BELOW the one before, USAGE
#           naming the face itself, nothing on stderr. A face whose page
#           has another shape is named with what is missing.
# examples  every example line of every face that states one, TYPED in a
#           test directory of a fresh tree whose cases are run and
#           accepted: the exit, and what was refused. An example its own
#           face refuses is a page that lies. A line that needs a person
#           -- '$EDITOR', or a question a terminal must answer -- says so
#           and is not typed.
# optional-last  'hwut.help' on a machine WITHOUT libvterm (taken away
#           for the face alone): its '--help' and its own answer begin
#           as on every machine, and the block 'OPTIONAL: ...' is what
#           they end with. MEASURED before (2027-01-01, macOS, which
#           brings no libvterm): the block stood before NAME; 'shape'
#           and 'test-launchers.sh answer' were red there. Ruled the
#           same day: the block goes to the end of the page.
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
VUT=$(cd "$HERE/../.." && pwd)

WORK=$(mktemp -d "${TMPDIR:-/tmp}/tmp.XXXXXXXXXX")
trap 'rm -rf "$WORK"' EXIT

app() {     #  <name> <header line> <body line>: one test application
    { echo '#! /bin/bash'; echo '# @hwut {'; echo "#     $2"; echo '# }'
      echo "$3"; echo 'echo "<hwut-end>"'; } > "$1"
    chmod +x "$1"
}

tree() {    #  a fresh tree, run and accepted; the shell stands in its TEST
    rm -rf "$WORK/tree"; mkdir -p "$WORK/tree/TEST"; cd "$WORK/tree/TEST"
    mkdir -p ../HWUT_ROOT
    printf 'hwut {\n    language-setup { bash { extensions: [".sh"], interpreter: "$( bash )" } }\n}\n' \
        | python3 -m hwut.support.test_writing.python.fixture_root ../HWUT_ROOT/setup.conf
    app test-parse.sh 'title: "parse"' 'echo parsed'
    app test-old.sh   'title: "old"'   'echo old'
    app test-gone.sh  'title: "gone"'  'echo gone'
    app test-net1.sh  'title: "net"'   'echo net'
    app test-io.sh    'title: "io", choices: ["big", "small"]' 'echo "$1"'
    "$VUT/bin/hwut.run" --silent                 > /dev/null 2>&1 < /dev/null
    "$VUT/bin/hwut.play" --all --plain            > /dev/null 2>&1 < /dev/null
    "$VUT/bin/hwut.accept" --force    > /dev/null 2>&1 < /dev/null
}

case "$1" in
    shape)
        cd "$WORK"
        for face in "$VUT"/bin/hwut "$VUT"/bin/hwut.*; do
            #  AN OLD NAME is no face: its shim refuses, naming the new
            #  one (intend/64 T-2).
            grep -q _renamed_face.sh "$face" && continue
            name=$(basename "$face")
            "$face" --help > page.txt 2> err.txt < /dev/null
            status=$?
            n=$(grep -n -m1 '^NAME$'        page.txt | cut -d: -f1)
            u=$(grep -n -m1 '^USAGE$'       page.txt | cut -d: -f1)
            d=$(grep -n -m1 '^DESCRIPTION$' page.txt | cut -d: -f1)
            e=$(grep -n -m1 '^EXAMPLE$'     page.txt | cut -d: -f1)
            said=""
            [ "$status" = 0 ]  || said="$said exit=$status"
            [ -s err.txt ]     && said="$said stderr-spoke"
            [ "$n" = 1 ]       || said="$said NAME-not-first"
            [ -n "$u" ] && [ "$u" -le 10 ] || said="$said USAGE-not-near-top"
            [ -n "$d" ] && [ "$d" -gt "${u:-0}" ] || said="$said DESCRIPTION-missing"
            [ -z "$e" ] || [ "$e" -gt "${d:-0}" ] || said="$said EXAMPLE-not-last"
            #  'hwut' alone is 'hwut.run' under its short name.
            own=$name; [ "$name" = hwut ] && own=hwut.run
            sed -n "$((u + 1))p" page.txt | grep -q "^    $own\b" \
                || said="$said USAGE-names-another-face"
            printf '%-28s %-9s %s\n' "$name" \
                   "$([ -n "$e" ] && echo EXAMPLE || echo -)" "${said:- ok}"
        done ;;
    optional-last)
        #  libvterm TAKEN AWAY for the face alone: the search for a shared
        #  library answers 'none' for this one name.
        mkdir "$WORK/shim" "$WORK/empty"
        printf '%s\n' 'import ctypes.util as _u' '_real = _u.find_library' \
            '_u.find_library = lambda name: None if name == "vterm" else _real(name)' \
            > "$WORK/shim/sitecustomize.py"
        export PYTHONPATH="$WORK/shim:$(dirname "$VUT")"
        cd "$WORK/empty"
        export COLUMNS=80
        for asked in "--help" ""; do
            "$VUT/bin/hwut.help" $asked > page.txt 2> err.txt < /dev/null
            echo "-- hwut.help $asked   [exit $?]"
            echo "   begins with: $(head -n 1 page.txt | awk '{ print $1 }')"
            o=$(grep -n -m1 '^OPTIONAL: ' page.txt | cut -d: -f1)
            if [ -z "$o" ]; then echo "   the block: NOT SAID"; continue; fi
            #  Below the block's first line nothing but its own indented lines.
            rest=$(sed -n "$((o + 1)),\$p" page.txt | grep -c -v '^    ')
            [ "$o" -gt 1 ] && [ "$rest" = 0 ] && echo "   the block: last" \
                                             || echo "   the block: NOT LAST (line $o)"
            sed -n "$((o - 1)),\$p" page.txt | sed 's/^/   | /'
            [ -s err.txt ] && echo "   stderr spoke"
        done ;;
    examples)
        export PYTHONPATH="$(dirname "$VUT")"
        export PATH="$VUT/bin:$PATH"
        python3 -c '
from hwut.services._core import EXAMPLE_DB
for name in sorted(EXAMPLE_DB):
    for line in EXAMPLE_DB[name].split("\n"):
        print("%s\t%s" % (name, line.split("   ")[0].strip()))' \
            | tr -d '\r' > "$WORK/lines.txt"   # Windows: a Python ends a line CR LF
        last=""
        while IFS=$'\t' read -r name line; do
            if [ "$name" != "$last" ]; then
                echo "-- $name"; tree; last=$name
            fi
            case "$line" in
                *EDITOR*)             echo "   \$ $line"
                                      echo "     (a person's step)"
                                      continue ;;
                "hwut.sanitize.root") echo "   \$ $line"
                                      echo "     (asks at a terminal)"
                                      continue ;;
            esac
            echo "   \$ $line"
            #  '--dont-ask' IS THIS TEST'S, where the face would ask: no
            #  person stands here to answer. 'hwut.accept' asks nothing
            #  (E-167) and refuses the word.
            typed=$line
            case "$line" in
                "hwut.move "*|"hwut.rename "*|"hwut.remove "*)
                    typed="$line --dont-ask" ;;
            esac
            #  no 'timeout' before it: macOS has none (exit 127, measured
            #  2027-01-01); this case's own time limit ends what hangs
            eval "$typed" > out.txt 2>&1 < /dev/null
            echo "     exit $?"
            grep -E "^(REFUSED|FAULT|usage:|MERGE|    (blessed|merge|undecided|skipped))" out.txt | sed "s/^/     | /"
        done < "$WORK/lines.txt" ;;
esac
echo "<hwut-end>"
