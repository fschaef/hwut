#! /usr/bin/env bash
#
# @hwut {
#     title:      "HWUCON parser: annotated tree"
#     choices {
#         comments  { requirements: ["test_writing_support.bash.hwucon"] }
#         own-keys  { requirements: ["test_writing_support.bash.hwucon"] }
#         named     { requirements: ["test_writing_support.bash.hwucon"] }
#         binding   { requirements: ["test_writing_support.bash.hwucon"] }
#         blanks    { requirements: ["test_writing_support.bash.hwucon"] }
#         paths     { requirements: ["test_writing_support.bash.hwucon"] }
#         derived   { requirements: ["test_writing_support.bash.hwucon"] }
#         escapes   { requirements: ["test_writing_support.bash.hwucon"] }
#         operators { requirements: ["test_writing_support.bash.hwucon"] }
#         range     { requirements: ["test_writing_support.bash.hwucon"] }
#         template  { requirements: ["test_writing_support.bash.hwucon"] }
#         faults    { requirements: ["test_writing_support.bash.hwucon"] }
#         fuzz      { requirements: ["test_writing_support.bash.hwucon"] }
#         numbers   { requirements: ["test_writing_support.bash.hwucon"] }
#         oneline   { requirements: ["test_writing_support.bash.hwucon"] }
#         positions { requirements: ["test_writing_support.bash.hwucon"] }
#         quoting   { requirements: ["test_writing_support.bash.hwucon"] }
#         refused   { requirements: ["test_writing_support.bash.hwucon"] }
#         scalars   { requirements: ["test_writing_support.bash.hwucon"] }
#         structure { requirements: ["test_writing_support.bash.hwucon"] }
#         triple    { requirements: ["test_writing_support.bash.hwucon"] }
#         unclosed  { requirements: ["test_writing_support.bash.hwucon"] }
#         relations         { requirements: ["test_writing_support.bash.hwucon"] }
#         relation-faults   { requirements: ["test_writing_support.bash.hwucon"] }
#         symbol-tables     { requirements: ["test_writing_support.bash.hwucon"] }
#         "variants"        { requirements: ["test_writing_support.bash.hwucon"] }
#         variant-faults    { requirements: ["test_writing_support.bash.hwucon"] }
#     }
#     interactive: true
# }
#
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#______________________________________________________________________________
#
# PURPOSE: The bash port of 'python/TEST/test-hwucon.py', choice for
#          choice, held against its GOOD files by '.link'. 'fuzz' draws its
#          3000 mutated headers from the same stream as Python's, and owes
#          the same counts.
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

test_scalars() {
    run "scalars" \
$'a: bare\nb: "quoted \\"x\\" and \\n"\nc: 42\nd: -3.14\ne: 1e-6\nf: true\ng: no\nh: make %.exe\ni: "colon-bound"\nj: null\nk: nihil\nm: True\nn: NULL\nl: \n'
}

test_numbers() {
    run "decimal, with sign and exponent" \
$'a: 42\nb: -0.12\nc: +7e212\nd: 6.02e23\ne: .5\n'
    run "the visual helper enters no value" \
$'a: 1_000\nb: 7_000.5_5\n'
    run "hexadecimal, binary, octal" \
$'a: 0xDEAD_BEEF\nb: 0b0111_11_01\nc: 0o3124\nd: 0XFF\ne: -0b1010\n'
    run "roman" \
$'a: 0rIV\nb: 0rMCMLXXXIV\nc: -0rX\nd: 0rMMMCMXCIX\n'
    run "a sign standing apart from its digits" \
$'a: - 0.12\nb: + 7\nc: - 0xFF\nd: - -1.5e3\n'
    run "what spells no number is a string, and carries quotes" \
$'a: 1.2.3\nb: 0x\nc: 0b012\nd: 1__0\ne: 0rIIII\nf: 0rVX\ng: 0rMMMM\n'
    run "no arithmetic: this language computes nothing" \
$'a: 5 - 1\n'
}

