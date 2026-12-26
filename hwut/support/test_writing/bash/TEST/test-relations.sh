#! /usr/bin/env bash
#
# @hwut {
#     title:      "HWUCON parser: relations"
#     choices {
#         own-keys  { requirements: ["test_writing_support.bash.hwucon_relations"] }
#         derived   { requirements: ["test_writing_support.bash.hwucon_relations"] }
#         template  { requirements: ["test_writing_support.bash.hwucon_relations"] }
#         relations         { requirements: ["test_writing_support.bash.hwucon_relations"] }
#         relation-faults   { requirements: ["test_writing_support.bash.hwucon_relations"] }
#     }
#     interactive: true
# }
#
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#______________________________________________________________________________
#
# PURPOSE: The bash port of 'python/TEST/test-relations.py', choice for
#          choice, held against its GOOD files by '.link'.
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
    [template]=test_template
    [derived]=test_derived
    [own-keys]=test_ownkeys
    [relations]=test_relations
    [relation-faults]=test_relation_faults
)
hwut_runner_new runner "HWUCON parser: relations;" choice_map
hwut_runner_run runner "$@"
