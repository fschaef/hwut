#! /usr/bin/env bash
#
# @hwut {
#     title:      "HOCON parser: subset (A), annotated tree"
#     choices {
#         comments  { requirements: ["test_writing_support.bash.hocon"] }
#         own-keys  { requirements: ["test_writing_support.bash.hocon"] }
#         named     { requirements: ["test_writing_support.bash.hocon"] }
#         binding   { requirements: ["test_writing_support.bash.hocon"] }
#         paths     { requirements: ["test_writing_support.bash.hocon"] }
#         derived   { requirements: ["test_writing_support.bash.hocon"] }
#         escapes   { requirements: ["test_writing_support.bash.hocon"] }
#         operators { requirements: ["test_writing_support.bash.hocon"] }
#         range     { requirements: ["test_writing_support.bash.hocon"] }
#         template  { requirements: ["test_writing_support.bash.hocon"] }
#         faults    { requirements: ["test_writing_support.bash.hocon"] }
#         fuzz      { requirements: ["test_writing_support.bash.hocon"] }
#         numbers   { requirements: ["test_writing_support.bash.hocon"] }
#         oneline   { requirements: ["test_writing_support.bash.hocon"] }
#         positions { requirements: ["test_writing_support.bash.hocon"] }
#         quoting   { requirements: ["test_writing_support.bash.hocon"] }
#         refused   { requirements: ["test_writing_support.bash.hocon"] }
#         scalars   { requirements: ["test_writing_support.bash.hocon"] }
#         structure { requirements: ["test_writing_support.bash.hocon"] }
#         triple    { requirements: ["test_writing_support.bash.hocon"] }
#         unclosed  { requirements: ["test_writing_support.bash.hocon"] }
#     }
#     interactive: true
# }
#
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#______________________________________________________________________________
#
# PURPOSE: The bash port of 'python/TEST/test-hwut_hocon.py', choice for
#          choice, held against its GOOD files by '.link'. 'fuzz' draws its
#          3000 mutated headers from the same stream as Python's, and owes
#          the same counts.
#______________________________________________________________________________
source "$(dirname "$0")/../hwut_runner.sh"
source "$(dirname "$0")/../hwut_hocon.sh"
source "$(dirname "$0")/../deterministic_random.sh"

banner() { echo; echo "--- $1 ---"; }

show() {
    #  RETURN: 0; the node '$1' of the tree 'doc' printed, positions
    #          included, indented by '$2' levels.
    local node=$1 indent=${2:-0} pad child
    printf -v pad '%*s' $(( 4 * indent )) ''
    case ${doc_kind[node]} in
        object)
            echo "$pad{ at ${doc_position[node]}"
            for child in ${doc_children[node]}; do
                echo "$pad  key '${doc_key[child]}' at ${doc_key_position[child]} ->"
                show "$child" $(( indent + 1 ))
            done
            echo "$pad}" ;;
        list)
            echo "$pad[ at ${doc_position[node]}"
            for child in ${doc_children[node]}; do show "$child" $(( indent + 1 )); done
            echo "$pad]" ;;
        *)
            hocon_value_repr doc "$node"
            echo "$pad$REPLY (${doc_kind[node]}) at ${doc_position[node]}" ;;
    esac
}

run() {
    #  RETURN: 0; the text '$2' parsed -- its lines numbered from 1 + '$3',
    #          offset by '$4' columns -- and tree and faults printed under
    #          the banner '$1'.
    banner "$1"
    hocon_source_lines src "$2" "${3:-0}" "${4:-0}"
    hocon_parse doc src f.hocon
    show "${doc[root]}"
    local i
    for (( i = 0; i < ${#doc_fault_message[@]}; ++i )); do
        hocon_fault_text doc $i; echo "FAULT $REPLY"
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
#  WHAT A TYPO IS MADE OF: the characters HOCON gives meaning to, a few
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
        hocon_source_lines src "$text"
        hocon_parse doc src f.hocon bound_s=$FUZZ_BOUND_S; status=$?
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
    hocon_source_lines src $'a: -1\nb: 0x8000_0000_0000_0000\nc: 42\nd: 0\ne: 9223372036854775807\nf: 1.5\ng: true\nh: "7"\n'
    hocon_parse doc src f.hocon
    local child shown
    for child in ${doc_children[${doc[root]}]}; do
        hocon_value_repr doc "$child"; shown=$REPLY
        if hocon_as_unsigned64 doc "$child"; then echo "    ${doc_key[child]}  $shown -> $REPLY"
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
    [paths]=test_paths
)
hwut_runner_new runner "HOCON parser: subset (A), annotated tree;" choice_map
hwut_runner_run runner "$@"