test_quoting() {
    run "quoted: blanks, comment markers and binders are content" \
$'a: "make %.exe"\nb: "not # a comment"\nc: "x = y"\nd: "yes"\n'
    run "unquoted: refused, and shown in the quotes it wants" \
$'a: make\nb: strip.pype\nc: [one, two]\nd: 1\n'
}

test_structure() {
    run "nesting and key-brace" \
$'outer {\n    inner: { deep: 1 }\n    braced { x: 2 }\n}\n'
    run "lists" \
$'commas:   [one, two, three]\nnewlines: [\n    1\n    2\n]\nobjects:  [ { a: 1 }, { a: 2 } ]\nempty:    []\n'
    run "1000 nested objects and lists, 1000 brackets" \
$'given {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\ngiven {\nl: [\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n[\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n]\n}\ngiven {\nm: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n{ m: [\n1\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n] }\n]\n}\ne: !{ ((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((1)))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))) }\nf: !{ ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------1 }\n'
    run "a fault 1000 levels deep: one fault, the rest read" \
$'given {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\no {\nx: yes\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\n}\nafter: 1\n'
    run "a byte order mark before the text" \
$'﻿bom: 1\n'
}

test_oneline() {
    run "two entries, one line, no comma" \
$'caps { timeout_sec: 30, network: false }\n'
    run "a quoted value with blanks, beside a following key" \
$'a { build: "make %.exe", timeout_sec: 5 }\n'
    run "three entries, one line" \
$'x { a: 1, b: "two", c: { d: 3 } }\n'
}

test_comments() {
    run "comments" \
$'# whole line\na: 1   # trailing\n// slashes too\nb: 2   // trailing slashes\nc: bare value # comment cut\n'
}

test_refused() {
    run "refused, each by name" \
$'include "other.conf"\n"include": "a.conf"\na: ${outside.value}\nb += appended\nd: survives\n'
}

