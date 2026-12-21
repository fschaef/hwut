# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#______________________________________________________________________________
#
# PURPOSE: PARSE THE HOCON SUBSET OF THE SPECIFICATION LANGUAGE INTO THE
#          ANNOTATED TREE -- the port of 'python/hwut_hocon.py' (its README:
#          '../python/README-hwut_hocon.txt'): every key, every value and
#          every block carries its file-relative position.
#
#     hocon_source_lines src $'a: 1\nb: "x"'        # line offset, column offset
#     hocon_parse doc src f.hocon
#     hocon_get doc "${doc[root]}" a && echo "${doc_value[REPLY]}"     # 1
#     for (( i = 0; i < ${#doc_fault_message[@]}; ++i )); do
#         hocon_fault_text doc $i; echo "FAULT $REPLY"
#     done
#
# THE SOURCE LINES are three arrays: '<src>_text', '<src>_line' and
# '<src>_column_offset' (what was removed before the text) -- Python's
# SourceLine.
#
# THE TREE is the associative array '<doc>' ('root': the document's node)
# and arrays indexed by node: '<doc>_kind' -- 'object', 'list', 'str',
# 'int', 'float', 'bool', 'NoneType' (Python's type names) --
# '<doc>_value' (a scalar's: the text, the decimal, the float as written
# without '_', 'True'/'False'), '<doc>_position' ('line:column'),
# '<doc>_children' (an object's entries, a list's items: node numbers),
# and for an entry's value '<doc>_key', '<doc>_key_position'. The faults:
# '<doc>_fault_kind' ('SYNTAX', 'REFUSED'), '_fault_file',
# '_fault_position', '_fault_message'.
#
# The parser accumulates faults and recovers at the next line; it never
# fails. A bound -- 'bound_s=0.5' -- ends a parse that runs past it: status
# 2, the tree as far as read (Python's test raises from SIGALRM; bash has no
# way to leave a function from a trap, so the parse's loops look at the
# clock). The scan works on bytes (LC_ALL=C), a column counts characters.
#______________________________________________________________________________
[[ -n ${_HWUT_HOCON_SH:-} ]] && return 0
_HWUT_HOCON_SH=1
source "${BASH_SOURCE[0]%/*}/hwut_pytext.sh"

#  A TOKEN -- a bare value -- runs to the first character that
#  binds, opens, closes or separates; a blank ends it too (R-49).
_HOCON_TOKEN_RE=$'^[^][ \t{}=,:"#[]*'      # A BLANK IS ' ' OR TAB (2026-12-20)
#  A BARE KEY FOLLOWS HOCON'S UNQUOTED TEXT (intend/61 o-10, ruled
#  2026-12-19): none of these characters, no '//', no line end; a blank
#  INSIDE it is part of the key, a blank at its ends is not.
_HOCON_KEY_RE='^[^][$"{}:=,+#`^?!@*&\\]*'
_HOCON_KEY_STOP='$"{}[]:=,+#`^?!@*&\\'
_HOCON_DECIMAL_RE='^[-+]?([0-9](_?[0-9])*(\.([0-9](_?[0-9])*)?)?|\.[0-9](_?[0-9])*)([eE][-+]?[0-9](_?[0-9])*)?$'
_HOCON_ROMAN_RE='^M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})$'
_HOCON_QUOTED_PLAIN_RE='^([^"\\]*)"'
_HOCON_TRIPLE='"""'
declare -gA _HOCON_ROMAN_VALUE=([I]=1 [V]=5 [X]=10 [L]=50 [C]=100 [D]=500 [M]=1000)
declare -gA _HOCON_RADIX=([0x]=16 [0X]=16 [0b]=2 [0B]=2 [0o]=8 [0O]=8)
declare -gA _HOCON_RADIX_DIGITS=([16]='0-9a-fA-F' [2]='01' [8]='0-7')
#  EVERY INTEGER IS 64-BIT SIGNED (intend/61): a decimal is a VALUE in the
#  range; hexadecimal, binary and octal are 64-BIT PATTERNS in two's
#  complement (0xFFFF_FFFF_FFFF_FFFF is -1); a float beyond a double is a
#  fault, never inf.
_HOCON_INT64_MAX=9223372036854775807
_HOCON_INT64_MIN=-9223372036854775808
_HOCON_RANGE_TEXT="($_HOCON_INT64_MIN .. $_HOCON_INT64_MAX)"
_HOCON_OPERATOR_SET='+-*/!%&|^~<>='
_HOCON_DELIMITER_SET=',:;[]{}()'

hocon_as_unsigned64() {
    #  RETURN: 0, REPLY = the UNSIGNED reading of the integer node '$2' of
    #             the tree '$1' -- its 64-bit two's complement pattern, -1
    #             reads 18446744073709551615 (intend/61 o-6);
    #          1, the node holds no integer.
    local -n _hk=$1_kind _hv=$1_value
    [[ ${_hk[$2]} == int ]] || return 1
    printf -v REPLY '%u' "${_hv[$2]}"
}

