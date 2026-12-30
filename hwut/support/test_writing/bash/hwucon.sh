# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#______________________________________________________________________________
#
# PURPOSE: PARSE HWUCON, THE SPECIFICATION LANGUAGE, INTO THE
#          ANNOTATED TREE -- the port of 'python/hwucon.py' (its README:
#          '../python/README-hwucon.txt'): every key, every value and
#          every block carries its file-relative position.
#
#     hwucon_parse doc $'a: 1\nb: "x"\n' f.hocon     # a word: the text
#     hwucon_parse doc - rig.conf < rig.conf         # '-': the standard input
#     hwucon_get doc "${doc[root]}" a && echo "${doc_value[REPLY]}"     # 1
#     for (( i = 0; i < ${#doc_fault_message[@]}; ++i )); do
#         hwucon_fault_text doc $i; echo "FAULT $REPLY"
#     done
#
# VARIANTS AND SYMBOL TABLES (README of 'hwut/hwucon/', sections 5 and 16):
#
#     hwucon_symbol_table run  test str a.py  choice str fast
#     hwucon_parse doc "$text" f.hocon variants="OS.WINDOWS" given="shared run"
#     echo "${doc[triggered]}; ${doc[seen]}; ${doc[variants]}"
#     hwucon_givens table doc && hwucon_get table "${table[root]}" key
#
# NOTHING IS REFUSED BUT BY A FAULT (README H-67, H-84): bytes that are no
# text are one fault; a reading that cannot be is one of the kind READING, at
# no place. Then, and where the room for faults is full, the document is
# empty. 'hwucon_parse' returns 0, always.
#
# THE TREE is the associative array '<doc>' ('root': the document's node)
# and arrays indexed by node: '<doc>_kind' -- 'object', 'list', 'str',
# 'int', 'float', 'bool', 'NoneType' (Python's type names) --
# '<doc>_value' (a scalar's: the text, the decimal, the float as written
# without '_', 'True'/'False'), '<doc>_position' ('line:column'),
# '<doc>_children' (an object's entries, a list's items: node numbers),
# and for an entry's value '<doc>_key', '<doc>_key_position'; '<doc>_private',
# the node of an object's 'given { }' block. '<doc>' holds beside 'root' names
# parted by blanks: 'triggered', the variants read for whose section applied,
# and 'seen', those the text holds a section for, both sorted; 'variants',
# those the text and the tables handed in declare. The faults:
# '<doc>_fault_kind' ('SYNTAX', 'REFUSED', 'READING'), '_fault_file',
# '_fault_position', '_fault_message'.
#
# The parser accumulates faults and recovers at the next line; it never
# fails. The scan works on bytes (LC_ALL=C), a column counts characters.
#______________________________________________________________________________
[[ -n ${_HWUT_HWUCON_SH:-} ]] && return 0
_HWUT_HWUCON_SH=1

#  TEXT AS PYTHON PRINTS IT, what 'hwucon_value_repr' needs of it: the parser
#  stands alone and sources no other file. A float is carried as its text
#  and written by 'awk' (POSIX; the platform's libm).
_HWUCON_TEXT_AWK='
function float_repr(x,    p, text, sign, digits, e, point, n, mantissa) {
    #  RETURN: the shortest decimal that reads back to "x", fixed notation
    #          where the decimal point falls in (-4, 16], exponential else.
    if (x != x)                 return "nan"
    if (x == 2^1024)            return "inf"
    if (x == -(2^1024))         return "-inf"
    if (x == 0)                 return (sprintf("%g", x) ~ /^-/) ? "-0.0" : "0.0"
    for (p = 0; p <= 16; ++p) {
        text = sprintf("%." p "e", x)
        if (text + 0 == x) break
    }
    sign = ""
    if (substr(text, 1, 1) == "-") { sign = "-"; text = substr(text, 2) }
    e      = substr(text, index(text, "e") + 1) + 0
    digits = substr(text, 1, index(text, "e") - 1)
    sub(/\./, "", digits)
    sub(/0+$/, "", digits)
    if (digits == "") digits = "0"
    point = e + 1
    n     = length(digits)
    if (point > -4 && point <= 16) {
        if (point <= 0) return sign "0." zeros(-point) digits
        if (point >= n) return sign digits zeros(point - n) ".0"
        return sign substr(digits, 1, point) "." substr(digits, point + 1)
    }
    mantissa = (n > 1) ? substr(digits, 1, 1) "." substr(digits, 2) : digits
    return sprintf("%s%se%s%02d", sign, mantissa, (e < 0) ? "-" : "+", (e < 0) ? -e : e)
}
function zeros(n,    s) { s = ""; while (n-- > 0) s = s "0"; return s }
'

_hwucon_float_repr() {
    #  RETURN: 0, REPLY = the float the text '$1' spells (a decimal, or an
    #             awk expression such as '1/3') as Python's 'repr' writes it.
    #  A DECIMAL TEXT IS HANDED AS DATA, not as program: mawk refuses a
    #  literal such as '1e-999' in its source ('decimal underflow') and reads
    #  it as 0 at run time. MEASURED (2026-12-18): 'a = 1e-999' printed
    #  nothing. An expression such as '1/3' still stands in the program.
    if [[ $1 =~ ^[-+]?([0-9]+\.?[0-9]*|\.[0-9]+)([eE][-+]?[0-9]+)?$ ]]; then
        REPLY=$(awk -v x="$1" "$_HWUCON_TEXT_AWK"' BEGIN { print float_repr(x + 0) }')
    else
        REPLY=$(awk "$_HWUCON_TEXT_AWK"' BEGIN { print float_repr(('"$1"') + 0) }')
    fi
}

_hwucon_str_repr() {
    #  RETURN: 0, REPLY = '$1' in the quotes Python's repr chooses -- single,
    #             or double where it holds a single quote and no double one
    #             -- the backslash, that quote and what does not print
    #             escaped; non-ASCII characters as they stand.
    local LC_ALL=C
    local s=$1 quote="'" out="" c i n code
    [[ $s == *"'"* && $s != *'"'* ]] && quote='"'
    #  THE COMMON CASE AT ONCE: nothing in it to escape.
    if [[ $s != *[\\$quote$'\x01'-$'\x1f'$'\x7f'-$'\xff']* ]]; then
        REPLY=$quote$s$quote; return 0
    fi
    n=${#s}
    for (( i = 0; i < n; ++i )); do
        c=${s:i:1}
        case $c in
            \\)           out+='\\' ;;
            "$quote")     out+="\\$quote" ;;
            $'\n')        out+='\n' ;;
            $'\t')        out+='\t' ;;
            $'\r')        out+='\r' ;;
            [$'\x01'-$'\x1f'$'\x7f'])
                printf -v code '\\x%02x' "'$c"; out+=$code ;;
            *)            out+=$c ;;
        esac
    done
    REPLY=$quote$out$quote
}

#  A TOKEN -- a bare value -- runs to the first character that
#  binds, opens, closes or separates; a blank ends it too (R-49).
_HWUCON_TOKEN_RE=$'^[^][ \t{}=,:"#[]*'      # A BLANK IS ' ' OR TAB (2026-12-20)
#  A BARE KEY FOLLOWS HOCON'S UNQUOTED TEXT (intend/61 o-10, ruled
#  2026-12-19): none of these characters, no '//', no line end; a blank
#  INSIDE it is part of the key, a blank at its ends is not.
_HWUCON_KEY_RE='^[^][$"{}:=,+#`^?!@*&\\]*'
_HWUCON_KEY_STOP='$"{}[]:=,+#`^?!@*&\\'
#  A CHARACTER THAT LOOKS LIKE A BLANK, OR LIKE NOTHING, IS NONE OF THEM (README
#  H-83, ruled 2026-12-22): it ends a token and is a fault where it stands. One
#  fixed list, the same in every parser, never '[[:space:]]': first, last, ...
_HWUCON_FOREIGN=(0x0001 0x0008  0x000B 0x000C  0x000E 0x001F  0x007F 0x00A0
                 0x00AD 0x00AD  0x061C 0x061C  0x1680 0x1680  0x2000 0x200B
                 0x200E 0x200F  0x2028 0x202F  0x205F 0x2060  0x2066 0x2069
                 0x3000 0x3000  0xFEFF 0xFEFF)
_HWUCON_DECIMAL_RE='^[-+]?([0-9](_?[0-9])*(\.([0-9](_?[0-9])*)?)?|\.[0-9](_?[0-9])*)([eE][-+]?[0-9](_?[0-9])*)?$'
_HWUCON_ROMAN_RE='^M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})$'
_HWUCON_QUOTED_PLAIN_RE='^([^"\\]*)"'
_HWUCON_TRIPLE='"""'
declare -gA _HWUCON_ROMAN_VALUE=([I]=1 [V]=5 [X]=10 [L]=50 [C]=100 [D]=500 [M]=1000)
declare -gA _HWUCON_RADIX=([0x]=16 [0X]=16 [0b]=2 [0B]=2 [0o]=8 [0O]=8)
declare -gA _HWUCON_RADIX_DIGITS=([16]='0-9a-fA-F' [2]='01' [8]='0-7')
#  EVERY INTEGER IS 64-BIT SIGNED (intend/61): a decimal is a VALUE in the
#  range; hexadecimal, binary and octal are 64-BIT PATTERNS in two's
#  complement (0xFFFF_FFFF_FFFF_FFFF is -1); a float beyond a double is a
#  fault, never inf.
_HWUCON_INT64_MAX=9223372036854775807
_HWUCON_INT64_MIN=-9223372036854775808
_HWUCON_RANGE_TEXT="($_HWUCON_INT64_MIN .. $_HWUCON_INT64_MAX)"
_HWUCON_OPERATOR_SET='+-*/!%&|^~<>='
_HWUCON_DELIMITER_SET=',:;[]{}()'

hwucon_as_unsigned64() {
    #  RETURN: 0, REPLY = the UNSIGNED reading of the integer node '$2' of
    #             the tree '$1' -- its 64-bit two's complement pattern, -1
    #             reads 18446744073709551615 (intend/61 o-6);
    #          1, the node holds no integer.
    local -n _hk=$1_kind _hv=$1_value
    [[ ${_hk[$2]} == int ]] || return 1
    printf -v REPLY '%u' "${_hv[$2]}"
}

