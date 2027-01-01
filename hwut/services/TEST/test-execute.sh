#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:      "hwut.execute: a target over the tree, or shell commands in every test directory."
#     requirements:   ["services.execute.target"]
#     choices {
#         run               { requirements: ["services.execute.target", "services.execute.exit_codes_inform"] }
#         absence           { requirements: ["services.execute.phase_one"] }
#         default           { requirements: ["services.execute.phase_one"] }
#         reasons           { requirements: ["services.execute.phase_one"] }
#         lock              { requirements: ["services.execute.locked_directory"] }
#         passthrough       { }
#         chain             { requirements: ["services.execute.target"] }
#         quiet             { requirements: ["services.execute.quiet"] }
#         vocabulary        { requirements: ["services.execute.standard_target_refused"] }
#         refused           { requirements: ["services.face.refusal_by_name", "services.execute.nothing_bound"] }
#         help              { requirements: ["services.face.help_page"] }
#         command           { requirements: ["services.execute.command", "services.execute.exit_codes_inform"] }
#         "command-refused" { requirements: ["services.execute.command", "services.face.refusal_by_name"] }
#         boundary          { requirements: ["services.face.refusal_by_name"] }
#         tool              { requirements: ["services.execute.target"] }
#         "tool-refused"    { requirements: ["services.execute.target", "services.execute.phase_one"] }
#     }
# }
#
# ---------------------------------------------------------------------------
#
# 'hwut.execute <target>' runs the call each directory's 'hwut.conf'
# binds to <target> (E-7) -- '$( <program> <argument>... )', or a chain of
# them (intend/65; MEASURED before: a target was a FILE started by its
# '#!', its x bit and its interpreter checked in phase one); '-c "<command line>"' starts ONE program and
# its arguments in every TEST DIRECTORY instead -- no shell between
# (intend/59 o-5, ruled 2026-12-17: "c'est juste une commande et puis
# des arguments"; MEASURED before: the line ran by 'sh -c'). Both run each directory under its lock, from the
# directory itself, and report exit codes without letting them decide.
#
# run            the target over the tree: 'alpha' binds 'clean' to a
#                script exiting 3, 'beta/TEST' to one writing stderr.
# absence        a target nobody binds refuses everything, zero runs;
#                under '-i' each directory is skipped instead.
# default        '--default="$( <call> )"' runs where the target is absent;
#                a default that is no call is refused.
# reasons        refusing in phase one: the first call's program not
#                found; a binding written the old way ('./bad.sh'),
#                refused by the conf reader with its remedy; '+x', gone.
# lock           a directory another live run holds: its script does not
#                run, and the face says so and fails.
# passthrough    everything after the target reaches the call as is.
# chain          a chain runs in order; the words passed through go to its
#                FIRST call (intend/65 o-2); a non-zero exit ends it.
# quiet          '-q': the summary alone.
# vocabulary     a standard target ('on_entry') inside 'target { }' is
#                refused by name, where it stands.
# refused        no target; an unknown option; no directory binds any.
# help           the face's text.
# command        '-c': every test directory, in walk order; '--dir'
#                narrows; an exit 7 decides nothing; no tests is EMPTY.
# command-refused '-c' without commands; a word after them; '--default'
#                beside it; neither a target nor '-c'.
# boundary       '--directory=' naming no directory: refused, for a target
#                and for '-c'; '-c' where no 'HWUT_ROOT/setup.conf' stands
#                above: refused -- it walks the test directories as
#                'hwut.run' does. A target needs no root. MEASURED
#                2026-11-03 before: '-c' died in a traceback each time
#                (FileNotFoundError, RootConfMissing); the target was
#                answered "no directory below 'nowhere' binds any target".
# tool           a target names a tool of 'HWUT_ROOT/toolbox.conf' (intend/85
#                S-1). 'box' stands for a container: each of its scripts and
#                each call through it writes a line into 'log.txt'. Two
#                directories start a program through '%( box.execute ... )': the box
#                is launched ONCE, before the first of them, and shut down at
#                the end; the words passed through go to the program; a second
#                call of the chain goes through it too; a target that names no
#                tool launches nothing. '--default' knows the same names.
#                MEASURED 2026-12-29 before (main 1061a727): "'%{call.execute}'
#                is no program found".
# tool-refused   in phase one, nothing launched, nothing run: a tool that
#                nobody defines, one that stands in a place alone, tools of
#                two places, a name that is no variable of a target, no root
#                above. In phase two: the box does not start -- the directory's
#                target is not executed, and the face says so and fails.
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)
export PYTHONPATH="$ROOT"
FACE="python3 -m hwut.services.execute"
unset NO_COLOR CI COLUMNS
#  THE ORDER IN WHICH 'ls' NAMES FILES is the locale's: one order on every
#  system (macOS: 'test-x.sh' before 'TMP'; measured 2027-01-01).
export LC_ALL=C

