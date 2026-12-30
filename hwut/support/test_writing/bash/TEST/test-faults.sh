#! /usr/bin/env bash
#
# @hwut {
#     title:      "HWUCON parser: faults"
#     choices {
#         faults    { requirements: ["test_writing_support.bash.hwucon_faults"] }
#         fuzz      { requirements: ["test_writing_support.bash.hwucon_faults"] }
#         room      { requirements: ["test_writing_support.bash.hwucon_faults"] }
#         refused   { requirements: ["test_writing_support.bash.hwucon_faults"] }
#         unclosed  { requirements: ["test_writing_support.bash.hwucon_faults"] }
#     }
#     interactive: true
# }
#
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#______________________________________________________________________________
#
# PURPOSE: The bash port of 'python/TEST/test-faults.py', choice for
#          choice, held against its GOOD files by '.link'. 'fuzz' draws its
#          3000 mutated headers from the same stream as Python's, and owes
#          the same counts. THE BOUND IS THE PAGE'S, not the parser's: a
#          ticker signals the page every few seconds, and a parse found
#          running past FUZZ_BOUND_S is reported as the hang and ends the
#          page.
#______________________________________________________________________________
source "$(dirname "$0")/../hwut_runner.sh"
source "$(dirname "$0")/../hwucon.sh"
source "$(dirname "$0")/../deterministic_random.sh"

banner() { echo; echo "--- $1 ---"; }

show() {
    #  RETURN: 0; the node '$1' of the tree '$3' ('doc') printed, positions
    #          included, indented by '$2' levels.
    local node=$1 indent=${2:-0} tree=${3:-doc} pad child
    local -n _t_kind=${tree}_kind _t_position=${tree}_position _t_children=${tree}_children
    local -n _t_key=${tree}_key _t_key_position=${tree}_key_position
    printf -v pad '%*s' $(( 4 * indent )) ''
    case ${_t_kind[node]} in
        object)
            echo "$pad{ at ${_t_position[node]}"
            for child in ${_t_children[node]}; do
                echo "$pad  key '${_t_key[child]}' at ${_t_key_position[child]} ->"
                show "$child" $(( indent + 1 )) "$tree"
            done
            echo "$pad}" ;;
        list)
            echo "$pad[ at ${_t_position[node]}"
            for child in ${_t_children[node]}; do show "$child" $(( indent + 1 )) "$tree"; done
            echo "$pad]" ;;
        *)
            hwucon_value_repr "$tree" "$node"
            echo "$pad$REPLY (${_t_kind[node]}) at ${_t_position[node]}" ;;
    esac
}

run() {
    #  RETURN: 0; the text '$2' parsed, and tree and faults printed under
    #          the banner '$1'.
    banner "$1"
    hwucon_parse doc "$2" f.hocon
    show "${doc[root]}"
    faults
}

