#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title: "The words '--toolbox' and '--exclude-toolbox' ask the case"
#     choices {
#         header    { requirements: ["services.platform.words_taken"] }
#         directory { requirements: ["services.platform.words_taken"] }
#         choice    { requirements: ["services.platform.words_taken"] }
#         play      { requirements: ["services.platform.words_taken"] }
#         nobody    { requirements: ["services.platform.words_taken"] }
#         way       { requirements: ["services.platform.words_taken"] }
#     }
# }
#
# ---------------------------------------------------------------------------
#
# THE CASE DECIDES WHERE IT RUNS (spec/63 H-29), also for the platform words of
# the wish: what it needs is said by its directory, its header or its choice.
# The project has one toolbox, 'box', with the tool 'shell'; what needs no tool
# runs on 'local'. Shown per command: the notes, each case that ran, the counts
# and the exit.
#
# header     the tool stands in the header of 'a/TEST/test-x.sh'; beside it
#            'test-y.sh', without a tool. MEASURED before (book D-113):
#            '--toolbox box' said 'no directory below needs it', ran nothing,
#            exit 3; '--exclude-toolbox box' said 'nothing is taken out' and
#            took 'test-x.sh' out.
# directory  'b/TEST/hwut.conf' states it for all its tests, beside 'a': one
#            directory needs the box, one test of the other does.
#            MEASURED before: '--toolbox box' ran 'b' alone, exit 0.
# choice     one of two choices states it.
# play       'hwut.play' under the same words: one case, and '--all'.
# nobody     a tool that no toolbox promises (book D-116): the NOTE names no
#            toolbox and no word of the command line; 'hwut.play' says the
#            same. MEASURED before: the NOTE blamed a toolbox that has nothing
#            to do with it, and advised to take it out. A tool that 'tools.conf'
#            does not define: refused, by both, with the same words.
# way        a tool promised on this host whose probe does not answer: the
#            NOTE advises nothing. MEASURED before: "take it out:
#            '--exclude-toolbox local'", which is refused where 'local' stands alone,
#            and leaves out every case that needs no tool.
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
export PYTHONPATH=$(cd "$HERE/../../.." && pwd)
unset NO_COLOR CI COLUMNS

WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
cd "$WORK"

root() {                # <toolboxes> -- the project's root
    mkdir -p HWUT_ROOT
    printf 'hwut {\n    toolboxes { %s }\n}\n' "$1" \
        | python3 -m hwut.support.test_writing.python.fixture_root HWUT_ROOT/setup.conf
    cat > HWUT_ROOT/tools.conf <<-'END'
	shell  { doc: "a shell",   probe: "sh" }
	absent { doc: "not there", probe: "hwut-no-such-program" }
	lonely { doc: "in no toolbox", probe: "sh" }
	END
}

app() {                 # <file> <header> [<choice>...] -- a test, its GOODs
    mkdir -p "$(dirname "$1")/GOOD"
    printf '#! /bin/sh\n# @hwut { %s }\necho "hello $1"\necho "<hwut-end>"\n' \
           "$2" > "$1"
    chmod +x "$1"
    good=$(dirname "$1")/GOOD/$(basename "$1"); shift 2
    [ $# = 0 ] && printf 'hello \n<hwut-end>\n' > "$good.txt"
    for choice in "$@"; do
        printf 'hello %s\n<hwut-end>\n' "$choice" > "$good--$choice.txt"
    done
}

face() {                # <module> <args...> -- status, the lines that matter
    module=$1; shift
    echo "\$ hwut.${module##*.} $*"
    python3 -m "hwut.services.$module" "$@" > "$WORK/out.txt" 2>&1
    echo "    EXIT: $?"
    grep -E "^(NOTE|REFUSED|ERROR|RESULTS|RECORDED|nothing played| +=> )|\[(OK|FAIL|SKIP)\]" "$WORK/out.txt" \
        | grep -v -e "^NOTE  REGISTERED" -e "^NOTE: verdicts for" \
        | sed -e 's/, [0-9.]* \[sec\].*//' -e 's/(digest: [^)]*)/(digest)/' \
              -e 's/ *||[0-9]*$//' -e "s#$WORK#<root>#g" \
        | sed 's/^/    /'
}

three() {               # -- the run without a word, with each of the two
    face run --plain --deterministic --jobs=1
    face run --plain --deterministic --jobs=1 --toolbox box
    face run --plain --deterministic --jobs=1 --exclude-toolbox box
}

root 'box: [ "shell" ]'
case "$1" in
    header)
        app a/TEST/test-x.sh 'title: "X", tools: ["shell"]'
        app a/TEST/test-y.sh 'title: "Y"'
        three
        ;;
    directory)
        app a/TEST/test-x.sh 'title: "X", tools: ["shell"]'
        app a/TEST/test-y.sh 'title: "Y"'
        app b/TEST/test-z.sh 'title: "Z"'
        echo 'hwut { tools: ["shell"] }' > b/TEST/hwut.conf
        three
        ;;
    choice)
        app a/TEST/test-x.sh 'title: "X", choices { plain { }, boxed { tools: ["shell"] } }' \
            plain boxed
        three
        ;;
    play)
        app a/TEST/test-x.sh 'title: "X", tools: ["shell"]'
        app a/TEST/test-y.sh 'title: "Y"'
        cd a/TEST
        for word in --toolbox --exclude-toolbox; do
            face lib.run.play $word box test-x.sh
            face lib.run.play $word box test-y.sh
            face lib.run.play $word box --all
        done
        ;;
    nobody)
        app a/TEST/test-x.sh 'title: "X", tools: ["lonely"]'
        app a/TEST/test-y.sh 'title: "Y"'
        three
        cd a/TEST
        face lib.run.play test-x.sh
        app test-x.sh 'title: "X", tools: ["nosuch"]'
        face run --plain --deterministic --jobs=1
        face lib.run.play test-x.sh
        ;;
    way)
        root 'local: [ "shell", "absent" ]'
        app a/TEST/test-x.sh 'title: "X", tools: ["absent"]'
        app a/TEST/test-y.sh 'title: "Y", tools: ["shell"]'
        face run --plain --deterministic --jobs=1
        ;;
esac
echo "<hwut-end>"