WORK=$(mktemp -d "${TMPDIR:-/tmp}/tmp.XXXXXXXXXX")
trap 'rm -rf "$WORK"' EXIT
cd "$WORK"

section() { echo; echo "--- $1 ---"; }
face()    { $FACE "$@" 2>&1; echo "[status $?]"; }
script()  {             # <path> <body...> -- an executable bash script
    local path=$1; shift
    printf '#!/bin/bash\n%s\n' "$*" > "$path"; chmod +x "$path"
}
conf()    {             # <dir> <binding lines> -- a hwut.conf binding targets
    mkdir -p "$1"
    printf 'hwut {\n    target {\n%b    }\n}\n' "$2" > "$1/hwut.conf"
}
target_tree() {         # tree/alpha and tree/beta/TEST, both binding 'clean'
    conf tree/alpha      '        clean: "$( bash clean.sh )"\n'
    conf tree/beta/TEST  '        clean: "$( bash tidy.sh )"\n        fix:   "$( bash fix.sh )"\n'
    script tree/alpha/clean.sh     'echo "alpha cleaned: $*"; exit 3'
    script tree/beta/TEST/tidy.sh  'echo "beta tidied"; echo "beta grumbles" >&2'
    script tree/alpha/spare.sh     'echo "spare ran in alpha"'
    script tree/beta/TEST/spare.sh 'echo "spare ran in beta"'
    printf '#!/bin/bash\necho "beta fixed"\n' > tree/beta/TEST/fix.sh
}
test_tree() {           # a root, two test directories, one without tests
    mkdir -p HWUT_ROOT
    printf 'hwut {\n}\n' | python3 -m hwut.support.test_writing.python.fixture_root HWUT_ROOT/setup.conf
    for where in a b/c; do
        mkdir -p "tree/$where/TEST"
        printf '#!/bin/bash\n# @hwut { title: "T" }\necho x\necho "<hwut-end>"\n' \
            > "tree/$where/TEST/test-x.sh"
        chmod +x "tree/$where/TEST/test-x.sh"
    done
    mkdir -p tree/no-tests-here
}
tool_tree() {           # a root with the place 'box'
    mkdir -p HWUT_ROOT tree
    printf 'hwut { }\n' \
        | python3 -m hwut.support.test_writing.python.fixture_root HWUT_ROOT/setup.conf
    cat > HWUT_ROOT/toolbox.conf <<CONF
toolbox {
    calc { doc: "of this host", probe: "bash", call: "bash" }
    box  { doc: "a stand-in for a container"
           probe:    "bash"
           launch:   "\$( bash $WORK/said.sh LAUNCHED )"
           alive:    "\$( true )"
           shutdown: "\$( bash $WORK/said.sh 'SHUT DOWN' )"
           toolbox { execute { probe: "\$( true )", call: "bash $WORK/in.sh" } } }
}
CONF
    echo 'echo "$*" >> '"$WORK/log.txt"'; [ ! -e '"$WORK/broken"' ]' > said.sh
    echo 'echo "IN THE BOX: $*" >> '"$WORK/log.txt"'; exec "$@"'     > in.sh
    conf tree/alpha '        show: ["%( box.execute ./show.sh )", "%( box.execute ./show.sh again )"]\n        plain: "$( bash show.sh )"\n'
    conf tree/beta  '        show: "%( box.execute ./show.sh beta )"\n        plain: "$( bash show.sh )"\n'
    script tree/alpha/show.sh 'IFS="|"; echo "argv: $*"'
    script tree/beta/show.sh  'IFS="|"; echo "argv: $*"'
}
log()   { echo "log:"; sed 's/^/    /' "$WORK/log.txt" 2>/dev/null; rm -f "$WORK/log.txt"; }
cface() { $FACE "$@" 2>&1; echo "STATUS: $?"; }

# ---------------------------------------------------------------------------
case "$1" in
run)
    target_tree; cd tree
    section "the target over the tree: exit codes reported, never deciding"
    face clean
    ;;
absence)
    target_tree; cd tree
    section "'fix' is bound in beta alone: absence refuses, zero executions"
    face missing
    section "the same under '-i': skipped, and the run succeeds"
    face -i missing
    ;;
default)
    target_tree; cd tree
    section "'--default=' fills absence: 'polish' is bound nowhere"
    face --default='$( bash spare.sh )' polish
    section "a default that is no call: refused"
    face --default=./spare.sh polish
    ;;