_hwucon_all_in() {
    #  RETURN: 0, the text '$1' is not empty and every character is in '$2'.
    [[ -n $1 ]] || return 1
    local i
    for (( i = 0; i < ${#1}; ++i )); do [[ $2 == *"${1:i:1}"* ]] || return 1; done
}

_hwucon_what_it_is() {
    #  RETURN: 0, REPLY = the text '$1' named as what it is where a key was
    #             expected.
    if   [[ $1 == '$' ]];                                then REPLY="the template sign '\$'"
    elif _hwucon_all_in "$1" "$_HWUCON_OPERATOR_SET";  then REPLY="the operator '$1'"
    elif _hwucon_all_in "$1" "$_HWUCON_DELIMITER_SET"; then REPLY="the delimiter '$1'"
    else                                                    REPLY="'$1'"
    fi
}

_hwucon_foreign_at() {
    #  RETURN: 0, REPLY = the foreign character at byte '$2' of the text '$1', as
    #             'U+00A0', and '_hforeign_n' its bytes;
    #          1, none stands there.
    local c=${1:$2:1} code k n
    [[ -z $c || $c == [$' \t\n\r!-~'] ]] && return 1
    printf -v code '%d' "'$c"; (( code &= 255 ))
    if   (( code < 0x80 )); then n=1
    elif (( code >= 0xC2 && code < 0xE0 )); then n=2; (( code &= 0x1F ))
    elif (( code >= 0xE0 && code < 0xF0 )); then n=3; (( code &= 0x0F ))
    else return 1
    fi
    for (( k = 1; k < n; ++k )); do
        c=${1:$2+k:1}
        [[ $c == [$'\x80'-$'\xbf'] ]] || return 1
        printf -v c '%d' "'$c"; (( code = code << 6 | c & 0x3F ))
    done
    for (( k = 0; k < ${#_HWUCON_FOREIGN[@]}; k += 2 )); do
        (( code >= _HWUCON_FOREIGN[k] && code <= _HWUCON_FOREIGN[k+1] )) || continue
        printf -v REPLY 'U+%04X' "$code"; _hforeign_n=$n
        return 0
    done
    return 1
}

_HWUCON_FOREIGN_TEXT="cannot stand outside quotes and comments: a blank is a space or a tab"

_hwucon_foreign_index() {
    #  RETURN: 0, REPLY = the index of the first foreign character in the bytes
    #             '$2' .. '$3'-1 of the text '$1' that stands in no double quotes;
    #          1, none does.
    local _hforeign_n i=$2
    [[ ${1:$2:$3-$2} == *[!$' \t\n!-~']* ]] || return 1
    while (( i < $3 )); do
        if _hwucon_foreign_at "$1" "$i"; then REPLY=$i; return 0; fi
        if [[ ${1:i:1} == '"' ]]; then
            (( ++i ))
            while (( i < $3 )) && [[ ${1:i:1} != '"' ]]; do
                [[ ${1:i:1} == \\ ]] && (( i += 2 )) || (( ++i ))
            done
        fi
        (( ++i ))
    done
    return 1
}

_hwucon_gap() {
    #  RETURN: 0; the cursor stands behind the blanks and the foreign characters
    #          here.
    local _hforeign_n
    while true; do
        _hwucon_blanks
        _hwucon_foreign_at "$_ht" "$_hi_col" || return 0
        (( _hi_col += _hforeign_n ))
    done
}

_hwucon_say_foreign() {
    #  RETURN: 0; the foreign character at byte '$1' of the line is a fault at its
    #          own place -- where the entry being read has named none on this line
    #          yet (README H-83).
    local _hforeign_n text
    (( _hforeign_line == _hi_line || _hmute )) && return 0
    _hforeign_line=$_hi_line
    _hwucon_foreign_at "$_ht" "$1"; text="$REPLY $_HWUCON_FOREIGN_TEXT"
    _hwucon_place_at "$_hi_line" "$1"
    _hwucon_fault SYNTAX "$REPLY" "$text"
}

_hwucon_step_foreign() {
    #  RETURN: 0, a foreign character stood at the cursor, blanks before it passed
    #             over: it is named, and the cursor stands behind it, further ones
    #             and the blanks among them;
    #          1, none did, the cursor stays.
    (( _hi_line < _hl_n )) || return 1
    local _hforeign_n col=$_hi_col
    _hwucon_blanks
    if ! _hwucon_foreign_at "$_ht" "$_hi_col"; then _hi_col=$col; return 1; fi
    _hwucon_say_foreign "$_hi_col"
    _hwucon_gap
}

_hwucon_bare_key() {
    #  RETURN: 0, REPLY = the bare key that begins at byte '$2' of the text
    #             '$1' -- up to the first character of the stop set, a foreign one,
    #             a '//' or the line's end, blanks at its end dropped; empty where
    #             none begins there.
    [[ ${1:$2} =~ $_HWUCON_KEY_RE ]]
    REPLY=${BASH_REMATCH[0]}
    [[ $REPLY == *//* ]] && REPLY=${REPLY%%//*}
    local key=$REPLY
    if _hwucon_foreign_index "$key" 0 ${#key}; then REPLY=${key:0:REPLY}; else REPLY=$key; fi
    REPLY=${REPLY%"${REPLY##*[!$' \t']}"}
}

_hwucon_reference_end() {
    #  RETURN: 0, REPLY = the index of the '}' that closes the '{' at index
    #             '$2' of the text '$1' -- inside the braces a double quote
    #             opens a KEY in quotes, which runs to its own closing quote;
    #          1, it never closes (REPLY -1).
    local text=$1 k=$(( $2 + 1 )) n=${#1}
    if [[ ${text:k:1} == '"' ]]; then
        (( ++k ))
        while (( k < n )) && [[ ${text:k:1} != '"' ]]; do
            [[ ${text:k:1} == \\ ]] && (( k += 2 )) || (( ++k ))
        done
        (( k >= n )) && { REPLY=-1; return 1; }
        (( ++k ))
    fi
    while (( k < n )) && [[ ${text:k:1} != "}" ]]; do
        [[ ${text:k:1} == '"' ]] && { REPLY=-1; return 1; }
        (( ++k ))
    done
    (( k < n )) || { REPLY=-1; return 1; }
    REPLY=$k
}

_hwucon_place_at() {
    #  RETURN: 0, REPLY = 'line:column' of byte '$2' of source line '$1' --
    #             the column in CHARACTERS.
    local text=${_hlt[$1]:0:$2}
    text=${text//[$'\x80'-$'\xbf']/}
    REPLY=${_hll[$1]}:$(( _hlo[$1] + ${#text} + 1 ))
}

_hwucon_char_at() {
    #  RETURN: 0, REPLY = the whole character (UTF-8) that begins at byte '$2'
    #             of the text '$1'.
    REPLY=${1:$2:1}
    local k=$(( $2 + 1 ))
    while [[ ${1:k:1} == [$'\x80'-$'\xbf'] ]]; do REPLY+=${1:k:1}; (( ++k )); done
}

_hwucon_place_behind() {
    #  RETURN: 0, REPLY = 'line:column' of the place behind the UTF-8 text '$1':
    #             every line end is one -- CR LF, CR, LF.
    local text=${1//$'\r\n'/$'\n'}
    text=${text//$'\r'/$'\n'}
    local lines=${text//[!$'\n']/} last=${text##*$'\n'}
    last=${last//[$'\x80'-$'\xbf']/}
    REPLY=$(( ${#lines} + 1 )):$(( ${#last} + 1 ))
}

_hwucon_utf8_checked() {
    #  RETURN: 0, the bytes '$1' are UTF-8;
    #          1, they are not: REPLY = the place of the first byte that does
    #             not fit -- one that begins no code point, a sequence cut
    #             short, one longer than its value needs, half a surrogate
    #             pair, a value beyond U+10FFFF.
    local rest=$1 before="" run lead length code k byte
    while [[ -n $rest ]]; do
        run=${rest%%[$'\x80'-$'\xff']*}                 # what is ASCII goes at once
        before+=$run; rest=${rest:${#run}}
        [[ -z $rest ]] && return 0
        printf -v lead '%d' "'${rest:0:1}"
        if   (( (lead & 0xE0) == 0xC0 )); then length=2; code=$(( lead & 0x1F ))
        elif (( (lead & 0xF0) == 0xE0 )); then length=3; code=$(( lead & 0x0F ))
        elif (( (lead & 0xF8) == 0xF0 )); then length=4; code=$(( lead & 0x07 ))
        else length=0
        fi
        (( length && length <= ${#rest} )) || { _hwucon_place_behind "$before"; return 1; }
        for (( k = 1; k < length; ++k )); do
            printf -v byte '%d' "'${rest:k:1}"
            (( (byte & 0xC0) == 0x80 )) || { _hwucon_place_behind "$before"; return 1; }
            code=$(( code * 64 + (byte & 0x3F) ))
        done
        case $length in 2) k=0x80 ;; 3) k=0x800 ;; *) k=0x10000 ;; esac
        if (( code < k || code > 0x10FFFF || (code >= 0xD800 && code <= 0xDFFF) )); then
            _hwucon_place_behind "$before"; return 1
        fi
        before+=${rest:0:length}; rest=${rest:length}
    done
    return 0
}

_hwucon_utf16_decoded() {
    #  RETURN: 0, REPLY = the UTF-8 text of the UTF-16 the hexadecimal digits
    #             '$1' spell, behind their mark, of the byte order '$2' ('le',
    #             'be');
    #          1, REPLY = the place of the first byte that is no UTF-16 -- half
    #             a unit, half a surrogate pair.
    local hex=$1 text="" i=4 n=${#1} unit low code piece
    while (( i < n )); do
        (( i + 4 <= n )) || { _hwucon_place_behind "$text"; return 1; }
        if [[ $2 == le ]]; then unit=$(( 16#${hex:i+2:2}${hex:i:2} )); else unit=$(( 16#${hex:i:4} )); fi
        (( i += 4 )); code=$unit
        if (( unit >= 0xD800 && unit <= 0xDFFF )); then
            (( unit <= 0xDBFF && i + 4 <= n )) || { _hwucon_place_behind "$text"; return 1; }
            if [[ $2 == le ]]; then low=$(( 16#${hex:i+2:2}${hex:i:2} )); else low=$(( 16#${hex:i:4} )); fi
            (( low >= 0xDC00 && low <= 0xDFFF )) || { _hwucon_place_behind "$text"; return 1; }
            (( i += 4 )); code=$(( 0x10000 + ((unit - 0xD800) << 10) + (low - 0xDC00) ))
        fi
        if   (( code < 0x80 ));    then printf -v piece '\\x%02x' "$code"
        elif (( code < 0x800 ));   then printf -v piece '\\x%02x\\x%02x' $(( 0xC0 | code >> 6 )) $(( 0x80 | code & 0x3F ))
        elif (( code < 0x10000 )); then printf -v piece '\\x%02x\\x%02x\\x%02x' $(( 0xE0 | code >> 12 )) \
                                               $(( 0x80 | code >> 6 & 0x3F )) $(( 0x80 | code & 0x3F ))
        else printf -v piece '\\x%02x\\x%02x\\x%02x\\x%02x' $(( 0xF0 | code >> 18 )) $(( 0x80 | code >> 12 & 0x3F )) \
                    $(( 0x80 | code >> 6 & 0x3F )) $(( 0x80 | code & 0x3F ))
        fi
        printf -v piece '%b' "$piece"
        text+=$piece
    done
    REPLY=$text
}

_hwucon_nothing_read() {
    #  RETURN: 0; the tree is the empty document -- its root an object without
    #          an entry --, and its one fault is of the kind '$1' at the position
    #          '$2' ('' for none: a reading that cannot be) saying '$3'.
    _hd=([root]=0 [triggered]="" [seen]="" [variants]="")
    _hk=(object) _hv=("") _hp=(1:1) _hc=("") _hkey=() _hkp=() _hprivate=()
    _hfk=("$1") _hff=("$_hx_file") _hfp=("$2") _hfm=("$3")
}

hwucon_parse() {
    #  RETURN: 0; the tree '$1' (see the head) is the document of the source
    #          '$2' -- every entry of the outermost level, possibly none -- and
    #          its faults name the file '$3'; nothing is opened by that name.
    #          THE DOCUMENT IS EMPTY where the reading did not reach the text's
    #          end: the bytes are no text; the options name no variant, two of
    #          one namespace, or one that neither the text nor a symbol table
    #          handed in declares (one fault of the kind READING, at no place);
    #          or the room for faults is full. A text that declares nothing
    #          reads as it stands, whatever is named.
    #  THE SOURCE (README H-67, H-84) is a word, the bytes of a text in UTF-8,
    #  with or without its mark; or '-', the standard input, read to its end:
    #  UTF-8, or UTF-16 behind its mark -- A WORD HOLDS NO U+0000, so UTF-16
    #  comes this way alone. A line ends by LF, CR LF or CR.
    #  'variants=<names>', parted by blanks, without '@': the variants the
    #  text is read for, at most one per namespace. 'given=<tables>': the
    #  symbol tables handed in, the first looked at first. 'fault_max=<N>',
    #  THE ROOM FOR FAULTS: the reading gives the first N faults and no
    #  document where the text has that many -- BASH READS TO THE END AND
    #  THEN CUTS: a table's faults are taken back where it is read again.
    #  A TREE'S NAME IS THE CALLER'S: every name here that is no '_h...' would
    #  shadow it. MEASURED 2026-12-22: 'doc=$1' made '_hd[root]' of a tree called
    #  'doc' an element of that local -- 'root' stayed empty in the caller's.
    local _hx_doc=$1 _hx_text=$2 _hx_file=$3 _hx_option _hnames="" _hgiven="" _hx_room=0 _hx_hex
    for _hx_option in "${@:4}"; do
        case $_hx_option in
            variants=*)  _hnames=${_hx_option#variants=} ;;
            given=*)     _hgiven=${_hx_option#given=} ;;
            fault_max=*) _hx_room=${_hx_option#fault_max=}; (( _hx_room < 1 )) && _hx_room=1 ;;
        esac
    done
    [[ ${LC_ALL-} == C ]] || local LC_ALL=C
    declare -gA "$_hx_doc"
    declare -ga "${_hx_doc}_kind" "${_hx_doc}_value" "${_hx_doc}_position" "${_hx_doc}_children" \
                "${_hx_doc}_key" "${_hx_doc}_key_position" "${_hx_doc}_private" \
                "${_hx_doc}_fault_kind" "${_hx_doc}_fault_file" "${_hx_doc}_fault_position" "${_hx_doc}_fault_message"
    local -n _hd=$_hx_doc _hk=${_hx_doc}_kind _hv=${_hx_doc}_value _hp=${_hx_doc}_position _hc=${_hx_doc}_children
    local -n _hkey=${_hx_doc}_key _hkp=${_hx_doc}_key_position _hprivate=${_hx_doc}_private
    local -n _hfk=${_hx_doc}_fault_kind _hff=${_hx_doc}_fault_file _hfp=${_hx_doc}_fault_position _hfm=${_hx_doc}_fault_message
    local -a _hlt=() _hll=() _hlo=()                    # the lines: text, number, what was removed before it
    _hd=()
    if [[ $_hx_text == - ]]; then
        _hx_hex=$(od -An -v -tx1 | tr -d ' \n')
        case $_hx_hex in
            fffe*) _hwucon_utf16_decoded "$_hx_hex" le || { _hwucon_nothing_read SYNTAX "$REPLY" "no UTF-16 stands here"; return 0; }
                   _hx_text=$REPLY ;;
            feff*) _hwucon_utf16_decoded "$_hx_hex" be || { _hwucon_nothing_read SYNTAX "$REPLY" "no UTF-16 stands here"; return 0; }
                   _hx_text=$REPLY ;;
            *)     printf -v _hx_text '%b' "$(sed 's/../\\x&/g' <<< "$_hx_hex")" ;;
        esac
    fi
    #  A BYTE ORDER MARK before the text is no part of it (ruled 2026-12-20).
    [[ $_hx_text == $'\xef\xbb\xbf'* ]] && _hx_text=${_hx_text:3}
    if [[ $_hx_text == *[$'\x80'-$'\xff']* ]]; then
        _hwucon_utf8_checked "$_hx_text" || { _hwucon_nothing_read SYNTAX "$REPLY" "no UTF-8 stands here"; return 0; }
    fi
    #  EVERY LINE END IS ONE (ruled 2026-12-20): CR LF, CR, LF.
    _hx_text=${_hx_text//$'\r\n'/$'\n'}; _hx_text=${_hx_text//$'\r'/$'\n'}
    mapfile -t _hlt <<< "$_hx_text"
    for (( _hx_option = 0; _hx_option < ${#_hlt[@]}; ++_hx_option )); do
        _hll[_hx_option]=$(( _hx_option + 1 )); _hlo[_hx_option]=0
    done
    local -a _hvname=()                                 # the variants, sorted, each once
    _hwucon_sorted $_hnames; read -ra _hvname <<< "$REPLY"
    _hwucon_names_checked || { _hwucon_nothing_read READING "" "$REPLY"; return 0; }
    #  THE CURSOR: line, column (a byte index into the line), the line's text.
    local _hl_n=${#_hlt[@]} _hi_line _hi_col _ht _hn _hfile=$_hx_file _hwide_f
    local _hwucon_kind="" _hv_position=""
    #  WHAT A READING KNOWS ABOUT VARIANTS (README of 'hwut/hwucon/', section 16):
    #    _happly_f    1, the second reading: the picks stand
    #    _hpick_*     by member: the entry of the deepest section applying that
    #                 states a value of it -- its line, column, the path of its
    #                 body, its depth, the sections around it
    #    _happlied    by member: its pick stands
    #    _hdeclared   the variants declared, in order; '_hdeclares' to look up
    #    _hown        those the text declares itself
    #    _hdiscard    > 0, a statement read into nothing
    #    _hmute       > 0, a section's text read a second time, without a word
    #    _hgeneral    by member, what the objects state GENERALLY -- what a
    #                 variant may adapt (H-73): 'object' or 'value'
    #    _hstated_*   every key a section states, to be checked against it
    #    _hpaths      AN OBJECT'S PATH IS A NUMBER, made of its owner's and the
    #                 member's name, which begins with what it is: 'k' a key, 'i'
    #                 a list's index, 'g' the 'given' block, '@' a section
    #    _hself_*     the key an entry is read in the place of, and its general
    #                 value (empty: none)
    local _happly_f=0 _hpath_n=0
    local -A _hpaths=() _hseen=() _htriggered=()
    local -a _hpick_line=() _hpick_col=() _hpick_body=() _hpick_depth=() _hpick_around=()
    local -a _hdeclared _hstated_path _hstated_key _hstated_object _hstated_at _hgeneral _happlied
    local -A _hdeclares _hown
    local _hforeign_line=-1                             # the line whose foreign character the entry read has named (H-83)
    #  A FOLDED TABLE (README H-85). A CELL is an entry whose key stands in the
    #  table's head: '_hcell_key', written in quotes or not; '_hcell_none', the
    #  column's name is a fault. THE ROWS of a table: its cells, one per column,
    #  '_hrows_n' from '_hrows_first' + 1 on; '_hrows_fault', the head holds a
    #  fault: no row is held to its count; '_hrows_list', the rows stand in a
    #  list, without names. Both number from 1, and stay for the second reading.
    #    _hpick_cell  by member: the cell the picked entry is; 0, it is none
    #    _hrow_of     by member: the table that read it as a row
    #    _hsaid       the faults said, those said without a word too
    local -a _hpick_cell=() _hcell_key=("") _hcell_quoted=(0) _hcell_none=(0) _hrow_of=()
    local -a _hrows_first=(0) _hrows_n=(0) _hrows_fault=(0) _hrows_list=(0)
    local _hcell_count=0 _hrows_count=0 _hsaid=0
    local _hdeclared_f _hdiscard _hmute _hself_f _hself_key _hself_node _haround _hx_member _hx_name
    _hwucon_reading
    if (( ${#_hdeclared[@]} )); then
        for _hx_name in "${_hvname[@]}"; do
            [[ -n ${_hdeclares[$_hx_name]+x} ]] && continue
            _hwucon_at_list "${_hdeclared[@]}"
            _hwucon_nothing_read READING "" "'$_hx_name' is not declared by the text or a symbol table handed in; declared: $REPLY"
            return 0
        done
    fi
    _hwucon_sorted "${!_htriggered[@]}"; local _hx_triggered=$REPLY
    _hwucon_sorted "${!_hseen[@]}";      local _hx_seen=$REPLY
    #  A VARIANT ADAPTS WHAT STANDS (H-73): an entry picked for a key that its
    #  object does not state as a value is a fault, and applies nowhere.
    for _hx_member in "${!_hpick_line[@]}"; do
        [[ ${_hgeneral[_hx_member]-} == value ]] || unset '_hpick_line[_hx_member]'
    done
    #  TWO READINGS (README H-73): the first finds where the sections that apply
    #  stand; where none does, it is the answer. The second puts each section's
    #  entry where the general one stands, so that every relation below it reads
    #  the variant's value.
    if (( ${#_hpick_line[@]} )); then _happly_f=1; _hwucon_reading; fi
    _hd[triggered]=$_hx_triggered _hd[seen]=$_hx_seen _hd[variants]="${_hdeclared[*]}"
    if (( _hx_room && ${#_hfm[@]} >= _hx_room )); then
        #  THE ROOM FOR FAULTS IS FULL: what stands is of a text cut short.
        _hfk=("${_hfk[@]:0:_hx_room}"); _hff=("${_hff[@]:0:_hx_room}")
        _hfp=("${_hfp[@]:0:_hx_room}"); _hfm=("${_hfm[@]:0:_hx_room}")
        _hk=(object) _hv=("") _hp=(1:1) _hc=("") _hkey=() _hkp=() _hprivate=() _hd[root]=0
    fi
    return 0
}

_hwucon_reading() {
    #  RETURN: 0; the text is read once, from its beginning, into the tree.
    _hk=() _hv=() _hp=() _hc=() _hkey=() _hkp=() _hprivate=() _hfk=() _hff=() _hfm=() _hfp=()
    _hdeclared=() _hdeclares=() _hown=() _hdeclared_f=0 _hdiscard=0 _hmute=0 _haround=0 _hforeign_line=-1
    _hstated_path=() _hstated_key=() _hstated_object=() _hstated_at=() _hgeneral=() _happlied=()
    _hself_f=0 _hself_key="" _hself_node="" _hrow_of=() _hsaid=0
    _hi_line=-1 _hi_col=0 _ht="" _hn=0 _hwide_f=0
    local -A _hkeys=()                                  # object|key -> 1
    #  WHAT A NAME MAY BE LOOKED UP IN, and what is around it ('_hs_outer', 0:
    #  nothing): an 'object' of the text; 'general', the entry of a section read
    #  for the key '_hs_key', '_hs_object' its general value (empty: none stands
    #  above); 'handed', a symbol table.
    local -a _hs_kind=("") _hs_outer=(0) _hs_object=("") _hs_key=("")
    #  THE SECTIONS AROUND: the variant, whether it applies, how deep it lies.
    local -a _ha_outer=(0) _ha_word=("") _ha_applies=(1) _ha_depth=(0)
    #  A SECTION BEING READ -- or an object inside one, which adapts the members of
    #  the general object of its name: the path of the object it adapts, the node its
    #  entries go to and its path, how deep it lies (in thousandths), the sections
    #  around it, and whether its entries are picked.
    local -a _hse_owner=("") _hse_body=("") _hse_path=("") _hse_depth=("") _hse_around=("") _hse_record_f=("")
    #  THE SECTIONS OF ONE LEVEL (README H-71): level|variant -> where its body
    #  begins, its path, and the one it relates to.
    local -A _hl_line=() _hl_col=() _hl_path=() _hl_base=()
    local -a _hl_first=("")
    local _hx_table _hx_k _hx_scope=0
    local -a _hx_tables; read -ra _hx_tables <<< "$_hgiven"
    for _hx_table in "${_hx_tables[@]}"; do
        local -n _htab=$_hx_table
        for _hx_k in ${_htab[variants]-}; do _hwucon_declare "$_hx_k"; done
        unset -n _htab
    done
    for (( _hx_k = ${#_hx_tables[@]} - 1; _hx_k >= 0; --_hx_k )); do
        _hwucon_take_in "${_hx_tables[_hx_k]}"
        [[ -z ${_hc[REPLY]} && -z ${_hprivate[REPLY]+x} ]] && continue    # a declaration of variants alone
        _hwucon_scope "$_hx_scope" handed "$REPLY"; _hx_scope=$REPLY
    done
    _hwucon_skip_line                                   # onto the first line
    _hwucon_document "$_hx_scope"
    _hd[root]=$REPLY
    _hwucon_check_adapted
    return 0
}

_hwucon_take_in() {
    #  RETURN: 0, REPLY = the node of the tree read that stands for the root of
    #             the tree '$1', all of whose nodes are copied into it.
    local -n _ht_tree=$1 _ht_k=$1_kind _ht_v=$1_value _ht_p=$1_position _ht_c=$1_children
    local -n _ht_key=$1_key _ht_kp=$1_key_position _ht_own=$1_private
    local _hx_root=${_ht_tree[root]}
    local i child offset=$_hn
    for i in "${!_ht_k[@]}"; do
        _hk[offset+i]=${_ht_k[i]} _hv[offset+i]=${_ht_v[i]} _hp[offset+i]=${_ht_p[i]} _hc[offset+i]=""
        for child in ${_ht_c[i]}; do _hc[offset+i]+="${_hc[offset+i]:+ }$(( offset + child ))"; done
        [[ -n ${_ht_key[i]+x} ]] && _hkey[offset+i]=${_ht_key[i]} _hkp[offset+i]=${_ht_kp[i]}
        [[ -n ${_ht_own[i]+x} ]] && _hprivate[offset+i]=$(( offset + _ht_own[i] ))
        (( offset + i >= _hn )) && _hn=$(( offset + i + 1 ))
    done
    REPLY=$(( offset + _hx_root ))
}

hwucon_givens() {
    #  RETURN: 0, the tree '$1' is the SYMBOL TABLE of the text the tree '$2' was
    #             read from (README H-75): its root holds the keys of the
    #             outermost 'given { }' block, '[variants]' names those the text
    #             declares;
    #          1, the text states neither.
    local -n _hg_from=$2 _hg_own=$2_private
    local _hx_root=${_hg_from[root]} _hx_variants=${_hg_from[variants]-}
    [[ -n ${_hg_own[_hx_root]+x} || -n $_hx_variants ]] || return 1
    _hwucon_empty_tree "$1"
    local -n _hd=$1 _hk=$1_kind _hv=$1_value _hp=$1_position _hc=$1_children _hkey=$1_key _hkp=$1_key_position _hprivate=$1_private
    local _hn=0 _hx_private=${_hg_own[_hx_root]-}
    _hwucon_take_in "$2"
    if [[ -n $_hx_private ]]; then _hd[root]=$_hx_private
    else _hwucon_node object "" "${_hp[REPLY]}"; _hd[root]=$REPLY
    fi
    _hd[variants]=$_hx_variants
}

hwucon_symbol_table() {
    #  RETURN: 0; the tree '$1' is a symbol table of plain values, three words
    #          each -- key, kind ('str', 'int', 'float', 'bool', 'NoneType'), value
    #          -- every node at 1:1.
    _hwucon_empty_tree "$1"
    local -n _hd=$1 _hk=$1_kind _hv=$1_value _hp=$1_position _hc=$1_children _hkey=$1_key _hkp=$1_key_position
    local _hn=0
    _hwucon_node object "" 1:1; _hd[root]=$REPLY _hd[variants]=""
    shift
    while (( $# >= 3 )); do
        _hwucon_node "$2" "$3" 1:1
        _hkey[REPLY]=$1 _hkp[REPLY]=1:1 _hc[0]+="${_hc[0]:+ }$REPLY"
        shift 3
    done
}

_hwucon_empty_tree() {
    #  RETURN: 0; the tree '$1' holds nothing.
    declare -gA "$1"; declare -ga "$1_kind" "$1_value" "$1_position" "$1_children" "$1_key" "$1_key_position" "$1_private"
    local -n _he_t=$1 _he_k=$1_kind _he_v=$1_value _he_p=$1_position _he_c=$1_children _he_ke=$1_key _he_kp=$1_key_position _he_o=$1_private
    _he_t=() _he_k=() _he_v=() _he_p=() _he_c=() _he_ke=() _he_kp=() _he_o=()
}

# --------------------------------------------------------- the variants' names
_hwucon_sorted() {
    #  RETURN: 0, REPLY = the words sorted by their bytes, each once, parted by
    #             blanks.
    local -a list=()
    local word k
    for word in "$@"; do
        for (( k = ${#list[@]}; k > 0; --k )); do [[ ${list[k-1]} > $word ]] || break; done
        (( k > 0 )) && [[ ${list[k-1]} == "$word" ]] && continue
        list=("${list[@]:0:k}" "$word" "${list[@]:k}")
    done
    local IFS=' '
    REPLY="${list[*]}"
}

_hwucon_names_checked() {
    #  RETURN: 0, every variant of '_hvname' is one with its namespace, no two of
    #             one namespace;
    #          1, REPLY = what is wrong.
    local i k
    for (( i = 0; i < ${#_hvname[@]}; ++i )); do
        local name=${_hvname[i]}
        local namespace=${name%.*}
        _hwucon_variant_path "$name"
        if [[ $namespace == "$name" || $REPLY != "$name" ]]; then
            REPLY="'$name' names no variant: a variant is '<NAMESPACE>.<NAME>', without '@'"; return 1
        fi
        for (( k = 0; k < i; ++k )); do
            [[ ${_hvname[k]%.*} == "$namespace" ]] || continue
            REPLY="'${_hvname[k]}' and '$name' lie in one namespace, '$namespace': a reading selects one variant of a namespace"
            return 1
        done
    done
    return 0
}

_hwucon_variant_path() {
    #  RETURN: 0, REPLY = the names parted by dots that begin the text '$1' --
    #             "OS.WINDOWS" of "OS.WINDOWS {" --, empty where none does.
    if [[ $1 =~ ^[A-Za-z0-9_]+(\.[A-Za-z0-9_]+)* ]]; then REPLY=${BASH_REMATCH[0]}; else REPLY=""; fi
}

_hwucon_at_list() {
    #  RETURN: 0, REPLY = the variants among the names -- no namespace alone --,
    #             '@' before each, ', ' between them.
    local v out=""
    for v in "$@"; do [[ $v == *.* ]] && out+="${out:+, }@$v"; done
    REPLY=$out
}

_hwucon_declare() {
    #  RETURN: 0; the variant '$1' is declared. A NAME DECLARED BY A TABLE HANDED IN
    #          TOO is the same name: the declarations meet, they do not collide.
    [[ -n ${_hdeclares[$1]+x} ]] && return 0
    _hdeclares[$1]=1; _hdeclared+=("$1")
}

hwucon_fault_text() {
    #  RETURN: 0, REPLY = fault '$2' of the tree '$1' as Python's
    #             'str(ParseFault)' writes it: 'file:line:column: KIND:
    #             message' -- 'file: READING: message' for a reading that
    #             cannot be: it stands at no place.
    local -n _hfk=$1_fault_kind _hff=$1_fault_file _hfp=$1_fault_position _hfm=$1_fault_message
    if [[ ${_hfk[$2]} == READING ]]; then REPLY="${_hff[$2]}: READING: ${_hfm[$2]}"; return 0; fi
    REPLY="${_hff[$2]}:${_hfp[$2]}: ${_hfk[$2]}: ${_hfm[$2]}"
}

hwucon_get() {
    #  RETURN: 0, REPLY = the node of the entry named '$3' in the object
    #             node '$2' of the tree '$1';
    #          1, no such entry.
    local -n _hc=$1_children _hkey=$1_key
    local child
    for child in ${_hc[$2]}; do
        [[ ${_hkey[child]} == "$3" ]] && { REPLY=$child; return 0; }
    done
    return 1
}

hwucon_keys() {
    #  RETURN: 0, REPLY_LIST = the keys of the object node '$2' of the tree
    #             '$1', in written order.
    local -n _hc=$1_children _hkey=$1_key
    local child
    REPLY_LIST=()
    for child in ${_hc[$2]}; do REPLY_LIST+=("${_hkey[child]}"); done
}

hwucon_value_repr() {
    #  RETURN: 0, REPLY = the value of the scalar node '$2' of the tree '$1'
    #             as Python's '%r' writes it: a str quoted, a float in its
    #             shortest form, True, False, None.
    local -n _hk=$1_kind _hv=$1_value
    case ${_hk[$2]} in
        str)      _hwucon_str_repr "${_hv[$2]}" ;;
        float)    _hwucon_float_repr "${_hv[$2]}" ;;
        NoneType) REPLY=None ;;
        *)        REPLY=${_hv[$2]} ;;
    esac
}

hwucon_cleandoc() {
    #  RETURN: 0, REPLY = the text '$1' laid out as Python's
    #             'inspect.cleandoc' lays out a docstring: tabs expanded,
    #             the indentation common to the lines after the first
    #             removed, the first line's removed, blank lines at the
    #             beginning and the end dropped.
    local LC_ALL=C
    local -a line_list
    local line i content margin=-1 text=$1
    [[ $text == *$'\t'* ]] && { _hwucon_expandtabs "$text"; text=$REPLY; }
    mapfile -t line_list <<< "$text"
    for (( i = 1; i < ${#line_list[@]}; ++i )); do
        line=${line_list[i]}
        content=${line#"${line%%[![:space:]]*}"}
        if [[ -n $content ]]; then
            local indent=$(( ${#line} - ${#content} ))
            (( margin < 0 || indent < margin )) && margin=$indent
        fi
    done
    (( ${#line_list[@]} )) && line_list[0]=${line_list[0]#"${line_list[0]%%[![:space:]]*}"}
    if (( margin >= 0 )); then
        for (( i = 1; i < ${#line_list[@]}; ++i )); do line_list[i]=${line_list[i]:margin}; done
    fi
    while (( ${#line_list[@]} )) && [[ -z ${line_list[-1]} ]]; do unset 'line_list[-1]'; done
    while (( ${#line_list[@]} )) && [[ -z ${line_list[0]} ]]; do line_list=("${line_list[@]:1}"); done
    printf -v REPLY '%s\n' "${line_list[@]}"
    REPLY=${REPLY%$'\n'}
}

_hwucon_expandtabs() {
    #  RETURN: 0, REPLY = '$1' with every tab replaced by blanks up to the
    #             next column that is a multiple of 8; a line end restarts
    #             the count -- Python's 'str.expandtabs()'.
    local text=$1 out="" c i column=0
    for (( i = 0; i < ${#text}; ++i )); do
        c=${text:i:1}
        case $c in
            $'\t')       local n=$(( 8 - column % 8 )); printf -v c '%*s' $n ''; out+=$c; (( column += n )) ;;
            $'\n'|$'\r') out+=$c; column=0 ;;
            *)           out+=$c; (( ++column )) ;;
        esac
    done
    REPLY=$out
}

# ---------------------------------------------------------------- the cursor
_hwucon_skip_line() {
    #  RETURN: 0; the cursor stands at the beginning of the next line;
    #          '_hwide_f' says whether that line holds a byte beyond ASCII.
    (( ++_hi_line )); _hi_col=0
    _ht=${_hlt[_hi_line]-}
    #  A BYTE ORDER MARK before the first line's text is no part of it
    #  (python hwucon, ruled 2026-12-20).
    (( _hi_line == 0 )) && [[ $_ht == $'\xef\xbb\xbf'* ]] && _ht=${_ht:3}
    [[ $_ht == *[$'\x80'-$'\xff']* ]] && _hwide_f=1 || _hwide_f=0
}

_hwucon_skip_unquoted() {
    #  RETURN: 0; the rest of a bare value that is no value is stepped over --
    #          to the ',', the closer, the comment or the line's end that
    #          ends what HOCON would read as ONE unquoted string: 'a: xx 1'
    #          and the item '[1 zz]' say one fault, not two (2026-12-20).
    local k=$_hi_col n=${#_ht} depth=0 c
    while (( k < n )); do
        c=${_ht:k:1}
        if [[ $c == '"' ]]; then
            for (( ++k; k < n; )); do
                c=${_ht:k:1}
                [[ $c == '"' ]] && break
                [[ $c == '\' ]] && (( k += 2 )) || (( ++k ))
            done
            (( ++k )); continue
        fi
        [[ $c == '#' || ${_ht:k:2} == '//' ]] && break
        case $c in
            '{'|'[') (( ++depth )) ;;
            '}'|']') (( depth == 0 )) && break; (( --depth )) ;;
            ',')     (( depth == 0 )) && break ;;
        esac
        (( ++k ))
    done
    (( k > n )) && k=$n
    _hi_col=$k
}

_hwucon_skip_entry() {
    #  RETURN: 0; what is left of a faulty entry or value is stepped over:
    #          to the beginning of the next line -- or, where it stands on
    #          this line, to the closer of '$1' that closes what was open
    #          before the fault, outside a string. A fault in 'a { c++: 1 }'
    #          so leaves the brace to its object (reported 2026-12-20). An
    #          entry stops at '}' alone, which a body always takes; a value
    #          at ']' too, which its list takes.
    local k=$_hi_col n=${#_ht} depth=0 c
    while (( k < n )); do
        c=${_ht:k:1}
        if [[ $c == '"' ]]; then
            for (( ++k; k < n; )); do
                c=${_ht:k:1}
                [[ $c == '"' ]] && break
                [[ $c == '\' ]] && (( k += 2 )) || (( ++k ))
            done
            (( ++k )); continue
        fi
        [[ $c == '#' || ${_ht:k:2} == '//' ]] && break
        case $c in
            '{'|'[') (( ++depth )) ;;
            '}'|']')
                if (( depth == 0 )) && [[ $1 == *"$c"* ]]; then _hi_col=$k; return 0; fi
                (( --depth )) ;;
        esac
        (( ++k ))
    done
    _hwucon_skip_line
}

_hwucon_position() {
    #  RETURN: 0, REPLY = 'line:column', file-relative, of the character at
    #             the cursor -- the column in CHARACTERS (UTF-8).
    if (( ! _hwide_f && _hi_line < _hl_n )); then
        REPLY=${_hll[_hi_line]}:$(( _hlo[_hi_line] + _hi_col + 1 )); return
    fi
    local text
    if (( _hi_line >= _hl_n )); then
        if (( _hl_n == 0 )); then REPLY=1:1; return; fi
        text=${_hlt[_hl_n-1]}; text=${text//[$'\x80'-$'\xbf']/}
        REPLY=${_hll[_hl_n-1]}:$(( _hlo[_hl_n-1] + ${#text} + 1 ))
        return
    fi
    text=${_ht:0:_hi_col}; text=${text//[$'\x80'-$'\xbf']/}
    REPLY=${_hll[_hi_line]}:$(( _hlo[_hi_line] + ${#text} + 1 ))
}

_hwucon_fault() {
    #  RETURN: 0; the fault of kind '$1' at the position '$2' saying '$3' is
    #          recorded -- or dropped, where a section's text is read a second
    #          time.
    (( ++_hsaid ))
    (( _hmute )) && return 0
    _hfk+=("$1"); _hff+=("$_hfile"); _hfp+=("$2"); _hfm+=("$3")
}

_hwucon_faults_cut() {
    #  RETURN: 0; of the faults recorded the first '$1' are left.
    (( ${#_hfm[@]} > $1 )) || return 0
    _hfk=("${_hfk[@]:0:$1}"); _hff=("${_hff[@]:0:$1}"); _hfp=("${_hfp[@]:0:$1}"); _hfm=("${_hfm[@]:0:$1}")
}

_hwucon_node() {
    #  RETURN: 0, REPLY = a new node of kind '$1', value '$2', at the
    #             position '$3'.
    REPLY=$_hn
    _hk[_hn]=$1; _hv[_hn]=$2; _hp[_hn]=$3; _hc[_hn]=""
    (( ++_hn ))
}

_hwucon_skip_space() {
    #  RETURN: 0; blanks and a comment on the current line are skipped.
    #  The most called function of the parser: the common case -- nothing
    #  to skip -- is decided on one character.
    case ${_ht:_hi_col:1} in
        [$' \t'])
            local rest=${_ht:_hi_col}
            local blank=${rest%%[!$' \t']*}
            (( _hi_col += ${#blank} ))
            [[ ${_ht:_hi_col:1} == '#' || ${_ht:_hi_col:2} == '//' ]] && _hwucon_skip_line ;;
        '#')  _hwucon_skip_line ;;
        /)    [[ ${_ht:_hi_col:2} == '//' ]] && _hwucon_skip_line ;;
    esac
    return 0
}

_hwucon_skip_blank() {
    #  RETURN: 0; blanks, newlines, commas and comments are skipped; a line
    #          whose remainder is blank, or a comment, is left in one step.
    local rest blank
    while (( _hi_line < _hl_n )); do
        case ${_ht:_hi_col:1} in
            "")         _hwucon_skip_line; continue ;;
            '#')        _hwucon_skip_line; continue ;;
            /)          [[ ${_ht:_hi_col:2} == '//' ]] || return 0
                        _hwucon_skip_line; continue ;;
            [$' \t,'])  ;;
            *)          return 0 ;;
        esac
        rest=${_ht:_hi_col}
        blank=${rest%%[!$' \t,']*}
        if (( ${#blank} == ${#rest} )); then _hwucon_skip_line; continue; fi
        (( _hi_col += ${#blank} ))
    done
}

_hwucon_rest_free() {
    #  RETURN: 0, REPLY = what follows a value on its line where it is no
    #             ',', line end, comment or the closer '$1';
    #          1, else. A BLANK NEVER SEPARATES (intend/61 o-10).
    local rest=${_ht:_hi_col} blank k c
    blank=${rest%%[!$' \t']*}
    k=$(( _hi_col + ${#blank} ))
    c=${_ht:k:1}
    [[ -z $c || $c == '#' || $c == ',' || ${_ht:k:2} == '//' ]] && return 1
    [[ -n $1 && $c == "$1" ]] && return 1
    _hwucon_char_at "$_ht" "$k"
    return 0
}

_hwucon_separator_fault() {
    #  RETURN: 0; "after $1 stands ',' or the line's end, not $2" is recorded
    #          where the stray text begins.
    local found=$2 rest=${_ht:_hi_col} blank
    blank=${rest%%[!$' \t']*}
    _hwucon_place_at "$_hi_line" $(( _hi_col + ${#blank} ))
    local at=$REPLY
    _hwucon_what_it_is "$found"
    _hwucon_fault SYNTAX "$at" "after $1 stands ',' or the line's end, not $REPLY"
}

_hwucon_get() {
    #  RETURN: 0, REPLY = the node of the entry named '$2' of the object
    #             node '$1'; 1, none.
    local child
    for child in ${_hc[$1]}; do
        [[ ${_hkey[child]} == "$2" ]] && { REPLY=$child; return 0; }
    done
    return 1
}

_hwucon_member() {
    #  RETURN: 0, REPLY = the member '$2' of the object node '$1': an entry
    #             of it first, then a key of its 'given { }' block; 1, none.
    _hwucon_get "$1" "$2" && return 0
    [[ -n ${_hprivate[$1]+x} ]] || return 1
    _hwucon_get "${_hprivate[$1]}" "$2"
}

_hwucon_private_of() {
    #  RETURN: 0, REPLY = the 'given { }' node of the object '$1', made at
    #             the position '$2' where none stands.
    if [[ -z ${_hprivate[$1]+x} ]]; then _hwucon_node object "" "$2"; _hprivate[$1]=$REPLY; fi
    REPLY=${_hprivate[$1]}
}

_hwucon_member_object() {
    #  RETURN: 0, REPLY = the object the member '$2' of the object '$1' holds
    #             -- made, and empty, where none stands yet ('$3' 1: the key
    #             is in quotes; '$4' the key as written, '$5' its position);
    #          1, the member stands and holds no object (fault recorded).
    if [[ $2 == given && $3 == 0 ]]; then _hwucon_private_of "$1" "$5"; return 0; fi
    if _hwucon_get "$1" "$2"; then
        [[ ${_hk[REPLY]} == object ]] && return 0
        _hwucon_kind_text "$REPLY"
        _hwucon_fault SYNTAX "$5" "'$2' holds $REPLY; '$4' cannot describe a member of it"
        return 1
    fi
    _hwucon_node object "" "$5"
    _hkeys[$1|$2]=1; _hkey[REPLY]=$2; _hkp[REPLY]=$5
    _hc[$1]+="${_hc[$1]:+ }$REPLY"
}

# ---------------------------------------------------------------- the parse
#  THE PARSE KEEPS ITS OWN STACK (python hwucon, ruled 2026-12-20: "a
#  'stack' instead of recursion ... so that I would not rely on the call
#  stack size"): one frame per object, list, entry or section being read, held
#  in the arrays '_hf_*' of '_hwucon_document'. What a frame needs read first it
#  pushes, and ends its step; when that frame has ended, '_hdone' is the node it
#  read (empty: none), and the frame below goes on in its phase. MEASURED before:
#  1000 nested objects ended in a segmentation fault.

_hwucon_after_entry() {
    #  RETURN: 0; what follows an entry on its line is checked -- the entry
    #          began on line '$1'.
    if (( _hi_col == 0 && _hi_line > $1 || _hi_line >= _hl_n )); then
        return 0                                        # it left its line already
    elif _hwucon_step_foreign; then
        _hwucon_rest_free "}" && _hwucon_skip_entry '}'
    elif _hwucon_rest_free "}"; then                     # a '}' BEHIND A VALUE closes this
                                                        # object, or the body says "unmatched '}'"
        _hwucon_separator_fault "a value" "$REPLY"
        _hwucon_skip_entry '}'
    fi
    (( _hmute )) || _hforeign_line=-1
    return 0
}

_hwucon_item_ends() {
    #  RETURN: 0, what follows an item on its line may;
    #          1, not: ONE FAULT, the junk stepped over to the next ',', closer
    #             or line end (python hwucon, 2026-12-20).
    if _hwucon_step_foreign; then
        _hwucon_rest_free "]" && [[ $REPLY != "}" ]] && _hwucon_skip_unquoted
        return 1
    fi
    (( _hi_line < _hl_n )) && _hwucon_rest_free "]" && [[ $REPLY != "}" ]] || return 0
    _hwucon_separator_fault "an item" "$REPLY"
    _hwucon_blanks
    _hwucon_skip_unquoted
    return 1
}

_hwucon_blanks() {
    #  RETURN: 0; the cursor stands behind the blanks here.
    local rest=${_ht:_hi_col} blank
    blank=${rest%%[!$' \t']*}
    (( _hi_col += ${#blank} ))
    return 0
}

_hwucon_goto() {
    #  RETURN: 0; the cursor stands at byte '$2' of line '$1'.
    if (( _hi_line != $1 )); then _hi_line=$(( $1 - 1 )); _hwucon_skip_line; fi
    _hi_col=$2
}

_hwucon_scope() {
    #  RETURN: 0, REPLY = a new scope inside the scope '$1', of the kind '$2', the
    #             object '$3' and the key '$4'.
    REPLY=${#_hs_kind[@]}
    _hs_kind[REPLY]=$2 _hs_outer[REPLY]=$1 _hs_object[REPLY]=$3 _hs_key[REPLY]=${4-}
}

_hwucon_child() {
    #  RETURN: 0, REPLY = the path of the member '$2' of the object at the path
    #             '$1'.
    local name="$1 $2"
    REPLY=${_hpaths[$name]-}
    [[ -n $REPLY ]] && return 0
    REPLY=$(( ++_hpath_n ))
    _hpaths[$name]=$REPLY
}

_hwucon_section() {
    #  RETURN: 0, REPLY = the section that adapts the object at the path '$1',
    #             its entries read into the node '$2' at the path '$3', '$4'
    #             thousandths deep, inside the sections '$5', picked with '$6' 1.
    REPLY=${#_hse_owner[@]}
    _hse_owner[REPLY]=$1 _hse_body[REPLY]=$2 _hse_path[REPLY]=$3 _hse_depth[REPLY]=$4 _hse_around[REPLY]=$5 _hse_record_f[REPLY]=$6
}

_hwucon_document() {
    #  RETURN: 0, REPLY = the object node of every entry up to the text's
    #          end -- the document -- read inside the scope '$1'.
    #  A frame: what is read ('body', 'list', 'joined', 'entry', 'section') and
    #  the phase its reading is in; its node -- an entry's: the object the member
    #  is entered in --, its scope and path; whose sections stand here (a node,
    #  empty for an object in a section; its path), the section read, or read in
    #  (0: none), and the level its sections stand at.
    local -a _hf_kind=() _hf_phase=() _hf_node=() _hf_scope=() _hf_path=() \
             _hf_owner=() _hf_owner_path=() _hf_section=() _hf_level=() \
             _hf_line=() _hf_col=() _hf_term=() _hf_before=() _hf_faulty_f=() \
             _hf_key=() _hf_kp=() _hf_name=() _hf_name_n=() _hf_quoted_f=() _hf_member=() _hf_general_f=() \
             _hf_standing=() _hf_into=() _hf_after_line=() _hf_after_col=() _hf_around=() \
             _hf_base=() _hf_base_k=() _hf_at=() \
             _hf_cell=() _hf_rows=() _hf_cell_n=() _hf_said=() _hf_fault_f=() _hf_silent_f=() \
             _hf_fault_keep=() _hf_said_keep=()
    #  A folded table. 'entry': '_hf_cell', it is that cell and begins with its
    #  value; '_hf_rows', it is a row of that table. 'body': '_hf_rows', its
    #  entries are rows. 'row', 'rows': '_hf_rows', the table read; 'row':
    #  '_hf_cell', the one being read, '_hf_cell_n' those read, '_hf_fault_f' the
    #  count is not held against the row, '_hf_said' the faults said before the
    #  cell, '_hf_silent_f' it is read into nothing: '_hf_fault_keep' and
    #  '_hf_said_keep' are what stood before it.
    local _hfn=0 _hfi _hdone=""
    _hwucon_position; _hwucon_node object "" "$REPLY"
    _hwucon_push_body "$REPLY" "" "$1" 0
    while (( _hfn )); do
        _hfi=$(( _hfn - 1 ))
        case ${_hf_kind[_hfi]} in
            body)    _hwucon_body_step "$_hfi" ;;
            entry)   _hwucon_entry_step "$_hfi" ;;
            list)    _hwucon_list_step "$_hfi" ;;
            joined)  _hwucon_joined_step "$_hfi" ;;
            section) _hwucon_section_step "$_hfi" ;;
            row)     _hwucon_row_step "$_hfi" ;;
            rows)    _hwucon_rows_step "$_hfi" ;;
        esac
    done
    REPLY=$_hdone
}

_hwucon_push() {
    #  RETURN: 0; the frame '_hfi' stands on top: kind '$1', node '$2', scope '$3',
    #          path '$4'.
    _hfi=$_hfn
    _hf_kind[_hfi]=$1 _hf_phase[_hfi]=begin _hf_node[_hfi]=$2 _hf_scope[_hfi]=$3 _hf_path[_hfi]=$4
    _hf_section[_hfi]=0 _hf_faulty_f[_hfi]=0 _hf_base_k[_hfi]=0 _hf_cell[_hfi]=0 _hf_rows[_hfi]=0
    (( ++_hfn ))
}

_hwucon_push_body() {
    #  RETURN: 0; the frame '_hfi' stands on top: the entries up to '$2' ('}', or
    #          empty, the text's end) into the object '$1', whose sections are its
    #          own, inside the scope '$3', at the path '$4'.
    _hwucon_scope "$3" object "$1"
    _hwucon_push body "$1" "$REPLY" "$4"
    _hwucon_new_level
    _hf_term[_hfi]=$2 _hf_owner[_hfi]=$1 _hf_owner_path[_hfi]=$4 _hf_level[_hfi]=$REPLY
}

_hwucon_new_level() {
    #  RETURN: 0, REPLY = a new level, no section stands at it.
    REPLY=${#_hl_first[@]}; _hl_first[REPLY]=""
}

_hwucon_push_section_body() {
    #  RETURN: 0; on top a frame of the entries of the body of the section '$5'
    #          into the node '$1', inside the scope '$2', at the path '$3', the
    #          sections there '$4's.
    _hwucon_push_body "$1" "}" "$2" "$3"
    _hf_owner[_hfi]=$4 _hf_owner_path[_hfi]=${_hse_owner[$5]} _hf_section[_hfi]=$5
}

_hwucon_push_entry() {
    #  RETURN: 0; on top a frame of one entry -- a key's, a section, or the
    #          declaration -- into the object '$1', inside the scope '$2', at the
    #          path '$3', the owner '$4' at '$5', the section '$6', the level '$7'.
    _hwucon_push entry "$1" "$2" "$3"
    _hf_owner[_hfi]=$4 _hf_owner_path[_hfi]=$5 _hf_section[_hfi]=$6 _hf_level[_hfi]=$7
}

_hwucon_end() {
    #  RETURN: 0; the top frame has ended, the node '$1' is what it read.
    _hfn=$(( _hfn - 1 )) _hdone=${1-}
}

_hwucon_value() {
    #  RETURN: 0; the value here is '_hdone' -- empty, nothing usable -- or a frame
    #          that reads it stands on top. '$1' 1: inside a list; '$2' its scope,
    #          '$3' its path -- with '$4', that item of the list there.
    local path=$3 rc
    _hwucon_value_begin "$1" "$2"; rc=$?
    case $rc in
        0) _hdone=$REPLY; return 0 ;;
        1) _hdone="";     return 0 ;;
    esac
    [[ -n ${4-} ]] && { _hwucon_child "$path" "i$4"; path=$REPLY; }
    case $rc in
        2) _hwucon_position; _hwucon_node object "" "$REPLY"; _hwucon_push_body "$REPLY" "}" "$2" "$path" ;;
        3) _hwucon_node list "" "$_hv_position"; _hwucon_push list   "$REPLY" "$2" "$path" ;;
        4) _hwucon_node list "" "$_hv_position"; _hwucon_push joined "$REPLY" "$2" "$path" ;;
    esac
}

_hwucon_body_step() {
    #  RETURN: 0; the body of frame '$1' has read on: an entry waits on top, or the
    #          body has ended.
    local i=$1 c section=${_hf_section[$1]} into=${_hf_node[$1]}
    if [[ ${_hf_phase[i]} == read ]]; then
        (( section )) && _hwucon_section_entry_end "$i"
        _hwucon_after_entry "${_hf_line[i]}"
    fi
    while true; do
        _hwucon_skip_blank
        _hwucon_step_foreign && continue
        if (( _hi_line >= _hl_n )); then
            if [[ -n ${_hf_term[i]} ]]; then
                _hwucon_position
                _hwucon_fault SYNTAX "$REPLY" "unterminated object: '${_hf_term[i]}' missing"
            fi
            _hwucon_end "$into"; return 0
        fi
        c=${_ht:_hi_col:1}
        [[ $c == "}" ]] || break
        if [[ -n ${_hf_term[i]} ]]; then (( ++_hi_col )); _hwucon_end "$into"; return 0; fi
        _hwucon_position; _hwucon_fault SYNTAX "$REPLY" "unmatched '}'"
        (( ++_hi_col ))
    done
    _hf_line[i]=$_hi_line _hf_col[i]=$_hi_col _hf_phase[i]=read
    if (( section )); then into=${_hse_body[section]}; _hwucon_section_entry_begin "$i" "$c" 0 "${_hf_rows[i]}"; fi
    _hwucon_push_entry "$into" "${_hf_scope[i]}" "${_hf_path[i]}" "${_hf_owner[i]}" "${_hf_owner_path[i]}" \
                      "$section" "${_hf_level[i]}"
    _hf_rows[_hfi]=${_hf_rows[i]}
}

_hwucon_section_entry_begin() {
    #  RETURN: 0; the key of the section's entry at the cursor is noted, to be
    #          checked against what the object states ('_hwucon_check_adapted'); it
    #          begins with '$2'. ONE MISTAKE, ONE FAULT: a key stated twice in the
    #          section, a path ('a.b') or 'given' -- refused as written -- is not
    #          checked. '$3': the entry is that cell, 0 for none; '$4' not 0: it
    #          is a row of a table.
    local body=${_hse_body[_hf_section[$1]]} key object_f=0 line=$_hi_line col=$_hi_col found_f=0 bare_f=1 head_col=-1 said
    _hf_before[$1]=${_hc[body]}
    (( _hmute )) && return 0
    if (( $3 )); then
        key=${_hcell_key[$3]} found_f=1
        [[ ${_ht:_hi_col:1} == "{" ]] && object_f=1
        (( _hcell_quoted[$3] )) && bare_f=0
    else
        [[ $2 == '"' ]] && bare_f=0
        said=$_hsaid
        _hmute=1
        _hwucon_key && { key=$REPLY found_f=1; }
        #  A key that a foreign character parts from no binder is none: the entry
        #  says that alone (H-83).
        _hwucon_blanks; local behind=$_hi_col
        _hwucon_gap
        (( _hi_col != behind )) && [[ ${_ht:_hi_col:1} != [:{] ]] && found_f=0
        (( $4 == 0 )) && [[ ${_ht:_hi_col:1} == "[" ]] && head_col=$_hi_col
        [[ ${_ht:_hi_col:1} == : ]] && { (( ++_hi_col )); _hwucon_gap; }
        [[ ${_ht:_hi_col:1} == "{" ]] && object_f=1
        (( $4 )) && object_f=1
        _hmute=0 _hsaid=$said
        _hwucon_goto "$line" "$col"
    fi
    (( found_f )) || return 0
    _hwucon_get "$body" "$key" && return 0
    (( bare_f )) && [[ $key == *.* || $key == given ]] && return 0
    if (( head_col >= 0 )); then
        #  The columns of a table behind the key are passed over, without a word.
        local fault_n=${#_hfm[@]} rows_count=$_hrows_count cell_count=$_hcell_count
        said=$_hsaid
        _hi_col=$head_col
        _hwucon_parse_head ""
        [[ ${_ht:_hi_col:1} == : ]] && { (( ++_hi_col )); _hwucon_gap; }
        object_f=0
        [[ ${_ht:_hi_col:1} == "{" ]] && object_f=1
        _hsaid=$said _hrows_count=$rows_count _hcell_count=$cell_count
        _hwucon_faults_cut "$fault_n"
        _hwucon_goto "$line" "$col"
    fi
    _hwucon_position
    _hstated_path+=("${_hse_owner[_hf_section[$1]]}") _hstated_key+=("$key") _hstated_object+=("$object_f") _hstated_at+=("$REPLY")
}

_hwucon_section_entry_end() {
    #  RETURN: 0; a value that the section's entry stated is PICKED for its key,
    #          where the section applies and no deeper one picks it.
    local section=${_hf_section[$1]}
    local body=${_hse_body[section]} entry
    (( _hse_record_f[section] )) || return 0
    [[ ${_hc[body]} == "${_hf_before[$1]}" ]] && return 0
    entry=${_hc[body]##* }
    [[ ${_hk[entry]} == object ]] && return 0
    _hwucon_child "${_hse_owner[section]}" "k${_hkey[entry]}"
    [[ -n ${_hpick_line[REPLY]+x} ]] && (( _hpick_depth[REPLY] >= _hse_depth[section] )) && return 0
    _hpick_line[REPLY]=${_hf_line[$1]} _hpick_col[REPLY]=${_hf_col[$1]}
    _hpick_body[REPLY]=${_hse_path[section]} _hpick_depth[REPLY]=${_hse_depth[section]} _hpick_cell[REPLY]=0
    [[ ${_hf_kind[$1]} == row ]] && _hpick_cell[REPLY]=${_hf_cell[$1]}
    #  THE SECTIONS AROUND IT, as the second reading finds them again: outermost
    #  first, the variant and whether it applies.
    local a=${_hse_around[section]} around=""
    while (( a )); do around="${_ha_word[a]}=${_ha_applies[a]} $around"; a=${_ha_outer[a]}; done
    _hpick_around[REPLY]=$around
}

_hwucon_new_around() {
    #  RETURN: 0; the sections around are those around so far and one for the
    #          variant '$1', which applies with '$2' 1.
    local outer=$_haround
    _haround=${#_ha_word[@]}
    _ha_outer[_haround]=$outer _ha_word[_haround]=$1 _ha_applies[_haround]=$2 _ha_depth[_haround]=$(( _ha_depth[outer] + 1 ))
}

_hwucon_check_adapted() {
    #  RETURN: 0. A VARIANT ADAPTS WHAT STANDS (ruled 2026-12-21, README H-73):
    #          every key a section states must be stated by its object generally,
    #          an object as an object and a value as a value; a fault each, else
    #          -- the same in every reading.
    local -a order=()
    local -A refused=()                                 # no second fault below it
    local q k at
    #  In the order of the text: near it already, two readings of one section apart.
    for (( q = 0; q < ${#_hstated_key[@]}; ++q )); do
        at=${_hstated_at[q]}
        for (( k = q; k > 0; --k )); do
            local before=${_hstated_at[order[k-1]]}
            (( ${before%:*} > ${at%:*} || ${before%:*} == ${at%:*} && ${before#*:} > ${at#*:} )) || break
            order[k]=${order[k-1]}
        done
        order[k]=$q
    done
    for q in "${order[@]}"; do
        local key=${_hstated_key[q]} owner=${_hstated_path[q]} object_f=${_hstated_object[q]} message="" under_f=0
        _hwucon_child "$owner" "k$key"; local member=$REPLY
        local kind=${_hgeneral[member]-}
        [[ -n ${refused[$owner]+x} ]] && under_f=1
        if   [[ -z $kind ]];                          then message="'$key': the object states no '$key'; a variant adapts what stands"
        elif [[ $kind == object && $object_f == 0 ]]; then message="'$key' is an object; a variant adapts its members: '$key { ... }'"
        elif [[ $kind == value && $object_f == 1 ]];  then message="'$key' is a value, not an object; a variant replaces it as a value"
        fi
        [[ -n $message && $under_f == 0 ]] && _hwucon_fault SYNTAX "${_hstated_at[q]}" "$message"
        [[ $object_f == 1 && ( $under_f == 1 || $kind != object ) ]] && refused[$member]=1
    done
    return 0
}

_hwucon_list_goes_on() {
    #  RETURN: 0, the list of frame '$1' goes on;
    #          1, it has ended -- faulty, where it never closes.
    while true; do
        _hwucon_skip_blank
        if _hwucon_step_foreign; then [[ ${_hf_kind[$1]} == joined ]] && _hf_faulty_f[$1]=1; continue; fi
        if (( _hi_line >= _hl_n )); then
            _hwucon_position; _hwucon_fault SYNTAX "$REPLY" "unterminated list: ']' missing"
            _hf_faulty_f[$1]=1; return 1
        fi
        case ${_ht:_hi_col:1} in
            "]") (( ++_hi_col )); return 1 ;;
            ",") (( ++_hi_col )) ;;
            "}")
                #  A BRACE CLOSES THE OBJECT AROUND THE LIST: the ']' was
                #  forgotten. Said once, and the brace left to its owner.
                _hwucon_position; _hwucon_fault SYNTAX "$REPLY" "unterminated list: ']' missing before '}'"
                _hf_faulty_f[$1]=1; return 1 ;;
            *)   return 0 ;;
        esac
    done
}

_hwucon_add_item() {
    #  RETURN: 0; '_hdone' entered the list of frame '$1';
    #          1, there was none, or what follows it on its line may not (fault
    #             recorded). NO VALUE READ AND NOTHING CONSUMED: the character the
    #             value refused is stepped over, or the loop never ends.
    if [[ -z $_hdone ]]; then
        (( _hf_line[$1] == _hi_line && _hf_col[$1] == _hi_col )) && (( ++_hi_col ))
        return 1
    fi
    local list=${_hf_node[$1]}
    _hc[list]+="${_hc[list]:+ }$_hdone"
    _hwucon_item_ends
}

_hwucon_next_item() {
    #  RETURN: 0; the item at the cursor is begun: a frame waits on top, or
    #          '_hdone' is the item.
    local i=$1
    local -a items=(${_hc[_hf_node[i]]})
    _hf_line[i]=$_hi_line _hf_col[i]=$_hi_col _hf_phase[i]=read
    _hwucon_value 1 "${_hf_scope[i]}" "${_hf_path[i]}" "${#items[@]}"
}

_hwucon_list_step() {
    #  RETURN: 0; the list of frame '$1' has read on: an item waits, or it has ended.
    [[ ${_hf_phase[$1]} == read ]] && _hwucon_add_item "$1"
    if _hwucon_list_goes_on "$1"; then _hwucon_next_item "$1"; else _hwucon_end "${_hf_node[$1]}"; fi
}

_hwucon_joined_step() {
    #  RETURN: 0; the LIST RELATION '~[ ... ]' of frame '$1' has read on (ruled
    #          2026-12-21): its items in the order written, every '{name}' replaced
    #          by the items of the LIST the key 'name' holds above. It joins, and
    #          nothing else. It is no value where it is faulty.
    local i=$1 name node at list=${_hf_node[$1]}
    local _hpl_raw=0 _hpl_line=0 _hpl_col=0 _hpl_begin _hnext _hname_key
    local -a _hname_path
    if [[ ${_hf_phase[i]} == read ]]; then _hf_phase[i]=begin; _hwucon_add_item "$i" || _hf_faulty_f[i]=1; fi
    while true; do
        if ! _hwucon_list_goes_on "$i"; then
            if (( _hf_faulty_f[i] )); then _hwucon_end ""; else _hwucon_end "$list"; fi
            return 0
        fi
        [[ ${_ht:_hi_col:1} == "{" ]] || break
        _hwucon_position; at=$REPLY _hpl_begin=$REPLY _hpl_raw=1 _hpl_line=$_hi_line
        if ! _hwucon_name_at "$_ht" "$_hi_col"; then _hf_faulty_f[i]=1
        else
            name=$REPLY
            if ! _hwucon_lookup "${_hf_scope[i]}"; then
                _hf_faulty_f[i]=1
                _hwucon_no_key "$name" "${_hf_scope[i]}"; _hwucon_fault SYNTAX "$at" "$REPLY"
            elif [[ ${_hk[REPLY]} != list ]]; then
                _hf_faulty_f[i]=1
                _hwucon_kind_text "$REPLY"; _hwucon_fault SYNTAX "$at" "'{$name}' holds $REPLY; a list relation joins lists only"
            elif [[ -n ${_hc[REPLY]} ]]; then _hc[list]+="${_hc[list]:+ }${_hc[REPLY]}"
            fi
        fi
        _hi_col=$_hnext
        _hwucon_item_ends || _hf_faulty_f[i]=1
    done
    _hwucon_next_item "$i"
}

_hwucon_entry_step() {
    #  RETURN: 0; the entry of frame '$1' has gone on, or ended.
    local i=$1
    case ${_hf_phase[i]} in
        begin)     _hwucon_entry_begin "$i"; return 0 ;;
        discarded) _hwucon_overridden "$i";  return 0 ;;
        picked)    #  The silent reading has ended.
                   (( --_hmute )); _hself_f=0 _haround=${_hf_around[i]}
                   _hwucon_goto "${_hf_after_line[i]}" "${_hf_after_col[i]}" ;;
        given)     _hwucon_fault SYNTAX "${_hf_kp[i]}" \
                       "'given' holds the keys that templates and expressions name; it is written 'given { ... }'" ;;
        object)    [[ ${_hf_standing[i]} == "${_hf_into[i]}" ]] || _hwucon_enter "$i" "${_hf_into[i]}" ;;
        value)     if [[ -n $_hdone ]]; then            # else the value parser has recovered already
                       if (( _hf_general_f[i] )); then
                           [[ ${_hk[_hdone]} == object ]] && _hgeneral[_hf_member[i]]=object || _hgeneral[_hf_member[i]]=value
                       fi
                       _hwucon_enter "$i" "$_hdone"
                   fi ;;
    esac
    _hwucon_end ""
}

_hwucon_enter() {
    #  RETURN: 0; the node '$2' is the value of the member of the entry of frame
    #          '$1' -- or refused, where one stands already: the first stands.
    local object=${_hf_node[$1]} name=${_hf_name[$1]}
    if [[ -n ${_hf_standing[$1]} ]]; then
        _hwucon_fault SYNTAX "${_hf_kp[$1]}" "duplicate key '${_hf_key[$1]}'; the first stands, this one is refused"
        return 0
    fi
    _hkeys[$object|$name]=1
    _hkey[$2]=$name; _hkp[$2]=${_hf_kp[$1]}
    _hc[object]+="${_hc[object]:+ }$2"
}

_hwucon_entry_begin() {
    #  RETURN: 0; the entry at the cursor is begun: the frame '$1' has ended -- a
    #          fault recorded, the parse recovered -- or it waits for what it needs
    #          read, in the phase that takes it.
    if [[ ${_ht:_hi_col:1} == '@' ]] && (( ! _hf_cell[$1] )); then
        if (( _hf_rows[$1] )); then _hwucon_refused_section "${_hf_rows[$1]}"; _hwucon_end ""; return 0; fi
        _hf_phase[$1]=done
        _hwucon_push section "" "${_hf_scope[$1]}" "${_hf_path[$1]}"
        _hf_owner[_hfi]=${_hf_owner[$1]} _hf_owner_path[_hfi]=${_hf_owner_path[$1]} _hf_level[_hfi]=${_hf_level[$1]}
        return 0
    fi
    _hwucon_entry_head "$1"
    [[ ${_hf_phase[$1]} == begin ]] && _hwucon_end ""
    return 0
}

_hwucon_entry_head() {
    #  RETURN: 0; the key's entry at the cursor is begun, the frame '$1' in the
    #          phase that takes what it needs read -- 'begin' still: it has ended.
    local i=$1 key key_position c quoted_f=0 key_line=$_hi_line key_col=$_hi_col
    local object=${_hf_node[$1]} section=${_hf_section[$1]} scope=${_hf_scope[$1]} at_path=${_hf_path[$1]}
    local cell=${_hf_cell[$1]} rows=${_hf_rows[$1]} head=0
    _hwucon_position; key_position=$REPLY
    if (( cell )); then
        #  A CELL: its key stands in the table's head, its value here.
        key=${_hcell_key[cell]} quoted_f=${_hcell_quoted[cell]}
    else
        [[ ${_ht:_hi_col:1} == '"' ]] && quoted_f=1
        if ! _hwucon_key; then _hwucon_skip_entry '}'; return 0; fi
        key=$REPLY
    fi
    if (( ! quoted_f )) && [[ $key == include ]]; then
        #  'include' BARE IS REFUSED, IN QUOTES IT IS A KEY (2026-12-20).
        _hwucon_fault REFUSED "$key_position" "'include' is not supported: a specification refers to nothing outside its file; a key of that name carries quotes: \"include\""
        _hwucon_skip_entry '}'; return 0
    fi
    #  Blanks only: a comment between a key and its binder leaves the key
    #  without one.
    (( cell )) || _hwucon_blanks
    #  A FOREIGN CHARACTER IS NAMED AND STEPPED OVER: where the binder stands
    #  behind it, the entry is read on (README H-83).
    if (( ! cell )) && _hwucon_step_foreign && [[ ${_ht:_hi_col:1} != [:{] ]] \
       && ! [[ ${_ht:_hi_col:1} == "[" && ( $quoted_f == 1 || $key != given ) ]]; then
        _hwucon_skip_entry '}'; return 0
    fi
    if (( ! quoted_f )) && [[ $key == variants ]]; then
        (( at_path == 0 && section == 0 && _haround == 0 && _hdiscard == 0 )); _hwucon_declaration "$key_position" $(( ! $? ))
        return 0
    fi
    local rest blank
    c=${_ht:_hi_col:1}
    #  A FOLDED TABLE (README H-85): the columns stand behind the key.
    if (( rows )); then
        if [[ $c != : ]]; then
            local shown=$key
            (( quoted_f )) && shown="\"$key\""
            _hwucon_position; _hwucon_fault SYNTAX "$REPLY" "a row of a table is written '$shown: [ ... ]'"
            _hwucon_skip_block '}'; return 0
        fi
    elif (( ! cell )) && [[ $c == "[" && ( $quoted_f == 1 || $key != given ) ]]; then
        _hwucon_parse_head "$key" || { _hwucon_skip_entry '}'; return 0; }
        head=$REPLY
        c=${_ht:_hi_col:1}
    fi
    if (( cell )); then
        :                                               # a cell begins with its value
    elif [[ $c == : ]]; then
        (( ++_hi_col ))
        local foreign_f=0
        _hwucon_step_foreign && foreign_f=1
        rest=${_ht:_hi_col}; blank=${rest%%[!$' \t']*}
        local k=$(( _hi_col + ${#blank} ))
        if [[ -z ${_ht:k:1} || ${_ht:k:1} == [#,}\]] || ${_ht:k:2} == '//' ]]; then
            #  A BINDER WITH NO VALUE (intend/61 o-10): nothing is written 'null'.
            (( foreign_f )) || { _hwucon_position; _hwucon_fault SYNTAX "$REPLY" "a value is missing after ':'; nothing is written 'null'"; }
            if [[ ${_ht:k:1} == [,}\]] ]]; then _hi_col=$k; else _hwucon_skip_entry '}'; fi
            return 0
        fi
        _hwucon_skip_space
    elif [[ $c == "{" ]]; then
        :                                               # a brace binds without a sign
    elif [[ $c == + && ${_ht:_hi_col+1:1} == = ]]; then
        _hwucon_position; _hwucon_fault REFUSED "$REPLY" "'+=' does not exist here"
        _hwucon_skip_entry '}'; return 0
    elif [[ $c == = ]]; then
        #  ONLY ':' BINDS (intend/61 o-10, ruled 2026-12-19).
        _hwucon_position; _hwucon_fault REFUSED "$REPLY" "'=' does not exist here: a key is bound with ':'"
        _hwucon_skip_entry '}'; return 0
    elif [[ -n $c && $_HWUCON_KEY_STOP == *"$c"* && $c != [,}\]#] ]]; then
        local written=${_ht:key_col}
        written=${written%%[:{=]*}
        written=${written#"${written%%[!$' \t']*}"}; written=${written%"${written##*[!$' \t']}"}
        _hwucon_position; _hwucon_fault SYNTAX "$REPLY" "'$c' cannot stand in a bare key: a key with it carries quotes: \"$written\""
        _hwucon_skip_entry '}'; return 0
    else
        _hwucon_position; _hwucon_fault SYNTAX "$REPLY" "expected ':' or '{' after key '$key'"
        _hwucon_skip_entry '}'; return 0
    fi
    if (( rows )) && [[ ${_ht:_hi_col:1} != "[" ]]; then
        _hwucon_position; _hwucon_fault SYNTAX "$REPLY" "a row of a table is written '[ ... ]', a cell per column"
        _hwucon_skip_block '}'; return 0
    fi
    #  A DOT IN A BARE KEY IS A PATH, as in HOCON (intend/61 o-10): a key in
    #  quotes is one key, dots and all.
    local -a path=()
    if (( quoted_f )) || [[ $key != *.* ]]; then path=("$key")
    else
        local part_rest=$key
        while true; do
            path+=("${part_rest%%.*}")
            [[ $part_rest == *.* ]] || break
            part_rest=${part_rest#*.}
        done
    fi
    local part
    for part in "${path[@]}"; do
        if [[ -z $part ]]; then
            _hwucon_fault SYNTAX "$key_position" "'$key' is no path: a name is missing beside a dot"
            _hwucon_skip_entry '}'; return 0
        fi
    done
    local k name=${path[-1]} name_n=${#path[@]} member inner
    _hf_key[i]=$key _hf_kp[i]=$key_position _hf_name[i]=$name _hf_name_n[i]=$name_n _hf_quoted_f[i]=$quoted_f _hf_standing[i]=""
    if (( section )) && { (( name_n > 1 )) || [[ $key == given && $quoted_f == 0 ]]; }; then
        #  A SECTION ADAPTS ITS OBJECT MEMBER BY MEMBER, an object in it the
        #  members of the object of that name: written as the object is.
        if (( name_n == 1 )); then _hwucon_fault SYNTAX "$key_position" "'given' stands in no variant section"
        else
            local opened="" closed=""
            for (( k = 0; k < name_n; ++k )); do opened+="${opened:+ { }${path[k]}"; (( k > 1 )) && closed+=" }"; done
            _hwucon_fault SYNTAX "$key_position" \
                "a variant section states keys as its object does, not '$key': '$opened: ... }'$closed"
        fi
        _hwucon_skip_entry '}'; return 0
    fi
    local general_f=$(( section == 0 && _hmute == 0 )) apply_f=$(( _happly_f && _hdiscard == 0 && section == 0 ))
    _hf_general_f[i]=$general_f
    local entry_scope=$scope entry_path=$at_path
    for (( k = 0; ; ++k )); do
        if [[ ${path[k]} == given && $quoted_f == 0 ]]; then _hwucon_child "$at_path" g; member=$REPLY
        else
            _hwucon_child "$at_path" "k${path[k]}"; member=$REPLY
            (( general_f && k + 1 < name_n )) && _hgeneral[member]=object
            if (( apply_f )) && [[ -n ${_hpick_line[member]+x} ]]; then
                #  A SECTION THAT APPLIES OVERRIDES IT: the statement is read into
                #  nothing -- its faults remain faults.
                _hwucon_goto "$key_line" "$key_col"
                (( ++_hdiscard ))
                _hwucon_node object "" "$key_position"
                _hf_node[i]=$object _hf_scope[i]=$scope _hf_path[i]=$at_path _hf_member[i]=$member
                _hf_name[i]=${path[k]} _hf_name_n[i]=$(( k + 1 )) _hf_into[i]=$REPLY _hf_phase[i]=discarded
                _hwucon_new_level
                _hwucon_push_entry "${_hf_into[i]}" "$entry_scope" "$entry_path" "${_hf_into[i]}" "$entry_path" 0 "$REPLY"
                _hf_cell[_hfi]=$cell _hf_rows[_hfi]=$rows
                return 0
            fi
        fi
        (( k + 1 == name_n )) && break
        _hwucon_member_object "$object" "${path[k]}" "$quoted_f" "$key" "$key_position" || { _hwucon_skip_entry '}'; return 0; }
        object=$REPLY at_path=$member
        _hwucon_scope "$scope" object "$object"; scope=$REPLY
    done
    _hf_node[i]=$object _hf_scope[i]=$scope _hf_path[i]=$at_path _hf_member[i]=$member
    if [[ $name == given && $quoted_f == 0 ]]; then
        #  THE AUTHOR'S OWN KEYS (intend/61 o-7): seen by the templates and
        #  expressions below, part of no result.
        if [[ ${_ht:_hi_col:1} != "{" ]]; then _hf_phase[i]=given; _hwucon_value 0 "$scope" 0; return 0; fi
        _hwucon_private_of "$object" "$key_position"
        (( ++_hi_col ))
        _hf_phase[i]=done
        _hwucon_push_body "$REPLY" "}" "$scope" "$member"
        return 0
    fi
    if (( section )); then
        _hwucon_general_value "$i" "$name"
        _hself_f=0
        _hwucon_scope "$scope" general "$REPLY" "$name"; scope=$REPLY
    fi
    local standing="" stands_f=0 brace_f=0
    _hwucon_get "$object" "$name" && standing=$REPLY
    _hf_standing[i]=$standing
    [[ -n $standing && ${_hk[${standing:-0}]} == object ]] && stands_f=1
    [[ ${_ht:_hi_col:1} == "{" ]] && brace_f=1
    #  AN OBJECT, HOWEVER IT IS WRITTEN: '{ }', a table of named rows, a row.
    local object_f=$(( brace_f || rows ))
    if (( rows && ! _hdiscard )); then
        if [[ ${_hrow_of[member]-} == "$rows" ]]; then
            #  ONE MISTAKE, ONE FAULT: a row stated twice is refused whole.
            _hwucon_fault SYNTAX "$key_position" "duplicate key '$key'; the first stands, this one is refused"
            _hwucon_skip_block '}'; return 0
        fi
        _hrow_of[member]=$rows
    fi
    if (( section && object_f )); then
        #  AN OBJECT IN A SECTION ADAPTS THE MEMBERS of the general object of its
        #  name (ruled 2026-12-21): read as a section of that object.
        (( ++_hi_col ))
        local into=$standing
        (( stands_f )) || { _hwucon_node object "" "$key_position"; into=$REPLY; }
        _hf_into[i]=$into _hf_phase[i]=object
        _hwucon_child "${_hse_owner[section]}" "k$name"
        _hwucon_section "$REPLY" "$into" "$member" "${_hse_depth[section]}" "${_hse_around[section]}" "${_hse_record_f[section]}"
        if (( rows )); then _hwucon_push_row "$rows" "$into" "$scope" "$member" "$REPLY"
        else _hwucon_push_section_body "$into" "$scope" "$member" "" "$REPLY"; _hf_rows[_hfi]=$head; fi
        return 0
    fi
    if (( general_f )); then (( object_f || stands_f )) && _hgeneral[member]=object || _hgeneral[member]=value; fi
    if (( object_f && stands_f )); then
        #  FURTHER MEMBERS OF AN OBJECT THAT STANDS: described, not merged.
        (( ++_hi_col ))
        _hf_phase[i]=done
        if (( rows )); then _hwucon_push_row "$rows" "$standing" "$scope" "$member" 0
        else _hwucon_push_body "$standing" "}" "$scope" "$member"; _hf_rows[_hfi]=$head; fi
        return 0
    fi
    _hf_phase[i]=value
    if (( head && ! object_f )); then
        #  THE ROWS STAND IN A LIST, an object each.
        _hwucon_position; _hwucon_node list "" "$REPLY"
        (( ++_hi_col ))
        _hwucon_push rows "$REPLY" "$scope" "$member"; _hf_rows[_hfi]=$head
    elif (( head || rows )); then
        (( ++_hi_col ))
        _hwucon_position; _hwucon_node object "" "$REPLY"
        if (( rows )); then _hwucon_push_row "$rows" "$REPLY" "$scope" "$member" 0
        else _hwucon_push_body "$REPLY" "}" "$scope" "$member"; _hf_rows[_hfi]=$head; fi
    else
        _hwucon_value $(( cell != 0 )) "$scope" "$member"
    fi
    return 0
}

# ------------------------------------------------------------- folded tables
_hwucon_skip_block() {
    #  RETURN: 0; what is left of a faulty entry is stepped over as
    #          '_hwucon_skip_entry' does -- and the '{ }' and '[ ]' it opens, over
    #          as many lines as they take, texts and comments passed over. '$1':
    #          the closers.
    local k n depth=0 c
    while (( _hi_line < _hl_n )); do
        k=$_hi_col n=${#_ht}
        while (( k < n )); do
            c=${_ht:k:1}
            if [[ $c == '"' ]]; then
                for (( ++k; k < n; )); do
                    c=${_ht:k:1}
                    [[ $c == '"' ]] && break
                    [[ $c == '\' ]] && (( k += 2 )) || (( ++k ))
                done
                (( ++k )); continue
            fi
            [[ $c == '#' || ${_ht:k:2} == '//' ]] && break
            case $c in
                '{'|'[') (( ++depth )) ;;
                '}'|']')
                    if (( depth == 0 )) && [[ $1 == *"$c"* ]]; then _hi_col=$k; return 0; fi
                    (( --depth )) ;;
                ',')
                    if (( depth <= 0 )); then _hi_col=$k; return 0; fi ;;
            esac
            (( ++k ))
        done
        _hwucon_skip_line
        (( depth <= 0 )) && return 0
    done
    return 0
}

_hwucon_refused_section() {
    #  RETURN: 0; a variant section stands inside the folded table '$1': a fault
    #          that names the form that adapts it, and the section is stepped over
    #          (README H-86).
    local rest=${_ht:_hi_col+1} named
    named="@${rest%%[!A-Z0-9_.]*}"
    _hwucon_position
    if (( _hrows_list[$1] )); then
        _hwucon_fault SYNTAX "$REPLY" "a table holds rows only; a variant adapts the list of rows from outside, as a whole: '$named { <table> [ ... ]: [ ... ] }'"
    else
        _hwucon_fault SYNTAX "$REPLY" "a table holds rows only; a variant adapts a cell from outside: '$named { <table> { <row> { <column>: ... } } }'"
    fi
    _hwucon_skip_block '}]'
}

_hwucon_row_begins() {
    #  RETURN: 0, what begins at the cursor is the table's next row and no cell:
    #             'key: [' -- or a bare '[' where '$1' is 1: no cell is due, behind
    #             a fault, behind the last column;
    #          1, else. The cursor stays.
    local c=${_ht:_hi_col:1} line=$_hi_line col=$_hi_col mute=$_hmute said=$_hsaid key_f=0 rest blank k result=1
    if [[ $c == "[" ]]; then (( $1 )); return; fi
    case $c in ""|']'|'}'|'@'|'$'|'!'|'~'|'{') return 1 ;; esac
    _hmute=$(( mute + 1 ))
    _hwucon_key && key_f=1
    _hmute=$mute _hsaid=$said
    if (( key_f )); then
        rest=${_ht:_hi_col}; blank=${rest%%[!$' \t']*}; k=$(( _hi_col + ${#blank} ))
        if [[ ${_ht:k:1} == : ]]; then
            rest=${_ht:k+1}; blank=${rest%%[!$' \t']*}; k=$(( k + 1 + ${#blank} ))
            [[ ${_ht:k:1} == "[" ]] && result=0
        fi
    fi
    _hwucon_goto "$line" "$col"
    return $result
}

_hwucon_path_code() {
    #  RETURN: 0, REPLY = the path that the key '$1' is -- written in quotes with
    #             '$2' 1 --, each name behind its length: a path is the beginning
    #             of another where its code is; '_hparts' its names, '_hfirst' the
    #             first, '_hempty_f' 1 where one of them is empty.
    local rest=$1 part
    REPLY="" _hparts=0 _hempty_f=0 _hfirst=""
    if (( $2 )) || [[ $1 != *.* ]]; then REPLY="${#1}:$1" _hparts=1 _hfirst=$1; return 0; fi
    while true; do
        part=${rest%%.*}
        (( _hparts == 0 )) && _hfirst=$part
        [[ -z $part ]] && _hempty_f=1
        REPLY+="${#part}:$part"; (( ++_hparts ))
        [[ $rest == *.* ]] || break
        rest=${rest#*.}
    done
    return 0
}

_hwucon_column_refused() {
    #  RETURN: 0, REPLY = why the column '$1' of the head being read ('col_...') is
    #             none beside those before it that are one;
    #          1, it is one.
    local i=$1 j key=${col_key[$1]} path=${col_path[$1]} other=-1
    if (( ! col_quoted[i] )) && [[ $_hfirst == given || $_hfirst == variants || $_hfirst == include ]]; then
        REPLY="'$key' is no column; a key of that name carries quotes: \"$key\""; return 0
    fi
    if (( _hempty_f )); then REPLY="'$key' is no path: a name is missing beside a dot"; return 0; fi
    for (( j = 0; j < i; ++j )); do
        (( col_none[j] )) && continue
        if [[ ${col_path[j]} == "$path" ]]; then REPLY="column '$key' stands twice"; return 0; fi
    done
    #  THE FIRST COLUMN THAT LEADS THROUGH ITS PATH -- or, where none does, the
    #  one whose path is the shortest beginning of it.
    for (( j = 0; j < i; ++j )); do
        (( col_none[j] )) && continue
        if [[ ${col_path[j]} == "$path"* ]]; then other=$j; break; fi
    done
    if (( other < 0 )); then
        for (( j = 0; j < i; ++j )); do
            (( col_none[j] )) && continue
            [[ $path == "${col_path[j]}"* ]] || continue
            (( other < 0 || col_n[j] < col_n[other] )) && other=$j
        done
    fi
    (( other < 0 )) && return 1
    REPLY="column '$key' and column '${col_key[other]}' state the same member"
    return 0
}

_hwucon_after_cell() {
    #  RETURN: 0; the cursor stands past what follows a cell -- or a column, a row:
    #          '$1' -- on its line: a fault where something stands there that is no
    #          ',', comment or ']', the junk stepped over. '$2' 1: a '}' may stand
    #          there, it is its owner's.
    local found=""
    _hwucon_rest_free "]" && found=$REPLY
    if _hwucon_step_foreign; then
        if _hwucon_rest_free "]"; then
            (( $2 )) && [[ $REPLY == "}" ]] || _hwucon_skip_unquoted
        fi
        return 0
    fi
    [[ -z $found ]] && return 0
    (( $2 )) && [[ $found == "}" ]] && return 0
    _hwucon_separator_fault "$1" "$found"
    _hwucon_blanks
    _hwucon_skip_unquoted
    return 0
}

_hwucon_parse_head() {
    #  RETURN: 0, REPLY = the rows of the folded table '$1', its columns read, the
    #             cursor on the '{' or ':' that opens its rows;
    #          1, no table stands here (fault recorded).
    #  A column is a key, written as a key. A COLUMN THAT IS NONE is a fault, and
    #  the rows are read all the same: one mistake, one fault. Its faults are said
    #  only where rows follow: '[ 1, 2 ]' behind a key is a list whose ':' was
    #  forgotten.
    local key=$1 fault_n=${#_hfm[@]} said=$_hsaid n=0 name quoted_f at k c opener cell rest blank
    local _hparts _hempty_f _hfirst
    local -a col_key=() col_quoted=() col_none=() col_path=() col_n=()
    (( ++_hi_col ))
    while true; do
        _hwucon_skip_blank
        _hwucon_step_foreign && continue
        if (( _hi_line >= _hl_n )); then
            _hwucon_faults_cut "$fault_n"
            _hwucon_position; _hwucon_fault SYNTAX "$REPLY" "unterminated columns of '$key': ']' missing"
            return 1
        fi
        if [[ ${_ht:_hi_col:1} == "]" ]]; then (( ++_hi_col )); break; fi
        _hwucon_position; at=$REPLY
        quoted_f=0
        [[ ${_ht:_hi_col:1} == '"' ]] && quoted_f=1
        if ! _hwucon_key; then
            col_key[n]="" col_quoted[n]=0 col_none[n]=1 col_path[n]="" col_n[n]=0
            (( ++n ))
            _hwucon_skip_entry ']'
            continue
        fi
        name=$REPLY
        _hwucon_after_cell "a column" 0
        _hwucon_path_code "$name" "$quoted_f"
        col_key[n]=$name col_quoted[n]=$quoted_f col_none[n]=0 col_path[n]=$REPLY col_n[n]=$_hparts
        if _hwucon_column_refused "$n"; then
            _hwucon_fault SYNTAX "$at" "$REPLY"
            col_none[n]=1
        fi
        (( ++n ))
    done
    _hwucon_blanks
    k=$_hi_col
    c=${_ht:k:1}
    if [[ $c == : ]]; then
        rest=${_ht:k+1}; blank=${rest%%[!$' \t']*}; k=$(( k + 1 + ${#blank} ))
    elif [[ $c == "[" ]]; then
        k=${#_ht}
    fi
    opener=${_ht:k:1}
    if [[ $opener != "{" && $opener != "[" ]]; then
        _hwucon_faults_cut "$fault_n"
        _hwucon_position
        _hwucon_fault SYNTAX "$REPLY" "behind the columns of '$key' stand its rows, '{' or ': ['; a list is written '$key: [ ... ]'"
        return 1
    fi
    if (( n == 0 )); then _hwucon_position; _hwucon_fault SYNTAX "$REPLY" "a table has a column"; fi
    local rows=$(( ++_hrows_count ))
    _hrows_first[rows]=$_hcell_count _hrows_n[rows]=$n _hrows_fault[rows]=$(( _hsaid > said )) _hrows_list[rows]=0
    [[ $opener == "[" ]] && _hrows_list[rows]=1
    for (( k = 0; k < n; ++k )); do
        cell=$(( ++_hcell_count ))
        _hcell_key[cell]=${col_key[k]} _hcell_quoted[cell]=${col_quoted[k]} _hcell_none[cell]=${col_none[k]}
    done
    REPLY=$rows
    return 0
}

_hwucon_push_row() {
    #  RETURN: 0; on top a frame of the cells up to ']' -- the cursor stands behind
    #          the '[' -- as the members of the node '$2' that the columns of the
    #          table '$1' name, inside the scope '$3', at the path '$4'. A CELL IS
    #          READ AS AN ENTRY, its column as the key: only so does a variant reach
    #          it (README H-86). '$5': the section the row is read in, 0 for none.
    local at
    _hwucon_position; at=${REPLY%:*}:$(( ${REPLY##*:} - 1 ))
    _hwucon_scope "$3" object "$2"
    _hwucon_push row "$2" "$REPLY" "$4"
    _hwucon_new_level
    _hf_level[_hfi]=$REPLY _hf_rows[_hfi]=$1 _hf_kp[_hfi]=$at
    _hf_owner[_hfi]=$2 _hf_owner_path[_hfi]=$4 _hf_section[_hfi]=$5
    if (( $5 )); then _hf_owner[_hfi]="" _hf_owner_path[_hfi]=${_hse_owner[$5]}; fi
    _hf_fault_f[_hfi]=${_hrows_fault[$1]} _hf_line[_hfi]=$_hi_line _hf_cell_n[_hfi]=0 _hf_silent_f[_hfi]=0
}

_hwucon_row_ended() {
    #  RETURN: 0; the row of frame '$1' has ended: the cells it lacks are a fault,
    #          where its count is held against it.
    local i=$1 rows=${_hf_rows[$1]} k lacking=""
    local n=${_hrows_n[rows]}
    if (( _hf_cell_n[i] < n && ! _hf_fault_f[i] )); then
        for (( k = _hf_cell_n[i] + 1; k <= n; ++k )); do
            lacking+="${lacking:+, }'${_hcell_key[_hrows_first[rows] + k]}'"
        done
        _hwucon_fault SYNTAX "${_hf_kp[i]}" "the row lacks $lacking; a cell that holds nothing is written 'null'"
    fi
    _hwucon_end "${_hf_node[i]}"
}

_hwucon_row_step() {
    #  RETURN: 0; the row of frame '$1' has read on: a cell waits on top, or the row
    #          has ended.
    local i=$1 rows=${_hf_rows[$1]} section=${_hf_section[$1]} cell lost_f=0 after_f=0 into
    local n=${_hrows_n[rows]}
    if [[ ${_hf_phase[i]} == read ]]; then
        if (( _hf_silent_f[i] )); then
            #  What stands in no column is read into nothing, without a word.
            _hwucon_faults_cut "${_hf_fault_keep[i]}"; _hsaid=${_hf_said_keep[i]}
        elif (( section )); then
            _hwucon_section_entry_end "$i"
        fi
        after_f=1
    else
        _hwucon_skip_blank
        _hwucon_step_foreign && return 0
        if [[ ${_ht:_hi_col:1} == "]" ]]; then (( ++_hi_col )); _hwucon_row_ended "$i"; return 0; fi
        if (( _hi_line > _hf_line[i] )); then
            _hwucon_row_begins $(( _hf_fault_f[i] || _hf_cell_n[i] >= n )) && lost_f=1
        fi
        if (( _hi_line >= _hl_n || lost_f )) || [[ ${_ht:_hi_col:1} == "}" ]]; then
            #  THE NEXT ROW, or what holds the table, begins: the ']' is missing --
            #  said once, and never where a fault ate it.
            (( lost_f && _hf_fault_f[i] && ! _hrows_fault[rows] )) \
                || _hwucon_fault SYNTAX "${_hf_kp[i]}" "unterminated row: ']' missing"
            (( lost_f )) && _hi_col=0
            _hf_fault_f[i]=1
            _hwucon_row_ended "$i"; return 0
        fi
        _hf_said[i]=$_hsaid _hf_after_line[i]=$_hi_line _hf_after_col[i]=$_hi_col _hf_line[i]=$_hi_line _hf_col[i]=$_hi_col
        cell=0
        if (( _hf_cell_n[i] < n )); then
            cell=$(( _hrows_first[rows] + _hf_cell_n[i] + 1 ))
            (( _hcell_none[cell] )) && cell=0
        fi
        _hf_cell[i]=$cell _hf_silent_f[i]=0
        if [[ ${_ht:_hi_col:1} == "@" ]]; then
            _hwucon_refused_section "$rows"
            after_f=1
        elif (( ! cell )); then
            if (( _hf_cell_n[i] >= n && ! _hf_fault_f[i] )); then
                _hwucon_position
                _hwucon_fault SYNTAX "$REPLY" "the row has more cells than the table columns ($n)"
            fi
            _hf_silent_f[i]=1 _hf_fault_keep[i]=${#_hfm[@]} _hf_said_keep[i]=$_hsaid _hf_phase[i]=read
            _hwucon_value 1 "${_hf_scope[i]}" 0
            return 0
        else
            into=${_hf_node[i]}
            if (( section )); then into=${_hse_body[section]}; _hwucon_section_entry_begin "$i" "" "$cell" 0; fi
            _hf_phase[i]=read
            _hwucon_push_entry "$into" "${_hf_scope[i]}" "${_hf_path[i]}" "${_hf_owner[i]}" "${_hf_owner_path[i]}" \
                              "$section" "${_hf_level[i]}"
            _hf_cell[_hfi]=$cell
            return 0
        fi
    fi
    if (( after_f )); then
        _hf_phase[i]=begin
        (( ++_hf_cell_n[i] ))
        if (( _hi_line == _hf_after_line[i] && _hi_col == _hf_after_col[i] )); then
            (( ++_hi_col ))
        elif (( _hsaid == _hf_said[i] && _hi_line < _hl_n )); then
            _hwucon_after_cell "a cell" 1
        fi
        (( _hsaid > _hf_said[i] )) && _hf_fault_f[i]=1
    fi
    return 0
}

_hwucon_rows_step() {
    #  RETURN: 0; the rows of a table that stand in a list, frame '$1', have read
    #          on: a row waits on top, or the list has ended.
    local i=$1 list=${_hf_node[$1]} c found col path
    if [[ ${_hf_phase[i]} == read ]]; then
        _hc[list]+="${_hc[list]:+ }$_hdone"
        _hf_phase[i]=begin
        if (( _hi_line < _hl_n )) && ! (( _hi_col == 0 && _hi_line > _hf_line[i] )) \
           && _hwucon_rest_free "]" && [[ $REPLY != "}" ]]; then
            local _hforeign_n
            found=$REPLY col=$_hi_col
            _hwucon_blanks
            if _hwucon_foreign_at "$_ht" "$_hi_col"; then
                _hi_col=$col
            else
                _hi_col=$col
                _hwucon_separator_fault "a row" "$found"
                _hwucon_blanks
                _hwucon_skip_unquoted
            fi
        fi
    fi
    _hwucon_skip_blank
    _hwucon_step_foreign && return 0
    if (( _hi_line >= _hl_n )); then
        _hwucon_position; _hwucon_fault SYNTAX "$REPLY" "unterminated table: ']' missing"
        _hwucon_end "$list"; return 0
    fi
    c=${_ht:_hi_col:1}
    case $c in
        "}") _hwucon_position; _hwucon_fault SYNTAX "$REPLY" "unterminated table: ']' missing before '}'"
             _hwucon_end "$list" ;;
        "]") (( ++_hi_col )); _hwucon_end "$list" ;;
        "@") _hwucon_refused_section "${_hf_rows[i]}" ;;
        "[") (( ++_hi_col ))
             _hf_line[i]=$_hi_line _hf_phase[i]=read
             local -a items=(${_hc[list]})
             _hwucon_child "${_hf_path[i]}" "i${#items[@]}"; path=$REPLY
             _hwucon_position; _hwucon_node object "" "$REPLY"
             _hwucon_push_row "${_hf_rows[i]}" "$REPLY" "${_hf_scope[i]}" "$path" 0 ;;
        *)   _hwucon_position; _hwucon_fault SYNTAX "$REPLY" "a row of a table is written '[ ... ]', a cell per column"
             _hwucon_skip_block ']' ;;
    esac
    return 0
}

_hwucon_general_value() {
    #  RETURN: 0, REPLY = the node of the value that '{name}' names in the section's
    #             entry for 'name', '$2', of the frame '$1' (ruled 2026-12-21): what
    #             the object states generally ABOVE the section (H-23) -- or, where
    #             the entry is read in the general key's place, the value standing
    #             there; empty, none.
    if (( _hself_f )) && [[ $_hself_key == "$2" ]]; then REPLY=$_hself_node; return 0; fi
    local stated=${_hf_owner[$1]} s=${_hf_scope[$1]}
    if [[ -z $stated ]]; then
        #  An object in a section: its general object is the value the enclosing
        #  entry names, the innermost in scope.
        while (( s )) && [[ ${_hs_kind[s]} != general ]]; do s=${_hs_outer[s]}; done
        stated=${_hs_object[s]}
        [[ -n $stated && ${_hk[${stated:-0}]} == object ]] || { REPLY=""; return 0; }
    fi
    _hwucon_get "$stated" "$2" || REPLY=""
    return 0
}

_hwucon_overridden() {
    #  RETURN: 0; the general statement of the entry of frame '$1' is read into
    #          nothing, and, where it states its key the first time, THE ENTRY OF
    #          THE DEEPEST SECTION THAT APPLIES IS READ HERE, with the scope of this
    #          place: every relation below sees the variant's value (README H-73).
    #          Its faults were said where the section stands; here it is read
    #          without a word, '{name}' standing for the general value.
    local i=$1 member=${_hf_member[$1]} held=${_hf_into[$1]} k rest=${_hf_key[$1]} part word section
    (( --_hdiscard ))
    if [[ -n ${_happlied[member]+x} ]]; then _hwucon_end ""; return 0; fi
    _happlied[member]=1
    #  THE GENERAL VALUE: the statement just read into nothing holds it, perhaps
    #  down a path.
    for (( k = 0; k < _hf_name_n[i]; ++k )); do
        if (( _hf_quoted_f[i] )); then part=$rest; else part=${rest%%.*}; rest=${rest#*.}; fi
        if [[ -n $held && ${_hk[${held:-0}]} == object ]] && _hwucon_get "$held" "$part"; then held=$REPLY; else held=""; fi
    done
    _hf_after_line[i]=$_hi_line _hf_after_col[i]=$_hi_col _hf_around[i]=$_haround _hf_phase[i]=picked
    _hwucon_goto "${_hpick_line[member]}" "${_hpick_col[member]}"
    _haround=0
    for word in ${_hpick_around[member]}; do _hwucon_new_around "${word%=*}" "${word#*=}"; done
    _hself_f=1 _hself_key=${_hf_name[i]} _hself_node=$held
    (( ++_hmute ))
    _hwucon_section "${_hf_path[i]}" "${_hf_node[i]}" "${_hpick_body[member]}" "${_hpick_depth[member]}" "$_haround" 0; section=$REPLY
    _hwucon_new_level
    _hwucon_push_entry "${_hf_node[i]}" "${_hf_scope[i]}" "${_hpick_body[member]}" "${_hf_node[i]}" "${_hf_path[i]}" "$section" "$REPLY"
    _hf_cell[_hfi]=${_hpick_cell[member]:-0}
}

# ------------------------------------- the variant sections and the declaration
_hwucon_section_word() {
    #  RETURN: 0, REPLY = the variant named at the cursor, which stands behind its
    #             '@', empty where none is; it is stepped over, and the blanks
    #             behind it.
    _hwucon_variant_path "${_ht:_hi_col}"
    (( _hi_col += ${#REPLY} ))
    _hwucon_blanks
}

_hwucon_section_wrong() {
    #  RETURN: 0, REPLY = what is wrong with a section for the variant '$1' at the
    #             level '$2' of this place; 1, nothing.
    local word=$1 level=$2 v out="" a
    local namespace=${word%.*}
    if [[ -z $word ]]; then REPLY="'@' alone names no variant: a section is '@<NAMESPACE>.<VARIANT> { ... }'"; return 0; fi
    if [[ $namespace == "$word" ]]; then
        for v in "${_hdeclared[@]}"; do [[ $v == *".$word" ]] && out+="${out:+ or }'@$v'"; done
        REPLY="'@$word' names no variant: a section names a variant with its namespace, ${out:-"'@<NAMESPACE>.$word'"}"
        return 0
    fi
    if [[ -z ${_hdeclares[$word]+x} ]]; then
        for v in "${_hdeclared[@]}"; do [[ $v == *.* && ${v%.*} == "$namespace" ]] && out+="${out:+, }@$v"; done
        if [[ -n $out ]]; then REPLY="'@$word' is not declared; '$namespace' has $out"
        else                   REPLY="'@$word' is not declared: 'variants [ ... ]' above declares no namespace '$namespace'"
        fi
        return 0
    fi
    local first=${_hl_first[level]}
    if [[ -n $first && ${first%.*} != "$namespace" ]]; then
        REPLY="'@$word' stands beside '@$first': the sections of one level select within one namespace"; return 0
    fi
    [[ -n ${_hl_line[$level|$word]+x} ]] && { REPLY="'@$word' stands twice at this level"; return 0; }
    for (( a = _haround; a; a = _ha_outer[a] )); do
        [[ ${_ha_word[a]%%.*} == "${word%%.*}" ]] || continue
        [[ $word == "${_ha_word[a]}."* ]] && return 1
        REPLY="'@$word' inside '@${_ha_word[a]}' can never apply"; return 0
    done
    return 1
}

_hwucon_relation_wrong() {
    #  RETURN: 0, REPLY = what is wrong with the relation of a section for '$1' at
    #             the level '$2' to '$3'; 1, nothing.
    if   [[ -z $3 ]];                      then REPLY="'@$1 :' relates to a section: '@$1 : @<NAMESPACE>.<VARIANT> { ... }'"
    elif [[ ${3%.*} != "${1%.*}" ]]; then REPLY="'@$3' lies in another namespace than '@$1': a variant relates to one of its own namespace"
    elif [[ -z ${_hl_line[$2|$3]+x} ]];    then REPLY="'@$1 : @$3': no section '@$3' stands above at this level; a variant relates to one stated before it"
    else return 1
    fi
}

_hwucon_section_begin() {
    #  RETURN: 0; the head of the variant section '@NAMESPACE.NAME { ... }' at the
    #          cursor is read: the frame '$1' has ended (fault recorded), or waits to
    #          read its bodies. It applies where its variant is read for and every
    #          section around it applies; every section is read for its faults in
    #          every reading (README H-70 .. H-74).
    local i=$1 level=${_hf_level[$1]} word base="" base_f=0 base_at applies=0 name
    _hwucon_position; _hf_at[i]=$REPLY
    local foreign_f=0
    (( ++_hi_col ))
    _hwucon_step_foreign && foreign_f=1
    _hwucon_section_word; word=$REPLY
    _hwucon_step_foreign && foreign_f=1
    #  A VARIANT RELATION (ruled 2026-12-21): '@OS.MACOS : @OS.BSD { ... }' -- here
    #  MACOS reads as BSD does, and as its own entries say.
    if [[ ${_ht:_hi_col:1} == : ]]; then
        (( ++_hi_col )); _hwucon_blanks
        base_f=1
        _hwucon_step_foreign && foreign_f=1
        _hwucon_position; base_at=$REPLY
        [[ ${_ht:_hi_col:1} == '@' ]] && { (( ++_hi_col )); _hwucon_section_word; base=$REPLY; }
        _hwucon_step_foreign && foreign_f=1
    fi
    if [[ ${_ht:_hi_col:1} != "{" ]]; then
        _hwucon_position
        (( foreign_f )) || _hwucon_fault SYNTAX "$REPLY" "a variant section is written '@${word:-<NAMESPACE>.<VARIANT>} { ... }'"
        _hwucon_skip_entry '}'
        _hwucon_end ""; return 0
    fi
    (( ++_hi_col ))
    _hf_after_line[i]=$_hi_line _hf_after_col[i]=$_hi_col
    _hwucon_child "${_hf_path[i]}" "@$word"; _hf_member[i]=$REPLY
    if _hwucon_section_wrong "$word" "$level"; then _hwucon_fault SYNTAX "${_hf_at[i]}" "$REPLY"; base=""
    else
        (( base_f )) && _hwucon_relation_wrong "$word" "$level" "$base" && { _hwucon_fault SYNTAX "$base_at" "$REPLY"; base=""; }
        [[ -z ${_hl_first[level]} ]] && _hl_first[level]=$word
        _hl_line[$level|$word]=$_hi_line _hl_col[$level|$word]=$_hi_col
        _hl_path[$level|$word]=${_hf_member[i]} _hl_base[$level|$word]=$base
        _hseen[$word]=1
        if (( ! _hdiscard && _ha_applies[_haround] )); then
            for name in "${_hvname[@]}"; do [[ $name == "$word" ]] && applies=1; done
        fi
        (( applies )) && _htriggered[$word]=1
    fi
    _hwucon_new_around "$word" "$applies"
    #  THE SECTIONS IT RELATES TO apply here as well, beneath it, in the reading
    #  that picks.
    (( applies && ! _happly_f )) || base=""
    _hf_base[i]=$base _hf_phase[i]=base
}

_hwucon_section_step() {
    #  RETURN: 0; the section of frame '$1' has gone on: a body waits on top -- of
    #          one it relates to, read again in silence, picking, each a step
    #          shallower than the one that names it; then its own -- or it has ended.
    local i=$1 body into base=${_hf_base[$1]-} level=${_hf_level[$1]} a=$_haround
    case ${_hf_phase[i]} in
        begin) _hwucon_section_begin "$i"; return 0 ;;
        body)  _haround=${_ha_outer[a]}; _hwucon_end ""; return 0 ;;
    esac
    (( _hf_base_k[i] )) && (( --_hmute ))
    _hwucon_node object "" "${_hf_at[i]}"; body=$REPLY
    if [[ -n $base ]]; then
        _hf_base[i]=${_hl_base[$level|$base]}
        (( ++_hf_base_k[i] ))
        _hwucon_node object "" "${_hf_at[i]}"; into=$REPLY
        _hwucon_section "${_hf_owner_path[i]}" "$into" "${_hl_path[$level|$base]}" \
                       $(( _ha_depth[a] * 1000 - _hf_base_k[i] )) "$a" 1
        _hwucon_goto "${_hl_line[$level|$base]}" "${_hl_col[$level|$base]}"
        (( ++_hmute ))
        _hwucon_push_section_body "$body" "${_hf_scope[i]}" "${_hl_path[$level|$base]}" "${_hf_owner[i]}" "$REPLY"
        return 0
    fi
    _hwucon_goto "${_hf_after_line[i]}" "${_hf_after_col[i]}"
    _hf_phase[i]=body
    _hwucon_section "${_hf_owner_path[i]}" "$body" "${_hf_member[i]}" $(( _ha_depth[a] * 1000 )) "$a" \
                   $(( _ha_applies[a] && ! _happly_f ))
    _hwucon_push_section_body "$body" "${_hf_scope[i]}" "${_hf_member[i]}" "${_hf_owner[i]}" "$REPLY"
}

_hwucon_declaration() {
    #  RETURN: 0; 'variants [ ... ]' is read at the cursor (behind the key at '$1')
    #          -- a tree of names, '@' before each namespace -- into the declared
    #          variants where it is the text's one declaration at its outermost level
    #          ('$2' 1); read for its faults alone, else (README H-70).
    local keep_f=0 c at word at_f behind
    [[ ${_ht:_hi_col:1} == : ]] && { (( ++_hi_col )); _hwucon_blanks; _hwucon_step_foreign; }
    if [[ ${_ht:_hi_col:1} != "[" ]]; then
        _hwucon_fault SYNTAX "$1" "'variants' declares the variants of a text: 'variants [ @OS [ WINDOWS, LINUX ] ]'"
        _hwucon_skip_entry '}'; return 0
    fi
    if   (( ! $2 ));         then _hwucon_fault SYNTAX "$1" "'variants' is declared at the outermost level of a text"
    elif (( _hdeclared_f )); then _hwucon_fault SYNTAX "$1" "'variants' is declared once in a text"
    else keep_f=1 _hdeclared_f=1
    fi
    (( ++_hi_col ))
    #  THE LISTS OPEN: what the innermost declares members of -- a path, '' the
    #  outermost; '-', the name was refused, and so is what its '[' holds.
    local -a open=("")
    local last_f=0 last=- bare="" bare_at=""            # the name just read; a namespace whose '[' has not come yet
    while true; do
        _hwucon_skip_blank
        _hwucon_step_foreign && continue
        c=${_ht:_hi_col:1}
        _hwucon_position; at=$REPLY
        [[ -n $bare && -n $c && $c != "[" ]] && _hwucon_fault SYNTAX "$bare_at" "'@$bare' declares no variant: '@$bare [ <NAME>, ... ]'"
        bare=""
        case $c in
            "")  _hwucon_fault SYNTAX "$at" "unterminated declaration: ']' missing"; return 0 ;;
            "]") (( ++_hi_col ))
                 unset 'open[-1]'
                 (( ${#open[@]} )) || return 0
                 last_f=0; continue ;;
            "[") (( ++_hi_col ))
                 (( last_f )) || { _hwucon_fault SYNTAX "$at" "'[' follows a name: '<NAME> [ ... ]'"; last=-; }
                 open+=("$last") last_f=0; continue ;;
        esac
        at_f=0; [[ $c == '@' ]] && { at_f=1; (( ++_hi_col )); _hwucon_step_foreign; }
        word=${_ht:_hi_col}; word=${word%%[!A-Za-z0-9_]*}
        if [[ -z $word ]]; then
            _hwucon_char_at "$_ht" "$_hi_col"; c=$REPLY
            (( _hi_col += ${#c} ))
            [[ $c == [[:space:]] ]] && c=""
            _hwucon_what_it_is "$c"
            _hwucon_fault SYNTAX "$at" "$REPLY cannot stand in 'variants [ ... ]'"
            last_f=0; continue
        fi
        (( _hi_col += ${#word} ))
        _hwucon_declared_name "${open[-1]}" "$word" "$at_f" "$keep_f" "$at"; last=$REPLY last_f=1
        [[ $last != - && ${#open[@]} == 1 ]] && bare=$word bare_at=$at
        behind=$_hi_col
        _hwucon_blanks
        c=${_ht:_hi_col:1}
        local _hforeign_n
        if [[ -z $c || $c == [],[#] || ${_ht:_hi_col:2} == '//' ]] || _hwucon_foreign_at "$_ht" "$_hi_col"; then
            _hi_col=$behind; continue
        fi
        _hwucon_char_at "$_ht" "$_hi_col"; _hwucon_what_it_is "$REPLY"
        _hwucon_fault SYNTAX "$at" "after a name stands ',', '[', ']' or the line's end, not $REPLY"
        _hwucon_skip_unquoted
    done
}

_hwucon_declared_name() {
    #  RETURN: 0, REPLY = the path that '$2' declares as a member of '$1' -- '$3' 1:
    #             an '@' stands before it, '$4' 1: it is declared, not only checked,
    #             '$5' its position --, or '-', it is written wrongly (fault
    #             recorded) or stands in a list already refused.
    local path=$1${1:+.}$2
    REPLY=-
    [[ $1 == - ]] && return 0
    if [[ $2 == *[a-z]* ]];      then _hwucon_fault SYNTAX "$5" "'$2': a variant is written in capitals, digits and '_'"; REPLY=-; return 0; fi
    if [[ -z $1 && $3 == 0 ]];   then _hwucon_fault SYNTAX "$5" "'$2': a namespace is written '@$2'"; REPLY=-; return 0; fi
    if [[ -n $1 && $3 == 1 ]];   then _hwucon_fault SYNTAX "$5" "'@$2': a member is written without '@'"; REPLY=-; return 0; fi
    if (( $4 )); then
        if [[ -n ${_hown[$path]+x} ]]; then _hwucon_fault SYNTAX "$5" "'@$path' is declared twice"
        else _hown[$path]=1; _hwucon_declare "$path"
        fi
    fi
    REPLY=$path
}

_hwucon_key() {
    #  RETURN: 0, REPLY = the key at the cursor;
    #          1, no key stands here (fault recorded).
    if [[ ${_ht:_hi_col:1} == '"' ]]; then
        local begin
        _hwucon_position; begin=$REPLY
        if [[ ${_ht:_hi_col:3} == "$_HWUCON_TRIPLE" ]]; then
            _hwucon_fault SYNTAX "$begin" "a text of several lines is no key: a key stands in one pair of double quotes"
            return 1
        fi
        _hwucon_quoted || return 1
        if [[ -z $REPLY ]]; then _hwucon_fault SYNTAX "$begin" "a key is not empty"; return 1; fi
        return 0
    fi
    _hwucon_bare_key "$_ht" "$_hi_col"
    local text=$REPLY
    if [[ -z $text || $text == '$' ]] || _hwucon_all_in "$text" "$_HWUCON_OPERATOR_SET"; then
        if [[ -z $text ]]; then
            text=${_ht:_hi_col:1}
            [[ $text == [[:space:]] ]] && text=""
        fi
        _hwucon_what_it_is "$text"; local what=$REPLY
        _hwucon_position
        _hwucon_fault SYNTAX "$REPLY" "expected a key, found $what"
        return 1
    fi
    REPLY=$text
    (( _hi_col += ${#REPLY} ))
}

_hwucon_value_begin() {
    #  RETURN: 0, REPLY = the node of the value at the cursor -- a scalar;
    #          1, nothing usable stands here (fault recorded);
    #          2, a '{' opens an object; 3, a '[' a list, 4, a '~[' a list
    #             relation, which begins at '_hv_position' -- each stepped
    #             over: the caller pushes its frame. '$2' is its scope.
    #  '$1' 1 says an empty value is a fault rather than null: inside a
    #  list there is no key it could belong to.
    local position _hvscope=$2
    _hwucon_skip_space
    _hwucon_position; position=$REPLY
    case ${_ht:_hi_col:1} in
        "{") (( ++_hi_col )); return 2 ;;
        "[") (( ++_hi_col )); _hv_position=$position; return 3 ;;
        "~") if [[ ${_ht:_hi_col+1:1} == "[" ]]; then (( _hi_col += 2 )); _hv_position=$position; return 4; fi
             _hwucon_bare "$position" "$1" ;;
        '"')
            if [[ ${_ht:_hi_col:3} == "$_HWUCON_TRIPLE" ]]; then _hwucon_triple_quoted || return 1
            else                                              _hwucon_quoted       || return 1
            fi
            _hwucon_node str "$REPLY" "$position" ;;
        '!')
            if [[ ${_ht:_hi_col+1:1} == '{' ]]; then _hwucon_derived "$position"; return; fi
            if [[ ${_ht:_hi_col+1:1} == '"' ]]; then _hwucon_refused_quoted_expression "$position"; return; fi
            _hwucon_bare "$position" "$1" ;;
        '$')
            if [[ ${_ht:_hi_col+1:1} == '"' ]]; then _hwucon_template "$position"; return; fi
            if [[ ${_ht:_hi_col+1:1} == "{" ]]; then
                _hwucon_fault REFUSED "$position" "substitutions '\${...}' do not exist here: a specification refers to nothing outside its file"
                _hwucon_skip_entry '}]'
                return 1
            fi
            _hwucon_bare "$position" "$1" ;;
        *)   _hwucon_bare "$position" "$1" ;;
    esac
}

_hwucon_triple_quoted() {
    #  RETURN: 0, REPLY = the text between three double quotes and the next
    #             three, over as many lines as it takes, AS WRITTEN, laid
    #             out by 'hwucon_cleandoc';
    #          1, no closing three quotes stand before the text's end
    #             (fault recorded at the opening).
    local begin rest pieces=""
    _hwucon_position; begin=$REPLY
    (( _hi_col += 3 ))
    while (( _hi_line < _hl_n )); do
        rest=${_ht:_hi_col}
        if [[ $rest == *"$_HWUCON_TRIPLE"* ]]; then
            rest=${rest%%"$_HWUCON_TRIPLE"*}
            (( _hi_col += ${#rest} + 3 ))
            hwucon_cleandoc "$pieces$rest"
            return 0
        fi
        pieces+=$rest$'\n'
        _hwucon_skip_line
    done
    _hwucon_fault SYNTAX "$begin" "unterminated triple-quoted string: closing '\"\"\"' missing"
    return 1
}

_hwucon_quoted() {
    #  RETURN: 0, REPLY = the string's content at the cursor, escapes
    #             resolved -- with '$1' 1 (a template) what stands between
    #             '{' and its '}' AS WRITTEN: there a double quote opens a key
    #             and ends no string (intend/61, ruled 2026-12-19);
    #          1, the string is unterminated at its line's end (fault
    #             recorded).
    local begin i=$(( _hi_col + 1 )) out="" c escaped faulty_f=0 reference_f=${1:-0}
    if [[ ${_ht:i} =~ $_HWUCON_QUOTED_PLAIN_RE ]] && { (( ! reference_f )) || [[ ${BASH_REMATCH[1]} != *"{"* ]]; }; then
        _hi_col=$(( i + ${#BASH_REMATCH[0]} ))
        REPLY=${BASH_REMATCH[1]}
        return 0
    fi
    _hwucon_position; begin=$REPLY
    while true; do
        if (( i >= ${#_ht} )); then
            _hwucon_fault SYNTAX "$begin" "unterminated string"
            _hi_col=$i
            return 1
        fi
        c=${_ht:i:1}
        case $c in
            '"')  _hi_col=$(( i + 1 )); REPLY=$out; return $faulty_f ;;
            \\)   escaped=${_ht:i+1:1}
                  case $escaped in
                      n)        out+=$'\n' ;;
                      t)        out+=$'\t' ;;
                      '"'|\\)   out+=$escaped ;;
                      "")       ;;                          # at the line's end: unterminated
                      *)        #  NO ESCAPE: '\q', '\u00e9', 'C:\data' (intend/61 #1).
                                _hwucon_char_at "$_ht" $(( i + 1 )); escaped=$REPLY
                                _hwucon_place_at "$_hi_line" "$i"
                                _hwucon_fault SYNTAX "$REPLY" "'\\$escaped' is no escape; a backslash is written '\\\\'"
                                faulty_f=1
                                (( i += ${#escaped} - 1 )) ;;
                  esac
                  (( i += 2 )) ;;
            "{")  if (( ! reference_f )); then out+=$c; (( ++i ))
                  elif [[ ${_ht:i+1:1} == "{" ]]; then out+="{{"; (( i += 2 ))
                  elif _hwucon_reference_end "$_ht" "$i"; then
                      out+=${_ht:i:REPLY+1-i}; i=$(( REPLY + 1 ))
                  else
                      _hwucon_place_at "$_hi_line" "$i"
                      _hwucon_fault SYNTAX "$REPLY" "'{' opens no name: '}' missing; a brace is written '{{'"
                      _hi_col=${#_ht}
                      return 1
                  fi ;;
            *)    out+=$c; (( ++i )) ;;
        esac
    done
}

# ------------------------------------------ '$"..."' and '!{ ... }' (intend/61)
_hwucon_lookup() {
    #  RETURN: 0, REPLY = the node of the key the name in '_hname_path'
    #             stands for, stated ABOVE this place, looked up from the
    #             scope '$1' outwards -- THE FIRST NAME decides where the
    #             path begins;
    #          1, none stands above.
    local s j node
    for (( s = $1; s; s = _hs_outer[s] )); do
        if [[ ${_hs_kind[s]} == general ]]; then
            #  In a section's entry '{key}' of its own key: the GENERAL value.
            [[ ${#_hname_path[@]} == 1 && ${_hname_path[0]} == "${_hs_key[s]}" ]] || continue
            REPLY=${_hs_object[s]}
            [[ -n $REPLY ]]; return
        fi
        _hwucon_member "${_hs_object[s]}" "${_hname_path[0]}" || continue
        for (( j = 1; j < ${#_hname_path[@]}; ++j )); do
            node=$REPLY
            [[ ${_hk[node]} == object ]] || return 1
            _hwucon_member "$node" "${_hname_path[j]}" || return 1
        done
        return 0
    done
    return 1
}

_hwucon_no_key() {
    #  RETURN: 0, REPLY = the fault for the name '$1' that no key in the scope '$2'
    #             answers, naming the symbol tables handed in where the parse has
    #             any.
    local s=$2
    while (( s )) && [[ ${_hs_kind[s]} != handed ]]; do s=${_hs_outer[s]}; done
    REPLY="'{$1}': no key '$_hname_key' stands above, in this file"
    (( s )) && REPLY+=", nor in the symbol tables handed in"
    return 0
}

_hwucon_kind_text() {
    #  RETURN: 0, REPLY = what the node '$1' holds, as a fault names it.
    case ${_hk[$1]} in
        object)   REPLY="an object" ;;   list)  REPLY="a list" ;;
        NoneType) REPLY="nothing" ;;     bool)  REPLY="a boolean" ;;
        int)      REPLY="an integer" ;;  float) REPLY="a float" ;;
        *)        REPLY="a string" ;;
    esac
}

#  WHERE INDEX i OF A TEMPLATE'S OR AN EXPRESSION'S TEXT STANDS: '_hpl_raw'
#  1: at byte '_hpl_col' + i of line '_hpl_line'; 0: at '_hpl_begin'.
_hwucon_place() {
    #  RETURN: 0, REPLY = the position of index '$1' of the text read; an
    #          expression over several lines ('_hpl_raw' 2) is placed by its
    #          pieces, one per line.
    if (( _hpl_raw == 2 )); then
        local q=0 r
        for (( r = 0; r < ${#_hpp_at[@]}; ++r )); do (( _hpp_at[r] <= $1 )) && q=$r; done
        _hwucon_place_at "${_hpp_line[q]}" $(( _hpp_col[q] + $1 - _hpp_at[q] ))
    elif (( _hpl_raw )); then _hwucon_place_at "$_hpl_line" $(( _hpl_col + $1 ))
    else                    REPLY=$_hpl_begin
    fi
}

_hwucon_name_at() {
    #  RETURN: 0, REPLY = the name between '{' at index '$2' of the text '$1'
    #             and its '}', as written; '_hname_path' the keys it names,
    #             '_hname_key' them joined by dots; '_hnext' the index behind
    #             the '}';
    #          1, none stands there (fault recorded) -- '_hnext' the text's
    #             end where it never closes. A NAME IS A KEY, WRITTEN AS A
    #             KEY IS WRITTEN (intend/61, ruled 2026-12-19).
    local shown
    if ! _hwucon_reference_end "$1" "$2"; then
        _hwucon_place "$2"
        _hwucon_fault SYNTAX "$REPLY" "'{' opens no name: '}' missing; a brace is written '{{'"
        _hnext=${#1}; return 1
    fi
    shown=${1:$2+1:REPLY-$2-1}
    _hnext=$(( REPLY + 1 ))
    _hname_path=()
    if _hwucon_foreign_index "$1" $(( $2 + 1 )) $(( _hnext - 1 )); then
        local _hforeign_n foreign_at=$REPLY text
        _hwucon_foreign_at "$1" "$foreign_at"; text="$REPLY $_HWUCON_FOREIGN_TEXT"
        _hwucon_place "$foreign_at"; _hwucon_fault SYNTAX "$REPLY" "$text"
        return 1
    fi
    if (( ${#shown} >= 2 )) && [[ $shown == '"'*'"' ]]; then
        local inner=${shown:1:${#shown}-2} key="" k=0 e
        while (( k < ${#inner} )); do
            e=${inner:k:1}
            if [[ $e == '"' ]]; then key=""; break; fi
            if [[ $e != \\ ]]; then key+=$e; (( ++k )); continue; fi
            case ${inner:k+1:1} in
                n) key+=$'\n' ;; t) key+=$'\t' ;; '"'|\\) key+=${inner:k+1:1} ;;
                *) key=""; break ;;
            esac
            (( k += 2 ))
        done
        (( k >= ${#inner} )) && [[ -n $key ]] && _hname_path=("$key")
    elif [[ -n $shown && $shown != [$' \t']* ]] && _hwucon_bare_key "$shown" 0 && [[ $REPLY == "$shown" ]] \
         && ! _hwucon_all_in "$shown" "$_HWUCON_OPERATOR_SET" \
         && [[ $shown != .* && $shown != *. && $shown != *..* ]]; then
        local part_rest=$shown
        while true; do
            _hname_path+=("${part_rest%%.*}")
            [[ $part_rest == *.* ]] || break
            part_rest=${part_rest#*.}
        done
    fi
    if (( ! ${#_hname_path[@]} )); then
        _hwucon_place "$2"
        _hwucon_fault SYNTAX "$REPLY" "'{$shown}' names no key: between the braces stands a key and nothing else"
        return 1
    fi
    local IFS=.
    _hname_key="${_hname_path[*]}"
    REPLY=$shown
}

_hwucon_template() {
    #  RETURN: 0, REPLY = the str node of '$"..."' or '$"""..."""' at the
    #             position '$1', every '{name}' replaced by the STRING the
    #             key 'name' holds above; '{{' and '}}' are one brace;
    #          1, faulty (fault recorded).
    local begin_line=$_hi_line begin_col=$_hi_col before=${#_hfk[@]} text out="" faulty_f=0 i=0 c name node
    local _hpl_raw=0 _hpl_line=$_hi_line _hpl_col=$(( _hi_col + 2 )) _hpl_begin=$1 _hnext _hname_key
    local -a _hname_path
    (( ++_hi_col ))
    if [[ ${_ht:_hi_col:3} == "$_HWUCON_TRIPLE" ]]; then
        _hwucon_triple_quoted || return 1
        text=$REPLY
    else
        _hwucon_quoted 1 || return 1
        text=$REPLY
        (( ${#_hfk[@]} == before && _hi_line == begin_line && _hi_col - begin_col - 3 == ${#text} )) && _hpl_raw=1
    fi
    while (( i < ${#text} )); do
        c=${text:i:1}
        if [[ $c == "{" && ${text:i+1:1} == "{" ]]; then out+="{"; (( i += 2 )); continue; fi
        if [[ $c == "}" && ${text:i+1:1} == "}" ]]; then out+="}"; (( i += 2 )); continue; fi
        if [[ $c == "}" ]]; then
            _hwucon_place "$i"; _hwucon_fault SYNTAX "$REPLY" "a lone '}': a brace is written '}}'"
            faulty_f=1; (( ++i )); continue
        fi
        if [[ $c != "{" ]]; then out+=$c; (( ++i )); continue; fi
        if ! _hwucon_name_at "$text" "$i"; then faulty_f=1; i=$_hnext; continue; fi
        name=$REPLY
        if ! _hwucon_lookup "$_hvscope"; then
            _hwucon_place "$i"; local at=$REPLY
            _hwucon_no_key "$name" "$_hvscope"; _hwucon_fault SYNTAX "$at" "$REPLY"
            faulty_f=1
        elif [[ ${_hk[REPLY]} != str ]]; then
            node=$REPLY; _hwucon_kind_text "$node"; local what=$REPLY
            _hwucon_place "$i"; _hwucon_fault SYNTAX "$REPLY" "'{$name}' holds $what; a template fills in strings only"
            faulty_f=1
        else
            out+=${_hv[REPLY]}
        fi
        i=$_hnext
    done
    (( faulty_f )) && return 1
    _hwucon_node str "$out" "$1"
}

_hwucon_refused_quoted_expression() {
    #  RETURN: 1; '!"..."', the expression's former spelling at the position
    #          '$1', is refused, naming the one it has now (ruled
    #          2026-12-21); the cursor steps over it.
    local k=$(( _hi_col + 2 ))
    while (( k < ${#_ht} )) && [[ ${_ht:k:1} != '"' ]]; do
        if [[ ${_ht:k:1} == "{" ]]; then
            if ! _hwucon_reference_end "$_ht" "$k"; then k=${#_ht}; break; fi
            k=$REPLY
        fi
        (( ++k ))
    done
    _hwucon_fault SYNTAX "$1" "an expression is written '!{ ... }', not '!\"...\"'"
    (( k < ${#_ht} )) && _hi_col=$(( k + 1 )) || _hi_col=${#_ht}
    return 1
}

_hwucon_derived() {
    #  RETURN: 0, REPLY = the int node of what '!{ ... }' at the position '$1'
    #             computes -- '+', '-', '*' and parentheses over integer
    #             literals of any radix and '{name}' of integer keys above,
    #             64-bit signed at every step;
    #          1, faulty (fault recorded). There is no division.
    #  THE BRACES BOUND IT (ruled 2026-12-21): it closes at the first '}' that
    #  closes no name, on this line or a later one; a line end inside is a
    #  blank.
    local k=$(( _hi_col + 2 )) end start _hdx=""
    local -a _hpp_at=() _hpp_line=() _hpp_col=()
    while :; do
        if (( _hi_line >= _hl_n )); then
            _hwucon_fault SYNTAX "$1" "unterminated expression: '}' missing"
            return 1
        fi
        start=$k end=-1
        while (( k < ${#_ht} )); do
            if [[ ${_ht:k:1} == "}" ]]; then end=$k; break; fi
            if [[ ${_ht:k:1} == "{" ]]; then
                if ! _hwucon_reference_end "$_ht" "$k"; then
                    _hwucon_place_at "$_hi_line" "$k"
                    _hwucon_fault SYNTAX "$REPLY" "'{' opens no name: '}' missing"
                    _hwucon_skip_line; return 1
                fi
                k=$REPLY
            fi
            (( ++k ))
        done
        _hpp_at+=("${#_hdx}") _hpp_line+=("$_hi_line") _hpp_col+=("$start")
        if (( end >= 0 )); then
            _hdx+=${_ht:start:end-start}
            _hi_col=$(( end + 1 ))
            break
        fi
        _hdx+=${_ht:start}$'\n'
        _hwucon_skip_line; k=0
    done
    local _hdi=0 _hdfault=0 _hname_key
    local -a _hname_path
    local _hpl_raw=2 _hpl_line=0 _hpl_col=0 _hpl_begin=$1 _hnext
    _hwucon_d_blank
    if (( _hdi >= ${#_hdx} )); then _hwucon_d_fault "$_hdi" "an expression is empty"; return 1; fi
    _hwucon_d_expression || return 1
    local value=$REPLY
    _hwucon_d_blank
    if (( _hdi < ${#_hdx} )); then _hwucon_d_unexpected; return 1; fi
    _hwucon_node int "$value" "$1"
}

_hwucon_d_fault() {
    #  RETURN: 1; the expression's first fault recorded at index '$1'; where a
    #          foreign character stands there, that is the fault (README H-83).
    local _hforeign_n text=$2
    _hwucon_foreign_at "$_hdx" "$1" && text="$REPLY $_HWUCON_FOREIGN_TEXT"
    if (( ! _hdfault )); then _hwucon_place "$1"; _hwucon_fault SYNTAX "$REPLY" "$text"; fi
    _hdfault=1
    return 1
}

_hwucon_d_blank() { while [[ ${_hdx:_hdi:1} == [$' \t\n'] ]]; do (( ++_hdi )); done; return 0; }

_hwucon_d_unexpected() {
    #  RETURN: 1; the character here has no place (fault recorded).
    (( _hdi >= ${#_hdx} )) && { _hwucon_d_fault "$_hdi" "the expression ends too early"; return 1; }
    [[ ${_hdx:_hdi:1} == / ]] && { _hwucon_d_fault "$_hdi" "'/' does not exist here: there is no division"; return 1; }
    _hwucon_char_at "$_hdx" "$_hdi"
    _hwucon_d_fault "$_hdi" "'$REPLY' has no place in an expression"
}

_hwucon_d_overflow() {
    #  RETURN: 1; the step at index '$1' left 64-bit signed (fault recorded).
    _hwucon_d_fault "$1" "the expression leaves the 64-bit signed integers $_HWUCON_RANGE_TEXT"
}

_hwucon_d_expression() {
    #  RETURN: 0, REPLY = the value of a sum of terms; 1, faulty.
    #  THE EXPRESSION KEEPS ITS OWN STACK (python hwucon, ruled
    #  2026-12-20): one frame per rule the descent would call -- a sum, a
    #  product, a sign, a bracket -- in the arrays below, so that brackets
    #  nest as deep as memory allows. The order of the steps, and so the
    #  fault said first, is the descent's.
    local -a rule=(sum) phase=(0) op=("") at=(0) acc=(0)
    local n=1 i v=0 c next right overflow_f
    while (( n > 0 )); do
        i=$(( n - 1 ))
        local factor_f=0
        case ${rule[i]} in
            sum|product)
                if (( phase[i] == 0 )); then
                    phase[i]=1
                    if [[ ${rule[i]} == sum ]]; then
                        rule[n]=product phase[n]=0 op[n]="" at[n]=0 acc[n]=0; (( ++n )); continue
                    fi
                    factor_f=1
                else
                    if (( phase[i] == 1 )); then
                        acc[i]=$v
                    elif [[ ${rule[i]} == product ]]; then
                        right=$v overflow_f=0
                        if (( acc[i] > 0 )); then
                            if (( right > 0 )); then (( acc[i] > _HWUCON_INT64_MAX / right )) && overflow_f=1
                            else                     (( right < _HWUCON_INT64_MIN / acc[i] )) && overflow_f=1
                            fi
                        elif (( acc[i] < 0 )); then
                            if (( right > 0 )); then (( acc[i] < _HWUCON_INT64_MIN / right )) && overflow_f=1
                            elif (( right < 0 )); then (( right < _HWUCON_INT64_MAX / acc[i] )) && overflow_f=1
                            fi
                        fi
                        (( overflow_f )) && { _hwucon_d_overflow "${at[i]}"; return 1; }
                        acc[i]=$(( acc[i] * right ))
                    else
                        right=$v
                        if [[ ${op[i]} == - ]]; then
                            if (( right == _HWUCON_INT64_MIN )); then
                                (( acc[i] >= 0 )) && { _hwucon_d_overflow "${at[i]}"; return 1; }
                                right=""
                                acc[i]=$(( acc[i] - _HWUCON_INT64_MIN ))
                            else
                                right=$(( -right ))
                            fi
                        fi
                        if [[ -n $right ]]; then
                            if (( (right > 0 && acc[i] > _HWUCON_INT64_MAX - right) || (right < 0 && acc[i] < _HWUCON_INT64_MIN - right) )); then
                                _hwucon_d_overflow "${at[i]}"; return 1
                            fi
                            acc[i]=$(( acc[i] + right ))
                        fi
                    fi
                    _hwucon_d_blank
                    next=${_hdx:_hdi:1}
                    if [[ ${rule[i]} == product && $next != '*' || ${rule[i]} == sum && $next != [-+] ]]; then
                        v=${acc[i]}
                        unset 'rule[i]' 'phase[i]' 'op[i]' 'at[i]' 'acc[i]'; (( --n ))
                        continue
                    fi
                    at[i]=$_hdi op[i]=$next phase[i]=2; (( ++_hdi ))
                    if [[ ${rule[i]} == sum ]]; then
                        rule[n]=product phase[n]=0 op[n]="" at[n]=0 acc[n]=0; (( ++n )); continue
                    fi
                    factor_f=1
                fi ;;
            sign)
                c=${op[i]} right=${at[i]}
                unset 'rule[i]' 'phase[i]' 'op[i]' 'at[i]' 'acc[i]'; (( --n ))
                if [[ $c == - ]]; then
                    (( v == _HWUCON_INT64_MIN )) && { _hwucon_d_overflow "$right"; return 1; }
                    v=$(( -v ))
                fi ;;
            bracket)
                unset 'rule[i]' 'phase[i]' 'op[i]' 'at[i]' 'acc[i]'; (( --n ))
                _hwucon_d_blank
                [[ ${_hdx:_hdi:1} == ")" ]] || { _hwucon_d_fault "$_hdi" "'(' is not closed: ')' missing"; return 1; }
                (( ++_hdi )) ;;
        esac
        (( factor_f )) || continue
        #  A FACTOR: '+' or '-' and a factor, '(' a sum ')', or a leaf.
        while true; do
            _hwucon_d_blank
            (( _hdi >= ${#_hdx} )) && { _hwucon_d_unexpected; return 1; }
            c=${_hdx:_hdi:1}
            case $c in
                [-+])
                    rule[n]=sign phase[n]=0 op[n]=$c at[n]=$_hdi acc[n]=0; (( ++n ))
                    (( ++_hdi ))
                    continue ;;
                "(")
                    rule[n]=bracket phase[n]=0 op[n]="" at[n]=$_hdi acc[n]=0; (( ++n ))
                    rule[n]=sum phase[n]=0 op[n]="" at[n]=0 acc[n]=0; (( ++n ))
                    (( ++_hdi ))
                    break ;;
            esac
            _hwucon_d_leaf || return 1
            v=$REPLY
            break
        done
    done
    REPLY=$v
}

_hwucon_d_leaf() {
    #  RETURN: 0, REPLY = the value of the factor here that is no sign and
    #             no '(' -- a '{name}' or an integer literal; 1, faulty.
    local at=$_hdi c=${_hdx:_hdi:1} raw
    if [[ $c == "{" ]]; then
        if ! _hwucon_name_at "$_hdx" "$at"; then _hdi=$_hnext; _hdfault=1; return 1; fi
        _hdi=$_hnext
        local name=$REPLY
        if ! _hwucon_lookup "$_hvscope"; then
            _hwucon_no_key "$name" "$_hvscope"; _hwucon_d_fault "$at" "$REPLY"; return 1
        fi
        if [[ ${_hk[REPLY]} != int ]]; then
            _hwucon_kind_text "$REPLY"
            _hwucon_d_fault "$at" "'{$name}' holds $REPLY; an expression computes with integers only"; return 1
        fi
        REPLY=${_hv[REPLY]}; return 0
    fi
    raw=${_hdx:_hdi}; raw=${raw%%[!A-Za-z0-9_.]*}
    [[ -z $raw ]] && { _hwucon_d_unexpected; return 1; }
    (( _hdi += ${#raw} ))
    _hwucon_number "$raw"
    case $? in
        1) _hwucon_d_fault "$at" "'$raw' is no integer"; return 1 ;;
        2) _hwucon_d_fault "$at" "$REPLY"; return 1 ;;
    esac
    [[ $_hwucon_kind == float ]] && { _hwucon_d_fault "$at" "'$raw' is a float; an expression computes with integers only"; return 1; }
    return 0
}

_hwucon_token() {
    #  RETURN: 0, REPLY = the token that begins the text '$1': up to the first
    #             character that binds, opens, closes or separates, a blank, or a
    #             foreign one.
    [[ $1 =~ $_HWUCON_TOKEN_RE ]]
    local token=${BASH_REMATCH[0]}
    if _hwucon_foreign_index "$token" 0 ${#token}; then REPLY=${token:0:REPLY}; else REPLY=$token; fi
}

_hwucon_bare() {
    #  RETURN: 0, REPLY = the scalar node of the bare token at the cursor --
    #             a boolean, a number, a spelling of nothing -- at the
    #             position '$1';
    #          1, the token is none of those (fault recorded): a string
    #             value is written in double quotes.
    #  '$2' 1: an empty value is a fault (inside a list), not null.
    local position=$1 in_list_f=$2 raw after blank_end
    _hwucon_token "${_ht:_hi_col}"; raw=$REPLY
    #  A SIGN STANDING APART from its digits: '- 0.12'. Where nothing but
    #  blanks lies between it and a number, and the two make ONE number,
    #  they are one ('- -0.12' makes none).
    if [[ $raw == [-+] ]]; then
        local rest=${_ht:_hi_col+1}
        local blank=${rest%%[!$' \t']*}
        blank_end=$(( _hi_col + 1 + ${#blank} ))
        _hwucon_token "${_ht:blank_end}"; after=$REPLY
        if [[ -n $after ]] && { _hwucon_number "$after"; (( $? != 1 )); } \
                           && { _hwucon_number "$raw$after"; (( $? != 1 )); }; then
            _hi_col=$(( blank_end + ${#after} ))
            if [[ $_hwucon_kind == range ]]; then
                _hwucon_fault SYNTAX "$position" "$REPLY"
                return 1
            fi
            _hwucon_node "${_hwucon_kind}" "$REPLY" "$position"
            return 0
        fi
    fi
    if [[ $raw == '${'* ]]; then
        _hwucon_position
        _hwucon_fault REFUSED "$REPLY" "substitutions '\${...}' do not exist here"
        _hwucon_skip_entry '}]'
        return 1
    fi
    [[ $raw == *//* ]] && raw=${raw%%//*}
    local begin=$_hi_col
    (( _hi_col += ${#raw} ))
    if [[ -z $raw ]]; then
        #  NO VALUE STANDS HERE, in a list or behind a key: an empty value is
        #  no 'null' (python hwucon, 2026-12-20).
        _hwucon_what_it_is "${_ht:_hi_col:1}"
        _hwucon_fault SYNTAX "$position" "expected a value, found $REPLY"
        _hwucon_skip_unquoted
        return 1
    fi
    case $raw in
        null)  _hwucon_node NoneType "" "$position"; return 0 ;;
        true)  _hwucon_node bool True "$position";   return 0 ;;
        false) _hwucon_node bool False "$position";  return 0 ;;
        #  WORDS THAT ARE NO VALUE ANY MORE (intend/61 o-10, ruled 2026-12-19):
        #  'yes' and 'no' -- the Norway problem -- and the other spellings of
        #  nothing, each refused with its remedy.
        yes)   _hwucon_fault SYNTAX "$position" "'yes' is no value here: write true"; _hwucon_skip_unquoted; return 1 ;;
        no)    _hwucon_fault SYNTAX "$position" "'no' is no value here: write false"; _hwucon_skip_unquoted; return 1 ;;
        nil|none|nihil) _hwucon_fault SYNTAX "$position" "'$raw' is no value here: write null"; _hwucon_skip_unquoted; return 1 ;;
    esac
    if ! _hwucon_number "$raw"; then
        if [[ $_hwucon_kind == range ]]; then
            _hwucon_fault SYNTAX "$position" "$REPLY"
            _hwucon_skip_unquoted
        else
            #  WHAT HOCON READS AS ONE UNQUOTED STRING is one fault, named whole.
            _hwucon_skip_unquoted
            if _hwucon_foreign_index "$_ht" "$begin" "$_hi_col"; then _hwucon_say_foreign "$REPLY"; return 1; fi
            local shown=${_ht:begin:_hi_col-begin}
            shown=${shown%"${shown##*[!$' \t']}"}
            _hwucon_fault SYNTAX "$position" "a string is written in double quotes: \"$shown\""
        fi
        return 1
    fi
    _hwucon_node "$_hwucon_kind" "$REPLY" "$position"
}

_hwucon_number() {
    #  RETURN: 0, REPLY = the number the text '$1' spells, in whatever radix
    #             it spells it, as a decimal ('int') or as written without
    #             '_' ('float') -- the kind in '_hwucon_kind';
    #          2, it spells a number no value holds: '_hwucon_kind' is
    #             'range', REPLY the fault's message (intend/61);
    #          1, the text spells no number.
    local raw=$1 body=$1 sign=""
    [[ $raw == [-+]* ]] && body=${raw:1}
    [[ $raw == -* ]] && sign=-
    local prefix=${body:0:2}
    _hwucon_kind=int
    if [[ $prefix == 0[rR] ]]; then
        _hwucon_roman "${body:2}" || return 1
        _hwucon_signed "$sign" "$REPLY"
        return 0
    fi
    if [[ -n $prefix && -n ${_HWUCON_RADIX[$prefix]+x} ]]; then
        local radix=${_HWUCON_RADIX[$prefix]} digits=${body:2}
        #  '_' between digits only: none first, none last, never two.
        [[ -z $digits || $digits == _* || $digits == *_ || $digits == *__* ]] && return 1
        digits=${digits//_/}
        [[ -z $digits || $digits == *[!${_HWUCON_RADIX_DIGITS[$radix]}]* ]] && return 1
        #  MORE THAN 64 BITS: counted on the digits, leading zeros dropped.
        local bare=${digits#"${digits%%[!0]*}"}
        if (( radix == 16 && ${#bare} > 16 || radix == 2 && ${#bare} > 64 \
              || radix == 8 && (${#bare} > 22 || ${#bare} == 22 && ${bare:0:1} > 1) )); then
            _hwucon_kind=range; REPLY="'$raw' has more than 64 bits"; return 2
        fi
        #  A 64-BIT PATTERN: bash's arithmetic reads it in two's complement.
        local pattern=$(( $radix#${bare:-0} ))
        if [[ $sign == - ]]; then
            if (( pattern == _HWUCON_INT64_MIN )); then _hwucon_range "$raw"; return 2; fi
            pattern=$(( -pattern ))
        fi
        REPLY=$pattern
        return 0
    fi
    [[ $raw =~ $_HWUCON_DECIMAL_RE ]] || return 1
    local text=${raw//_/}
    if [[ $text == *[.eE]* ]]; then
        if awk -v s="$text" 'BEGIN { x = s + 0; exit !(x == 2 * x && x != 0) }'; then
            _hwucon_kind=range; REPLY="'$raw' lies beyond the range of a float"; return 2
        fi
        _hwucon_kind=float; REPLY=$text; return 0
    fi
    text=${text#[-+]}
    _hwucon_signed "$sign" "$text"
    _hwucon_in_range "$REPLY" || { _hwucon_range "$raw"; return 2; }
    return 0
}

_hwucon_range() {
    #  RETURN: 0; '_hwucon_kind' is 'range', REPLY the fault's message for the
    #          text '$1' beyond 64-bit signed.
    _hwucon_kind=range
    REPLY="'$1' lies beyond the 64-bit signed integers $_HWUCON_RANGE_TEXT"
}

_hwucon_in_range() {
    #  RETURN: 0, the decimal integer '$1' (Python's form: no leading zero)
    #             lies in 64-bit signed; 1 else -- compared as digits, before
    #             bash's arithmetic could wrap it.
    local digits=${1#-} limit=$_HWUCON_INT64_MAX
    [[ $1 == -* ]] && limit=${_HWUCON_INT64_MIN#-}
    (( ${#digits} < ${#limit} )) && return 0
    (( ${#digits} > ${#limit} )) && return 1
    [[ ! $digits > $limit ]]
}

_hwucon_signed() {
    #  RETURN: 0, REPLY = the decimal digits '$2' as Python prints the int:
    #             leading zeros dropped, the sign '$1' ('-' or '') kept
    #             unless the value is 0.
    local digits=${2#"${2%%[!0]*}"}
    if [[ -z $digits ]]; then REPLY=0; else REPLY=$1$digits; fi
}

_hwucon_radix_decimal() {
    #  RETURN: 0, REPLY = the decimal digits of the number the digits '$2'
    #             spell in radix '$1' -- of any length: beyond 60 bits the
    #             digits are carried in limbs of nine decimals, as Python's
    #             int has no bound.
    local radix=$1 digits=$2
    if (( ${#digits} * (radix == 16 ? 4 : radix == 8 ? 3 : 1) <= 60 )); then
        REPLY=$(( $radix#$digits )); return 0
    fi
    local -a limb=(0)                                   # little end first
    local i k d carry
    for (( i = 0; i < ${#digits}; ++i )); do
        d=$(( $radix#${digits:i:1} )) carry=$d
        for (( k = 0; k < ${#limb[@]}; ++k )); do
            carry=$(( limb[k] * radix + carry ))
            limb[k]=$(( carry % 1000000000 )) carry=$(( carry / 1000000000 ))
        done
        (( carry )) && limb+=("$carry")
    done
    REPLY=${limb[-1]}
    for (( k = ${#limb[@]} - 2; k >= 0; --k )); do printf -v d '%09d' "${limb[k]}"; REPLY+=$d; done
}

_hwucon_roman() {
    #  RETURN: 0, REPLY = the number the roman numeral '$1' spells;
    #          1, it is no roman numeral -- 'IIII' and 'VX' among them: the
    #             form is the strict one.
    [[ -n $1 && $1 =~ $_HWUCON_ROMAN_RE ]] || return 1
    local total=0 previous=0 value i
    for (( i = ${#1} - 1; i >= 0; --i )); do
        value=${_HWUCON_ROMAN_VALUE[${1:i:1}]}
        if (( value < previous )); then (( total -= value )); else (( total += value )); fi
        (( value > previous )) && previous=$value
    done
    REPLY=$total
}