faults() {
    #  RETURN: 0; the faults of the tree 'doc' printed.
    local i
    for (( i = 0; i < ${#doc_fault_message[@]}; ++i )); do
        hwucon_fault_text doc $i; echo "FAULT $REPLY"
    done
}

test_refused() {
    run "refused, each by name" \
$'include "other.conf"\n"include": "a.conf"\na: ${outside.value}\nb += appended\nd: survives\n'
}

test_faults() {
    run "faults accumulate" \
$'a: 1\na: 2\nb: "unterminated\n}\nc {\n    d: 3\n'
    run "a fault inside an object on one line: one fault each" \
$'a { c++: 1 }\nb { c = 1 }\nd { e: 1 f: 2 }\ng { h: ${x} }\ni { j { k: 1 x } }\nl: [1, ${y}, 2]\nm: 1 }\nn: 2\n'
    run "one mistake, one fault: an unquoted string is one" \
$'a: xx 1\nb: [1 zz, 2]\nc: [k: 1]\nd: =1\ne:1\nf: [1, 2]\ng: yes please\nh: 99999999999999999999 x\ni: [xx yy, 2]\nj: 3\n'
}

test_unclosed() {
    run "a list closed by the object's brace" \
$'"@hwut" { title: "B", choices: [ }\nafter: 1\n'
    run "a stray character in a list" \
$'a: [1, ; 2]\n'
}

FUZZ_SEED_TUPLE=(
$'"@hwut" {\n    title:    "T"\n    choices:  ["a", "b"]\n    tolerance { eq_pattern: ["x.*"] }\n    n:        -1.5e3\n    f:        true\n}\n'
$'hwut {\n    target     { clean: "./c.sh" }\n    dependency { "a.py": ["b.py one"] }\n    ignore:     ["x"]   // comment\n    # comment\n}\n'
)
#  WHAT A TYPO IS MADE OF: the characters HWUCON gives meaning to, a few
#  that it refuses by name, and some ordinary ones.
FUZZ_ALPHABET=('{' '}' '[' ']' '"' ',' '=' ':' '#' '/' '\' '$' ' ' $'\n' $'\t' '-' '+' '.' 'e' 'E' '0' 'a'
               '"""' '${' '//' '+=')
FUZZ_INPUT_N=3000
FUZZ_BOUND_S=60                  # no parse comes near it: it only ends one that never would

mutated() {
    #  RETURN: 0, REPLY = the text '$2' edited by one to four random
    #             insertions, deletions and duplications of a short stretch,
    #             drawn from the stream '$1'.
    local stream_name=$1 text=$2 n k i j
    dr_stream_next_int "$stream_name" 1 4; n=$REPLY
    for (( k = 0; k < n; ++k )); do
        dr_stream_next_int "$stream_name" 0 ${#text}; i=$REPLY
        dr_stream_next_int "$stream_name" 0 2
        case $REPLY in
            0) dr_stream_select "$stream_name" FUZZ_ALPHABET
               text=${text:0:i}$REPLY${text:i} ;;
            1) text=${text:0:i}${text:i+1} ;;
            *) dr_stream_next_int "$stream_name" 0 ${#text}; j=$REPLY
               text=${text:0:i}${text:j:5}${text:i} ;;
        esac
    done
    REPLY=$text
}

fuzz_report() {
    #  RETURN: 0; the counts of 'fuzz_tally' and the first example of a hang
    #          and of an exception, if any, are printed.
    local k
    banner "$FUZZ_INPUT_N mutated headers"
    for k in clean "with faults" hang exception; do printf '    %-12s %d\n' "$k" "${fuzz_tally[$k]}"; done
    for k in hang exception; do
        [[ -n ${fuzz_example[$k]+x} ]] && printf 'FIRST %s:\n%s\n' "${k^^}" "${fuzz_example[$k]}"
    done
    return 0
}

fuzz_tick() {
    #  RETURN: 0, no parse runs, or the one that does began less than
    #             FUZZ_BOUND_S ago. Else it does not return: the parse is
    #             counted as the hang, the counts are printed and the page
    #             ends -- bash cannot leave a function from a trap.
    (( fuzz_began_s >= 0 && SECONDS - fuzz_began_s > FUZZ_BOUND_S )) || return 0
    fuzz_tally[hang]=1; fuzz_example[hang]=$fuzz_text
    fuzz_report
    exit 0
}

test_fuzz() {
    local LC_ALL=C
    declare -gA fuzz_tally=([clean]=0 [with faults]=0 [hang]=0 [exception]=0) fuzz_example=()
    declare -g  fuzz_began_s=-1 fuzz_text=""
    #  THE SHELL THAT PARSES is signalled, by its own id: with --interactive a
    #  choice runs in a child of the page, and '$$' would name the page -- which
    #  has no trap and would die of the signal (MEASURED 2026-12-25).
    local k text status ticker me=$BASHPID
    trap fuzz_tick USR1
    ( while sleep 5; do kill -USR1 "$me" 2>/dev/null || exit; done ) >/dev/null 2>&1 &
    ticker=$!
    dr_stream_new fuzz_stream 4711
    for (( k = 0; k < FUZZ_INPUT_N; ++k )); do
        dr_stream_select fuzz_stream FUZZ_SEED_TUPLE
        mutated fuzz_stream "$REPLY"; text=$REPLY
        fuzz_text=$text; fuzz_began_s=$SECONDS
        hwucon_parse doc "$text" f.hocon; status=$?
        fuzz_began_s=-1
        if (( status != 0 )); then
            (( ++fuzz_tally[exception] ))
            [[ -n ${fuzz_example[exception]+x} ]] || fuzz_example[exception]="status $status"$'\n'$text
        elif (( ${#doc_fault_message[@]} )); then
            (( ++fuzz_tally[with faults] ))
        else
            (( ++fuzz_tally[clean] ))
        fi
    done
    kill "$ticker" 2>/dev/null; trap - USR1
    fuzz_report
}

test_room() {
    #  RETURN: 0; the room for faults is the caller's to give: with none given
    #          every fault is collected; with N the reading stops at the N-th,
    #          and there is no document.
    local text=$'a: 1\nb = 2\nc: yes\nd: [1, ${x}]\ne: 5\n' room
    for room in "" 1 2 3 9; do
        if [[ -z $room ]]; then banner "room for every fault"; hwucon_parse doc "$text" f.hocon
        else                    banner "room for $room";       hwucon_parse doc "$text" f.hocon fault_max="$room"
        fi
        faults
        set -- ${doc_children[${doc[root]}]}; echo "entries: $#"
    done
}

declare -A choice_map=(
    [refused]=test_refused [unclosed]=test_unclosed
    [fuzz]=test_fuzz [faults]=test_faults [room]=test_room
)
hwut_runner_new runner "HWUCON parser: faults;" choice_map
hwut_runner_run runner "$@"