reasons)
    conf odd '        bad:  "$( hwut-no-such-program x )"\n'
    cd odd
    section "the first call's program is not found: refused, zero runs"
    face bad
    cd ..
    conf old '        gone: "./gone.sh"\n'
    cd old
    section "a binding written as a file, not a call: refused, the remedy"
    face gone
    cd ..
    section "'+x' is no option any more"
    face --directory=odd +x bad
    ;;
lock)
    target_tree; cd tree
    python3 -c "
import sys, time
from hwut.engine.bookkeeper.api import DirectoryLock
lock = DirectoryLock('alpha'); lock.acquire()
open('held', 'w').close(); time.sleep(60)" &
    holder=$!
    while [ ! -f held ]; do sleep 0.05; done
    section "a held directory lock: the script does not run; FAULT, named"
    face clean
    kill $holder 2>/dev/null; wait $holder 2>/dev/null; rm -f held
    ;;
passthrough)
    conf pass '        show: "$( bash args.sh )"\n'
    script pass/args.sh 'IFS="|"; echo "argv: $*"'
    cd pass
    section "everything after the target name reaches the call, untouched"
    face show --fast -q "two words"
    ;;
chain)
    conf chain '        tidy: ["$( bash one.sh first )", "$( bash two.sh )"]\n        stop: ["$( bash fail.sh )", "$( bash two.sh )"]\n'
    script chain/one.sh 'IFS="|"; echo "one: $*"'
    script chain/two.sh 'IFS="|"; echo "two: $*"'
    script chain/fail.sh 'echo "fail exits 4"; exit 4'
    cd chain
    section "a chain in order; the words passed through go to the first call"
    face tidy --all "two words"
    section "a non-zero exit ends the chain, and decides nothing"
    face stop
    ;;
quiet)
    target_tree; cd tree
    section "'-q': no per-directory recording, the summary alone"
    face -q clean
    ;;
vocabulary)
    mkdir -p vocab
    printf 'hwut {\n    target {\n        on_entry: "./x.sh"\n    }\n}\n' > vocab/hwut.conf
    cd vocab
    section "a standard target inside 'target { }': refused by name"
    face on_entry
    ;;
refused)
    mkdir -p none; cd none
    section "no target named"
    face
    section "an unknown option before the target name"
    face --bogus clean
    section "no directory binds any target: EMPTY"
    face clean
    ;;
help)
    face --help
    ;;
command)
    test_tree
    echo "--- every test directory, from its own cwd"
    cface --directory=tree -c 'ls'
    echo "--- '--dir' narrows; a quoted argument is one word"
    cface --directory=tree --dir c -c 'echo "in  c" and here'
    echo "--- an exit code informs, it does not decide"
    cface --directory=tree -c 'false'
    echo "--- who wants a shell names it"
    cface --directory=tree --dir c -c "sh -c 'basename \$(dirname \$PWD); exit 7'"
    echo "--- shell syntax: refused before anything runs"
    cface --directory=tree -c 'ls; pwd'
    cface --directory=tree -c 'echo $HOME'
    echo "--- a program not found: said per directory"
    cface --directory=tree --dir c -c 'hwut-no-such-program x'
    echo "--- a tree without tests"
    cface --directory=tree/no-tests-here -c 'echo never'
    ;;
command-refused)
    test_tree
    cface -c
    cface -c ls extra
    cface --default='$( bash x.sh )' -c ls
    cface
    ;;
boundary)
    #  THE CLIMB'S OWN WORDS END AT ' -- ': what follows says where the
    #  climb stopped, a fact of where this scratch directory lies.
    mkdir -p bare; cd bare
    cface --directory=nowhere clean
    cface --directory=nowhere -c ls
    $FACE -c ls 2>&1 | sed 's/ -- .*//'; echo "STATUS: ${PIPESTATUS[0]}"
    ;;
tool)
    tool_tree; cd tree
    section "two directories, one box: launched once, shut down once"
    face show "two words"; log
    section "a target that names no tool launches nothing"
    face plain; log
    section "'--default' names a tool"
    face --default='%( box.execute ./show.sh default )' polish; log
    ;;
tool-refused)
    tool_tree; cd tree
    one() { rm -rf ../one; conf ../one "        x: $1\n"; section "$2"
            face --directory=../one x; log; }
    one '"%( nosuch a )"'  "a tool that nobody defines"
    one '"%( execute a )"'         "a tool that stands in a place alone"
    one '["%( calc a )", "%( box.execute b )"]' "tools of two places"
    one '"$( %{choice} a )"'       "no variable of a target"
    section "the box does not start: nothing is executed"
    touch "$WORK/broken"; face show | sed "s#$WORK#<dir>#g"; log
    section "no root above"
    rm -r ../HWUT_ROOT; face --directory=alpha show; log
    ;;
esac
echo "<hwut-end>"