test_triple() {
    run "several lines: indentation and blank ends go" \
$'doc: """\n    First line.\n\n      indented more\n    last line\n    """\nafter: 1\n'
    run "on one line; beside another entry; in a list" \
$'a: """one line""", b: 2\nc: ["""x""", "y"]\n'
    run "as written: a quote, a backslash-n, a comment marker" \
$'a: """says "no" \\n # not a comment"""\n'
    run "never closed: a fault, at its beginning" \
$'a: 1\nb: """open\nc: 2\n'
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
FUZZ_BOUND_S=0.5                 # one parse takes a few milliseconds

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

test_fuzz() {
    local LC_ALL=C
    local -A tally=([clean]=0 [with faults]=0 [hang]=0 [exception]=0) example=()
    local k text status
    dr_stream_new fuzz_stream 4711
    for (( k = 0; k < FUZZ_INPUT_N; ++k )); do
        dr_stream_select fuzz_stream FUZZ_SEED_TUPLE
        mutated fuzz_stream "$REPLY"; text=$REPLY
        hwucon_source_lines src "$text"
        hwucon_parse doc src f.hocon bound_s=$FUZZ_BOUND_S; status=$?
        if (( status == 2 )); then
            (( ++tally[hang] ))
            [[ -n ${example[hang]+x} ]] || example[hang]=$text
        elif (( status != 0 )); then
            (( ++tally[exception] ))
            [[ -n ${example[exception]+x} ]] || example[exception]="status $status"$'\n'$text
        elif (( ${#doc_fault_message[@]} )); then
            (( ++tally[with faults] ))
        else
            (( ++tally[clean] ))
        fi
    done
    banner "$FUZZ_INPUT_N mutated headers"
    for k in clean "with faults" hang exception; do printf '    %-12s %d\n' "$k" "${tally[$k]}"; done
    for k in hang exception; do
        [[ -n ${example[$k]+x} ]] && printf 'FIRST %s:\n%s\n' "${k^^}" "${example[$k]}"
    done
}

test_positions() {
    local text=$'hwut {\n    title: "T"\n}'
    run "plain: as its own file" "$text"
    run "offset: same text, region begins at line 40, 3 columns stripped" "$text" 39 3
}

test_range() {
    run "decimal: the ends of 64-bit signed, and one beyond each" \
$'a: 9223372036854775807\nb: -9223372036854775808\nc: - 9223372036854775808\nd: 9223372036854775808\ne: -9223372036854775809\n'
    run "hexadecimal, binary, octal: a 64-bit pattern, two's complement" \
$'a: 0xFFFF_FFFF_FFFF_FFFF\nb: 0x8000_0000_0000_0000\nc: 0x7FFF_FFFF_FFFF_FFFF\nd: - 0xFFFF_FFFF_FFFF_FFFF\ne: 0b1111111111111111111111111111111111111111111111111111111111111111\nf: 0o1777777777777777777777\ng: 0x1_0000_0000_0000_0000\nh: 0o2000000000000000000000\ni: -0x8000_0000_0000_0000\n'
    run "float: beyond a double is a fault, never inf" \
$'a: 1.7976931348623157e308\nb: 1e999\nc: -1e999\nd: 1e-999\n'
    banner "the unsigned reading"
    hwucon_source_lines src $'a: -1\nb: 0x8000_0000_0000_0000\nc: 42\nd: 0\ne: 9223372036854775807\nf: 1.5\ng: true\nh: "7"\n'
    hwucon_parse doc src f.hocon
    local child shown
    for child in ${doc_children[${doc[root]}]}; do
        hwucon_value_repr doc "$child"; shown=$REPLY
        if hwucon_as_unsigned64 doc "$child"; then echo "    ${doc_key[child]}  $shown -> $REPLY"
        else                                      echo "    ${doc_key[child]}  $shown -> None"
        fi
    done
}

test_escapes() {
    run "the four escapes" \
$'a: "tab\\there"\nb: "line\\nbreak"\nc: "say \\"so\\""\nd: "back\\\\slash"\ne: "C:\\\\temp"\n'
    run "no escape: a fault at the backslash, the string refused" \
$'a: "C:\\data"\nb: "x\\qy"\nc: "\\u00e9"\nd: "two \\a and \\b"\ne: "survives"\n'
    run "in a key" \
$'"a\\qb": 1\nc: 2\n'
}

test_operators() {
    run "operator signs are no key" \
$'a: 5 - 1\nb: 5 - = 1\nc: 2 * 3\n+: 1\n--: 1\nd: 4\n'
    run "a delimiter where a key stands" \
$': 1\n= 2\ne: 5\n'
    run "a key may hold such signs among others" \
$'a-b: 1\n"x+": 2\n"-": 3\n'
}

test_template() {
    run "names filled in, from the enclosing object outwards" \
$'root: "/opt/gateway"\ncaps {\n    log:  $"{root}/log"\n    deep: $"{log}/deep"\n}\nplain: "{root} stays as written"\nbrace: $"{{root}} and }}"\nesc:   $"\\t{root}\\n"\nlist:  [$"{root}/a", "{root}"]\n'
    run "several lines: laid out first, then filled in" \
$'two: "x\\ny"\ndoc: $"""\n    head {two}\n      tail {{ok}}\n    """\n'
    run "faults: each at its place" \
$'port: 8080\na: $"{a}"\nb: $"{nowhere}"\nc: $"port {port}"\nd: $"lone } brace"\ne: $"{ root }"\nf: $"{open"\ng: $"{}"\nh: $"{-}"\n$"k": 1\nlater: "L"\ni: $"{caps}"\ncaps { x: 1 }\nj: $"{caps}"\n'
}

test_derived() {
    run "computed from keys above" \
$'vga_base:  0x4000_1000\nadr_hsync: !{ {vga_base} + 0x10 }\nadr_vsync: !{ {vga_base} + 0x14 }\nstride:    !{ {vga_base} + 4 * (2 + 1) }\nseconds:   !{ 5 * 60 * 60 }\nnegative:  !{ -(1 + 2) * - 0rIII }\npattern:   !{ 0xFFFF_FFFF_FFFF_FFFF + 2 }\nlist:      [!{ 1 + 1 }, !{ {adr_vsync} - {adr_hsync} }]\n'
    run "over several lines: a line end is a blank" \
$'base: 0x4000_0000\nadr:  !{\n          {base}\n        + 4 * ( 2\n              + 1 ) }\nnext: !{ {"adr"} + 1 }, last: 1\n'
    run "the ends of 64-bit signed: reached, and left" \
$'max:  9223372036854775807\na: !{ {max} }\nb: !{ {max} + 1 }\nc: !{ - {max} - 1 }\nd: !{ - {max} - 2 }\ne: !{ {max} * 2 }\nf: !{ - 0x8000_0000_0000_0000 }\n'
    run "faults: each at its place" \
$'text: "x"\nflag: true\na: !{ 10 / 2 }\nb: !{ 1.5 + 1 }\nc: !{ {text} + 1 }\nd: !{ {flag} + 1 }\ne: !{ {nowhere} }\nf: !{}\ng: !{ 1 + }\nh: !{ (1 + 2 }\ni: !{ 1 2 }\nj: !{ 0x }\nk: !"1 + 1"\nl: !{ 1 + 1\nl: 1\n'
}


test_ownkeys() {
    run "named below; no entry of the object" \
$'given {\n    root: "/opt/rig"\n    base: 0x4000_0000\n    log:  $"{root}/log"\n}\ntitle: $"{root} probe"\nhsync: !{ {base} + 0x10 }\ncaps { deep: $"{log}/deep" }\n'
    run "an entry of the object stands before its given key" \
$'given { x: "given" }\nx: "entry"\ny: $"{x}"\n'
    run "seen from inside the object only; stated above only" \
$'a: $"{later}"\ngiven { later: "now" }\ninner { given { own: "mine" } }\nb: $"{own}"\n'
    run "no braces: a fault; a second block describes further keys" \
$'given: 5\ngiven { a: "1" }\ngiven { b: "2" }\nc: $"{a}"\nd: $"{b}"\n'
}

test_named() {
    run "in quotes: template, text of several lines, expression" \
$'"shop.sh report": "red"\n"base addr": 0x20\nbase: 0x10\na: $"{"shop.sh report"} failed"\nb: !{ {"base addr"} + {base} }\nc: $"""\n    {"shop.sh report"} twice\n    """\n'
    run "a key is its text however written; an escape in the name" \
$'root: "/opt"\n"say \\"hi\\"": "hello"\na: $"{"root"}/x"\nb: $"{"say \\"hi\\""} there"\n'
    run "by path" \
$'caps.log: "/var"\ncaps.deep.n: 3\n"caps.log": "one key"\na: $"{caps.log}/x"\nb: !{ {caps.deep.n} * 2 }\nc: $"{"caps.log"}"\n'
    run "faults" \
$'k: "v"\nn: 3\na: $"{"nope"}"\nb: $"{"n"}"\nc: $"{"k" }"\nd: $"{""}"\ne: $"{"a\\qb"}"\nf: $"{k.x}"\ng: $"{k..x}"\nh: !{ {"k"} + 1 }\ni: $"{"k}"\nj: !{ {"k} + 1 }\n'
}

test_blanks() {
    #  RETURN: 0; the choice 'blanks' of the Python test.
    run "a no-break space, in a key and in a value" \
$'k\xC2\xA0: 1\nk\xC2\xA02: 2\n\xC2\xA0k3: 3\ncaps\xC2\xA0{\n    log: 1\n}\nv1:\xC2\xA01\nv2: 2\xC2\xA0\nv3: tr\xC2\xA0ue\nv4: [1,\xC2\xA02 ]\nok: 3\n'
    run "the first and the last character of every range of the list" \
$'k1\x01: 1\nk2\x08: 1\nk3\x0B: 1\nk4\x0C: 1\nk5\x0E: 1\nk6\x1C: 1\nk7\x1F: 1\nk8\x7F: 1\nk9\xC2\x9F: 1\nk10\xC2\xAD: 1\nk11\xD8\x9C: 1\nk12\xE1\x9A\x80: 1\nk13\xE2\x80\x80: 1\nk14\xE2\x80\x8B: 1\nk15\xE2\x80\x8E: 1\nk16\xE2\x80\x8F: 1\nk17\xE2\x80\xA8: 1\nk18\xE2\x80\xAF: 1\nk19\xE2\x81\x9F: 1\nk20\xE2\x81\xA0: 1\nk21\xE2\x81\xA6: 1\nk22\xE2\x81\xA9: 1\nk23\xE3\x80\x80: 1\nk24\xEF\xBB\xBF: 1\nok: 3\n'
    run "their neighbours: a blank, and letters of a key" \
$'k1\x09: 1\nk2\xC2\xA1: 1\nk3\xC2\xAC: 1\nk4\xC2\xAE: 1\nk5\xE2\x80\x8C: 1\nk6\xE2\x80\x8D: 1\nk7\xE2\x80\x90: 1\nk8\xE2\x80\xA7: 1\nk9\xE2\x80\xB0: 1\nk10\xE2\x81\x9E: 1\nk11\xE3\x80\x81: 1\n'
    run "no line end but LF, CR LF and CR" \
$'a: 1\x0B\nb: 1\x0C\nc: 1\xC2\x85\nd: 1\xE2\x80\xA8\ne: 1\xE2\x80\xA9\nf: 1\ng: x\n'
    run "quotes and comments keep it" \
$'# a\xC2\xA0comment\n"k\xC2\xA0": 1    #\xC2\xA0and one behind a value\ngiven { "n\xC2\xA0": "v", s: "in\xC2\xA0side" }\nt: $"{"n\xC2\xA0"}"    //\xC2\xA0and another\n'
    run "a name in braces is written as a key is" \
$'given { n: 1, s: "x", l: [1] }\na: !{ {n\xC2\xA0} + 1 }\nb: !{ 1 +\xC2\xA01 }\nc: $"y{\xC2\xA0s}"\nd: ~[ {l\xC2\xA0} ]\nok: 3\n'
    run "variants" \
$'variants\xC2\xA0[ @OS [ LINUX,\xC2\xA0BSD ] ]\na: 1\n@\xC2\xA0OS.LINUX { a: 2 }\n@OS.BSD\xC2\xA0: @OS.LINUX { a: 3 }\n'
    run "a column counts characters, not bytes" \
$'"\xC3\xBC \xE2\x82\xAC \xF0\x9F\x98\x80": 1, z: 1\nb { "\xC3\xBC \xE2\x82\xAC \xF0\x9F\x98\x80": 1 } c\nd: $"\xC3\xBC \xE2\x82\xAC \xF0\x9F\x98\x80 {nowhere}"\ne: !{ {"\xC3\xBC \xE2\x82\xAC \xF0\x9F\x98\x80"} }\nf: [{ "\xC3\xBC \xE2\x82\xAC \xF0\x9F\x98\x80": 1 }, "\xC3\xBC \xE2\x82\xAC \xF0\x9F\x98\x80", x]\nk\xC3\xBC \xE2\x82\xAC \xF0\x9F\x98\x80\xC2\xA0: 1\n'
}

test_binding() {
    run "':' binds, a brace binds; '=' and '+=' are refused" \
$'a: 1\nb = 2\nc { x: 1 }\nd: { y: 2 }\nf += 1\n'
    run "',' and the line's end separate, a blank never does" \
$'a: 1, b: 2\nc: 3  d: 4\ne { x: 1 } f: 2\nl: [1, 2\n    3]\nm: [1 2]\nn: true # comment\no: 1 // comment\n'
    run "the retired words, a binder without value" \
$'a: yes\nb: no\nc: nil\nd: none\ne: nihil\nf: null\ng: [null, true, false]\nh:\ni: # comment\nj { k: }\n'
    run "a bare key: blanks inside belong to it; '+' wants quotes" \
$'a b c: "abc"\nobjective-c: 1\nc++: 2\n"c++": 3\nk: $"{a b c}!"\n'
}

test_paths() {
    run "a dot parts a path; a key in quotes is one key" \
$'caps.timeout_sec: 30\ncaps.log: "/var"\n"delivery.json": 1\na.b.c: true\n'
    run "further members: by a path, by a second brace, mixed" \
$'caps { deep.x: 1 }\ncaps.deep.y: 2\ncaps { log: "/var" }\ncaps { deep { z: 3 } }\n'
    run "a member stands once" \
$'a: 12\na: 13\nb.x: 1\nb.x: 2\nb { x: 3 }\nb: 4\n'
    run "what stands above is seen from a later brace of the object" \
$'a { q: "Q" }\na { y: $"{q}" }\nb.r: "R"\nb.s: $"{r}"\n'
    run "given: a second block and a path describe further keys" \
$'given { r: "R" }\ngiven { s: "S" }\ngiven.t: "T"\nu: $"{r}{s}{t}"\n'
    run "faults: no object there, a name missing, three quotes, empty" \
$'a: 12\na.z: 1\nc..d: 1\n.e: 1\nf.: 1\n"""k""": 1\n"": 2\nok: 3\n'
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

IFS= read -r -d '' relation_text <<'TEXT'
variants [ @OS [ WINDOWS, LINUX, BSD, MACOS ] ]
base:  ["-Wall"]
extra: ["-g", "-O0"]
all:   ~[ {base}, "-O2", {extra} ]
none:  ~[]
tool {
    flags: ~[ {base}, "-c" ]
    exe:   "hwut"
    @OS.WINDOWS { flags: ~[ {flags}, "/utf-8" ], exe: $"{exe}.exe" }
    license: "free"
    shell:   "sh"
    retries: 1
    port:    !{ {retries} * 2 }
    @OS.BSD   { shell: "csh", retries: 3, port: !{ {port} + 1 } }
    @OS.LINUX : @OS.BSD { }
    @OS.MACOS : @OS.LINUX { license: "commercial" }
}
env { PATH: "/bin" }
@OS.WINDOWS { env { PATH: $"{PATH};C:/rig" } }
TEXT

IFS= read -r -d '' relation_fault_text <<'TEXT'
variants [ @OS [ WINDOWS, LINUX, BSD, MACOS, SOLARIS ], @CPU [ ARM ] ]
n: 3
a: ~[ {n} ]
b: ~[ {nowhere} ]
c: ~[ "x" "y" ]
d: ~[ {d} ]
t { k: 1
    @OS.LINUX : @OS.BSD { k: 2 }
    @OS.BSD { k: 3 }
    @OS.WINDOWS : @CPU.ARM { k: 4 }
    @OS.MACOS : { k: 5 }
    @OS.SOLARIS { k: $"{k}", j: $"{j}" }
    j: "late" }
TEXT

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

test_relations() {
    #  RETURN: 0; list and variant relations, read for no variant and each one.
    local names
    for names in "" OS.WINDOWS OS.BSD OS.LINUX OS.MACOS; do run_for "read for " "$relation_text" "$names"; done
}

test_relation_faults() {
    #  RETURN: 0; the faults of relations, the same for every reading.
    local names
    for names in "" OS.LINUX OS.WINDOWS OS.SOLARIS; do run_for "faults, read for " "$relation_fault_text" "$names"; done
}


declare -A choice_map=(
    [scalars]=test_scalars [numbers]=test_numbers [quoting]=test_quoting
    [structure]=test_structure [oneline]=test_oneline [comments]=test_comments
    [refused]=test_refused [triple]=test_triple [unclosed]=test_unclosed
    [fuzz]=test_fuzz [faults]=test_faults [positions]=test_positions
    [range]=test_range
    [escapes]=test_escapes
    [operators]=test_operators
    [template]=test_template
    [derived]=test_derived
    [own-keys]=test_ownkeys
    [named]=test_named
    [binding]=test_binding
    [blanks]=test_blanks
    [paths]=test_paths
    [variants]=test_variants
    [variant-faults]=test_variant_faults
    [symbol-tables]=test_symbol_tables
    [relations]=test_relations
    [relation-faults]=test_relation_faults
)
hwut_runner_new runner "HWUCON parser: annotated tree;" choice_map
hwut_runner_run runner "$@"
