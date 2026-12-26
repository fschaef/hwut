#! /usr/bin/env bash
#
# @hwut {
#     title:      "HWUCON parser: variants"
#     choices {
#         "variants"        { requirements: ["test_writing_support.bash.hwucon_variants"] }
#         variant-faults    { requirements: ["test_writing_support.bash.hwucon_variants"] }
#     }
#     interactive: true
# }
#
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#______________________________________________________________________________
#
# PURPOSE: The bash port of 'python/TEST/test-variants.py', choice for choice,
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

IFS= read -r -d '' variant_text <<'TEXT'
variants [
    @OS        [ WINDOWS [ 10 [ SERVER, DESKTOP ], 11 [ SERVER, DESKTOP ] ],
                 LINUX, MACOS, BSD, QNX ]
    @TRANSPORT [ TCP, UDP, CAN, MOST ]
]
# general first, the sections of an object at its end
env { PYTHON:  "python3"
      path:    ["adm/tools"]
      command: $"{PYTHON} -m hwut"
      @OS.WINDOWS { PYTHON: "python"
                    @OS.WINDOWS.10 { @OS.WINDOWS.10.SERVER  { PYTHON: "py -3.9" }
                                     @OS.WINDOWS.10.DESKTOP { PYTHON: "py" } } }
      @OS.LINUX   { path: ["/usr/local/bin"] } }
# an object in a section adapts the members it names, no more
greeting { x: "Hi", y: "world" }
@OS.WINDOWS { greeting { x: "Hallo" } }
line: $"{greeting.x} {greeting.y}"
# a section above the key it overrides
@OS.BSD { tmp: "/var/tmp" }
tmp: "/tmp"
log: $"{tmp}/hwut.log"
link { port: 5000, retries: 0
       @OS.BSD { @TRANSPORT.TCP { port: 7000 }
                 @TRANSPORT.UDP { port: 7001, retries: 3 } } }
# an object in a list; a given block
step: [ { run: "make", @OS.WINDOWS { run: "nmake" } }, { run: "test" } ]
given { root: "/opt"
        @OS.WINDOWS { root: "C:/hwut" } }
bin: $"{root}/bin"
TEXT

IFS= read -r -d '' variant_fault_text <<'TEXT'
variants [ @OS [ WINDOWS [ 10, 11 ], LINUX ], @TRANSPORT [ TCP, UDP ] ]
a: 1
@OS.WINDOWS.12 { a: 2 }
@WINDOWS { a: 2 }
@OS.WINDOWS a: 2
b { x: 0, @TRANSPORT.TCP { x: 1 }
          @OS.WINDOWS    { x: 2 } }
c { x: 0, @OS.LINUX { x: 1 }
          @OS.LINUX { x: 2 } }
d { x: 0, @OS.LINUX { @OS.WINDOWS.10 { x: 1 } } }
e { b { c: 0 }, @OS.WINDOWS { b.c: 1 }
                @OS.LINUX { given { p: 1 } } }
# a variant adapts what stands: no new key, an object as an object
g { x: 1, h { y: 2 } }
@OS.LINUX { g { z: 3, x { q: 1 }, h: 5, h2 { y: 4 } } }
variants [ @X [ Y ] ]
f { variants [ @X [ Y ] ] }
variants: 5
TEXT

IFS= read -r -d '' declaration_fault_text <<'TEXT'
variants [ @os [ windows ], OS [ A ], @B, @C [ D, D, @E ] ]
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

test_variants() {
    #  RETURN: 0; one text read for no variant and three sets.
    local names
    for names in "" "OS.WINDOWS" "OS.WINDOWS OS.WINDOWS.10 OS.WINDOWS.10.SERVER" "OS.BSD TRANSPORT.UDP"; do
        run_for "read for " "$variant_text" "$names"
        joined "${doc[triggered]}" none; echo "triggered: $REPLY"
    done
}

test_variant_faults() {
    #  RETURN: 0; the faults of sections and declarations, the sets refused.
    local names
    for names in "" "OS.LINUX"; do run_for "faults, read for " "$variant_fault_text" "$names"; done
    run "faults of a declaration" "$declaration_fault_text"
    for names in "OS.LINUX OS.WINDOWS" "OS.WINDOWS.12" "WINDOWS"; do run_for "handed in: " "$variant_fault_text" "$names"; done
    banner "a text that declares nothing, read for OS.WINDOWS"
    hwucon_source_lines src $'a: 1\n'
    hwucon_parse doc src f.hocon variants=OS.WINDOWS
    show "${doc[root]}"
    joined "${doc[triggered]}" none; echo "faults: ${#doc_fault_message[@]}; triggered: $REPLY"
}

declare -A choice_map=(
    [variants]=test_variants
    [variant-faults]=test_variant_faults
)
hwut_runner_new runner "HWUCON parser: variants;" choice_map
hwut_runner_run runner "$@"