_hocon_all_in() {
    #  RETURN: 0, the text '$1' is not empty and every character is in '$2'.
    [[ -n $1 ]] || return 1
    local i
    for (( i = 0; i < ${#1}; ++i )); do [[ $2 == *"${1:i:1}"* ]] || return 1; done
}

_hocon_what_it_is() {
    #  RETURN: 0, REPLY = the text '$1' named as what it is where a key was
    #             expected.
    if   [[ $1 == '$' ]];                                then REPLY="the template sign '\$'"
    elif _hocon_all_in "$1" "$_HOCON_OPERATOR_SET";  then REPLY="the operator '$1'"
    elif _hocon_all_in "$1" "$_HOCON_DELIMITER_SET"; then REPLY="the delimiter '$1'"
    else                                                    REPLY="'$1'"
    fi
}

_hocon_bare_key() {
    #  RETURN: 0, REPLY = the bare key that begins at byte '$2' of the text
    #             '$1' -- up to the first character of the stop set, a '//'
    #             or the line's end, blanks at its end dropped; empty where
    #             none begins there.
    [[ ${1:$2} =~ $_HOCON_KEY_RE ]]
    REPLY=${BASH_REMATCH[0]}
    [[ $REPLY == *//* ]] && REPLY=${REPLY%%//*}
    REPLY=${REPLY%"${REPLY##*[!$' \t']}"}
}

_hocon_reference_end() {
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

_hocon_place_at() {
    #  RETURN: 0, REPLY = 'line:column' of byte '$2' of source line '$1' --
    #             the column in CHARACTERS.
    local text=${_hlt[$1]:0:$2}
    text=${text//[$'\x80'-$'\xbf']/}
    REPLY=${_hll[$1]}:$(( _hlo[$1] + ${#text} + 1 ))
}

_hocon_char_at() {
    #  RETURN: 0, REPLY = the whole character (UTF-8) that begins at byte '$2'
    #             of the text '$1'.
    REPLY=${1:$2:1}
    local k=$(( $2 + 1 ))
    while [[ ${1:k:1} == [$'\x80'-$'\xbf'] ]]; do REPLY+=${1:k:1}; (( ++k )); done
}

hocon_source_lines() {
    #  RETURN: 0; the source lines '$1' hold the text '$2' split at its
    #          newlines, numbered from 1 + '$3' (default 0), each with the
    #          column offset '$4' (default 0).
    declare -ga "$1_text" "$1_line" "$1_column_offset"
    local -n _hs_text=$1_text _hs_line=$1_line _hs_offset=$1_column_offset
    local i
    mapfile -t _hs_text <<< "$2"
    _hs_line=() _hs_offset=()
    for (( i = 0; i < ${#_hs_text[@]}; ++i )); do
        _hs_line[i]=$(( i + 1 + ${3:-0} )); _hs_offset[i]=${4:-0}
    done
}

hocon_parse() {
    #  RETURN: 0, the tree '$1' (see the head) is the document the source
    #             lines '$2' hold -- every entry of the outermost level,
    #             possibly none -- and its faults name the file '$3';
    #          2, the option 'bound_s=<seconds>' was given and the parse ran
    #             past it: the tree stands as far as it was read.
    local doc=$1 src=$2 file=$3 option bound_s=""
    for option in "${@:4}"; do [[ $option == bound_s=* ]] && bound_s=${option#bound_s=}; done
    [[ ${LC_ALL-} == C ]] || local LC_ALL=C
    declare -gA "$doc"
    declare -ga "${doc}_kind" "${doc}_value" "${doc}_position" "${doc}_children" \
                "${doc}_key" "${doc}_key_position" \
                "${doc}_fault_kind" "${doc}_fault_file" "${doc}_fault_position" "${doc}_fault_message"
    local -n _hd=$doc _hk=${doc}_kind _hv=${doc}_value _hp=${doc}_position _hc=${doc}_children
    local -n _hkey=${doc}_key _hkp=${doc}_key_position
    local -n _hfk=${doc}_fault_kind _hff=${doc}_fault_file _hfp=${doc}_fault_position _hfm=${doc}_fault_message
    local -n _hlt=${src}_text _hll=${src}_line _hlo=${src}_column_offset
    _hd=() _hk=() _hv=() _hp=() _hc=() _hkey=() _hkp=() _hfk=() _hff=() _hfm=() _hfp=()
    #  THE CURSOR: line, column (a byte index into the line), the line's text.
    local _hl_n=${#_hlt[@]} _hi_line=-1 _hi_col=0 _ht="" _hn=0 _hfile=$file _hwide_f=0
    local -A _hkeys=()                                  # object|key -> 1
    local -A _hprivate=()                               # object -> the node of its 'given { }' block
    local -a _hscope=()                                 # the objects around, outermost first
    local _hdeadline=0 _hhang_f=0 _hocon_kind=""
    if [[ -n $bound_s ]]; then
        local micro
        printf -v micro '%.0f' "${bound_s}e6" 2>/dev/null || micro=$(( ${bound_s%.*} * 1000000 ))
        _hdeadline=$(( ${EPOCHREALTIME/./} + micro ))
    fi
    _hocon_skip_line                                    # onto the first line
    local _hv_position=""
    _hocon_document
    _hd[root]=$REPLY
    (( _hhang_f )) && return 2
    return 0
}

hocon_fault_text() {
    #  RETURN: 0, REPLY = fault '$2' of the tree '$1' as Python's
    #             'str(ParseFault)' writes it: 'file:line:column: KIND:
    #             message'.
    local -n _hfk=$1_fault_kind _hff=$1_fault_file _hfp=$1_fault_position _hfm=$1_fault_message
    REPLY="${_hff[$2]}:${_hfp[$2]}: ${_hfk[$2]}: ${_hfm[$2]}"
}

hocon_get() {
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

hocon_keys() {
    #  RETURN: 0, REPLY_LIST = the keys of the object node '$2' of the tree
    #             '$1', in written order.
    local -n _hc=$1_children _hkey=$1_key
    local child
    REPLY_LIST=()
    for child in ${_hc[$2]}; do REPLY_LIST+=("${_hkey[child]}"); done
}

hocon_value_repr() {
    #  RETURN: 0, REPLY = the value of the scalar node '$2' of the tree '$1'
    #             as Python's '%r' writes it: a str quoted, a float in its
    #             shortest form, True, False, None.
    local -n _hk=$1_kind _hv=$1_value
    case ${_hk[$2]} in
        str)      pytext_str_repr "${_hv[$2]}" ;;
        float)    pytext_float_repr "${_hv[$2]}" ;;
        NoneType) REPLY=None ;;
        *)        REPLY=${_hv[$2]} ;;
    esac
}

hocon_cleandoc() {
    #  RETURN: 0, REPLY = the text '$1' laid out as Python's
    #             'inspect.cleandoc' lays out a docstring: tabs expanded,
    #             the indentation common to the lines after the first
    #             removed, the first line's removed, blank lines at the
    #             beginning and the end dropped.
    local LC_ALL=C
    local -a line_list
    local line i content margin=-1 text=$1
    [[ $text == *$'\t'* ]] && { _hocon_expandtabs "$text"; text=$REPLY; }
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

_hocon_expandtabs() {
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
_hocon_skip_line() {
    #  RETURN: 0; the cursor stands at the beginning of the next line;
    #          '_hwide_f' says whether that line holds a byte beyond ASCII.
    (( ++_hi_line )); _hi_col=0
    _ht=${_hlt[_hi_line]-}
    #  A BYTE ORDER MARK before the first line's text is no part of it
    #  (python hwut_hocon, ruled 2026-12-20).
    (( _hi_line == 0 )) && [[ $_ht == $'\xef\xbb\xbf'* ]] && _ht=${_ht:3}
    [[ $_ht == *[$'\x80'-$'\xff']* ]] && _hwide_f=1 || _hwide_f=0
}

_hocon_skip_unquoted() {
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

_hocon_skip_entry() {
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
    _hocon_skip_line
}

_hocon_position() {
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

_hocon_fault() {
    #  RETURN: 0; the fault of kind '$1' at the position '$2' saying '$3' is
    #          recorded.
    _hfk+=("$1"); _hff+=("$_hfile"); _hfp+=("$2"); _hfm+=("$3")
}

_hocon_node() {
    #  RETURN: 0, REPLY = a new node of kind '$1', value '$2', at the
    #             position '$3'.
    REPLY=$_hn
    _hk[_hn]=$1; _hv[_hn]=$2; _hp[_hn]=$3; _hc[_hn]=""
    (( ++_hn ))
}

_hocon_hang() {
    #  RETURN: 0; the parse ran past its bound: it is marked hung and the
    #          cursor put at the end -- every loop then ends.
    _hhang_f=1; _hi_line=$_hl_n; _ht=""; _hwide_f=0
}

_hocon_skip_space() {
    #  RETURN: 0; blanks and a comment on the current line are skipped.
    #  The most called function of the parser: the common case -- nothing
    #  to skip -- is decided on one character.
    case ${_ht:_hi_col:1} in
        [$' \t'])
            local rest=${_ht:_hi_col}
            local blank=${rest%%[!$' \t']*}
            (( _hi_col += ${#blank} ))
            [[ ${_ht:_hi_col:1} == '#' || ${_ht:_hi_col:2} == '//' ]] && _hocon_skip_line ;;
        '#')  _hocon_skip_line ;;
        /)    [[ ${_ht:_hi_col:2} == '//' ]] && _hocon_skip_line ;;
    esac
    return 0
}

_hocon_skip_blank() {
    #  RETURN: 0; blanks, newlines, commas and comments are skipped; a line
    #          whose remainder is blank, or a comment, is left in one step.
    local rest blank
    while (( _hi_line < _hl_n )); do
        case ${_ht:_hi_col:1} in
            "")         _hocon_skip_line; continue ;;
            '#')        _hocon_skip_line; continue ;;
            /)          [[ ${_ht:_hi_col:2} == '//' ]] || return 0
                        _hocon_skip_line; continue ;;
            [$' \t,'])  ;;
            *)          return 0 ;;
        esac
        rest=${_ht:_hi_col}
        blank=${rest%%[!$' \t,']*}
        if (( ${#blank} == ${#rest} )); then _hocon_skip_line; continue; fi
        (( _hi_col += ${#blank} ))
    done
}

_hocon_rest_free() {
    #  RETURN: 0, REPLY = what follows a value on its line where it is no
    #             ',', line end, comment or the closer '$1';
    #          1, else. A BLANK NEVER SEPARATES (intend/61 o-10).
    local rest=${_ht:_hi_col} blank k c
    blank=${rest%%[!$' \t']*}
    k=$(( _hi_col + ${#blank} ))
    c=${_ht:k:1}
    [[ -z $c || $c == '#' || $c == ',' || ${_ht:k:2} == '//' ]] && return 1
    [[ -n $1 && $c == "$1" ]] && return 1
    _hocon_char_at "$_ht" "$k"
    return 0
}

_hocon_separator_fault() {
    #  RETURN: 0; "after $1 stands ',' or the line's end, not $2" is recorded
    #          where the stray text begins.
    local found=$2 rest=${_ht:_hi_col} blank
    blank=${rest%%[!$' \t']*}
    _hocon_place_at "$_hi_line" $(( _hi_col + ${#blank} ))
    local at=$REPLY
    _hocon_what_it_is "$found"
    _hocon_fault SYNTAX "$at" "after $1 stands ',' or the line's end, not $REPLY"
}

_hocon_get() {
    #  RETURN: 0, REPLY = the node of the entry named '$2' of the object
    #             node '$1'; 1, none.
    local child
    for child in ${_hc[$1]}; do
        [[ ${_hkey[child]} == "$2" ]] && { REPLY=$child; return 0; }
    done
    return 1
}

_hocon_member() {
    #  RETURN: 0, REPLY = the member '$2' of the object node '$1': an entry
    #             of it first, then a key of its 'given { }' block; 1, none.
    _hocon_get "$1" "$2" && return 0
    [[ -n ${_hprivate[$1]+x} ]] || return 1
    _hocon_get "${_hprivate[$1]}" "$2"
}

_hocon_private_of() {
    #  RETURN: 0, REPLY = the 'given { }' node of the object '$1', made at
    #             the position '$2' where none stands.
    if [[ -z ${_hprivate[$1]+x} ]]; then _hocon_node object "" "$2"; _hprivate[$1]=$REPLY; fi
    REPLY=${_hprivate[$1]}
}

_hocon_member_object() {
    #  RETURN: 0, REPLY = the object the member '$2' of the object '$1' holds
    #             -- made, and empty, where none stands yet ('$3' 1: the key
    #             is in quotes; '$4' the key as written, '$5' its position);
    #          1, the member stands and holds no object (fault recorded).
    if [[ $2 == given && $3 == 0 ]]; then _hocon_private_of "$1" "$5"; return 0; fi
    if _hocon_get "$1" "$2"; then
        [[ ${_hk[REPLY]} == object ]] && return 0
        _hocon_kind_text "$REPLY"
        _hocon_fault SYNTAX "$5" "'$2' holds $REPLY; '$4' cannot describe a member of it"
        return 1
    fi
    _hocon_node object "" "$5"
    _hkeys[$1|$2]=1; _hkey[REPLY]=$2; _hkp[REPLY]=$5
    _hc[$1]+="${_hc[$1]:+ }$REPLY"
}

# ---------------------------------------------------------------- the parse
#  THE PARSE KEEPS ITS OWN STACK (python hwut_hocon, ruled 2026-12-20: "a
#  'stack' instead of recursion ... so that I would not rely on the call
#  stack size"): one frame per object or list being read, held in the
#  arrays '_hf_*' of '_hocon_document'. A value that opens one pushes its
#  frame; the frame below waits -- a body with its entry, a list with its
#  item -- and takes what it reads. MEASURED before: 1000 nested objects
#  ended in a segmentation fault.

_hocon_after_entry() {
    #  RETURN: 0; what follows an entry on its line is checked -- the entry
    #          began on line '$1'.
    if (( _hi_col == 0 && _hi_line > $1 || _hi_line >= _hl_n )); then
        :                                               # it left its line already
    elif _hocon_rest_free "}"; then                     # a '}' BEHIND A VALUE closes this
                                                        # object, or the body says "unmatched '}'"
        _hocon_separator_fault "a value" "$REPLY"
        _hocon_skip_entry '}'
    fi
    return 0
}

_hocon_after_item() {
    #  RETURN: 0; the item read entered the list node '$1' -- '$2' 0: the
    #          item is REPLY; else none (fault recorded) -- and what follows
    #          it on its line checked; it began at line '$3', column '$4'.
    if (( $2 == 0 )); then
        _hc[$1]+="${_hc[$1]:+ }$REPLY"
        if (( _hi_line < _hl_n )) && _hocon_rest_free "]" && [[ $REPLY != "}" ]]; then
            _hocon_separator_fault "an item" "$REPLY"
            #  THE JUNK IS ONE FAULT: stepped over to the next ',', closer
            #  or line end (python hwut_hocon, 2026-12-20).
            local item_rest=${_ht:_hi_col} item_blank
            item_blank=${item_rest%%[!$' \t']*}; (( _hi_col += ${#item_blank} ))
            _hocon_skip_unquoted
        fi
    elif (( $3 == _hi_line && $4 == _hi_col )); then
        #  NO VALUE READ AND NOTHING CONSUMED: step over the character the
        #  value refused, or the loop never ends.
        (( ++_hi_col ))
    fi
    return 0
}

_hocon_document() {
    #  RETURN: 0, REPLY = the object node of every entry up to the text's
    #          end -- the document.
    local -a _hf_kind=() _hf_id=() _hf_term=() _hf_line=() _hf_col=() _hf_step=() \
             _hf_key=() _hf_kp=() _hf_obj=() _hf_name=() _hf_stand=() _hf_depth=()
    local n=0 i c done_node="" ended=0 ends opens rc position
    local _he_step _he_key _he_kp _he_object _he_name _he_standing _he_depth _he_into
    _hocon_position; _hocon_node object "" "$REPLY"
    _hf_kind[0]=body _hf_id[0]=$REPLY _hf_term[0]="" _hf_step[0]=""; n=1
    _hscope+=("$REPLY")
    while true; do
        i=$(( n - 1 )) ends=0 opens=""
        if [[ ${_hf_kind[i]} == body ]]; then
            if (( ended )); then
                ended=0
                _hocon_entry_end "${_hf_step[i]}" "${_hf_key[i]}" "${_hf_kp[i]}" "${_hf_obj[i]}" \
                                 "${_hf_name[i]}" "${_hf_stand[i]}" "${_hf_depth[i]}" 0 "$done_node"
                _hf_step[i]=""
                _hocon_after_entry "${_hf_line[i]}"
            fi
            while true; do
                _hocon_skip_blank
                if (( _hi_line >= _hl_n )); then
                    if [[ -n ${_hf_term[i]} ]]; then
                        _hocon_position
                        _hocon_fault SYNTAX "$REPLY" "unterminated object: '${_hf_term[i]}' missing"
                    fi
                    ends=1; break
                fi
                c=${_ht:_hi_col:1}
                if [[ -n ${_hf_term[i]} && $c == "${_hf_term[i]}" ]]; then (( ++_hi_col )); ends=1; break; fi
                if [[ $c == "}" ]]; then
                    _hocon_position; _hocon_fault SYNTAX "$REPLY" "unmatched '}'"
                    (( ++_hi_col ))
                    continue
                fi
                _hf_line[i]=$_hi_line
                _hocon_entry_begin "${_hf_id[i]}"
                if [[ $_he_step == done ]]; then
                    _hocon_after_entry "${_hf_line[i]}"
                    (( _hdeadline && ${EPOCHREALTIME/./} > _hdeadline )) && _hocon_hang
                    continue
                fi
                if [[ $_he_step == into ]]; then
                    _hocon_entry_wait "$i"
                    opens=into; break
                fi
                _hocon_value_begin 0; rc=$?
                if (( rc <= 1 )); then
                    _hocon_entry_end "$_he_step" "$_he_key" "$_he_kp" "$_he_object" "$_he_name" \
                                     "$_he_standing" "$_he_depth" "$rc" "$REPLY"
                    _hocon_after_entry "${_hf_line[i]}"
                    (( _hdeadline && ${EPOCHREALTIME/./} > _hdeadline )) && _hocon_hang
                    continue
                fi
                _hocon_entry_wait "$i"
                opens=$rc position=$_hv_position; break
            done
        else
            if (( ended )); then
                ended=0
                REPLY=$done_node
                _hocon_after_item "${_hf_id[i]}" 0 "${_hf_line[i]}" "${_hf_col[i]}"
            fi
            while true; do
                _hocon_skip_blank
                if (( _hi_line >= _hl_n )); then
                    _hocon_position; _hocon_fault SYNTAX "$REPLY" "unterminated list: ']' missing"
                    ends=1; break
                fi
                case ${_ht:_hi_col:1} in
                    "]") (( ++_hi_col )); ends=1; break ;;
                    ",") (( ++_hi_col )); continue ;;
                    "}")
                        #  A BRACE CLOSES THE OBJECT AROUND THE LIST: the ']' was
                        #  forgotten. Said once, and the brace left to its owner.
                        _hocon_position; _hocon_fault SYNTAX "$REPLY" "unterminated list: ']' missing before '}'"
                        ends=1; break ;;
                esac
                _hf_line[i]=$_hi_line _hf_col[i]=$_hi_col
                _hocon_value_begin 1; rc=$?
                if (( rc <= 1 )); then
                    _hocon_after_item "${_hf_id[i]}" "$rc" "${_hf_line[i]}" "${_hf_col[i]}"
                    (( _hdeadline && ${EPOCHREALTIME/./} > _hdeadline )) && _hocon_hang
                    continue
                fi
                opens=$rc position=$_hv_position; break
            done
        fi
        if (( ends )); then
            #  THE FRAME ENDS: what it read goes to the frame below.
            done_node=${_hf_id[i]}
            [[ ${_hf_kind[i]} == body ]] && unset '_hscope[-1]'
            (( --n ))
            (( n == 0 )) && break
            ended=1
            continue
        fi
        #  THE VALUE OPENS AN OBJECT OR A LIST, or the entry a body: its frame
        #  goes on top.
        case $opens in
            into) _hf_kind[n]=body _hf_id[n]=$_he_into _hf_term[n]="}" ;;
            2)    _hocon_position; _hocon_node object "" "$REPLY"
                  _hf_kind[n]=body _hf_id[n]=$REPLY _hf_term[n]="}" ;;
            3)    _hocon_node list "" "$position"
                  _hf_kind[n]=list _hf_id[n]=$REPLY _hf_term[n]="" ;;
        esac
        _hf_step[n]=""
        [[ ${_hf_kind[n]} == body ]] && _hscope+=("${_hf_id[n]}")
        (( ++n ))
    done
    REPLY=$done_node
}

_hocon_entry_wait() {
    #  RETURN: 0; the entry of '_hocon_entry_begin' waits in frame '$1'.
    _hf_step[$1]=$_he_step _hf_key[$1]=$_he_key _hf_kp[$1]=$_he_kp _hf_obj[$1]=$_he_object
    _hf_name[$1]=$_he_name _hf_stand[$1]=$_he_standing _hf_depth[$1]=$_he_depth
}

_hocon_entry_end() {
    #  RETURN: 0; what the entry waited for is entered -- step '$1', key
    #          '$2' at '$3', the member '$5' of the object '$4', standing
    #          '$6' (empty: none), the scope's depth before it '$7'; '$8' 0:
    #          the value node is '$9', else none (the value parser recorded
    #          a fault and recovered) -- and the objects of its path leave the
    #          scope.
    if [[ $1 == private ]]; then
        _hocon_fault SYNTAX "$3" \
            "'given' holds the keys that templates and expressions name; it is written 'given { ... }'"
    elif [[ $1 == value ]] && (( $8 == 0 )); then
        if [[ -n $6 ]]; then
            _hocon_fault SYNTAX "$3" "duplicate key '$2'; the first stands, this one is refused"
        else
            _hkeys[$4|$5]=1
            _hkey[$9]=$5; _hkp[$9]=$3
            _hc[$4]+="${_hc[$4]:+ }$9"
        fi
    fi
    while (( ${#_hscope[@]} > $7 )); do unset '_hscope[-1]'; done    # the objects of a path stand no more
    return 0
}

_hocon_entry_begin() {
    #  RETURN: 0; '_he_step' says what the entry in the object node '$1'
    #          waits for -- 'done' (a fault recorded, the parse recovers at
    #          the next line), 'value' or 'private' (its value, the cursor
    #          before it), 'into' (a body read into '_he_into', the cursor
    #          behind its '{') -- the other '_he_*' its state for
    #          '_hocon_entry_end'.
    _he_depth=${#_hscope[@]} _he_step=done
    _hocon_entry_head "$1"
    [[ $_he_step == done ]] && while (( ${#_hscope[@]} > _he_depth )); do unset '_hscope[-1]'; done
    return 0
}

_hocon_entry_head() {
    local object=$1 key key_position c quoted_f=0 key_col=$_hi_col
    _hocon_position; key_position=$REPLY
    [[ ${_ht:_hi_col:1} == '"' ]] && quoted_f=1
    if ! _hocon_key; then _hocon_skip_entry '}'; return 0; fi
    key=$REPLY
    if (( ! quoted_f )) && [[ $key == include ]]; then
        #  'include' BARE IS REFUSED, IN QUOTES IT IS A KEY (2026-12-20).
        _hocon_fault REFUSED "$key_position" "'include' is not supported: a specification refers to nothing outside its file; a key of that name carries quotes: \"include\""
        _hocon_skip_entry '}'; return 0
    fi
    #  Blanks only: a comment between a key and its binder leaves the key
    #  without one.
    local rest=${_ht:_hi_col} blank
    blank=${rest%%[!$' \t']*}; (( _hi_col += ${#blank} ))
    c=${_ht:_hi_col:1}
    if [[ $c == : ]]; then
        (( ++_hi_col ))
        rest=${_ht:_hi_col}; blank=${rest%%[!$' \t']*}
        local k=$(( _hi_col + ${#blank} ))
        if [[ -z ${_ht:k:1} || ${_ht:k:1} == [#,}\]] || ${_ht:k:2} == '//' ]]; then
            #  A BINDER WITH NO VALUE (intend/61 o-10): nothing is written 'null'.
            _hocon_position; _hocon_fault SYNTAX "$REPLY" "a value is missing after ':'; nothing is written 'null'"
            if [[ ${_ht:k:1} == [,}\]] ]]; then _hi_col=$k; else _hocon_skip_entry '}'; fi
            return 0
        fi
        _hocon_skip_space
    elif [[ $c == "{" ]]; then
        :                                               # a brace binds without a sign
    elif [[ $c == + && ${_ht:_hi_col+1:1} == = ]]; then
        _hocon_position; _hocon_fault REFUSED "$REPLY" "'+=' does not exist here"
        _hocon_skip_entry '}'; return 0
    elif [[ $c == = ]]; then
        #  ONLY ':' BINDS (intend/61 o-10, ruled 2026-12-19).
        _hocon_position; _hocon_fault REFUSED "$REPLY" "'=' does not exist here: a key is bound with ':'"
        _hocon_skip_entry '}'; return 0
    elif [[ -n $c && $_HOCON_KEY_STOP == *"$c"* && $c != [,}\]#] ]]; then
        local written=${_ht:key_col}
        written=${written%%[:{=]*}
        written=${written#"${written%%[![:space:]]*}"}; written=${written%"${written##*[![:space:]]}"}
        _hocon_position; _hocon_fault SYNTAX "$REPLY" "'$c' cannot stand in a bare key: a key with it carries quotes: \"$written\""
        _hocon_skip_entry '}'; return 0
    else
        _hocon_position; _hocon_fault SYNTAX "$REPLY" "expected ':' or '{' after key '$key'"
        _hocon_skip_entry '}'; return 0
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
            _hocon_fault SYNTAX "$key_position" "'$key' is no path: a name is missing beside a dot"
            _hocon_skip_entry '}'; return 0
        fi
    done
    local k
    for (( k = 0; k + 1 < ${#path[@]}; ++k )); do
        _hocon_member_object "$object" "${path[k]}" "$quoted_f" "$key" "$key_position" || { _hocon_skip_entry '}'; return 0; }
        object=$REPLY
        _hscope+=("$object")
    done
    local name=${path[-1]}
    _he_key=$key _he_kp=$key_position _he_object=$object _he_name=$name _he_standing="" _he_into=""
    if [[ $name == given && $quoted_f == 0 ]]; then
        #  THE AUTHOR'S OWN KEYS (intend/61 o-7): seen by the templates and
        #  expressions below, part of no result.
        if [[ ${_ht:_hi_col:1} != "{" ]]; then _he_step=private; return 0; fi
        _hocon_private_of "$object" "$key_position"
        (( ++_hi_col ))
        _he_into=$REPLY _he_step=into
        return 0
    fi
    local standing=""
    _hocon_get "$object" "$name" && standing=$REPLY
    if [[ -n $standing && ${_ht:_hi_col:1} == "{" && ${_hk[standing]} == object ]]; then
        #  FURTHER MEMBERS OF AN OBJECT THAT STANDS: described, not merged.
        (( ++_hi_col ))
        _he_into=$standing _he_step=into
        return 0
    fi
    _he_standing=$standing _he_step=value
}

_hocon_key() {
    #  RETURN: 0, REPLY = the key at the cursor;
    #          1, no key stands here (fault recorded).
    if [[ ${_ht:_hi_col:1} == '"' ]]; then
        local begin
        _hocon_position; begin=$REPLY
        if [[ ${_ht:_hi_col:3} == "$_HOCON_TRIPLE" ]]; then
            _hocon_fault SYNTAX "$begin" "a text of several lines is no key: a key stands in one pair of double quotes"
            return 1
        fi
        _hocon_quoted || return 1
        if [[ -z $REPLY ]]; then _hocon_fault SYNTAX "$begin" "a key is not empty"; return 1; fi
        return 0
    fi
    _hocon_bare_key "$_ht" "$_hi_col"
    local text=$REPLY
    if [[ -z $text || $text == '$' ]] || _hocon_all_in "$text" "$_HOCON_OPERATOR_SET"; then
        if [[ -z $text ]]; then
            text=${_ht:_hi_col:1}
            [[ $text == [[:space:]] ]] && text=""
        fi
        _hocon_what_it_is "$text"; local what=$REPLY
        _hocon_position
        _hocon_fault SYNTAX "$REPLY" "expected a key, found $what"
        return 1
    fi
    REPLY=$text
    (( _hi_col += ${#REPLY} ))
}

_hocon_value_begin() {
    #  RETURN: 0, REPLY = the node of the value at the cursor -- a scalar;
    #          1, nothing usable stands here (fault recorded);
    #          2, a '{' opens an object; 3, a '[' opens a list, which
    #             begins at '_hv_position' -- each stepped over: the caller
    #             pushes its frame.
    #  '$1' 1 says an empty value is a fault rather than null: inside a
    #  list there is no key it could belong to.
    local position
    _hocon_skip_space
    _hocon_position; position=$REPLY
    case ${_ht:_hi_col:1} in
        "{") (( ++_hi_col )); return 2 ;;
        "[") (( ++_hi_col )); _hv_position=$position; return 3 ;;
        '"')
            if [[ ${_ht:_hi_col:3} == "$_HOCON_TRIPLE" ]]; then _hocon_triple_quoted || return 1
            else                                              _hocon_quoted        || return 1
            fi
            _hocon_node str "$REPLY" "$position" ;;
        '!')
            if [[ ${_ht:_hi_col+1:1} == '{' ]]; then _hocon_derived "$position"; return; fi
            if [[ ${_ht:_hi_col+1:1} == '"' ]]; then _hocon_refused_quoted_expression "$position"; return; fi
            _hocon_bare "$position" "$1" ;;
        '$')
            if [[ ${_ht:_hi_col+1:1} == '"' ]]; then _hocon_template "$position"; return; fi
            if [[ ${_ht:_hi_col+1:1} == "{" ]]; then
                _hocon_fault REFUSED "$position" "substitutions '\${...}' do not exist here: a specification refers to nothing outside its file"
                _hocon_skip_entry '}]'
                return 1
            fi
            _hocon_bare "$position" "$1" ;;
        *)   _hocon_bare "$position" "$1" ;;
    esac
}

_hocon_triple_quoted() {
    #  RETURN: 0, REPLY = the text between three double quotes and the next
    #             three, over as many lines as it takes, AS WRITTEN, laid
    #             out by 'hocon_cleandoc';
    #          1, no closing three quotes stand before the text's end
    #             (fault recorded at the opening).
    local begin rest pieces=""
    _hocon_position; begin=$REPLY
    (( _hi_col += 3 ))
    while (( _hi_line < _hl_n )); do
        rest=${_ht:_hi_col}
        if [[ $rest == *"$_HOCON_TRIPLE"* ]]; then
            rest=${rest%%"$_HOCON_TRIPLE"*}
            (( _hi_col += ${#rest} + 3 ))
            hocon_cleandoc "$pieces$rest"
            return 0
        fi
        pieces+=$rest$'\n'
        _hocon_skip_line
    done
    _hocon_fault SYNTAX "$begin" "unterminated triple-quoted string: closing '\"\"\"' missing"
    return 1
}

_hocon_quoted() {
    #  RETURN: 0, REPLY = the string's content at the cursor, escapes
    #             resolved -- with '$1' 1 (a template) what stands between
    #             '{' and its '}' AS WRITTEN: there a double quote opens a key
    #             and ends no string (intend/61, ruled 2026-12-19);
    #          1, the string is unterminated at its line's end (fault
    #             recorded).
    local begin i=$(( _hi_col + 1 )) out="" c escaped faulty_f=0 reference_f=${1:-0}
    if [[ ${_ht:i} =~ $_HOCON_QUOTED_PLAIN_RE ]] && { (( ! reference_f )) || [[ ${BASH_REMATCH[1]} != *"{"* ]]; }; then
        _hi_col=$(( i + ${#BASH_REMATCH[0]} ))
        REPLY=${BASH_REMATCH[1]}
        return 0
    fi
    _hocon_position; begin=$REPLY
    while true; do
        if (( i >= ${#_ht} )); then
            _hocon_fault SYNTAX "$begin" "unterminated string"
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
                                _hocon_char_at "$_ht" $(( i + 1 )); escaped=$REPLY
                                _hocon_place_at "$_hi_line" "$i"
                                _hocon_fault SYNTAX "$REPLY" "'\\$escaped' is no escape; a backslash is written '\\\\'"
                                faulty_f=1
                                (( i += ${#escaped} - 1 )) ;;
                  esac
                  (( i += 2 )) ;;
            "{")  if (( ! reference_f )); then out+=$c; (( ++i ))
                  elif [[ ${_ht:i+1:1} == "{" ]]; then out+="{{"; (( i += 2 ))
                  elif _hocon_reference_end "$_ht" "$i"; then
                      out+=${_ht:i:REPLY+1-i}; i=$(( REPLY + 1 ))
                  else
                      _hocon_place_at "$_hi_line" "$i"
                      _hocon_fault SYNTAX "$REPLY" "'{' opens no name: '}' missing; a brace is written '{{'"
                      _hi_col=${#_ht}
                      return 1
                  fi ;;
            *)    out+=$c; (( ++i )) ;;
        esac
    done
}

# ------------------------------------------ '$"..."' and '!{ ... }' (intend/61)
_hocon_lookup() {
    #  RETURN: 0, REPLY = the node of the key the name in '_hname_path'
    #             stands for, stated ABOVE this place, looked up from the
    #             innermost object outwards -- THE FIRST NAME decides where
    #             the path begins;
    #          1, none stands above.
    local k j node
    for (( k = ${#_hscope[@]} - 1; k >= 0; --k )); do
        _hocon_member "${_hscope[k]}" "${_hname_path[0]}" || continue
        for (( j = 1; j < ${#_hname_path[@]}; ++j )); do
            node=$REPLY
            [[ ${_hk[node]} == object ]] || return 1
            _hocon_member "$node" "${_hname_path[j]}" || return 1
        done
        return 0
    done
    return 1
}

_hocon_kind_text() {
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
_hocon_place() {
    #  RETURN: 0, REPLY = the position of index '$1' of the text read; an
    #          expression over several lines ('_hpl_raw' 2) is placed by its
    #          pieces, one per line.
    if (( _hpl_raw == 2 )); then
        local q=0 r
        for (( r = 0; r < ${#_hpp_at[@]}; ++r )); do (( _hpp_at[r] <= $1 )) && q=$r; done
        _hocon_place_at "${_hpp_line[q]}" $(( _hpp_col[q] + $1 - _hpp_at[q] ))
    elif (( _hpl_raw )); then _hocon_place_at "$_hpl_line" $(( _hpl_col + $1 ))
    else                    REPLY=$_hpl_begin
    fi
}

_hocon_name_at() {
    #  RETURN: 0, REPLY = the name between '{' at index '$2' of the text '$1'
    #             and its '}', as written; '_hname_path' the keys it names,
    #             '_hname_key' them joined by dots; '_hnext' the index behind
    #             the '}';
    #          1, none stands there (fault recorded) -- '_hnext' the text's
    #             end where it never closes. A NAME IS A KEY, WRITTEN AS A
    #             KEY IS WRITTEN (intend/61, ruled 2026-12-19).
    local shown
    if ! _hocon_reference_end "$1" "$2"; then
        _hocon_place "$2"
        _hocon_fault SYNTAX "$REPLY" "'{' opens no name: '}' missing; a brace is written '{{'"
        _hnext=${#1}; return 1
    fi
    shown=${1:$2+1:REPLY-$2-1}
    _hnext=$(( REPLY + 1 ))
    _hname_path=()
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
    elif [[ -n $shown && $shown != [$' \t']* ]] && _hocon_bare_key "$shown" 0 && [[ $REPLY == "$shown" ]] \
         && ! _hocon_all_in "$shown" "$_HOCON_OPERATOR_SET" \
         && [[ $shown != .* && $shown != *. && $shown != *..* ]]; then
        local part_rest=$shown
        while true; do
            _hname_path+=("${part_rest%%.*}")
            [[ $part_rest == *.* ]] || break
            part_rest=${part_rest#*.}
        done
    fi
    if (( ! ${#_hname_path[@]} )); then
        _hocon_place "$2"
        _hocon_fault SYNTAX "$REPLY" "'{$shown}' names no key: between the braces stands a key and nothing else"
        return 1
    fi
    local IFS=.
    _hname_key="${_hname_path[*]}"
    REPLY=$shown
}

_hocon_template() {
    #  RETURN: 0, REPLY = the str node of '$"..."' or '$"""..."""' at the
    #             position '$1', every '{name}' replaced by the STRING the
    #             key 'name' holds above; '{{' and '}}' are one brace;
    #          1, faulty (fault recorded).
    local begin_line=$_hi_line begin_col=$_hi_col before=${#_hfk[@]} text out="" faulty_f=0 i=0 c name node
    local _hpl_raw=0 _hpl_line=$_hi_line _hpl_col=$(( _hi_col + 2 )) _hpl_begin=$1 _hnext _hname_key
    local -a _hname_path
    (( ++_hi_col ))
    if [[ ${_ht:_hi_col:3} == "$_HOCON_TRIPLE" ]]; then
        _hocon_triple_quoted || return 1
        text=$REPLY
    else
        _hocon_quoted 1 || return 1
        text=$REPLY
        (( ${#_hfk[@]} == before && _hi_line == begin_line && _hi_col - begin_col - 3 == ${#text} )) && _hpl_raw=1
    fi
    while (( i < ${#text} )); do
        c=${text:i:1}
        if [[ $c == "{" && ${text:i+1:1} == "{" ]]; then out+="{"; (( i += 2 )); continue; fi
        if [[ $c == "}" && ${text:i+1:1} == "}" ]]; then out+="}"; (( i += 2 )); continue; fi
        if [[ $c == "}" ]]; then
            _hocon_place "$i"; _hocon_fault SYNTAX "$REPLY" "a lone '}': a brace is written '}}'"
            faulty_f=1; (( ++i )); continue
        fi
        if [[ $c != "{" ]]; then out+=$c; (( ++i )); continue; fi
        if ! _hocon_name_at "$text" "$i"; then faulty_f=1; i=$_hnext; continue; fi
        name=$REPLY
        if ! _hocon_lookup "$name"; then
            _hocon_place "$i"; _hocon_fault SYNTAX "$REPLY" "'{$name}': no key '$_hname_key' stands above, in this file"
            faulty_f=1
        elif [[ ${_hk[REPLY]} != str ]]; then
            node=$REPLY; _hocon_kind_text "$node"; local what=$REPLY
            _hocon_place "$i"; _hocon_fault SYNTAX "$REPLY" "'{$name}' holds $what; a template fills in strings only"
            faulty_f=1
        else
            out+=${_hv[REPLY]}
        fi
        i=$_hnext
    done
    (( faulty_f )) && return 1
    _hocon_node str "$out" "$1"
}

_hocon_refused_quoted_expression() {
    #  RETURN: 1; '!"..."', the expression's former spelling at the position
    #          '$1', is refused, naming the one it has now (ruled
    #          2026-12-21); the cursor steps over it.
    local k=$(( _hi_col + 2 ))
    while (( k < ${#_ht} )) && [[ ${_ht:k:1} != '"' ]]; do
        if [[ ${_ht:k:1} == "{" ]]; then
            if ! _hocon_reference_end "$_ht" "$k"; then k=${#_ht}; break; fi
            k=$REPLY
        fi
        (( ++k ))
    done
    _hocon_fault SYNTAX "$1" "an expression is written '!{ ... }', not '!\"...\"'"
    (( k < ${#_ht} )) && _hi_col=$(( k + 1 )) || _hi_col=${#_ht}
    return 1
}

_hocon_derived() {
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
            _hocon_fault SYNTAX "$1" "unterminated expression: '}' missing"
            return 1
        fi
        start=$k end=-1
        while (( k < ${#_ht} )); do
            if [[ ${_ht:k:1} == "}" ]]; then end=$k; break; fi
            if [[ ${_ht:k:1} == "{" ]]; then
                if ! _hocon_reference_end "$_ht" "$k"; then
                    _hocon_place_at "$_hi_line" "$k"
                    _hocon_fault SYNTAX "$REPLY" "'{' opens no name: '}' missing"
                    _hocon_skip_line; return 1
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
        _hocon_skip_line; k=0
    done
    local _hdi=0 _hdfault=0 _hname_key
    local -a _hname_path
    local _hpl_raw=2 _hpl_line=0 _hpl_col=0 _hpl_begin=$1 _hnext
    _hocon_d_blank
    if (( _hdi >= ${#_hdx} )); then _hocon_d_fault "$_hdi" "an expression is empty"; return 1; fi
    _hocon_d_expression || return 1
    local value=$REPLY
    _hocon_d_blank
    if (( _hdi < ${#_hdx} )); then _hocon_d_unexpected; return 1; fi
    _hocon_node int "$value" "$1"
}

_hocon_d_fault() {
    #  RETURN: 1; the expression's first fault recorded at index '$1'.
    if (( ! _hdfault )); then _hocon_place "$1"; _hocon_fault SYNTAX "$REPLY" "$2"; fi
    _hdfault=1
    return 1
}

_hocon_d_blank() { while [[ ${_hdx:_hdi:1} == [$' \t\n'] ]]; do (( ++_hdi )); done; return 0; }

_hocon_d_unexpected() {
    #  RETURN: 1; the character here has no place (fault recorded).
    (( _hdi >= ${#_hdx} )) && { _hocon_d_fault "$_hdi" "the expression ends too early"; return 1; }
    [[ ${_hdx:_hdi:1} == / ]] && { _hocon_d_fault "$_hdi" "'/' does not exist here: there is no division"; return 1; }
    _hocon_char_at "$_hdx" "$_hdi"
    _hocon_d_fault "$_hdi" "'$REPLY' has no place in an expression"
}

_hocon_d_overflow() {
    #  RETURN: 1; the step at index '$1' left 64-bit signed (fault recorded).
    _hocon_d_fault "$1" "the expression leaves the 64-bit signed integers $_HOCON_RANGE_TEXT"
}

_hocon_d_expression() {
    #  RETURN: 0, REPLY = the value of a sum of terms; 1, faulty.
    #  THE EXPRESSION KEEPS ITS OWN STACK (python hwut_hocon, ruled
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
                            if (( right > 0 )); then (( acc[i] > _HOCON_INT64_MAX / right )) && overflow_f=1
                            else                     (( right < _HOCON_INT64_MIN / acc[i] )) && overflow_f=1
                            fi
                        elif (( acc[i] < 0 )); then
                            if (( right > 0 )); then (( acc[i] < _HOCON_INT64_MIN / right )) && overflow_f=1
                            elif (( right < 0 )); then (( right < _HOCON_INT64_MAX / acc[i] )) && overflow_f=1
                            fi
                        fi
                        (( overflow_f )) && { _hocon_d_overflow "${at[i]}"; return 1; }
                        acc[i]=$(( acc[i] * right ))
                    else
                        right=$v
                        if [[ ${op[i]} == - ]]; then
                            if (( right == _HOCON_INT64_MIN )); then
                                (( acc[i] >= 0 )) && { _hocon_d_overflow "${at[i]}"; return 1; }
                                right=""
                                acc[i]=$(( acc[i] - _HOCON_INT64_MIN ))
                            else
                                right=$(( -right ))
                            fi
                        fi
                        if [[ -n $right ]]; then
                            if (( (right > 0 && acc[i] > _HOCON_INT64_MAX - right) || (right < 0 && acc[i] < _HOCON_INT64_MIN - right) )); then
                                _hocon_d_overflow "${at[i]}"; return 1
                            fi
                            acc[i]=$(( acc[i] + right ))
                        fi
                    fi
                    _hocon_d_blank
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
                    (( v == _HOCON_INT64_MIN )) && { _hocon_d_overflow "$right"; return 1; }
                    v=$(( -v ))
                fi ;;
            bracket)
                unset 'rule[i]' 'phase[i]' 'op[i]' 'at[i]' 'acc[i]'; (( --n ))
                _hocon_d_blank
                [[ ${_hdx:_hdi:1} == ")" ]] || { _hocon_d_fault "$_hdi" "'(' is not closed: ')' missing"; return 1; }
                (( ++_hdi )) ;;
        esac
        (( factor_f )) || continue
        #  A FACTOR: '+' or '-' and a factor, '(' a sum ')', or a leaf.
        while true; do
            _hocon_d_blank
            (( _hdi >= ${#_hdx} )) && { _hocon_d_unexpected; return 1; }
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
            _hocon_d_leaf || return 1
            v=$REPLY
            break
        done
    done
    REPLY=$v
}

_hocon_d_leaf() {
    #  RETURN: 0, REPLY = the value of the factor here that is no sign and
    #             no '(' -- a '{name}' or an integer literal; 1, faulty.
    local at=$_hdi c=${_hdx:_hdi:1} raw
    if [[ $c == "{" ]]; then
        if ! _hocon_name_at "$_hdx" "$at"; then _hdi=$_hnext; _hdfault=1; return 1; fi
        _hdi=$_hnext
        local name=$REPLY
        if ! _hocon_lookup "$name"; then
            _hocon_d_fault "$at" "'{$name}': no key '$_hname_key' stands above, in this file"; return 1
        fi
        if [[ ${_hk[REPLY]} != int ]]; then
            _hocon_kind_text "$REPLY"
            _hocon_d_fault "$at" "'{$name}' holds $REPLY; an expression computes with integers only"; return 1
        fi
        REPLY=${_hv[REPLY]}; return 0
    fi
    raw=${_hdx:_hdi}; raw=${raw%%[!A-Za-z0-9_.]*}
    [[ -z $raw ]] && { _hocon_d_unexpected; return 1; }
    (( _hdi += ${#raw} ))
    _hocon_number "$raw"
    case $? in
        1) _hocon_d_fault "$at" "'$raw' is no integer"; return 1 ;;
        2) _hocon_d_fault "$at" "$REPLY"; return 1 ;;
    esac
    [[ $_hocon_kind == float ]] && { _hocon_d_fault "$at" "'$raw' is a float; an expression computes with integers only"; return 1; }
    return 0
}

_hocon_bare() {
    #  RETURN: 0, REPLY = the scalar node of the bare token at the cursor --
    #             a boolean, a number, a spelling of nothing -- at the
    #             position '$1';
    #          1, the token is none of those (fault recorded): a string
    #             value is written in double quotes.
    #  '$2' 1: an empty value is a fault (inside a list), not null.
    local position=$1 in_list_f=$2 raw after blank_end
    [[ ${_ht:_hi_col} =~ $_HOCON_TOKEN_RE ]]; raw=${BASH_REMATCH[0]}
    #  A SIGN STANDING APART from its digits: '- 0.12'. Where nothing but
    #  blanks lies between it and a number, and the two make ONE number,
    #  they are one ('- -0.12' makes none).
    if [[ $raw == [-+] ]]; then
        local rest=${_ht:_hi_col+1}
        local blank=${rest%%[!$' \t']*}
        blank_end=$(( _hi_col + 1 + ${#blank} ))
        [[ ${_ht:blank_end} =~ $_HOCON_TOKEN_RE ]]; after=${BASH_REMATCH[0]}
        if [[ -n $after ]] && { _hocon_number "$after"; (( $? != 1 )); } \
                           && { _hocon_number "$raw$after"; (( $? != 1 )); }; then
            _hi_col=$(( blank_end + ${#after} ))
            if [[ $_hocon_kind == range ]]; then
                _hocon_fault SYNTAX "$position" "$REPLY"
                return 1
            fi
            _hocon_node "${_hocon_kind}" "$REPLY" "$position"
            return 0
        fi
    fi
    if [[ $raw == '${'* ]]; then
        _hocon_position
        _hocon_fault REFUSED "$REPLY" "substitutions '\${...}' do not exist here"
        _hocon_skip_entry '}]'
        return 1
    fi
    [[ $raw == *//* ]] && raw=${raw%%//*}
    local begin=$_hi_col
    (( _hi_col += ${#raw} ))
    if [[ -z $raw ]]; then
        #  NO VALUE STANDS HERE, in a list or behind a key: an empty value is
        #  no 'null' (python hwut_hocon, 2026-12-20).
        _hocon_what_it_is "${_ht:_hi_col:1}"
        _hocon_fault SYNTAX "$position" "expected a value, found $REPLY"
        _hocon_skip_unquoted
        return 1
    fi
    case $raw in
        null)  _hocon_node NoneType "" "$position"; return 0 ;;
        true)  _hocon_node bool True "$position";   return 0 ;;
        false) _hocon_node bool False "$position";  return 0 ;;
        #  WORDS THAT ARE NO VALUE ANY MORE (intend/61 o-10, ruled 2026-12-19):
        #  'yes' and 'no' -- the Norway problem -- and the other spellings of
        #  nothing, each refused with its remedy.
        yes)   _hocon_fault SYNTAX "$position" "'yes' is no value here: write true"; _hocon_skip_unquoted; return 1 ;;
        no)    _hocon_fault SYNTAX "$position" "'no' is no value here: write false"; _hocon_skip_unquoted; return 1 ;;
        nil|none|nihil) _hocon_fault SYNTAX "$position" "'$raw' is no value here: write null"; _hocon_skip_unquoted; return 1 ;;
    esac
    if ! _hocon_number "$raw"; then
        if [[ $_hocon_kind == range ]]; then
            _hocon_fault SYNTAX "$position" "$REPLY"
            _hocon_skip_unquoted
        else
            #  WHAT HOCON READS AS ONE UNQUOTED STRING is one fault, named whole.
            _hocon_skip_unquoted
            local shown=${_ht:begin:_hi_col-begin}
            shown=${shown%"${shown##*[!$' \t']}"}
            _hocon_fault SYNTAX "$position" "a string is written in double quotes: \"$shown\""
        fi
        return 1
    fi
    _hocon_node "$_hocon_kind" "$REPLY" "$position"
}

_hocon_number() {
    #  RETURN: 0, REPLY = the number the text '$1' spells, in whatever radix
    #             it spells it, as a decimal ('int') or as written without
    #             '_' ('float') -- the kind in '_hocon_kind';
    #          2, it spells a number no value holds: '_hocon_kind' is
    #             'range', REPLY the fault's message (intend/61);
    #          1, the text spells no number.
    local raw=$1 body=$1 sign=""
    [[ $raw == [-+]* ]] && body=${raw:1}
    [[ $raw == -* ]] && sign=-
    local prefix=${body:0:2}
    _hocon_kind=int
    if [[ $prefix == 0[rR] ]]; then
        _hocon_roman "${body:2}" || return 1
        _hocon_signed "$sign" "$REPLY"
        return 0
    fi
    if [[ -n $prefix && -n ${_HOCON_RADIX[$prefix]+x} ]]; then
        local radix=${_HOCON_RADIX[$prefix]} digits=${body:2}
        #  '_' between digits only: none first, none last, never two.
        [[ -z $digits || $digits == _* || $digits == *_ || $digits == *__* ]] && return 1
        digits=${digits//_/}
        [[ -z $digits || $digits == *[!${_HOCON_RADIX_DIGITS[$radix]}]* ]] && return 1
        #  MORE THAN 64 BITS: counted on the digits, leading zeros dropped.
        local bare=${digits#"${digits%%[!0]*}"}
        if (( radix == 16 && ${#bare} > 16 || radix == 2 && ${#bare} > 64 \
              || radix == 8 && (${#bare} > 22 || ${#bare} == 22 && ${bare:0:1} > 1) )); then
            _hocon_kind=range; REPLY="'$raw' has more than 64 bits"; return 2
        fi
        #  A 64-BIT PATTERN: bash's arithmetic reads it in two's complement.
        local pattern=$(( $radix#${bare:-0} ))
        if [[ $sign == - ]]; then
            if (( pattern == _HOCON_INT64_MIN )); then _hocon_range "$raw"; return 2; fi
            pattern=$(( -pattern ))
        fi
        REPLY=$pattern
        return 0
    fi
    [[ $raw =~ $_HOCON_DECIMAL_RE ]] || return 1
    local text=${raw//_/}
    if [[ $text == *[.eE]* ]]; then
        if awk -v s="$text" 'BEGIN { x = s + 0; exit !(x == 2 * x && x != 0) }'; then
            _hocon_kind=range; REPLY="'$raw' lies beyond the range of a float"; return 2
        fi
        _hocon_kind=float; REPLY=$text; return 0
    fi
    text=${text#[-+]}
    _hocon_signed "$sign" "$text"
    _hocon_in_range "$REPLY" || { _hocon_range "$raw"; return 2; }
    return 0
}

_hocon_range() {
    #  RETURN: 0; '_hocon_kind' is 'range', REPLY the fault's message for the
    #          text '$1' beyond 64-bit signed.
    _hocon_kind=range
    REPLY="'$1' lies beyond the 64-bit signed integers $_HOCON_RANGE_TEXT"
}

_hocon_in_range() {
    #  RETURN: 0, the decimal integer '$1' (Python's form: no leading zero)
    #             lies in 64-bit signed; 1 else -- compared as digits, before
    #             bash's arithmetic could wrap it.
    local digits=${1#-} limit=$_HOCON_INT64_MAX
    [[ $1 == -* ]] && limit=${_HOCON_INT64_MIN#-}
    (( ${#digits} < ${#limit} )) && return 0
    (( ${#digits} > ${#limit} )) && return 1
    [[ ! $digits > $limit ]]
}

_hocon_signed() {
    #  RETURN: 0, REPLY = the decimal digits '$2' as Python prints the int:
    #             leading zeros dropped, the sign '$1' ('-' or '') kept
    #             unless the value is 0.
    local digits=${2#"${2%%[!0]*}"}
    if [[ -z $digits ]]; then REPLY=0; else REPLY=$1$digits; fi
}

_hocon_radix_decimal() {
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

_hocon_roman() {
    #  RETURN: 0, REPLY = the number the roman numeral '$1' spells;
    #          1, it is no roman numeral -- 'IIII' and 'VX' among them: the
    #             form is the strict one.
    [[ -n $1 && $1 =~ $_HOCON_ROMAN_RE ]] || return 1
    local total=0 previous=0 value i
    for (( i = ${#1} - 1; i >= 0; --i )); do
        value=${_HOCON_ROMAN_VALUE[${1:i:1}]}
        if (( value < previous )); then (( total -= value )); else (( total += value )); fi
        (( value > previous )) && previous=$value
    done
    REPLY=$total
}
