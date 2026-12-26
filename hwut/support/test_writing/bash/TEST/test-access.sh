#! /usr/bin/env bash
#
# @hwut {
#     title:      "HWUCON parser: access"
#     choices {
#         positions { requirements: ["test_writing_support.bash.hwucon_access"] }
#         symbol-tables     { requirements: ["test_writing_support.bash.hwucon_access"] }
#     }
#     interactive: true
# }
#
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#______________________________________________________________________________
#
# PURPOSE: The bash port of 'python/TEST/test-access.py', choice for choice,
#          held against its GOOD files by '.link'.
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
    #  RETURN: 0; the text '$2' parsed -- its lines numbered from 1 + '$3',
    #          offset by '$4' columns -- and tree and faults printed under
    #          the banner '$1'.
    banner "$1"
    hwucon_source_lines src "$2" "${3:-0}" "${4:-0}"
    hwucon_parse doc src f.hocon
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

test_positions() {
    local text=$'hwut {\n    title: "T"\n}'
    run "plain: as its own file" "$text"
    run "offset: same text, region begins at line 40, 3 columns stripped" "$text" 39 3
}

IFS= read -r -d '' shared_text <<'TEXT'
variants [ @OS [ WINDOWS, LINUX ] ]
given { root: "/opt/rig"
        base: 0x4000_0000
        @OS.WINDOWS { root: "C:/rig" } }
title: "shared"
TEXT

IFS= read -r -d '' using_text <<'TEXT'
log:   $"{root}/log"
hsync: !{ {base} + 0x10 }
run:   $"{test} {choice}"
given { base: 7 }
own:   !{ {base} }
shell: "sh"
@OS.WINDOWS { shell: "pwsh" }
lost:  $"{nowhere}"
TEXT

joined() {
    #  RETURN: 0, REPLY = the names '$1', parted by blanks, with ', ' between them;
    #             '$2' where there are none.
    REPLY=${1// /, }
    [[ -n $REPLY ]] || REPLY=$2
}

run_for() {
    #  RETURN: 0; the text '$2', read for the variants '$3' and with the tables '$4',
    #          printed as 'run' prints it;
    #          1, the reading was refused, why is printed.
    joined "$3" "no variant"; banner "$1$REPLY"
    hwucon_source_lines src "$2"
    hwucon_parse doc src f.hocon variants="$3" given="${4:-}" || { echo "ValueError: $REPLY"; return 1; }
    show "${doc[root]}"
    faults
}

test_symbol_tables() {
    #  RETURN: 0; a text's givens extracted and handed to another parse.
    local names
    run "the shared text" "$shared_text"
    hwucon_symbol_table plain  test str test-a.py  choice str fast
    for names in "" "OS.WINDOWS"; do
        hwucon_source_lines src "$shared_text"
        hwucon_parse doc src shared.conf variants="$names"
        hwucon_givens table doc
        joined "$names" "no variant"; banner "its givens, read for $REPLY"
        show "${table[root]}" 0 table
        joined "${table[variants]}" none; echo "variants declared: $REPLY"
        run_for "handed in, with {test, choice}, read for " "$using_text" "$names" "table plain"
    done
    run "nothing handed in" "$using_text"
    hwucon_source_lines src $'a: 1\n'
    hwucon_parse doc src f.hocon
    banner "a text without givens"
    if hwucon_givens table doc; then echo "a table"; else echo None; fi
}

declare -A choice_map=(
    [positions]=test_positions
    [symbol-tables]=test_symbol_tables
)
hwut_runner_new runner "HWUCON parser: access;" choice_map
hwut_runner_run runner "$@"
