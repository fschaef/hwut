#! /usr/bin/env bash
#
# @hwut {
#     title:      "HWUCON parser: values"
#     choices {
#         escapes   { requirements: ["test_writing_support.bash.hwucon_values"] }
#         operators { requirements: ["test_writing_support.bash.hwucon_values"] }
#         range     { requirements: ["test_writing_support.bash.hwucon_values"] }
#         numbers   { requirements: ["test_writing_support.bash.hwucon_values"] }
#         quoting   { requirements: ["test_writing_support.bash.hwucon_values"] }
#         scalars   { requirements: ["test_writing_support.bash.hwucon_values"] }
#         triple    { requirements: ["test_writing_support.bash.hwucon_values"] }
#     }
#     interactive: true
# }
#
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#______________________________________________________________________________
#
# PURPOSE: The bash port of 'python/TEST/test-values.py', choice for choice,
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

declare -A choice_map=(
    [scalars]=test_scalars [numbers]=test_numbers [quoting]=test_quoting
    [triple]=test_triple
    [range]=test_range
    [escapes]=test_escapes
    [operators]=test_operators
)
hwut_runner_new runner "HWUCON parser: values;" choice_map
hwut_runner_run runner "$@"
