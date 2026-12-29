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
#         apart     { requirements: ["engine.orchestrator.plan.one_toolbox_per_case"] }
#         ways      { requirements: ["engine.orchestrator.plan.one_way_to_a_tool"] }
#         named     { requirements: ["engine.orchestrator.plan.one_toolbox_per_case"] }
#         refused   { requirements: ["engine.orchestrator.plan.one_toolbox_per_case"] }
#         nested    { requirements: ["engine.orchestrator.plan.one_toolbox_per_case"] }
#         started   { requirements: ["engine.orchestrator.plan.call_not_used"] }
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
# nobody     a tool that no toolbox promises: REFUSED, a fault of the
#            configuration, whatever the words of the command line;
#            'hwut.play' refuses with the same words (ruled 2026-12-26, 22:22:
#            "a tool that no one holds is a failed dependency"; intend/80
#            F-3). MEASURED before: its case was skipped with a NOTE, exit 4
#            (book D-116 had made that NOTE name no toolbox). A tool that
#            'tools.conf' does not define: refused, by both, with the same
#            words, as before.
# way        a tool promised on this host whose probe does not answer: the
#            NOTE advises nothing. MEASURED before: "take it out:
#            '--exclude-toolbox local'", which is refused where 'local' stands alone,
#            and leaves out every case that needs no tool.
# apart      ONE TOOLBOX SERVES A CASE (intend/80 F-3; ruled 2026-12-26,
#            21:00). Two toolboxes, 'box' with 'shell' and 'bay' with
#            'lonely'; 'test-x.sh' needs both: REFUSED by 'hwut.run',
#            'hwut.plan' and 'hwut.play', exit 2, each toolbox named with
#            what it lacks -- the play of 'test-y.sh' beside it plays.
#            'hwut.tools.dependencies' is not refused: it lists the run under
#            NO PLACE. MEASURED before: 'test-x.sh' ran, 'shell' taken from
#            'box' and 'lonely' from 'bay'. Then five such tests: the first
#            three are named, the others counted. Then 'bay' promises both:
#            the case runs, served by 'bay'.
# ways       A TOOL HAS ONE WAY OF ACCESS (intend/80 F-5; ruled 2026-12-26,
#            22:22: "it cannot be that two holders down the tree provide the
#            same tool"). 'cage' and 'crate' each hold 'saw'. Both in the
#            toolbox 'box': REFUSED at the start by 'hwut.run', 'hwut.plan',
#            'hwut.play' and 'hwut.tools.dependencies', the toolbox, the tool
#            and both holders named; 'hwut.tools.list', which reads no tree,
#            shows both ways. 'saw' named in 'box' for the host and held by
#            its 'cage': the same. MEASURED before: no face said a word; a
#            case got the 'saw' of whichever stood first. One holder in
#            'box', the other in 'bay': no fault -- one toolbox serves a
#            case, and that is the first that promises its tools.
# named      A TOOL CALL, '%( <path> <argument>... )', over a 'toolbox.conf'
#            (intend/85 laws 20, 27 to 30; spec/85 section 3). 'dev' is a place
#            with a 'launch'; 'say' stands in it and at this machine, and each
#            writes down what it was called with. The header states no 'tools:':
#            the call is the need. The stem and the choice are arguments like
#            any other; 'dev.at' names its arguments and has them where it
#            names them, one of them twice. In a handler, in a target of
#            'hwut.execute', in the interpreter of a language, in
#            'app_defaults'; a script started inside with its pipe. 'hwut.config.show'
#            shows the call as it is written.
# refused    REFUSED, each with what stands there or the line to write: one
#            argument missing, one too many; a namespace; a tool that is not
#            there; one without a call; two places; the word 'toolbox.' inside;
#            the variable of before; a blank instead of a path; an interpreter that names
#            its arguments; a tool call in a script of a namespace; one where
#            'tools.conf' stands. Nothing is launched.
# nested     A PLACE INSIDE ANOTHER (intend/85 law 19; spec/85 5.2): 'lab.dev' in
#            'lab', each with a 'launch'. A probe, a launch and an alive of
#            'lab.dev' that find no 'lab' write "NO LAB". One test in
#            'lab.dev', one without a tool. Four jobs: 'lab' stands before
#            'lab.dev' is asked, and goes after it. Then 'hwut.play', and a
#            target of 'hwut.execute'. Then 'lab' does not start: it is the
#            one that is said, 'lab.dev' is not asked, the other test runs.
#            Then 'lab.dev' does not start: 'lab' is shut down. MEASURED
#            before (main 2d6c835a): both launched at once.
# started    BUILT THERE, STARTED THERE (intend/85 laws 1, 2, 7). 'cage' stands
#            for a container: it holds 'make' and the start word 'execute',
#            and says when it is entered. 'test-x.sh' has two choices, is
#            built in it and started bare: REFUSED by 'hwut.run', 'hwut.plan'
#            and 'hwut.play', nothing built, the line to write named; with
#            that line it runs, its start inside. Then a handler that starts a
#            file bare: the handler does not run and says the line to write;
#            the tests run. Then with that line. MEASURED before (main
#            1061a727): no face said a word, and both started on the host.
#            Last, 'cage' without the start word: refused too, the line to
#            write is its entry in 'tools.conf'. That entry, taken from the
#            message as it stands, is read, and the refusal is then the first
#            one. MEASURED before (main f3b2b711): it ran, bare.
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
    grep -E "^(NOTE|REFUSED|ERROR|RESULTS|RECORDED|nothing played| +=> | +CONFIGURATION:|NO PLACE| +[a-z]/TEST/[^ ]+: no toolbox)|\[(OK|FAIL|SKIP)\]|  on [a-z]+\$" "$WORK/out.txt" \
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
    apart)
        root 'box: [ "shell" ], bay: [ "lonely" ]'
        app a/TEST/test-x.sh 'title: "X", tools: ["shell", "lonely"]'
        app a/TEST/test-y.sh 'title: "Y"'
        face run --plain --deterministic --jobs=1
        face plan
        face lib.tools.dependencies
        (cd a/TEST; face lib.run.play test-x.sh; face lib.run.play test-y.sh)
        for name in 1 2 3 4; do
            app a/TEST/test-x$name.sh 'title: "X", tools: ["lonely", "shell"]'
        done
        face run --plain --deterministic --jobs=1
        root 'box: [ "shell" ], bay: [ "shell", "lonely" ]'
        face run --plain --deterministic --jobs=1
        #  THE ORDER OF A PLAN IS THE TRACES' (the run before it left some):
        #  counted, not listed.
        face plan | grep -v -e "---"
        echo "    served by: $(python3 -m hwut.services.plan \
                               | grep -o ' on [a-z]*$' | sort | uniq -c \
                               | sed 's/^ *//')"
        ;;
    ways)
        tools() {       # <line>... -- 'HWUT_ROOT/tools.conf'
            printf '%s\n' "$@" > HWUT_ROOT/tools.conf
        }
        cage='cage  { doc: "holds", probe: "sh", launch: "$( true )", alive: "$( true )", tools { saw { probe: "$( true )", call: "sh" } } }'
        crate='crate { doc: "holds too", probe: "sh", launch: "$( true )", alive: "$( true )", tools { saw { probe: "$( true )", call: "sh" } } }'
        saw='saw   { doc: "on the host", probe: "sh", call: "sh" }'
        app a/TEST/test-x.sh 'title: "X", tools: ["saw"], execute: "$( %{call.saw} test-x.sh )"'
        echo "--- two holders of one toolbox hold 'saw'"
        root 'box: [ "cage", "crate" ]'; tools "$cage" "$crate"
        face run --plain --deterministic --jobs=1
        face plan
        face lib.tools.dependencies
        (cd a/TEST; face lib.run.play test-x.sh)
        echo "\$ hwut.list"
        python3 -m hwut.services.lib.tools.list > "$WORK/out.txt" 2>&1
        echo "    EXIT: $?"
        grep -e "^    box" -e "in c" "$WORK/out.txt" | sed 's/^/    /'
        echo "--- the toolbox names 'saw' for its host, and its holder has it too"
        root 'box: [ "saw", "cage" ]'; tools "$saw" "$cage"
        face run --plain --deterministic --jobs=1
        echo "--- one holder in 'box', the other in 'bay'"
        root 'box: [ "cage" ], bay: [ "crate" ]'; tools "$cage" "$crate"
        face run --plain --deterministic --jobs=1
        python3 -m hwut.services.plan | grep "test-x.sh" | sed 's/^ */    /'
        ;;
    named|refused)
        rm HWUT_ROOT/tools.conf
        printf 'hwut {\n language-setup { sayer { extensions: [".say"], interpreter: "%%( dev.say )" } }\n}\n' \
            | python3 -m hwut.support.test_writing.python.fixture_root HWUT_ROOT/setup.conf
        tree() {        # <launch of 'dev'> -- 'HWUT_ROOT/toolbox.conf'
            cat > HWUT_ROOT/toolbox.conf <<-END
	toolbox {
	    say { doc: "says", probe: "sh", call: "sh %{root}/say.sh HERE" }
	    lib { doc: "a library", probe: "sh" }
	    dev { doc: "a place", probe: "sh"
	          given { in: \$"sh %{{root}}/say.sh DEV" }
	          launch: "$1", alive: "\$( true )"
	          shutdown: "\$( sh %{root}/say.sh DEV down )"
	          toolbox {
	              say     { probe: "sh", call: \$"{in}" }
	              at      { probe: "sh", call: \$"{in} -k %{{kernel}} -D%{{log}} -again=%{{kernel}}" }
	              execute { probe: "sh", call: "env" } } }
	}
	END
        }
        tree '$( sh %{root}/say.sh DEV up )'
        echo 'echo "$*" >> "$(dirname "$0")/said.txt"; echo "hello "; echo "<hwut-end>"' > say.sh
        said() { sort -u "$WORK/said.txt" 2>/dev/null | sed 's/^/    said: /'; rm -f "$WORK/said.txt"; }
        case_of() { echo "--- $1"; app a/TEST/test-x.sh "title: \"X\", execute: \"$2\""
                    face run --plain --deterministic --jobs=1; said; }
        ;;&
    named)
        case_of "in the place"          '%( dev.say x )'
        case_of "at this machine"       '%( say x )'
        case_of "the stem, and a blank in an argument"  "%( dev.say ./%.exe 100%% 'a b' )"
        case_of "the tool places them"  "%( dev.at ./%.elf 'run log' )"
        python3 -m hwut.services.lib.config.show a/TEST/test-x.sh | grep "execute"
        echo "--- choices"; rm -r a
        app a/TEST/test-x.sh 'title: "X", execute: "%( dev.at %{choice} log )", choices { one { }, two { } }' one two
        cp a/TEST/GOOD/test-x.sh--one.txt a/TEST/GOOD/test-x.sh--two.txt
        printf 'hello \n<hwut-end>\n' | tee a/TEST/GOOD/test-x.sh--one.txt > a/TEST/GOOD/test-x.sh--two.txt
        face run --plain --deterministic --jobs=1; said
        echo "--- the interpreter of a language, with a choice"
        rm -r a; app a/TEST/test-y.say 'title: "Y", choices { one { } }' one
        printf 'hello \n<hwut-end>\n' > a/TEST/GOOD/test-y.say--one.txt
        face run --plain --deterministic --jobs=1; said
        echo "--- 'app_defaults', a handler, and a target"
        rm -r a; app a/TEST/test-x.sh 'title: "X"'
        echo 'hwut { app_defaults { execute: "%( dev.say % )" }, on_exit: "%( dev.say exit )", target { t: ["%( dev.say target )", "$( sh ../../say.sh SYSTEM target )"] } }' > a/TEST/hwut.conf
        face run --plain --deterministic --jobs=1; said
        python3 -m hwut.services.execute -q t; said
        echo "--- a script inside, with its pipe"
        rm a/TEST/hwut.conf
        app a/TEST/test-x.sh 'title: "X", execute: "%( dev.execute sh ./f.sh x )"'
        echo 'hwut { ignore: ["f.sh"] }' > a/TEST/hwut.conf
        echo 'echo "HELLO " | tr A-Z a-z; echo "<hwut-end>"' > a/TEST/f.sh
        face run --plain --deterministic --jobs=1; said
        ;;
    refused)
        eval "$(declare -f face | sed '1s/face/whole/')"
        #  WHAT IS REFUSED, AND HOW IT ENDS: the rest is the same each time.
        face() { whole "$@" | grep -E "^ +(EXIT|REFUSED|ERROR)"; }
        case_of "one missing"           '%( dev.at ./%.elf )'
        case_of "both missing"          '%( dev.at )'
        case_of "one too many"          '%( dev.at a b c )'
        case_of "a namespace"           '%( dev x )'
        case_of "not in the place"      '%( dev.lib x )'
        case_of "not at this machine"   '%( at a b )'
        case_of "it has no call"        '%( lib x )'
        case_of "'toolbox.' inside"     '%( toolbox.dev.say x )'
        case_of "the variable"          '$( %{toolbox.dev.say} x )'
        case_of "no path"               '%( ./x.sh a )'
        case_of "nothing inside"        '%( )'
        case_of "two in one string"     '%( dev.say a ) $( say b )'
        case_of "its call in a system call" '$( %{call.at} a b )'
        echo "--- two places"
        app a/TEST/test-x.sh 'title: "X", choices { one { execute: "%( dev.say x )" }, two { execute: "%( say x )" } }' one two
        face run --plain --deterministic --jobs=1; said
        echo "--- a call, and 'tools:' of another place"
        app a/TEST/test-x.sh 'title: "X", tools: ["lib"], execute: "%( dev.say x )"'
        face run --plain --deterministic --jobs=1; said
        echo "--- a handler"
        app a/TEST/test-x.sh 'title: "X"'
        echo 'hwut { on_exit: "%( dev.at exit )" }' > a/TEST/hwut.conf
        face run --plain --deterministic --jobs=1; said
        rm a/TEST/hwut.conf
        echo "--- an interpreter that names its arguments"
        sed -i 's/dev.say/dev.at/' HWUT_ROOT/setup.conf
        rm -r a; app a/TEST/test-y.say 'title: "Y"'
        face run --plain --deterministic --jobs=1; said
        sed -i 's/dev.at/dev.say/' HWUT_ROOT/setup.conf; rm -r a
        tree '%( say up )'
        case_of "in a script of a namespace" '%( dev.say x )'
        rm HWUT_ROOT/toolbox.conf
        printf 'say { doc: "says", probe: "sh", call: "sh" }\n' > HWUT_ROOT/tools.conf
        case_of "where 'tools.conf' stands"  '%( say x )'
        ;;
    nested)
        rm HWUT_ROOT/tools.conf
        printf 'hwut { }\n' | python3 -m hwut.support.test_writing.python.fixture_root HWUT_ROOT/setup.conf
        cat > HWUT_ROOT/toolbox.conf <<-'END'
	toolbox {
	    lab { doc: "outer", probe: "$( sh %{root}/do.sh lab probe )"
	          launch: "$( sh %{root}/do.sh lab launch )", alive: "$( sh %{root}/do.sh lab alive )"
	          shutdown: "$( sh %{root}/do.sh lab shutdown )"
	          toolbox {
	              dev { probe: "$( sh %{root}/do.sh dev probe )"
	                    launch: "$( sh %{root}/do.sh dev launch )", alive: "$( sh %{root}/do.sh dev alive )"
	                    shutdown: "$( sh %{root}/do.sh dev shutdown )"
	                    toolbox { say { probe: "sh", call: "sh %{root}/say.sh" } } } } }
	}
	END
        cat > do.sh <<-'END'
	cd "$(dirname "$0")"
	note=""; [ $1 = dev ] && [ ! -e lab.up ] && note=" -- NO LAB"
	echo "$1 $2$note" >> said.txt
	[ -e "broken.$1" ] && [ $2 = launch ] && { echo "$1 is broken"; exit 5; }
	[ $2 = launch ]   && touch $1.up
	[ $2 = shutdown ] && rm $1.up
	exit 0
	END
        echo 'echo "said $*" >> "$(dirname "$0")/said.txt"; echo "hello "; echo "<hwut-end>"' > say.sh
        said() { sed 's/^/    /' "$WORK/said.txt" 2>/dev/null; rm -f "$WORK/said.txt"; }
        app a/TEST/test-x.sh 'title: "X", execute: "%( lab.dev.say x )"'
        app a/TEST/test-y.sh 'title: "Y"'
        echo 'hwut { target { t: "%( lab.dev.say target )" } }' > a/TEST/hwut.conf
        many() { face run --plain --deterministic --jobs=4 | sort; grep "^NOTE: toolbox" "$WORK/out.txt" | sed 's/^/    /'; said; }
        echo "--- both stand"; many
        (cd a/TEST; face lib.run.play test-x.sh); said
        python3 -m hwut.services.execute -q t; said
        echo "--- 'lab' does not start";     touch broken.lab; many
        (cd a/TEST; face lib.run.play test-x.sh); said
        python3 -m hwut.services.execute -q t; said
        echo "--- 'lab.dev' does not start"; mv broken.lab broken.dev; many
        python3 -m hwut.services.execute -q t; said
        ;;
    started)
        root 'box: [ "cage" ]'
        cat > HWUT_ROOT/tools.conf <<-'END'
	cage { doc: "holds", probe: "sh"
	       tools { make    { probe: "$( true )", call: "sh %{root}/in.sh make" }
	               execute { probe: "$( true )", call: "sh %{root}/in.sh" } } }
	END
        echo 'echo "$*" >> "$(dirname "$0")/entered.txt"; exec "$@"' > in.sh
        entered() { echo "entered for:"; sort -u "$WORK/entered.txt" 2>/dev/null | sed 's/^/    /'; rm -f "$WORK/entered.txt"; }
        head='title: "X", tools: ["make", "execute"], build { framework: "make", target: "%.exe" }, choices { one { }, two { } }'
        app a/TEST/test-x.sh "$head" one two
        printf '%%.exe: %%.sh\n\tcp $< $@; chmod +x $@\n' > a/TEST/Makefile
        echo 'hwut { ignore: ["Makefile", "*.exe", "f.sh"] }' > a/TEST/hwut.conf
        echo "--- started bare"
        face run --plain --deterministic --jobs=1
        face plan
        (cd a/TEST; face lib.run.play test-x.sh one)
        entered
        echo "--- with the line that the refusal says"
        app a/TEST/test-x.sh "$head"', execute: "$( %{call.execute} ./%.exe %{choice} )"' one two
        face run --plain --deterministic --jobs=1
        entered
        echo "--- a handler starts a file bare"
        printf '#! /bin/sh\necho "f $*" >> ../../entered.txt\n' > a/TEST/f.sh; chmod +x a/TEST/f.sh
        echo 'hwut { ignore: ["Makefile", "*.exe", "f.sh"], on_exit { tools: ["execute"], execute: "$( ./f.sh close )" } }' > a/TEST/hwut.conf
        face run --plain --deterministic --jobs=1
        grep -h "on_exit" "$WORK/out.txt" | sed 's/^ */    /' | sort -u
        entered
        echo "--- with the line that the refusal says"
        sed -i 's#( ./f.sh#( %{call.execute} ./f.sh#' a/TEST/hwut.conf
        face run --plain --deterministic --jobs=1
        grep -h "on_exit" "$WORK/out.txt" | sed 's/^ */    /' | sort -u
        entered
        echo "--- a container without the start word"
        rm -r a; app a/TEST/test-x.sh 'title: "X", tools: ["make"], build { framework: "make", target: "%.exe" }'
        printf '%%.exe: %%.sh\n\tcp $< $@; chmod +x $@\n' > a/TEST/Makefile
        echo 'hwut { ignore: ["Makefile", "*.exe"] }' > a/TEST/hwut.conf
        cage_of() { printf 'cage { doc: "holds", probe: "sh"\n  tools { make { probe: "$( true )", call: "sh %%{root}/in.sh make" }\n  %s } }\n' "$1" > HWUT_ROOT/tools.conf; }
        cage_of ""
        face run --plain --deterministic --jobs=1
        entry=$(grep -o "write 'execute {.*}'" "$WORK/out.txt" | sed "s/^write '//; s/'\$//")
        echo "--- with the entry that the refusal says"
        cage_of "$entry"
        face run --plain --deterministic --jobs=1
        entered
        ;;
    way)
        root 'local: [ "shell", "absent" ]'
        app a/TEST/test-x.sh 'title: "X", tools: ["absent"]'
        app a/TEST/test-y.sh 'title: "Y", tools: ["shell"]'
        face run --plain --deterministic --jobs=1
        ;;
esac
echo "<hwut-end>"
