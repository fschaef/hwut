#! /usr/bin/env bash
#
# @hwut {
#     title:      "HWUCON parser: access"
#     choices {
#         positions { requirements: ["test_writing_support.bash.hwucon_access"] }
#         sources   { requirements: ["test_writing_support.bash.hwucon_access"] }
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

test_positions() {
    local text=$'hwut {\n    title: "T"\n}'
    run "plain: as its own file" "$text"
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
    #          printed as 'run' prints it.
    joined "$3" "no variant"; banner "$1$REPLY"
    hwucon_parse doc "$2" f.hocon variants="$3" given="${4:-}"
    show "${doc[root]}"
    faults
}

test_symbol_tables() {
    #  RETURN: 0; a text's givens extracted and handed to another parse.
    local names
    run "the shared text" "$shared_text"
    hwucon_symbol_table plain  test str test-a.py  choice str fast
    for names in "" "OS.WINDOWS"; do
        hwucon_parse doc "$shared_text" shared.conf variants="$names"
        hwucon_givens table doc
        joined "$names" "no variant"; banner "its givens, read for $REPLY"
        show "${table[root]}" 0 table
        joined "${table[variants]}" none; echo "variants declared: $REPLY"
        run_for "handed in, with {test, choice}, read for " "$using_text" "$names" "table plain"
    done
    run "nothing handed in" "$using_text"
    hwucon_parse doc $'a: 1\n' f.hocon
    banner "a text without givens"
    if hwucon_givens table doc; then echo "a table"; else echo None; fi
}

utf16_escaped() {
    #  RETURN: 0, REPLY = the bytes of the UTF-8 text '$1' as UTF-16 of the byte
    #             order '$2' ('le', 'be'), behind its mark, spelt '\xHH' each:
    #             A WORD HOLDS NO U+0000.
    local LC_ALL=C text=$1 out="" i=0 lead length code k byte unit
    local -a units=(65279)
    while (( i < ${#text} )); do
        printf -v lead '%d' "'${text:i:1}"
        if   (( lead < 0x80 )); then length=1; code=$lead
        elif (( lead < 0xE0 )); then length=2; code=$(( lead & 0x1F ))
        elif (( lead < 0xF0 )); then length=3; code=$(( lead & 0x0F ))
        else                         length=4; code=$(( lead & 0x07 ))
        fi
        for (( k = 1; k < length; ++k )); do
            printf -v byte '%d' "'${text:i+k:1}"; code=$(( code * 64 + (byte & 0x3F) ))
        done
        (( i += length ))
        if (( code < 0x10000 )); then units+=("$code")
        else units+=($(( 0xD800 + (code - 0x10000 >> 10) )) $(( 0xDC00 + (code - 0x10000 & 0x3FF) )))
        fi
    done
    for unit in "${units[@]}"; do
        if [[ $2 == be ]]; then printf -v byte '\\x%02x\\x%02x' $(( unit >> 8 )) $(( unit & 0xFF ))
        else                    printf -v byte '\\x%02x\\x%02x' $(( unit & 0xFF )) $(( unit >> 8 ))
        fi
        out+=$byte
    done
    REPLY=$out
}

shown() {
    #  RETURN: 0, REPLY = what the tree 'doc' holds: the tree and the faults,
    #             as 'run' prints them.
    REPLY=$(show "${doc[root]}"; faults)
}

test_sources() {
    #  RETURN: 0; one text in eighteen forms reads alike, and bytes that are no
    #          text are one fault. A WORD OF BASH IS BYTES WITHOUT U+0000: "a
    #          string" and "UTF-8" are one and the same; UTF-16 and the stream
    #          come by the standard input.
    local source=$'name: "probe"\ncity: "K\xc3\xb6ln \xf0\x9f\x98\x80"\nport = 7\nlast: [1, 2]\n'
    local first end_name end text form
    banner "the text, lines ended by LF, a string"
    hwucon_parse doc "$source" f.hocon; shown; first=$REPLY
    echo "$first"
    banner "the same text in every form"
    for end_name in "LF" "CR LF" "CR"; do
        case $end_name in LF) end=$'\n' ;; "CR LF") end=$'\r\n' ;; *) end=$'\r' ;; esac
        text=${source//$'\n'/$end}
        for form in "a string" "UTF-8" "UTF-8 with mark" "UTF-16 LE" "UTF-16 BE" "a stream"; do
            case $form in
                "a string"|"UTF-8") hwucon_parse doc "$text" f.hocon ;;
                "UTF-8 with mark")  hwucon_parse doc $'\xef\xbb\xbf'"$text" f.hocon ;;
                "UTF-16 LE")        utf16_escaped "$text" le; hwucon_parse doc - f.hocon < <(printf '%b' "$REPLY") ;;
                "UTF-16 BE")        utf16_escaped "$text" be; hwucon_parse doc - f.hocon < <(printf '%b' "$REPLY") ;;
                *)                  hwucon_parse doc - f.hocon < <(printf '%s' "$text") ;;
            esac
            shown
            if [[ $REPLY == "$first" ]]; then printf '%-6s %-16s as the first\n' "$end_name" "$form"
            else                              printf '%-6s %-16s DIFFERS:\n%s\n\n' "$end_name" "$form" "$REPLY"
            fi
        done
    done
    banner "bytes that are no text"
    hwucon_parse doc $'a: 1\nb: "\xff"\n' f.hocon
    faults; set -- ${doc_children[${doc[root]}]}; echo "entries: $#"
    utf16_escaped $'a: 1\nb' le
    hwucon_parse doc - f.hocon < <(printf '%b' "$REPLY"'\x00\xd8c\x00')
    faults; set -- ${doc_children[${doc[root]}]}; echo "entries: $#"
}

declare -A choice_map=(
    [positions]=test_positions
    [symbol-tables]=test_symbol_tables
    [sources]=test_sources
)
hwut_runner_new runner "HWUCON parser: access;" choice_map
hwut_runner_run runner "$@"
