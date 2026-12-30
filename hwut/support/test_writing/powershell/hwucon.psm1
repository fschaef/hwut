# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#_____________________________________________________________________________
#
# PURPOSE: Parse HWUCON, the specification language, into the
#          ANNOTATED TREE -- the port of 'python/hwucon.py' (read
#          '../python/README-hwucon.txt'): every key, every value and
#          every block carries its file-relative position.
#
#     using module ../hwucon.psm1
#     $document, $faultList = [Hwucon]::Parse("a: 1`n", 'f.hocon')
#     $document, $faultList = [Hwucon]::Parse([System.IO.File]::ReadAllBytes($path), 'rig.conf')
#
# 'Parse' READS A STRING, BYTES OR A STREAM (README H-67): bytes are those of
# a text file -- UTF-8, with or without its mark, or UTF-16 behind its mark;
# a line ends by LF, CR LF or CR. NOTHING IS REFUSED BUT BY A FAULT: bytes
# that are no text are one fault (H-84); a reading that cannot be is one of
# the kind READING, at no place. Then, and where the room for faults is full,
# the document is empty.
#     $document.Get('a').node.value;  "$($faultList[0])"   # 'f.hocon:3:5: SYNTAX: ...'
#
# VARIANTS AND SYMBOL TABLES (README of 'hwut/hwucon/', sections 5 and 16):
#
#     $reading = [HwuconReading]::new(@('OS.WINDOWS'), @([Hwucon]::SymbolTable([ordered]@{ test = 'a.py' })))
#     $document, $faultList = [Hwucon]::Parse($text, 'f.hocon', $reading)
#     $reading.triggered; $reading.seen; [Hwucon]::Givens($document)
#
# THE LANGUAGE, HWUCON ('hwut/hwucon/'): nested objects, lists, numbers
# (decimal, 0x, 0b, 0o, roman 0r, '_' between digits), 'true'/'false',
# 'null', '#' and '//' comments, ':' before a value (or a brace directly after
# a key), ',' or the line's end between two entries. A bare key is HOCON's
# unquoted text and a dot in it a path; a key in quotes is one key. A string
# value is written in
# double quotes; a text of several lines in triple quotes, laid out as a
# docstring ('inspect.cleandoc'). 'include', '${...}' and '+=' are REFUSED by
# name. The parser accumulates faults and recovers at the next line; it
# never throws.
#
# PYTHON'S TYPES IN .NET: an int is a [long] -- a [System.Numerics.BigInteger]
# where it is beyond (Python's ints have no bound) --, a float a [double], a
# bool a [bool], None $null. A ScalarNode carries 'py_type' ('str', 'int',
# 'float', 'bool', 'NoneType') and 'Repr()' writes the value as Python's '%r'
# does ('-1500.0' for the float, '42' for the int). Columns count code
# points, as Python's string indices do.
#
# THE NAMES are Python's: the classes Position, ParseFault, SourceLine,
# ScalarNode, ListNode, Entry, ObjectNode and the enum E_ParseFault keep
# theirs, fields too ('key_position', 'item_list', 'entry_list');
# 'parse' and 'cleandoc' are '[Hwucon]::Parse' and '[Hwucon]::Cleandoc',
# 'ObjectNode.get' and '.keys' are 'Get' and 'Keys'.
#_____________________________________________________________________________
Set-StrictMode -Version 3.0

<#
TEXT AS PYTHON PRINTS IT, what 'ScalarNode.Repr' needs of it: the parser
stands alone and uses no other module.
#>
class HwuconText {
    static hidden [System.Globalization.CultureInfo] $Invariant = [System.Globalization.CultureInfo]::InvariantCulture

    <#
    RETURN: string, 'x' as Python's 'repr(float)' writes it -- the shortest
            decimal reading back to the same double, fixed notation where the
            decimal point falls in (-4, 16], exponential with a signed
            two-digit-at-least exponent else; 'nan', 'inf', '-inf', '-0.0' as
            Python writes them.
    #>
    static [string] FloatRepr([double]$x) {
        if ([double]::IsNaN($x))              { return 'nan' }
        if ([double]::IsPositiveInfinity($x)) { return 'inf' }
        if ([double]::IsNegativeInfinity($x)) { return '-inf' }
        if ($x -eq 0.0) { if ([double]::IsNegative($x)) { return '-0.0' } else { return '0.0' } }
        $text = $x.ToString('R', [HwuconText]::Invariant)
        $m    = [regex]::Match($text, '^(-?)(\d+)(?:\.(\d+))?(?:E([-+]\d+))?$')
        $sign = $m.Groups[1].Value
        $int  = $m.Groups[2].Value
        $frac = $m.Groups[3].Value
        $exp  = if ($m.Groups[4].Success) { [int]$m.Groups[4].Value } else { 0 }
        #  value = 0.<digits> * 10^point
        $digits = $int + $frac
        $point  = $int.Length + $exp
        $lead   = $digits.Length - $digits.TrimStart('0').Length
        $digits = $digits.Substring($lead).TrimEnd('0')
        $point -= $lead
        if ($digits.Length -eq 0) { $digits = '0' }
        if ($point -gt -4 -and $point -le 16) {
            $n = $digits.Length
            if ($point -le 0)  { return $sign + '0.' + ('0' * (-$point)) + $digits }
            if ($point -ge $n) { return $sign + $digits + ('0' * ($point - $n)) + '.0' }
            return $sign + $digits.Substring(0, $point) + '.' + $digits.Substring($point)
        }
        $mantissa = if ($digits.Length -gt 1) { $digits.Substring(0, 1) + '.' + $digits.Substring(1) } else { $digits }
        $e        = $point - 1
        $esign    = if ($e -lt 0) { '-' } else { '+' }
        return $sign + $mantissa + 'e' + $esign + ([Math]::Abs($e)).ToString('00')
    }

    <#
    RETURN: bool, $true where the code point 'n' is one Python's
            'str.isprintable' refuses -- Unicode categories Other (Cc, Cf,
            Cs, Co, Cn) and Separator (Zs, Zl, Zp), the blank excepted --
            by .NET's Unicode tables; $false else.
    #>
    static hidden [bool] NotPrintable([int]$n) {
        if ($n -eq 0x20) { return $false }
        if ($n -ge 0xD800 -and $n -le 0xDFFF) { return $true }
        $category = [System.Globalization.CharUnicodeInfo]::GetUnicodeCategory($n)
        switch ($category) {
            'Control'            { return $true }
            'Format'             { return $true }
            'Surrogate'          { return $true }
            'PrivateUse'         { return $true }
            'OtherNotAssigned'   { return $true }
            'SpaceSeparator'     { return $true }
            'LineSeparator'      { return $true }
            'ParagraphSeparator' { return $true }
        }
        return $false
    }

    <#
    RETURN: string, the code points 'cp' in the quotes Python's repr chooses
            -- single, or double where they hold a single quote and no
            double one -- the backslash, that quote and what does not print
            escaped: '\n', '\t', '\r', and '\xNN', '\uNNNN', '\UNNNNNNNN'
            for what 'NotPrintable' names.
    #>
    static hidden [string] Quoted([int[]]$cp) {
        $hasSingle = $cp -contains 0x27
        $hasDouble = $cp -contains 0x22
        $quote = if ($hasSingle -and -not $hasDouble) { 0x22 } else { 0x27 }
        $sb = [System.Text.StringBuilder]::new()
        [void]$sb.Append([char]$quote)
        foreach ($n in $cp) {
            if     ($n -eq 0x5C)   { [void]$sb.Append('\\') }
            elseif ($n -eq $quote) { [void]$sb.Append('\').Append([char]$quote) }
            elseif ($n -eq 0x0A)   { [void]$sb.Append('\n') }
            elseif ($n -eq 0x09)   { [void]$sb.Append('\t') }
            elseif ($n -eq 0x0D)   { [void]$sb.Append('\r') }
            elseif ([HwuconText]::NotPrintable($n)) {
                if     ($n -lt 0x100)   { [void]$sb.Append('\x').Append($n.ToString('x2')) }
                elseif ($n -lt 0x10000) { [void]$sb.Append('\u').Append($n.ToString('x4')) }
                else                    { [void]$sb.Append('\U').Append($n.ToString('x8')) }
            }
            else { [void]$sb.Append([char]::ConvertFromUtf32($n)) }
        }
        [void]$sb.Append([char]$quote)
        return $sb.ToString()
    }

    <#
    RETURN: int[], the code points of 's' -- a surrogate pair is one code
            point, a lone surrogate stands as itself (Python's 'surrogateescape'
            view of it).
    #>
    static hidden [int[]] CodePoints([string]$s) {
        $list = [System.Collections.Generic.List[int]]::new()
        for ($i = 0; $i -lt $s.Length; $i++) {
            if ([char]::IsHighSurrogate($s[$i]) -and $i + 1 -lt $s.Length -and [char]::IsLowSurrogate($s[$i + 1])) {
                $list.Add([char]::ConvertToUtf32($s[$i], $s[$i + 1])); $i++
            } else {
                $list.Add([int]$s[$i])
            }
        }
        return $list.ToArray()
    }

    <#
    RETURN: string, 's' as Python's 'repr(str)' writes it; "''" for $null.
    #>
    static [string] StrRepr([string]$s) {
        if ($null -eq $s) { $s = '' }
        return [HwuconText]::Quoted([HwuconText]::CodePoints($s))
    }
}

#  READING: what the text was to be read for cannot be; such a fault stands at
#  no place ('position' $null): 'file: READING: message'.
enum E_ParseFault { SYNTAX; REFUSED; READING }

<# The reading cannot be: raised and caught inside the module alone. #>
class HwuconRefused : System.Exception {
    HwuconRefused([string]$message) : base($message) {}
}

[NoRunspaceAffinity()]
class Position {
    [int] $line
    [int] $column

    <# RETURN: Position, one place in one file; 1-based, as an editor counts. #>
    Position([int]$line, [int]$column) { $this.line = $line; $this.column = $column }

    <# RETURN: string, 'line:column'. #>
    [string] ToString() { return "$($this.line):$($this.column)" }
}

[NoRunspaceAffinity()]
class ParseFault {
    [E_ParseFault] $kind
    [string]       $file
    [Position]     $position
    [string]       $message

    <# RETURN: ParseFault, one fault of the parse: 'kind', 'file', 'position', 'message'. #>
    ParseFault([E_ParseFault]$kind, [string]$file, [Position]$position, [string]$message) {
        $this.kind = $kind; $this.file = $file; $this.position = $position; $this.message = $message
    }

    <# RETURN: string, 'file:line:column: KIND: message'; 'file: KIND: message' for a fault at no place. #>
    [string] ToString() {
        if ($null -eq $this.position) { return "$($this.file): $($this.kind): $($this.message)" }
        return "$($this.file):$($this.position): $($this.kind): $($this.message)"
    }
}

[NoRunspaceAffinity()]
class SourceLine {
    [string] $text
    [int]    $line
    [int]    $column_offset

    <#
    RETURN: SourceLine, one line as the parser reads it, tied to where it
            stands on disk; 'column_offset' counts what was removed before
            'text' begins.
    #>
    SourceLine([string]$text, [int]$line, [int]$column_offset) {
        $this.text = $text; $this.line = $line; $this.column_offset = $column_offset
    }
}

[NoRunspaceAffinity()]
class ScalarNode {
    [object]   $value
    [Position] $position
    [string]   $py_type

    <#
    RETURN: ScalarNode, one scalar value -- [string], [long] (every integer
            is 64-bit signed, intend/61), [double], [bool] or $null -- at
            'position'; 'py_type' the type Python gives it.
    #>
    ScalarNode([object]$value, [Position]$position, [string]$py_type) {
        $this.value = $value; $this.position = $position; $this.py_type = $py_type
    }

    <# RETURN: string, the value as Python's '%r' writes it: "'text'", '42', '-1500.0', 'True', 'None'. #>
    <# RETURN: [uint64], the UNSIGNED reading of an integer -- its 64-bit two's complement pattern, -1 reads 18446744073709551615 (intend/61 o-6); $null where the value is no integer. #>
    [object] AsUnsigned64() {
        if ($this.py_type -cne 'int') { return $null }
        return [System.BitConverter]::ToUInt64([System.BitConverter]::GetBytes([long]$this.value), 0)
    }

    [string] Repr() {
        switch ($this.py_type) {
            'NoneType' { return 'None' }
            'bool'     { if ($this.value) { return 'True' } else { return 'False' } }
            'str'      { return [HwuconText]::StrRepr($this.value) }
            'float'    { return [HwuconText]::FloatRepr($this.value) }
        }
        return $this.value.ToString()
    }
}

[NoRunspaceAffinity()]
class ListNode {
    [object[]] $item_list
    [Position] $position

    <# RETURN: ListNode, one list of nodes at 'position'. #>
    ListNode([object[]]$item_list, [Position]$position) { $this.item_list = $item_list; $this.position = $position }
}

[NoRunspaceAffinity()]
class Entry {
    [string]   $key
    [Position] $key_position
    [object]   $node

    <# RETURN: Entry, one key with its value inside an object. #>
    Entry([string]$key, [Position]$key_position, [object]$node) { $this.key = $key; $this.key_position = $key_position; $this.node = $node }
}

[NoRunspaceAffinity()]
class ObjectNode {
    [Position] $position
    [System.Collections.Generic.List[Entry]] $entry_list
    # The object of its 'given { }' block (intend/61 o-7): keys that
    # templates and expressions name, no entries; $null, none.
    [ObjectNode] $private_keys
    # The variants a text -- or the symbol table made of it -- declares:
    # 'OS', 'OS.WINDOWS'.
    [string[]] $variants = @()

    <# RETURN: ObjectNode at 'position', no entries yet. #>
    ObjectNode([Position]$position) { $this.position = $position; $this.entry_list = [System.Collections.Generic.List[Entry]]::new() }

    <# RETURN: Entry, the entry named 'key' (compared by case); $null, no such entry. #>
    [Entry] Get([string]$key) {
        #  ORDINAL: '-ceq' compares by culture, and U+200D counts for nothing there
        #  -- 'a' and 'a<U+200D>' were one key (measured 2026-12-22).
        foreach ($entry in $this.entry_list) { if ([string]::Equals($entry.key, $key)) { return $entry } }
        return $null
    }

    <# RETURN: string[], the keys in written order. #>
    [string[]] Keys() { return [string[]]@(foreach ($entry in $this.entry_list) { $entry.key }) }
}

<#
WHAT A TEXT IS READ FOR (README of 'hwut/hwucon/', sections 5 and 16) and,
once it is read, what that made of it: 'triggered', the variants read for whose
section applied; 'seen', every variant the text holds a section for. Both sorted.
#>
[NoRunspaceAffinity()]
class HwuconReading {
    [string[]]     $variants
    [ObjectNode[]] $given
    [string[]]     $triggered = @()
    [string[]]     $seen      = @()
    [int]          $fault_max = 0       # THE ROOM FOR FAULTS: 0, for all; N, the first N and no document

    <# RETURN: HwuconReading for the variants named, without '@', at most one per namespace, and with the symbol tables 'given', the first looked at first. #>
    HwuconReading([string[]]$variants, [ObjectNode[]]$given) { $this.variants = $variants; $this.given = $given }
}

<#
What a name may be looked up in, and what is around it: an object of the text;
with 'key', the entry of a section read for it, 'object' its general value ($null,
none stands above); with 'handed_f', a symbol table handed in.
#>
[NoRunspaceAffinity()]
class HwuconScope {
    [HwuconScope] $outer
    [object]     $object
    [object]     $key
    [bool]       $handed_f

    <# RETURN: HwuconScope inside 'outer' ($null: the outermost). #>
    HwuconScope([HwuconScope]$outer, [object]$object, [object]$key, [bool]$handed_f) {
        $this.outer = $outer; $this.object = $object; $this.key = $key; $this.handed_f = $handed_f
    }
}

[NoRunspaceAffinity()]
class HwuconCursor {
    [object[]] $line_list
    [int]      $line_n
    [int]      $i_line
    [int]      $i_col
    [string]   $text
    [int]      $mute                    # > 0: a section's text read a second time
    [int]      $foreign_line = -1       # the line whose foreign character the entry read has named (H-83)

    <# RETURN: HwuconCursor at the first character of the SourceLine list 'line_list'. #>
    HwuconCursor([object[]]$line_list) {
        $this.line_list = $line_list
        $this.line_n    = $line_list.Count
        $this.i_line    = 0
        $this.i_col     = 0
        $this.text      = if ($line_list.Count -gt 0) { $line_list[0].text } else { '' }
    }

    <# RETURN: bool, $true where no character remains. #>
    [bool] AtEnd() { return $this.i_line -ge $this.line_n }

    <# RETURN: string, the character here (a whole code point); "`n" at the line's end; '' beyond the last line. #>
    [string] Peek() { return $this.Peek(0) }

    <#
    RETURN: string, the character 'ahead' code units from here on this line
            (a whole code point); "`n" at this line's end; '' beyond the last
            line.
    #>
    [string] Peek([int]$ahead) {
        if ($this.i_line -ge $this.line_n) { return '' }
        $i = $this.i_col + $ahead
        if ($i -ge $this.text.Length) { return "`n" }
        if ([char]::IsHighSurrogate($this.text[$i]) -and $i + 1 -lt $this.text.Length) { return $this.text.Substring($i, 2) }
        return [string]$this.text[$i]
    }

    <# RETURN: nothing. Steps 'n' code units WITHIN the current line. #>
    [void] Skip([int]$n) { $this.i_col += $n }

    <# RETURN: nothing. Steps over what is left of a faulty entry or value:
       to the beginning of the next line -- or, where it stands on this line,
       to the closer of 'closer_set' that closes what was open before the
       fault, outside a string. A fault in 'a { c++: 1 }' so leaves the brace
       to its object (reported 2026-12-20). An entry stops at '}' alone,
       which a body always takes; a value at ']' too, which its list takes. #>
    <# RETURN: nothing. Steps over the rest of a bare value that is no value --
       to the ',', the closer, the comment or the line's end that ends what
       HOCON would read as ONE unquoted string: 'a: xx 1' and the item
       '[1 zz]' say one fault, not two (2026-12-20). #>
    [void] SkipUnquoted() {
        $t = $this.text; $n = $t.Length; $k = $this.i_col; $depth = 0
        while ($k -lt $n) {
            $c = $t[$k]
            if ($c -ceq '"') {
                $k++
                while ($k -lt $n -and $t[$k] -cne '"') { if ($t[$k] -ceq '\') { $k += 2 } else { $k++ } }
                $k++
                continue
            }
            if ($c -ceq '#' -or ($c -ceq '/' -and $k + 1 -lt $n -and $t[$k + 1] -ceq '/')) { break }
            if ($c -ceq '{' -or $c -ceq '[') { $depth++ }
            elseif ($c -ceq '}' -or $c -ceq ']') { if ($depth -eq 0) { break }; $depth-- }
            elseif ($c -ceq ',' -and $depth -eq 0) { break }
            $k++
        }
        $this.i_col = [Math]::Min($k, $n)
    }

    [void] SkipEntry([string]$closer_set) {
        $t = $this.text; $n = $t.Length; $k = $this.i_col; $depth = 0
        while ($k -lt $n) {
            $c = $t[$k]
            if ($c -ceq '"') {
                $k++
                while ($k -lt $n -and $t[$k] -cne '"') { if ($t[$k] -ceq '\') { $k += 2 } else { $k++ } }
                $k++
                continue
            }
            if ($c -ceq '#' -or ($c -ceq '/' -and $k + 1 -lt $n -and $t[$k + 1] -ceq '/')) { break }
            if ($c -ceq '{' -or $c -ceq '[') { $depth++ }
            elseif ($c -ceq '}' -or $c -ceq ']') {
                if ($depth -eq 0 -and $closer_set.IndexOf($c) -ge 0) { $this.i_col = $k; return }
                $depth--
            }
            $k++
        }
        $this.SkipLine()
    }

    <# RETURN: nothing. Steps to the beginning of the next line. #>
    [void] SkipLine() {
        $this.i_line++
        $this.i_col = 0
        $this.text  = if ($this.i_line -lt $this.line_n) { $this.line_list[$this.i_line].text } else { '' }
    }

    <# RETURN: Position, file-relative, of the character at the cursor -- columns in code points. #>
    [Position] Position() {
        if ($this.i_line -ge $this.line_n) {
            if ($this.line_list.Count -eq 0) { return [Position]::new(1, 1) }
            $last = $this.line_list[$this.line_list.Count - 1]
            return [Position]::new($last.line, $last.column_offset + [Hwucon]::CodePointLength($last.text) + 1)
        }
        $line = $this.line_list[$this.i_line]
        return [Position]::new($line.line, $line.column_offset + [Hwucon]::CodePointLength($this.text.Substring(0, $this.i_col)) + 1)
    }
}

[NoRunspaceAffinity()]
class Hwucon {
    #  A CHARACTER THAT LOOKS LIKE A BLANK, OR LIKE NOTHING, IS NONE OF THEM
    #  (README H-83, ruled 2026-12-22): it ends a token and is a fault where it
    #  stands. One fixed list, the same in every parser, never '\s'.
    static hidden [string] $FOREIGN_SET    = '\u0001-\u0008\u000B-\u000C\u000E-\u001F\u007F-\u00A0' +
        '\u00AD-\u00AD\u061C-\u061C\u1680-\u1680\u2000-\u200B' +
        '\u200E-\u200F\u2028-\u202F\u205F-\u2060\u2066-\u2069' +
        '\u3000-\u3000\uFEFF-\uFEFF'
    static hidden [regex] $FOREIGN_RE      = [regex]::new('\G[' + [Hwucon]::FOREIGN_SET + ']', 'Compiled')
    static hidden [regex] $TOKEN_RE        = [regex]::new('\G[^ \t{}\[\]=,:"#' + [Hwucon]::FOREIGN_SET + ']*', 'Compiled')   # A BLANK IS ' ' OR TAB (2026-12-20)
    static hidden [regex] $QUOTED_PLAIN_RE = [regex]::new('\G([^"\\\n]*)"', 'Compiled')
    static hidden [regex] $DECIMAL_RE      = [regex]::new('^[-+]?(?:[0-9](?:_?[0-9])*(?:\.(?:[0-9](?:_?[0-9])*)?)?|\.[0-9](?:_?[0-9])*)(?:[eE][-+]?[0-9](?:_?[0-9])*)?$', 'Compiled')
    static hidden [regex] $ROMAN_RE        = [regex]::new('^M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})$', 'Compiled')
    static hidden [regex] $VARIANT_NAME_RE = [regex]::new('\G[A-Za-z0-9_]*', 'Compiled')
    static hidden [regex] $VARIANT_PATH_RE = [regex]::new('\G(?:[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)*)?', 'Compiled')
    static hidden [object] $NOT_A_TOKEN    = [object]::new()     # a bare token that is none: an unquoted string
    static hidden [string] $OPERATOR_SET   = '+-*/!%&|^~<>='
    #  A BARE KEY FOLLOWS HOCON'S UNQUOTED TEXT (intend/61 o-10, ruled
    #  2026-12-19): none of these characters, no '//', no line end; a blank
    #  INSIDE it is part of the key.
    static hidden [string] $KEY_STOP       = '$"{}[]:=,+#`^?!@*&\'
    static hidden [string] $DELIMITER_SET  = ',:;[]{}()'
    static hidden [string] $RANGE_TEXT     = "($([long]::MinValue) .. $([long]::MaxValue))"

    <# RETURN: bool, 'text' is not empty and every character is in 'set'. #>
    static hidden [bool] AllIn([string]$text, [string]$set) {
        if (-not $text) { return $false }
        foreach ($c in $text.ToCharArray()) { if ($set.IndexOf($c) -lt 0) { return $false } }
        return $true
    }

    <# RETURN: string, 'text' named as what it is where a key was expected. #>
    static hidden [string] WhatItIs([string]$text) {
        if ($text -ceq '$')                                   { return "the template sign '`$'" }
        if ([Hwucon]::AllIn($text, [Hwucon]::OPERATOR_SET))    { return "the operator '$text'" }
        if ([Hwucon]::AllIn($text, [Hwucon]::DELIMITER_SET))   { return "the delimiter '$text'" }
        return "'$text'"
    }

    <# RETURN: Position of character index 'i' of source line 'line' -- columns in code points. #>
    static hidden [Position] PlaceAt([object]$line, [int]$i) {
        return [Position]::new($line.line, $line.column_offset + [Hwucon]::CodePointLength($line.text.Substring(0, [Math]::Min($i, $line.text.Length))) + 1)
    }

    <# RETURN: int, the number of code points of 's'. #>
    static [int] CodePointLength([string]$s) {
        $n = $s.Length
        foreach ($c in $s.ToCharArray()) { if ([char]::IsLowSurrogate($c)) { $n-- } }
        return $n
    }

    <# RETURN: string, the bare key that begins at 'i' -- HOCON's unquoted text: up to the first character of KEY_STOP, a foreign one, a '//' or the line's end, blanks at its end dropped; empty where none begins there. #>
    static hidden [string] BareKey([string]$text, [int]$i) {
        $i = [Math]::Min($i, $text.Length)
        $k = $i
        while ($k -lt $text.Length -and [Hwucon]::KEY_STOP.IndexOf($text[$k]) -lt 0 -and -not [Hwucon]::ForeignF($text, $k) -and -not ($text[$k] -ceq '/' -and $k + 1 -lt $text.Length -and $text[$k + 1] -ceq '/')) { $k++ }
        while ($k -gt $i -and ($text[$k - 1] -ceq ' ' -or $text[$k - 1] -ceq "`t")) { $k-- }
        return $text.Substring($i, $k - $i)
    }

    <# RETURN: string, the run of token characters in 'text' from index 'i' on (possibly empty). #>
    static hidden [string] TokenAt([string]$text, [int]$i) { return [Hwucon]::TOKEN_RE.Match($text, $i).Value }

    <#
    RETURN: object[], @(ObjectNode, ParseFault[]) -- the document, every
            entry of the outermost level (possibly empty), and every fault
            found (empty on a clean parse). 'file' names the file for
            faults; nothing is opened by it. Never throws on any text.

    'source' IS WHAT IS READ (README H-67, H-84): a [string], the text; a
    [byte[]], the bytes of a text file -- UTF-8, with or without its mark, or
    UTF-16 behind its mark; a [System.IO.Stream], read from where it stands to
    its end and not closed. A line ends by LF, CR LF or CR.
    #>
    static [object[]] Parse([object]$source, [string]$file) {
        return [Hwucon]::Parse($source, $file, [HwuconReading]::new(@(), @()))
    }

    <#
    RETURN: object[], as 'Parse' of two arguments, the text read for 'reading',
            whose 'triggered' and 'seen' are filled in.
            THE DOCUMENT IS EMPTY where the reading did not reach the text's
            end: the bytes are no text; 'reading' names no variant, two of
            one namespace, or one that neither the text nor a symbol table
            handed in declares (one fault of the kind READING, at no place);
            or the room for faults, 'reading.fault_max', is full. A text
            that declares nothing reads as it stands, whatever is named.
            POWERSHELL READS TO THE END AND THEN CUTS to the room for faults.
    THROWS: ArgumentException, 'source' is neither string, bytes nor stream.
    #>
    static [object[]] Parse([object]$source, [string]$file, [HwuconReading]$reading) {
        $nothing = [ObjectNode]::new([Position]::new(1, 1))
        if ($source -is [System.IO.Stream]) {
            $held = [System.IO.MemoryStream]::new()
            $source.CopyTo($held)
            $source = $held.ToArray()
        }
        if ($source -is [byte[]]) {
            $data   = [byte[]]$source
            $wide_f = $data.Length -ge 2 -and (($data[0] -eq 0xFF -and $data[1] -eq 0xFE) -or ($data[0] -eq 0xFE -and $data[1] -eq 0xFF))
            $big_f  = $wide_f -and $data[0] -eq 0xFE
            $begin  = if ($wide_f) { 2 } elseif ($data.Length -ge 3 -and $data[0] -eq 0xEF -and $data[1] -eq 0xBB -and $data[2] -eq 0xBF) { 3 } else { 0 }
            $bad    = if ($wide_f) { [Hwucon]::FirstNoUtf16($data, $begin, $big_f) } else { [Hwucon]::FirstNoUtf8($data, $begin) }
            $form   = if (-not $wide_f) { [System.Text.Encoding]::UTF8 } elseif ($big_f) { [System.Text.Encoding]::BigEndianUnicode } else { [System.Text.Encoding]::Unicode }
            if ($bad -ge 0) {
                $before = [regex]::Split($form.GetString($data, $begin, $bad - $begin), "\r\n|\r|\n")
                $last   = $before[$before.Length - 1]
                $column = 1
                foreach ($c in $last.ToCharArray()) { if (-not [char]::IsLowSurrogate($c)) { $column++ } }
                $what   = if ($wide_f) { 'UTF-16' } else { 'UTF-8' }
                return @($nothing, @([ParseFault]::new('SYNTAX', $file, [Position]::new($before.Length, $column), "no $what stands here")))
            }
            $source = $form.GetString($data, $begin, $data.Length - $begin)
        }
        if ($source -isnot [string]) {
            throw [System.ArgumentException]::new("'Parse' reads a string, bytes or a stream")
        }
        $text = [string]$source
        #  A BYTE ORDER MARK before the text is no part of it (ruled 2026-12-20).
        if ($text.StartsWith([string][char]0xFEFF, [System.StringComparison]::Ordinal)) { $text = $text.Substring(1) }
        $part_list = [regex]::Split($text, "\r\n|\r|\n")
        $line_list = [object[]]::new($part_list.Length)
        for ($i = 0; $i -lt $part_list.Length; $i++) { $line_list[$i] = [SourceLine]::new($part_list[$i], $i + 1, 0) }
        $result = $null
        try   { $result = [Hwucon]::ParseLines($line_list, $file, $reading) }
        catch [HwuconRefused] { return @($nothing, @([ParseFault]::new('READING', $file, $null, $_.Exception.Message))) }
        $fault_list = [ParseFault[]]$result[1]
        if ($reading.fault_max -gt 0 -and $fault_list.Length -ge $reading.fault_max) {
            #  THE ROOM FOR FAULTS IS FULL (intend/67 o-17): what stands is of a text cut short.
            return @($nothing, [ParseFault[]]@($fault_list[0..($reading.fault_max - 1)]))
        }
        return $result
    }

    <# RETURN: int, the index of the first byte of 'data' from 'i' on that is no UTF-8 -- a byte that begins no code point, a sequence cut short, one longer than its value needs, half a surrogate pair, a value beyond U+10FFFF; -1, every byte fits. #>
    static hidden [int] FirstNoUtf8([byte[]]$data, [int]$i) {
        $least = @(0, 0, 0x80, 0x800, 0x10000)
        while ($i -lt $data.Length) {
            $lead = [int]$data[$i]
            if ($lead -lt 0x80) { $i++; continue }
            $length = if (($lead -band 0xE0) -eq 0xC0) { 2 } elseif (($lead -band 0xF0) -eq 0xE0) { 3 } elseif (($lead -band 0xF8) -eq 0xF0) { 4 } else { 0 }
            if ($length -eq 0 -or $i + $length -gt $data.Length) { return $i }
            $code = $lead -band (0xFF -shr ($length + 1))
            for ($k = 1; $k -lt $length; $k++) {
                if (($data[$i + $k] -band 0xC0) -ne 0x80) { return $i }
                $code = $code * 64 + ($data[$i + $k] -band 0x3F)
            }
            if ($code -lt $least[$length] -or $code -gt 0x10FFFF -or ($code -ge 0xD800 -and $code -le 0xDFFF)) { return $i }
            $i += $length
        }
        return -1
    }

    <# RETURN: int, the index of the first byte of 'data' from 'i' on that is no UTF-16 of the byte order 'big_f' says -- half a unit, half a surrogate pair; -1, every byte fits. #>
    static hidden [int] FirstNoUtf16([byte[]]$data, [int]$i, [bool]$big_f) {
        while ($i -lt $data.Length) {
            if ($i + 2 -gt $data.Length) { return $i }
            $high = if ($big_f) { $data[$i] * 256 + $data[$i + 1] } else { $data[$i + 1] * 256 + $data[$i] }
            if ($high -lt 0xD800 -or $high -gt 0xDFFF) { $i += 2; continue }
            if ($high -gt 0xDBFF -or $i + 4 -gt $data.Length) { return $i }
            $low = if ($big_f) { $data[$i + 2] * 256 + $data[$i + 3] } else { $data[$i + 3] * 256 + $data[$i + 2] }
            if ($low -lt 0xDC00 -or $low -gt 0xDFFF) { return $i }
            $i += 4
        }
        return -1
    }

    <#
    RETURN: object[], the lines read for 'reading', whose 'triggered' and
            'seen' are filled in.
    THROWS: HwuconRefused, inside the module alone: the reading cannot be.
    #>
    static hidden [object[]] ParseLines([object[]]$line_list, [string]$file, [HwuconReading]$reading) {
        $names = [Hwucon]::NamesChecked($reading.variants)
        $parse    = [HwuconParse]::new($line_list, $file, $names, $reading)
        $document = $parse.Document()
        if ($parse.declared.Count -gt 0) {
            foreach ($name in $names) {
                if ($parse.declared.Contains($name)) { continue }
                throw [HwuconRefused]::new("'$name' is not declared by the text or a symbol table handed in; declared: " + [Hwucon]::AtList($parse.declared))
            }
        }
        #  TWO READINGS (README H-73): the first finds where the sections that
        #  apply stand; where none does, it is the answer. The second puts each
        #  section's entry where the general one stands, so that every relation
        #  below it reads the variant's value.
        $answer = $parse
        if ($parse.PicksThatStand()) {
            $answer = [HwuconParse]::new($line_list, $file, $names, $reading)
            $answer.apply_f = $true; $answer.picks = $parse.picks; $answer.paths = $parse.paths
            $document = $answer.Document()
        }
        $reading.triggered = [Hwucon]::Sorted($parse.triggered)
        $reading.seen      = [Hwucon]::Sorted($parse.seen)
        return @($document, $answer.fault_list.ToArray())
    }

    <# RETURN: ObjectNode, the SYMBOL TABLE of the text 'document' came from (README H-75): the keys of its outermost 'given { }' block, and in 'variants' those it declares; $null, it states neither. #>
    static [ObjectNode] Givens([ObjectNode]$document) {
        $table = $document.private_keys
        if ($null -eq $table) {
            if ($document.variants.Count -eq 0) { return $null }
            $table = [ObjectNode]::new($document.position)
        }
        $table.variants = $document.variants
        return $table
    }

    <# RETURN: ObjectNode, a symbol table of plain values -- $null, [bool], an integer, [double], [string] -- every node at 1:1. #>
    static [ObjectNode] SymbolTable([System.Collections.IDictionary]$values) {
        $at    = [Position]::new(1, 1)
        $table = [ObjectNode]::new($at)
        foreach ($key in $values.Keys) {
            $value = $values[$key]
            $type  = if ($null -eq $value) { 'NoneType' } elseif ($value -is [bool]) { 'bool' } elseif ($value -is [double]) { 'float' }
                     elseif ($value -is [string]) { 'str' } else { $value = [long]$value; 'int' }
            $table.entry_list.Add([Entry]::new([string]$key, $at, [ScalarNode]::new($value, $at, $type)))
        }
        return $table
    }

    <# RETURN: string[], the names sorted by their code units, each once. #>
    static hidden [string[]] Sorted([System.Collections.Generic.IEnumerable[string]]$names) {
        $set = [System.Collections.Generic.SortedSet[string]]::new([System.StringComparer]::Ordinal)
        foreach ($name in $names) { [void]$set.Add($name) }
        return [string[]]@($set)
    }

    <# RETURN: string[], the names sorted, each once. THROWS: ArgumentException, one is no variant with its namespace, or two lie in one namespace. #>
    static hidden [string[]] NamesChecked([string[]]$variants) {
        if ($null -eq $variants) { return @() }
        $names = [Hwucon]::Sorted($variants)
        for ($i = 0; $i -lt $names.Length; $i++) {
            $name = $names[$i]; $namespace = [Hwucon]::NamespaceOf($name)
            if ($namespace -ceq $name -or [Hwucon]::VariantPath($name, 0) -cne $name) {
                throw [HwuconRefused]::new("'$name' names no variant: a variant is '<NAMESPACE>.<NAME>', without '@'")
            }
            for ($k = 0; $k -lt $i; $k++) {
                if ([Hwucon]::NamespaceOf($names[$k]) -cne $namespace) { continue }
                throw [HwuconRefused]::new("'$($names[$k])' and '$name' lie in one namespace, '$namespace': a reading selects one variant of a namespace")
            }
        }
        return $names
    }

    <# RETURN: string, what stands before the last dot of the variant's name; all of it, where it has none. #>
    static hidden [string] NamespaceOf([string]$name) {
        $k = $name.LastIndexOf('.')
        if ($k -lt 0) { return $name }
        return $name.Substring(0, $k)
    }

    <# RETURN: string, the letters, digits and '_' that stand from 'i' on. #>
    static hidden [string] VariantName([string]$text, [int]$i) { return [Hwucon]::VARIANT_NAME_RE.Match($text, [Math]::Min($i, $text.Length)).Value }

    <# RETURN: string, the names parted by dots that stand from 'i' on -- 'OS.WINDOWS' of 'OS.WINDOWS {'; '' where none does. #>
    static hidden [string] VariantPath([string]$text, [int]$i) { return [Hwucon]::VARIANT_PATH_RE.Match($text, [Math]::Min($i, $text.Length)).Value }

    <# RETURN: string, the variants among 'names' -- no namespace alone --, '@' before each, ', ' between them. #>
    static hidden [string] AtList([object]$names) { return @(foreach ($name in $names) { if ($name.IndexOf('.') -ge 0) { "@$name" } }) -join ', ' }

    <# RETURN: string, the fault for the name 'shown' that no key answers, naming the symbol tables handed in where the parse has any. #>
    static [string] NoKey([string]$shown, [string[]]$path, [HwuconScope]$scope) {
        while ($null -ne $scope -and -not $scope.handed_f) { $scope = $scope.outer }
        $tables = if ($null -ne $scope) { ', nor in the symbol tables handed in' } else { '' }
        return "'{$shown}': no key '$($path -join '.')' stands above, in this file$tables"
    }

    <# RETURN: nothing; a fault of 'kind' at 'position' appended. #>
    static hidden [void] Fault([System.Collections.Generic.List[ParseFault]]$fault_list, [E_ParseFault]$kind,
                               [string]$file, [Position]$position, [string]$message) {
        $fault_list.Add([ParseFault]::new($kind, $file, $position, $message))
    }

    <# RETURN: string, what follows a value on its line where it is no ',', line end, comment or 'closer'; $null, else. A BLANK NEVER SEPARATES (intend/61 o-10, ruled 2026-12-19). #>
    static hidden [object] RestOfLineFree([HwuconCursor]$cursor, [object]$closer) {
        $t = $cursor.text
        $k = [Hwucon]::BlankEnd($t, $cursor.i_col)
        if ($k -ge $t.Length -or $t[$k] -ceq '#' -or $t[$k] -ceq ',' -or ($t[$k] -ceq '/' -and $k + 1 -lt $t.Length -and $t[$k + 1] -ceq '/')) { return $null }
        $c = if ([char]::IsHighSurrogate($t[$k]) -and $k + 1 -lt $t.Length) { $t.Substring($k, 2) } else { [string]$t[$k] }
        if ($null -ne $closer -and $c -ceq $closer) { return $null }
        return $c
    }

    <# RETURN: nothing; "after <what> stands ',' or the line's end, not ..." recorded where the stray text begins. #>
    static hidden [void] SeparatorFault([HwuconCursor]$cursor, [string]$file, [System.Collections.Generic.List[ParseFault]]$fault_list, [string]$what, [string]$found) {
        $at = $cursor.Position()
        [Hwucon]::Fault($fault_list, 'SYNTAX', $file,
                       [Position]::new($at.line, $at.column + [Hwucon]::BlankEnd($cursor.text, $cursor.i_col) - $cursor.i_col),
                       "after $what stands ',' or the line's end, not $([Hwucon]::WhatItIs($found))")
    }

    <# RETURN: bool, nothing but blanks, a comment, or a ',', '}' or ']' follows 'i' on the line: a binder stands without its value. #>
    static hidden [bool] ValueMissing([string]$t, [int]$i) {
        $k = [Hwucon]::BlankEnd($t, $i)
        return $k -ge $t.Length -or '#,}]'.IndexOf($t[$k]) -ge 0 -or ($t[$k] -ceq '/' -and $k + 1 -lt $t.Length -and $t[$k + 1] -ceq '/')
    }

    <# RETURN: ObjectNode, the object the member 'name' of 'object_node' holds -- made, and empty, where none stands yet; $null, the member stands and holds no object (fault recorded). #>
    static hidden [object] MemberObject([ObjectNode]$object_node, [string]$name, [bool]$quoted_f, [string]$key,
                                        [Position]$key_position, [string]$file, [System.Collections.Generic.List[ParseFault]]$fault_list) {
        if ([string]::Equals($name, 'given') -and -not $quoted_f) {
            if ($null -eq $object_node.private_keys) { $object_node.private_keys = [ObjectNode]::new($key_position) }
            return $object_node.private_keys
        }
        $standing = $object_node.Get($name)
        if ($null -eq $standing) {
            $result = [ObjectNode]::new($key_position)
            $object_node.entry_list.Add([Entry]::new($name, $key_position, $result))
            return $result
        }
        if ($standing.node -is [ObjectNode]) { return $standing.node }
        [Hwucon]::Fault($fault_list, 'SYNTAX', $file, $key_position, "'$name' holds $([Hwucon]::KindText($standing.node)); '$key' cannot describe a member of it")
        return $null
    }

    <# RETURN: bool, the key 'key', which began at column 'key_col', is bound: the cursor stands before its value, or at the brace that binds without a sign; $false, it is not (fault recorded, the parse recovered). #>
    static hidden [bool] EntryBinder([HwuconCursor]$cursor, [string]$file, [System.Collections.Generic.List[ParseFault]]$fault_list, [string]$key, [int]$key_col) {
        $c = $cursor.Peek()
        if ($c -ceq ':') {
            $cursor.Skip(1)
            $foreign_f = [Hwucon]::StepForeign($cursor, $file, $fault_list)
            if ([Hwucon]::ValueMissing($cursor.text, $cursor.i_col)) {
                #  A BINDER WITH NO VALUE (intend/61 o-10): nothing is written 'null'.
                if (-not $foreign_f) { [Hwucon]::Fault($fault_list, 'SYNTAX', $file, $cursor.Position(), "a value is missing after ':'; nothing is written 'null'") }
                $k = [Hwucon]::BlankEnd($cursor.text, $cursor.i_col)
                if ($k -lt $cursor.text.Length -and ',}]'.IndexOf($cursor.text[$k]) -ge 0) { $cursor.i_col = $k } else { $cursor.SkipEntry('}') }
                return $false
            }
            [Hwucon]::SkipSpace($cursor)
        } elseif ($c -ceq '{') {
            #  a brace binds without a sign
        } elseif ($c -ceq '+' -and $cursor.Peek(1) -ceq '=') {
            [Hwucon]::Fault($fault_list, 'REFUSED', $file, $cursor.Position(), "'+=' does not exist here")
            $cursor.SkipEntry('}')
            return $false
        } elseif ($c -ceq '=') {
            #  ONLY ':' BINDS (intend/61 o-10, ruled 2026-12-19).
            [Hwucon]::Fault($fault_list, 'REFUSED', $file, $cursor.Position(), "'=' does not exist here: a key is bound with ':'")
            $cursor.SkipEntry('}')
            return $false
        } elseif ($c -and $c -cne "`n" -and $c.Length -eq 1 -and [Hwucon]::KEY_STOP.IndexOf($c) -ge 0 -and ',}]#'.IndexOf($c) -lt 0) {
            $written = ($cursor.text.Substring($key_col) -split '[:{=]', 2)[0].Trim([char[]]@(' ', "`t"))
            [Hwucon]::Fault($fault_list, 'SYNTAX', $file, $cursor.Position(), "'$c' cannot stand in a bare key: a key with it carries quotes: `"$written`"")
            $cursor.SkipEntry('}')
            return $false
        } else {
            [Hwucon]::Fault($fault_list, 'SYNTAX', $file, $cursor.Position(), "expected ':' or '{' after key '$key'")
            $cursor.SkipEntry('}')
            return $false
        }
        return $true
    }

    <# RETURN: string, the key; $null, no key stands here (fault recorded). #>
    static hidden [object] ParseKey([HwuconCursor]$cursor, [string]$file, [System.Collections.Generic.List[ParseFault]]$fault_list) {
        if ($cursor.Peek() -ceq '"') {
            $begin = $cursor.Position()
            if ($cursor.Peek(1) -ceq '"' -and $cursor.Peek(2) -ceq '"') {
                [Hwucon]::Fault($fault_list, 'SYNTAX', $file, $begin, "a text of several lines is no key: a key stands in one pair of double quotes")
                return $null
            }
            $key = [Hwucon]::ParseQuoted($cursor, $file, $fault_list)
            if ($null -ne $key -and $key.Length -eq 0) {
                [Hwucon]::Fault($fault_list, 'SYNTAX', $file, $begin, 'a key is not empty')
                return $null
            }
            return $key
        }
        $t = [Hwucon]::BareKey($cursor.text, $cursor.i_col)
        if (-not $t -or $t -ceq '$' -or [Hwucon]::AllIn($t, [Hwucon]::OPERATOR_SET)) {
            $shown = if ($t) { $t } else { $cursor.Peek().Trim() }
            [Hwucon]::Fault($fault_list, 'SYNTAX', $file, $cursor.Position(), "expected a key, found $([Hwucon]::WhatItIs($shown))")
            return $null
        }
        $cursor.Skip($t.Length)
        return $t
    }

    <#
    RETURN: object[], @(step, node, position) -- step 0, 'node' the value
            here, a scalar, or $null where nothing usable stands here (fault
            recorded); step 1, 2 or 3, a '{', '[' or '~[' opens an object, a
            list or a list relation, stepped over: the caller pushes its frame. 'in_list_f' says an
            empty value is a fault rather than null.
    #>
    static hidden [object[]] ValueBegin([HwuconCursor]$cursor, [string]$file,
                                        [System.Collections.Generic.List[ParseFault]]$fault_list, [bool]$in_list_f,
                                        [HwuconScope]$scope) {
        [Hwucon]::SkipSpace($cursor)
        $position = $cursor.Position()
        $c = $cursor.Peek()
        if ($c -ceq '{') { $cursor.Skip(1); return @(1, $null, $position) }
        if ($c -ceq '[') { $cursor.Skip(1); return @(2, $null, $position) }
        if ($c -ceq '~' -and $cursor.Peek(1) -ceq '[') { $cursor.Skip(2); return @(3, $null, $position) }
        $node = $null
        if ($c -ceq '$' -and $cursor.Peek(1) -ceq '"') { $node = [Hwucon]::ParseTemplate($cursor, $position, $file, $fault_list, $scope) }
        elseif ($c -ceq '!' -and $cursor.Peek(1) -ceq '{') { $node = [Hwucon]::ParseDerived($cursor, $position, $file, $fault_list, $scope) }
        elseif ($c -ceq '!' -and $cursor.Peek(1) -ceq '"') { $node = [Hwucon]::RefusedQuotedExpression($cursor, $position, $file, $fault_list) }
        elseif ($c -ceq '"' -and $cursor.Peek(1) -ceq '"' -and $cursor.Peek(2) -ceq '"') {
            $value = [Hwucon]::ParseTripleQuoted($cursor, $file, $fault_list)
            if ($null -ne $value) { $node = [ScalarNode]::new($value, $position, 'str') }
        }
        elseif ($c -ceq '"') {
            $value = [Hwucon]::ParseQuoted($cursor, $file, $fault_list)
            if ($null -ne $value) { $node = [ScalarNode]::new($value, $position, 'str') }
        }
        elseif ($c -ceq '$' -and $cursor.Peek(1) -ceq '{') {
            [Hwucon]::Fault($fault_list, 'REFUSED', $file, $position,
                           "substitutions '`${...}' do not exist here: a specification refers to nothing outside its file")
            $cursor.SkipEntry('}]')
        }
        else { $node = [Hwucon]::ParseBare($cursor, $position, $file, $fault_list, $in_list_f) }
        return @(0, $node, $position)
    }

    <#
    RETURN: string, 'text' with every tab expanded to the next multiple of 8
            columns, as Python's 'str.expandtabs()' ("`n" and "`r" restart the
            count).
    #>
    static hidden [string] ExpandTabs([string]$text) {
        $sb = [System.Text.StringBuilder]::new()
        $column = 0
        foreach ($c in $text.ToCharArray()) {
            if ($c -eq "`t") { $n = 8 - ($column % 8); [void]$sb.Append(' ', $n); $column += $n }
            elseif ($c -eq "`n" -or $c -eq "`r") { [void]$sb.Append($c); $column = 0 }
            else { [void]$sb.Append($c); if (-not [char]::IsLowSurrogate($c)) { $column++ } }
        }
        return $sb.ToString()
    }

    <#
    RETURN: string, 'doc' laid out as Python's 'inspect.cleandoc' lays out a
            docstring: tabs expanded, the indentation (in blanks) common to
            the lines after the first removed, the first line's leading
            blanks removed, empty lines at both ends dropped.
    #>
    static [string] Cleandoc([string]$doc) {
        $lines = [System.Collections.Generic.List[string]]::new([string[]][Hwucon]::ExpandTabs($doc).Split("`n"))
        $margin = [int]::MaxValue
        for ($i = 1; $i -lt $lines.Count; $i++) {
            $content = $lines[$i].TrimStart(' ').Length
            if ($content -gt 0) { $margin = [Math]::Min($margin, $lines[$i].Length - $content) }
        }
        if ($lines.Count -gt 0) { $lines[0] = $lines[0].TrimStart(' ') }
        if ($margin -lt [int]::MaxValue) {
            for ($i = 1; $i -lt $lines.Count; $i++) {
                $lines[$i] = if ($lines[$i].Length -gt $margin) { $lines[$i].Substring($margin) } else { '' }
            }
        }
        while ($lines.Count -gt 0 -and -not $lines[$lines.Count - 1]) { $lines.RemoveAt($lines.Count - 1) }
        while ($lines.Count -gt 0 -and -not $lines[0]) { $lines.RemoveAt(0) }
        return $lines -join "`n"
    }

    <#
    RETURN: string, the text between three double quotes and the next three,
            over as many lines as it takes, AS WRITTEN (no escape resolved),
            laid out by 'Cleandoc'; $null, no closing three quotes stand
            before the text's end (fault recorded at the opening).
    #>
    static hidden [object] ParseTripleQuoted([HwuconCursor]$cursor, [string]$file, [System.Collections.Generic.List[ParseFault]]$fault_list) {
        $begin = $cursor.Position()
        $cursor.Skip(3)
        $piece_list = [System.Collections.Generic.List[string]]::new()
        while (-not $cursor.AtEnd()) {
            $t   = $cursor.text
            $end = $t.IndexOf('"""', $cursor.i_col, [System.StringComparison]::Ordinal)
            if ($end -ge 0) {
                $piece_list.Add($t.Substring($cursor.i_col, $end - $cursor.i_col))
                $cursor.i_col = $end + 3
                return [Hwucon]::Cleandoc($piece_list -join "`n")
            }
            $piece_list.Add($t.Substring($cursor.i_col))
            $cursor.SkipLine()
        }
        [Hwucon]::Fault($fault_list, 'SYNTAX', $file, $begin, "unterminated triple-quoted string: closing '`"`"`"' missing")
        return $null
    }

    <#
    RETURN: string, the quoted string's content, escapes ('\n', '\t', '\"',
            '\\'; any other escaped character stands for itself) resolved;
            $null, the string is unterminated at its line's end (fault
            recorded).
    #>
    static hidden [object] ParseQuoted([HwuconCursor]$cursor, [string]$file, [System.Collections.Generic.List[ParseFault]]$fault_list) {
        return [Hwucon]::ParseQuotedReference($cursor, $file, $fault_list, $false)
    }

    <# RETURN: as 'ParseQuoted' -- with 'reference_f' (a template) what stands between '{' and its '}' AS WRITTEN: there a double quote opens a key and ends no string (intend/61, ruled 2026-12-19). #>
    static hidden [object] ParseQuotedReference([HwuconCursor]$cursor, [string]$file, [System.Collections.Generic.List[ParseFault]]$fault_list, [bool]$reference_f) {
        $begin = $cursor.Position()
        $t     = $cursor.text
        $i     = $cursor.i_col + 1               # past the opening quote
        $match = [Hwucon]::QUOTED_PLAIN_RE.Match($t, $i)
        if ($match.Success -and -not ($reference_f -and $match.Groups[1].Value.IndexOf('{') -ge 0)) {
            $cursor.i_col = $match.Index + $match.Length
            return $match.Groups[1].Value
        }
        $sb = [System.Text.StringBuilder]::new()
        $faulty_f = $false
        while ($true) {
            if ($i -ge $t.Length) {
                [Hwucon]::Fault($fault_list, 'SYNTAX', $file, $begin, 'unterminated string')
                $cursor.i_col = $i
                return $null
            }
            $c = $t[$i]
            if ($c -ceq '"') { $cursor.i_col = $i + 1; if ($faulty_f) { return $null }; return $sb.ToString() }
            if ($c -ceq '\' -and $i + 1 -lt $t.Length) {
                $escaped = if ([char]::IsHighSurrogate($t[$i + 1]) -and $i + 2 -lt $t.Length) { $t.Substring($i + 1, 2) } else { [string]$t[$i + 1] }
                switch -CaseSensitive ($escaped) {
                    'n'     { [void]$sb.Append("`n") }
                    't'     { [void]$sb.Append("`t") }
                    '"'     { [void]$sb.Append('"') }
                    '\'     { [void]$sb.Append('\') }
                    default {
                        #  NO ESCAPE: '\q', '\u00e9', 'C:\data' (intend/61 #1).
                        [Hwucon]::Fault($fault_list, 'SYNTAX', $file, [Hwucon]::PlaceAt($cursor.line_list[$cursor.i_line], $i),
                                       "'\$escaped' is no escape; a backslash is written '\\'")
                        $faulty_f = $true
                    }
                }
                $i += 1 + $escaped.Length
            } elseif ($c -ceq '\') {
                $i++                                     # at the line's end: unterminated
            } elseif ($c -ceq '{' -and $reference_f -and -not ($i + 1 -lt $t.Length -and $t[$i + 1] -ceq '{')) {
                $end = [Hwucon]::ReferenceEnd($t, $i)
                if ($end -lt 0) {
                    [Hwucon]::Fault($fault_list, 'SYNTAX', $file, [Hwucon]::PlaceAt($cursor.line_list[$cursor.i_line], $i), "'{' opens no name: '}' missing; a brace is written '{{'")
                    $cursor.i_col = $t.Length
                    return $null
                }
                [void]$sb.Append($t.Substring($i, $end + 1 - $i))
                $i = $end + 1
            } elseif ($c -ceq '{' -and $reference_f) {
                [void]$sb.Append('{{')
                $i += 2
            } else {
                [void]$sb.Append($c)
                $i++
            }
        }
        return $null
    }

    <# RETURN: int, the index of the first character at or after 'i' in 'text' that is no blank (' ' or tab). #>
    static hidden [int] BlankEnd([string]$text, [int]$i) {
        while ($i -lt $text.Length -and ($text[$i] -eq ' ' -or $text[$i] -eq "`t")) { $i++ }
        return $i
    }

    <# RETURN: bool, the character at 'i' of 'text' is foreign: no blank, though it looks like one or like nothing. #>
    static hidden [bool] ForeignF([string]$text, [int]$i) {
        if ($i -ge $text.Length) { return $false }
        $c = [int]$text[$i]
        return ($c -lt 0x20 -or $c -gt 0x7E) -and [Hwucon]::FOREIGN_RE.Match($text, $i).Success
    }

    <# RETURN: string, the fault's message for the foreign character 'c'. #>
    static hidden [string] ForeignText([char]$c) {
        return 'U+{0:X4} cannot stand outside quotes and comments: a blank is a space or a tab' -f [int]$c
    }

    <# RETURN: int, the index of the first character at or after 'i' that is neither a blank nor foreign. #>
    static hidden [int] GapEnd([string]$text, [int]$i) {
        while ($i -lt $text.Length -and ($text[$i] -eq ' ' -or $text[$i] -eq "`t" -or [Hwucon]::ForeignF($text, $i))) { $i++ }
        return $i
    }

    <# RETURN: int, the index of the first foreign character in [i, end) that stands in no double quotes; -1, none. #>
    static hidden [int] ForeignIndex([string]$text, [int]$i, [int]$end) {
        for (; $i -lt $end; $i++) {
            if ([Hwucon]::ForeignF($text, $i)) { return $i }
            if ($text[$i] -cne '"') { continue }
            for ($i++; $i -lt $end -and $text[$i] -cne '"'; $i++) { if ($text[$i] -ceq '\') { $i++ } }
        }
        return -1
    }

    <# RETURN: nothing; the foreign character at index 'i' of the line is a fault at its own place -- where the entry being read has named none on this line yet (README H-83). #>
    static hidden [void] SayForeign([HwuconCursor]$cursor, [int]$i, [string]$file, [System.Collections.Generic.List[ParseFault]]$fault_list) {
        if ($cursor.foreign_line -eq $cursor.i_line) { return }
        if ($cursor.mute -eq 0) { $cursor.foreign_line = $cursor.i_line }
        [Hwucon]::Fault($fault_list, 'SYNTAX', $file, [Hwucon]::PlaceAt($cursor.line_list[$cursor.i_line], $i), [Hwucon]::ForeignText($cursor.text[$i]))
    }

    <# RETURN: bool, a foreign character stood at the cursor, blanks before it passed over: it is named, and the cursor stands behind it, further ones and the blanks among them. Where none did, the cursor stays. #>
    static hidden [bool] StepForeign([HwuconCursor]$cursor, [string]$file, [System.Collections.Generic.List[ParseFault]]$fault_list) {
        if ($cursor.i_line -ge $cursor.line_n) { return $false }
        $k = [Hwucon]::BlankEnd($cursor.text, $cursor.i_col)
        if (-not [Hwucon]::ForeignF($cursor.text, $k)) { return $false }
        [Hwucon]::SayForeign($cursor, $k, $file, $fault_list)
        $cursor.i_col = [Hwucon]::GapEnd($cursor.text, $k)
        return $true
    }

    <#
    RETURN: ScalarNode, the bare token here: a boolean, a number, or
            'null' (an empty value outside a list is null);
            $null, the token is none of those (fault recorded) -- a string is
            written in double quotes.
    #>
    static hidden [object] ParseBare([HwuconCursor]$cursor, [Position]$position, [string]$file,
                                     [System.Collections.Generic.List[ParseFault]]$fault_list, [bool]$in_list_f) {
        $raw = [Hwucon]::TokenAt($cursor.text, $cursor.i_col)

        #  A SIGN STANDING APART from its digits: '- 0.12'.
        if ($raw -ceq '+' -or $raw -ceq '-') {
            $t     = $cursor.text
            $after = [Hwucon]::TokenAt($t, [Hwucon]::BlankEnd($t, $cursor.i_col + 1))
            #  The two must make ONE number: '- -1.5e3' does not (services E-213).
            if ($after -and $null -ne [Hwucon]::Number($after) -and $null -ne [Hwucon]::Number($raw + $after)) {
                $cursor.i_col = [Hwucon]::BlankEnd($t, $cursor.i_col + 1) + $after.Length
                $n = [Hwucon]::Number($raw + $after)
                if ($n[1] -ceq 'range') { [Hwucon]::Fault($fault_list, 'SYNTAX', $file, $position, $n[0]); return $null }
                return [ScalarNode]::new($n[0], $position, $n[1])
            }
        }
        if ($raw.StartsWith('${', [System.StringComparison]::Ordinal)) {
            [Hwucon]::Fault($fault_list, 'REFUSED', $file, $cursor.Position(), "substitutions '`${...}' do not exist here")
            $cursor.SkipEntry('}]')
            return $null
        }
        $iComment = $raw.IndexOf('//', [System.StringComparison]::Ordinal)
        if ($iComment -ge 0) { $raw = $raw.Substring(0, $iComment) }
        $begin = $cursor.i_col
        $cursor.Skip($raw.Length)

        if (-not $raw) {
            #  NO VALUE STANDS HERE, in a list or behind a key: an empty value is
            #  no 'null' (python hwucon, 2026-12-20).
            [Hwucon]::Fault($fault_list, 'SYNTAX', $file, $position, "expected a value, found $([Hwucon]::WhatItIs($cursor.Peek()))")
            $cursor.SkipUnquoted()
            return $null
        }
        switch -CaseSensitive ($(if ($raw -cmatch '^[!-~]+$') { $raw } else { '' })) {      # it compares by culture, too
            'null'  { return [ScalarNode]::new($null, $position, 'NoneType') }
            'true'  { return [ScalarNode]::new($true, $position, 'bool') }
            'false' { return [ScalarNode]::new($false, $position, 'bool') }
            #  WORDS THAT ARE NO VALUE ANY MORE (intend/61 o-10, ruled 2026-12-19):
            #  'yes' and 'no' -- the Norway problem -- and the other spellings of nothing.
            'yes'   { [Hwucon]::Fault($fault_list, 'SYNTAX', $file, $position, "'yes' is no value here: write true"); $cursor.SkipUnquoted(); return $null }
            'no'    { [Hwucon]::Fault($fault_list, 'SYNTAX', $file, $position, "'no' is no value here: write false"); $cursor.SkipUnquoted(); return $null }
            'nil'   { [Hwucon]::Fault($fault_list, 'SYNTAX', $file, $position, "'nil' is no value here: write null"); $cursor.SkipUnquoted(); return $null }
            'none'  { [Hwucon]::Fault($fault_list, 'SYNTAX', $file, $position, "'none' is no value here: write null"); $cursor.SkipUnquoted(); return $null }
            'nihil' { [Hwucon]::Fault($fault_list, 'SYNTAX', $file, $position, "'nihil' is no value here: write null"); $cursor.SkipUnquoted(); return $null }
        }
        $number = [Hwucon]::Number($raw)
        if ($null -eq $number) {
            #  WHAT HOCON READS AS ONE UNQUOTED STRING is one fault, named whole.
            $cursor.SkipUnquoted()
            $k = [Hwucon]::ForeignIndex($cursor.text, $begin, $cursor.i_col)
            if ($k -ge 0) { [Hwucon]::SayForeign($cursor, $k, $file, $fault_list); return $null }
            $shown = $cursor.text.Substring($begin, $cursor.i_col - $begin).TrimEnd([char[]]@(' ', "`t"))
            [Hwucon]::Fault($fault_list, 'SYNTAX', $file, $position, "a string is written in double quotes: `"$shown`"")
            return $null
        }
        if ($number[1] -ceq 'range') { [Hwucon]::Fault($fault_list, 'SYNTAX', $file, $position, $number[0]); $cursor.SkipUnquoted(); return $null }
        return [ScalarNode]::new($number[0], $position, $number[1])
    }

    <# RETURN: object[], @([long] value, 'int') where 'value' lies in 64-bit signed; @(the fault's message, 'range') else. #>
    static hidden [object[]] Signed([string]$raw, [System.Numerics.BigInteger]$value) {
        if ($value -ge [long]::MinValue -and $value -le [long]::MaxValue) { return @([long]$value, 'int') }
        return @("'$raw' lies beyond the 64-bit signed integers $([Hwucon]::RANGE_TEXT)", 'range')
    }

    <#
    RETURN: object[], @(value, 'int'|'float') -- the number the text spells,
            in whatever radix it spells it ('_' enters no value); @(the
            fault's message, 'range'), a number no value holds (intend/61);
            $null, the text spells no number.
    #>
    static hidden [object[]] Number([string]$raw) {
        if ($raw.Length -eq 0) { return $null }
        $signF = $raw[0] -eq '+' -or $raw[0] -eq '-'
        $body  = if ($signF) { $raw.Substring(1) } else { $raw }
        $negF  = $raw[0] -eq '-'
        $prefix = if ($body.Length -ge 2) { $body.Substring(0, 2) } else { $body }
        if ($prefix -ceq '0r' -or $prefix -ceq '0R') {
            $value = [Hwucon]::Roman($body.Substring(2))
            if ($value -lt 0) { return $null }
            if ($negF) { $value = -$value }
            return @([long]$value, 'int')
        }
        $radix = switch -CaseSensitive ($prefix) { '0x' { 16 } '0X' { 16 } '0b' { 2 } '0B' { 2 } '0o' { 8 } '0O' { 8 } default { 0 } }
        if ($radix -ne 0) {
            $digits = [Hwucon]::WithoutHelper($body.Substring(2), $radix)
            if ($null -eq $digits) { return $null }
            $big = [System.Numerics.BigInteger]::Zero
            foreach ($c in $digits.ToCharArray()) {
                $big = $big * $radix + [System.Convert]::ToInt32([string]$c, 16)
            }
            $top = [System.Numerics.BigInteger]::One * [System.Numerics.BigInteger]::Pow(2, 64)
            if ($big -ge $top) { return @("'$raw' has more than 64 bits", 'range') }
            if ($big -gt [long]::MaxValue) { $big = $big - $top }      # two's complement
            if ($negF) { $big = -$big }
            return [Hwucon]::Signed($raw, $big)
        }
        if (-not [Hwucon]::DECIMAL_RE.IsMatch($raw)) { return $null }
        $text = $raw.Replace('_', '')
        if ($text.IndexOfAny([char[]]'.eE') -ge 0) {
            $value = [double]::Parse($text, [System.Globalization.NumberStyles]::Float, [System.Globalization.CultureInfo]::InvariantCulture)
            if ([double]::IsInfinity($value)) { return @("'$raw' lies beyond the range of a float", 'range') }
            return @($value, 'float')
        }
        $big = [System.Numerics.BigInteger]::Parse($text.TrimStart('+', '-'), [System.Globalization.CultureInfo]::InvariantCulture)
        if ($negF) { $big = -$big }
        return [Hwucon]::Signed($raw, $big)
    }

    # ----------------------------------- '$"..."' and '!{ ... }' (intend/61)

    <# RETURN: Entry, the member 'name' of 'object_node': an entry of it first, then a key of its 'given { }' block; $null, neither. #>
    static hidden [object] Member([ObjectNode]$object_node, [string]$name) {
        $entry = $object_node.Get($name)
        if ($null -eq $entry -and $null -ne $object_node.private_keys) { $entry = $object_node.private_keys.Get($name) }
        return $entry
    }

    <# RETURN: object, the node of the key the path names, stated ABOVE this place, looked up from the innermost object outwards -- THE FIRST NAME decides where the path begins; $null where none. #>
    static hidden [object] Lookup([string[]]$path, [HwuconScope]$scope) {
        for ($s = $scope; $null -ne $s; $s = $s.outer) {
            if ($null -ne $s.key) {
                #  In a section's entry '{key}' of its own key: the GENERAL value.
                if ($path.Length -eq 1 -and [string]::Equals($path[0], $s.key)) { return $s.object }
                continue
            }
            $entry = [Hwucon]::Member($s.object, $path[0])
            if ($null -eq $entry) { continue }
            for ($j = 1; $j -lt $path.Length; $j++) {
                if ($entry.node -isnot [ObjectNode]) { return $null }
                $entry = [Hwucon]::Member($entry.node, $path[$j])
                if ($null -eq $entry) { return $null }
            }
            return $entry.node
        }
        return $null
    }

    <# RETURN: string, what a node holds, as a fault names it. #>
    static hidden [string] KindText([object]$node) {
        if ($node -is [ObjectNode]) { return 'an object' }
        if ($node -is [ListNode])   { return 'a list' }
        switch -CaseSensitive ($node.py_type) {
            'NoneType' { return 'nothing' }    'bool'  { return 'a boolean' }
            'int'      { return 'an integer' } 'float' { return 'a float' }
        }
        return 'a string'
    }

    <# RETURN: int, the index of the '}' that closes the '{' at 'i'; inside the braces a double quote opens a KEY in quotes, which runs to its own closing quote. -1, it never closes. #>
    static hidden [int] ReferenceEnd([string]$text, [int]$i) {
        $k = $i + 1; $n = $text.Length
        if ($k -lt $n -and $text[$k] -ceq '"') {
            $k++
            while ($k -lt $n -and $text[$k] -cne '"') { if ($text[$k] -ceq '\') { $k += 2 } else { $k++ } }
            if ($k -ge $n) { return -1 }
            $k++
        }
        while ($k -lt $n -and $text[$k] -cne '}') {
            if ($text[$k] -ceq '"') { return -1 }
            $k++
        }
        if ($k -lt $n) { return $k }
        return -1
    }

    <# RETURN: string, 'text' with a string's escapes resolved; $null, it holds a backslash that is no escape, or a double quote. #>
    static hidden [object] Unescaped([string]$text) {
        $sb = [System.Text.StringBuilder]::new()
        $k = 0
        while ($k -lt $text.Length) {
            $c = [string]$text[$k]
            if ($c -ceq '"') { return $null }
            if ($c -cne '\') { [void]$sb.Append($c); $k++; continue }
            if ($k + 1 -ge $text.Length) { return $null }
            switch -CaseSensitive ([string]$text[$k + 1]) {
                'n'     { [void]$sb.Append("`n") }
                't'     { [void]$sb.Append("`t") }
                '"'     { [void]$sb.Append('"') }
                '\'     { [void]$sb.Append('\') }
                default { return $null }
            }
            $k += 2
        }
        return $sb.ToString()
    }

    <# RETURN: object[], @(shown or $null, next, path) -- the name between '{' at 'i' and its '}' as written ($null: none stands there, fault recorded), the index behind the '}' (the text's end where it never closes), and the keys it names. A NAME IS A KEY, WRITTEN AS A KEY IS WRITTEN (intend/61, ruled 2026-12-19). #>
    static hidden [object[]] NameAt([string]$text, [int]$i, [string]$file, [System.Collections.Generic.List[ParseFault]]$fault_list, [scriptblock]$place_of) {
        $end = [Hwucon]::ReferenceEnd($text, $i)
        if ($end -lt 0) {
            [Hwucon]::Fault($fault_list, 'SYNTAX', $file, (& $place_of $i), "'{' opens no name: '}' missing; a brace is written '{{'")
            return @($null, $text.Length, $null)
        }
        $k = [Hwucon]::ForeignIndex($text, $i + 1, $end)
        if ($k -ge 0) {
            [Hwucon]::Fault($fault_list, 'SYNTAX', $file, (& $place_of $k), [Hwucon]::ForeignText($text[$k]))
            return @($null, ($end + 1), $null)
        }
        $shown = $text.Substring($i + 1, $end - $i - 1)
        $path = $null
        if ($shown.Length -ge 2 -and $shown[0] -ceq '"' -and $shown[$shown.Length - 1] -ceq '"') {
            $key = [Hwucon]::Unescaped($shown.Substring(1, $shown.Length - 2))
            if ($key) { $path = [string[]]@($key) }
        } elseif ($shown -and $shown[0] -cne ' ' -and $shown[0] -cne "`t" -and [string]::Equals([Hwucon]::BareKey($shown, 0), $shown) -and -not [Hwucon]::AllIn($shown, [Hwucon]::OPERATOR_SET)) {
            $parts = [string[]]$shown.Split('.')
            $empty_f = $false
            foreach ($part in $parts) { if (-not $part) { $empty_f = $true } }
            if (-not $empty_f) { $path = $parts }
        }
        if ($null -eq $path) {
            [Hwucon]::Fault($fault_list, 'SYNTAX', $file, (& $place_of $i), "'{$shown}' names no key: between the braces stands a key and nothing else")
            return @($null, ($end + 1), $null)
        }
        return @($shown, ($end + 1), $path)
    }

    <# RETURN: ScalarNode, the string '$"..."' or '$"""..."""' spells, every '{name}' replaced by the STRING the key 'name' holds above; $null where faulty (fault recorded). '{{' and '}}' are one brace. #>
    static hidden [object] ParseTemplate([HwuconCursor]$cursor, [Position]$position, [string]$file, [System.Collections.Generic.List[ParseFault]]$fault_list, [HwuconScope]$scope) {
        $begin_line = $cursor.i_line; $begin_col = $cursor.i_col
        $line = $cursor.line_list[$begin_line]
        $cursor.Skip(1)
        $place_of = { param($i) $position }.GetNewClosure()
        if ($cursor.Peek(1) -ceq '"' -and $cursor.Peek(2) -ceq '"') {
            $text = [Hwucon]::ParseTripleQuoted($cursor, $file, $fault_list)
        } else {
            $before = $fault_list.Count
            $text = [Hwucon]::ParseQuotedReference($cursor, $file, $fault_list, $true)
            if ($null -ne $text -and $fault_list.Count -eq $before -and $cursor.i_line -eq $begin_line `
                -and $cursor.i_col - $begin_col - 3 -eq $text.Length) {
                $place_of = { param($i) [Hwucon]::PlaceAt($line, $begin_col + 2 + $i) }.GetNewClosure()
            }
        }
        if ($null -eq $text) { return $null }
        $out = [System.Text.StringBuilder]::new()
        $faulty_f = $false
        $i = 0
        while ($i -lt $text.Length) {
            $c = $text[$i]
            $twice = $i + 1 -lt $text.Length -and $text[$i + 1] -ceq $c
            if ($c -ceq '{' -and $twice) { [void]$out.Append('{'); $i += 2; continue }
            if ($c -ceq '}' -and $twice) { [void]$out.Append('}'); $i += 2; continue }
            if ($c -ceq '}') {
                [Hwucon]::Fault($fault_list, 'SYNTAX', $file, (& $place_of $i), "a lone '}': a brace is written '}}'")
                $faulty_f = $true; $i++; continue
            }
            if ($c -cne '{') { [void]$out.Append($c); $i++; continue }
            $found = [Hwucon]::NameAt($text, $i, $file, $fault_list, $place_of)
            $name = $found[0]; $next = $found[1]
            if ($null -eq $name) { $faulty_f = $true; $i = $next; continue }
            $node = [Hwucon]::Lookup([string[]]$found[2], $scope)
            if ($null -eq $node) {
                [Hwucon]::Fault($fault_list, 'SYNTAX', $file, (& $place_of $i), [Hwucon]::NoKey($name, [string[]]$found[2], $scope))
                $faulty_f = $true
            } elseif ($node -isnot [ScalarNode] -or $node.py_type -cne 'str') {
                [Hwucon]::Fault($fault_list, 'SYNTAX', $file, (& $place_of $i), "'{$name}' holds $([Hwucon]::KindText($node)); a template fills in strings only")
                $faulty_f = $true
            } else {
                [void]$out.Append($node.value)
            }
            $i = $next
        }
        if ($faulty_f) { return $null }
        return [ScalarNode]::new($out.ToString(), $position, 'str')
    }

    <# RETURN: $null. '!"..."', the expression's former spelling, is refused, naming the one it has now (ruled 2026-12-21); the cursor steps over it. #>
    static hidden [object] RefusedQuotedExpression([HwuconCursor]$cursor, [Position]$position, [string]$file, [System.Collections.Generic.List[ParseFault]]$fault_list) {
        $k = $cursor.i_col + 2
        while ($k -lt $cursor.text.Length -and $cursor.text[$k] -cne '"') {
            if ($cursor.text[$k] -ceq '{') {
                $close = [Hwucon]::ReferenceEnd($cursor.text, $k)
                if ($close -lt 0) { $k = $cursor.text.Length; break }
                $k = $close
            }
            $k++
        }
        [Hwucon]::Fault($fault_list, 'SYNTAX', $file, $position, "an expression is written '!{ ... }', not '!`"...`"'")
        $cursor.i_col = if ($k -lt $cursor.text.Length) { $k + 1 } else { $cursor.text.Length }
        return $null
    }

    <# RETURN: ScalarNode, the INTEGER '!{ ... }' computes -- '+', '-', '*' and parentheses over integer literals of any radix and '{name}' of integer keys above, 64-bit signed at every step; $null where faulty (fault recorded). There is no division. THE BRACES BOUND IT (ruled 2026-12-21): it closes at the first '}' that closes no name, on this line or a later one; a line end inside is a blank. #>
    static hidden [object] ParseDerived([HwuconCursor]$cursor, [Position]$position, [string]$file, [System.Collections.Generic.List[ParseFault]]$fault_list, [HwuconScope]$scope) {
        $i_line = $cursor.i_line
        $k = $cursor.i_col + 2
        $joined = [System.Text.StringBuilder]::new()
        $piece_list = [System.Collections.Generic.List[object]]::new()
        while ($true) {
            if ($i_line -ge $cursor.line_n) {
                [Hwucon]::Fault($fault_list, 'SYNTAX', $file, $position, "unterminated expression: '}' missing")
                $cursor.i_line = $i_line; $cursor.i_col = 0; $cursor.text = ''
                return $null
            }
            $line = $cursor.line_list[$i_line]
            $text = $line.text
            $start = $k; $end = -1
            for (; $k -lt $text.Length; $k++) {
                if ($text[$k] -ceq '}') { $end = $k; break }
                if ($text[$k] -ceq '{') {
                    $close = [Hwucon]::ReferenceEnd($text, $k)
                    if ($close -lt 0) {
                        [Hwucon]::Fault($fault_list, 'SYNTAX', $file, [Hwucon]::PlaceAt($line, $k), "'{' opens no name: '}' missing")
                        $cursor.i_line = $i_line; $cursor.SkipLine()
                        return $null
                    }
                    $k = $close
                }
            }
            $piece_list.Add(@($joined.Length, $line, $start))
            $stop = if ($end -ge 0) { $end } else { $text.Length }
            [void]$joined.Append($text.Substring($start, $stop - $start))
            if ($end -ge 0) { $cursor.i_line = $i_line; $cursor.i_col = $end + 1; $cursor.text = $text; break }
            [void]$joined.Append("`n")
            $i_line++; $k = 0
        }
        $d = [HwuconDerived]::new($joined.ToString(), $scope, $file, $fault_list, {
            param($i)
            $piece = $piece_list[0]
            foreach ($p in $piece_list) { if ($p[0] -le $i) { $piece = $p } }
            [Hwucon]::PlaceAt($piece[1], $piece[2] + ($i - $piece[0]))
        }.GetNewClosure())
        $value = $d.Result()
        if ($null -eq $value) { return $null }
        return [ScalarNode]::new([long]$value, $position, 'int')
    }

    <# RETURN: object[], what 'Number' says of 'raw' -- for the expression's literals. #>
    static [object[]] NumberOf([string]$raw) { return [Hwucon]::Number($raw) }

    <#
    RETURN: string, 'text' with every '_' removed; $null, the text carries no
            digit, a character that is no digit of 'radix', or an '_' that
            separates nothing.
    #>
    static hidden [object] WithoutHelper([string]$text, [int]$radix) {
        if (-not $text -or $text[0] -eq '_' -or $text[$text.Length - 1] -eq '_') { return $null }
        if ($text.Contains('__')) { return $null }
        $stripped = $text.Replace('_', '')
        if (-not $stripped) { return $null }
        $digitSet = switch ($radix) { 16 { '0123456789abcdefABCDEF' } 2 { '01' } default { '01234567' } }
        foreach ($c in $stripped.ToCharArray()) { if ($digitSet.IndexOf($c) -lt 0) { return $null } }
        return $stripped
    }

    <#
    RETURN: int, the number the roman numeral 'text' spells (the strict
            form); -1, the text is no roman numeral ('IIII', 'VX').
    #>
    static hidden [int] Roman([string]$text) {
        if (-not $text -or -not [Hwucon]::ROMAN_RE.IsMatch($text)) { return -1 }
        $total = 0; $previous = 0
        for ($i = $text.Length - 1; $i -ge 0; $i--) {
            $value = switch -CaseSensitive ([string]$text[$i]) { 'I' { 1 } 'V' { 5 } 'X' { 10 } 'L' { 50 } 'C' { 100 } 'D' { 500 } 'M' { 1000 } }
            if ($value -lt $previous) { $total -= $value } else { $total += $value }
            $previous = [Math]::Max($previous, $value)
        }
        return $total
    }

    <# RETURN: nothing. Skips blanks and comments on the current line. #>
    static hidden [void] SkipSpace([HwuconCursor]$cursor) {
        $t = $cursor.text
        $n = $t.Length
        $i = $cursor.i_col
        while ($i -lt $n -and ($t[$i] -eq ' ' -or $t[$i] -eq "`t")) { $i++ }
        $cursor.i_col = $i
        if ($i -lt $n -and ($t[$i] -eq '#' -or ($t[$i] -eq '/' -and $i + 1 -lt $n -and $t[$i + 1] -eq '/'))) { $cursor.SkipLine() }
    }

    <# RETURN: nothing. Skips blanks, newlines, commas and comments. #>
    static hidden [void] SkipBlank([HwuconCursor]$cursor) {
        while ($cursor.i_line -lt $cursor.line_n) {
            $t = $cursor.text
            $n = $t.Length
            $i = $cursor.i_col
            while ($i -lt $n -and ($t[$i] -eq ' ' -or $t[$i] -eq "`t" -or $t[$i] -eq ',')) { $i++ }
            if ($i -ge $n) { $cursor.SkipLine(); continue }
            $cursor.i_col = $i
            $c = $t[$i]
            if ($c -eq '#' -or ($c -eq '/' -and $i + 1 -lt $n -and $t[$i + 1] -eq '/')) { $cursor.SkipLine(); continue }
            return
        }
    }
}


<# THE SECTIONS AROUND a place, innermost first: the variant, and whether it applies. #>
[NoRunspaceAffinity()]
class HwuconAround {
    [HwuconAround] $outer
    [string]      $word
    [bool]        $applies
    [int]         $depth

    <# RETURN: HwuconAround inside 'outer' ($null: the outermost). #>
    HwuconAround([HwuconAround]$outer, [string]$word, [bool]$applies) {
        $this.outer = $outer; $this.word = $word; $this.applies = $applies
        $this.depth = if ($null -ne $outer) { $outer.depth + 1 } else { 1 }
    }
}

<#
A section being read -- or an object inside one, which adapts the members of the
general object of its name. 'owner_path' the object it adapts, 'body' where its
entries go, 'body_path' their path; 'record_f': they are picked.
#>
[NoRunspaceAffinity()]
class HwuconSection {
    [int] $owner_path; [ObjectNode] $body; [int] $body_path; [double] $depth; [HwuconAround] $context; [bool] $record_f

    HwuconSection([int]$owner_path, [ObjectNode]$body, [int]$body_path, [double]$depth, [HwuconAround]$context, [bool]$record_f) {
        $this.owner_path = $owner_path; $this.body = $body; $this.body_path = $body_path
        $this.depth = $depth; $this.context = $context; $this.record_f = $record_f
    }
}

<#
A FOLDED TABLE (README H-85). A CELL is an entry whose key stands in the table's
head: 'key', written in quotes or not, and the path it is.
#>
[NoRunspaceAffinity()]
class HwuconCell {
    [string] $key; [bool] $quoted_f; [string[]] $path

    HwuconCell([string]$key, [bool]$quoted_f) { $this.key = $key; $this.quoted_f = $quoted_f }
}

<#
THE ROWS of a folded table: a cell per column, $null for a column whose name is a
fault; 'fault_f', the head holds one: no row is held to its count; 'list_f', the
rows stand in a list, without names.
#>
[NoRunspaceAffinity()]
class HwuconRows {
    [object[]] $cell; [bool] $fault_f; [bool] $list_f

    HwuconRows([object[]]$cell, [bool]$fault_f, [bool]$list_f) { $this.cell = $cell; $this.fault_f = $fault_f; $this.list_f = $list_f }
}

<# One object, list, entry or section being read: 'kind' and 'phase' say how its reading goes on. #>
[NoRunspaceAffinity()]
class HwuconFrame {
    [string]       $kind               # body, list, joined, entry, section, row, rows
    [string]       $phase = 'begin'
    [object]       $node               # what is read; entry: the object the member is entered in
    [HwuconScope]  $scope
    [int]          $path
    [ObjectNode]   $owner              # whose sections stand here; $null, an object in a section
    [int]          $owner_path
    [HwuconSection] $section            # the one read, or read in
    [object]       $level              # THE SECTIONS OF ONE LEVEL (README H-71), in the order written
    [object]       $terminator         # body: '}', or $null, the text's end
    [int] $line; [int] $column         # where the entry or item began
    [int] $entry_n                     # body of a section: the entries before it
    [object] $items; [Position] $position; [bool] $faulty_f        # list, joined
    [Position] $key_position; [object] $key; [string[]] $name; [int] $name_n; [int] $member; [bool] $general_f
    [object] $standing; [object] $into                             # entry
    [int] $after_line; [int] $after_col; [object] $loud; [HwuconAround] $around    # what a silent reading puts back
    [object] $base; [int] $base_k                                  # section: the one it relates to next
    #  A folded table. entry: 'cell', it is that cell and begins with its value;
    #  'rows', it is a row of that table. body: 'rows', its entries are rows. row,
    #  rows: 'rows', the table read; row: 'cell', the one being read, 'cell_n'
    #  those read, 'fault_f' the count is not held against the row, 'fault' and
    #  'fault_n' the faults before the cell, 'silent_f' it is read into nothing.
    [HwuconCell] $cell; [HwuconRows] $rows; [int] $cell_n; [object] $fault; [int] $fault_n; [bool] $fault_f; [bool] $silent_f

    HwuconFrame([string]$kind, [object]$node, [HwuconScope]$scope, [int]$path) {
        $this.kind = $kind; $this.node = $node; $this.scope = $scope; $this.path = $path
    }
}

<#
ONE READING OF A TEXT.

THE PARSE KEEPS ITS OWN STACK (python hwucon, ruled 2026-12-20: "a 'stack'
instead of recursion ... so that I would not rely on the call stack size"): one
frame per object, list, entry or section being read, on the heap. What a frame
needs read first it pushes, and ends its step; when that frame has ended, 'done'
holds what it read and the frame below goes on in its 'phase'. MEASURED before:
1000 nested objects ended in "Stack overflow".

WHAT IT KNOWS ABOUT VARIANTS (README of 'hwut/hwucon/', section 16):
    apply_f     the second reading: the picks stand
    picks       for every member that a section applying states a value of, the
                entry of the deepest
    applied     the members whose pick stands
    declared    by the tables handed in, then by the text ('own')
    discard     > 0: a statement read into nothing
    mute        > 0: a section's text read a second time
    general     what the objects state GENERALLY -- what a variant may adapt
                (H-73): member path -> 'object' or 'value'
    pending     every key a section states, to be checked against it
    paths       AN OBJECT'S PATH IS A NUMBER, made of its owner's and the member's
                name, which begins with what it is: 'k' a key, 'i' a list's index,
                'g' the 'given' block, '@' a section
    self_key    the key an entry is read in the place of, 'self_node' its general
                value
#>
[NoRunspaceAffinity()]
class HwuconParse {
    [HwuconCursor] $cursor
    [string]      $file
    [System.Collections.Generic.List[ParseFault]] $fault_list = [System.Collections.Generic.List[ParseFault]]::new()
    [System.Collections.Generic.List[HwuconFrame]] $stack      = [System.Collections.Generic.List[HwuconFrame]]::new()
    [object]      $done
    [HwuconScope]  $handed
    [string[]]    $names
    [bool]        $apply_f
    [System.Collections.Generic.Dictionary[int, object]] $picks   = [System.Collections.Generic.Dictionary[int, object]]::new()
    [System.Collections.Generic.HashSet[int]]            $applied = [System.Collections.Generic.HashSet[int]]::new()
    [System.Collections.Generic.HashSet[string]] $seen      = [System.Collections.Generic.HashSet[string]]::new()
    [System.Collections.Generic.HashSet[string]] $triggered = [System.Collections.Generic.HashSet[string]]::new()
    [System.Collections.Generic.List[string]]    $declared  = [System.Collections.Generic.List[string]]::new()
    [System.Collections.Generic.HashSet[string]] $own       = [System.Collections.Generic.HashSet[string]]::new()
    [bool]        $declared_f
    [int]         $discard
    [System.Collections.Generic.Dictionary[int, string]] $general = [System.Collections.Generic.Dictionary[int, string]]::new()
    [System.Collections.Generic.List[object]]            $pending = [System.Collections.Generic.List[object]]::new()
    [System.Collections.Generic.Dictionary[string, int]] $paths   = [System.Collections.Generic.Dictionary[string, int]]::new([System.StringComparer]::Ordinal)
    [HwuconAround] $around
    [object]      $self_key
    [object]      $self_node
    #  The table that read a member as a row: a row stands once.
    [System.Collections.Generic.Dictionary[int, object]] $row_of = [System.Collections.Generic.Dictionary[int, object]]::new()

    <# RETURN: HwuconParse at the beginning of the text, for the variants 'names' and the symbol tables of 'reading'. #>
    HwuconParse([object[]]$line_list, [string]$file, [string[]]$names, [HwuconReading]$reading) {
        $this.cursor = [HwuconCursor]::new($line_list); $this.file = $file; $this.names = $names
        $tables = @($reading.given)
        for ($i = $tables.Count - 1; $i -ge 0; $i--) {
            if ($tables[$i].entry_list.Count -eq 0 -and $null -eq $tables[$i].private_keys) { continue }   # a declaration of variants alone
            $this.handed = [HwuconScope]::new($this.handed, $tables[$i], $null, $true)
        }
        foreach ($table in $tables) { foreach ($name in $table.variants) { if (-not $this.declared.Contains($name)) { $this.declared.Add($name) } } }
    }

    <# RETURN: ObjectNode, the whole text's; every key of its sections checked. #>
    [ObjectNode] Document() {
        [void]$this.PushBody([ObjectNode]::new($this.cursor.Position()), $null, $this.handed, 0)
        while ($this.stack.Count -gt 0) {
            $f = $this.stack[$this.stack.Count - 1]
            switch ($f.kind) {
                'body'    { $this.BodyStep($f) }
                'entry'   { $this.EntryStep($f) }
                'list'    { $this.ListStep($f) }
                'joined'  { $this.JoinedStep($f) }
                'section' { $this.SectionStep($f) }
                'row'     { $this.RowStep($f) }
                'rows'    { $this.RowsStep($f) }
            }
        }
        $document = $this.done
        $document.variants = $this.declared.ToArray()
        $this.CheckAdapted()
        return $document
    }

    <# RETURN: bool, a section's entry is picked for a value that an object states. A VARIANT ADAPTS WHAT STANDS (H-73): one picked for a key that its object does not state as a value is a fault, and applies nowhere. #>
    [bool] PicksThatStand() {
        foreach ($member in @($this.picks.Keys)) { if ($this.KindOf($member) -cne 'value') { [void]$this.picks.Remove($member) } }
        return $this.picks.Count -gt 0
    }

    <# RETURN: string, what the objects state generally at 'member': 'object', 'value', or '', nothing. #>
    hidden [string] KindOf([int]$member) {
        $kind = ''
        if ($this.general.TryGetValue($member, [ref]$kind)) { return $kind }
        return ''
    }

    <# RETURN: nothing; the fault recorded at 'position'. #>
    hidden [void] Fault([Position]$position, [string]$message) { $this.fault_list.Add([ParseFault]::new('SYNTAX', $this.file, $position, $message)) }

    <# RETURN: bool, a foreign character at the cursor was named and stepped over ('Hwucon.StepForeign'). #>
    hidden [bool] StepForeign() { return [Hwucon]::StepForeign($this.cursor, $this.file, $this.fault_list) }

    <# RETURN: nothing; the fault recorded at the cursor. #>
    hidden [void] FaultHere([string]$message) { $this.Fault($this.cursor.Position(), $message) }

    <# RETURN: int, the path of the member 'name' of the object at 'path'. #>
    hidden [int] Child([int]$path, [string]$name) {
        $key = "$path $name"; $i = 0
        if ($this.paths.TryGetValue($key, [ref]$i)) { return $i }
        $i = $this.paths.Count + 1
        $this.paths[$key] = $i
        return $i
    }

    <# RETURN: nothing; the cursor stands at column 'i_col' of line 'i_line'; behind the blanks here. #>
    hidden [void] GoTo([int]$i_line, [int]$i_col) {
        $c = $this.cursor
        $c.i_line = $i_line; $c.i_col = $i_col
        $c.text   = if ($i_line -lt $c.line_n) { $c.line_list[$i_line].text } else { '' }
    }
    hidden [void] SkipBlanks() { $this.cursor.i_col = [Hwucon]::BlankEnd($this.cursor.text, $this.cursor.i_col) }

    # --------------------------------------------------------------- the stack

    <# RETURN: HwuconFrame, the new top frame. #>
    hidden [HwuconFrame] Push([string]$kind, [object]$node, [HwuconScope]$scope, [int]$path) {
        $f = [HwuconFrame]::new($kind, $node, $scope, $path)
        $this.stack.Add($f)
        return $f
    }

    <# RETURN: HwuconFrame, the new top frame: the entries up to 'terminator' into 'node', whose sections are its own. #>
    hidden [HwuconFrame] PushBody([ObjectNode]$node, [object]$terminator, [HwuconScope]$outer, [int]$path) {
        $f = $this.Push('body', $node, [HwuconScope]::new($outer, $node, $null, $false), $path)
        $f.terminator = $terminator; $f.owner = $node; $f.owner_path = $path
        $f.level      = [System.Collections.Generic.List[object]]::new()
        return $f
    }

    <# RETURN: nothing; on top a frame of the entries of the body of 'section'. #>
    hidden [void] PushSectionBody([ObjectNode]$node, [HwuconScope]$outer, [int]$path, [ObjectNode]$owner, [HwuconSection]$section) {
        $f = $this.PushBody($node, '}', $outer, $path)
        $f.owner = $owner; $f.owner_path = $section.owner_path; $f.section = $section
    }

    <# RETURN: HwuconFrame, the new top frame: one entry -- a key's, a section, or the declaration -- into 'object'. #>
    hidden [HwuconFrame] PushEntry([ObjectNode]$object, [HwuconScope]$scope, [int]$path, [ObjectNode]$owner, [int]$owner_path, [HwuconSection]$section, [object]$level) {
        $f = $this.Push('entry', $object, $scope, $path)
        $f.owner = $owner; $f.owner_path = $owner_path; $f.section = $section; $f.level = $level
        return $f
    }

    <# RETURN: nothing; the top frame has ended, 'done' is what it read. #>
    hidden [void] End([object]$done) { $this.stack.RemoveAt($this.stack.Count - 1); $this.done = $done }

    <# RETURN: nothing; the value here is 'done' -- $null, nothing usable -- or a frame that reads it stands on top. It is the member at 'path'; with 'item' >= 0, that item of the list there. #>
    hidden [void] Value([bool]$in_list_f, [HwuconScope]$scope, [int]$path, [int]$item) {
        $v = [Hwucon]::ValueBegin($this.cursor, $this.file, $this.fault_list, $in_list_f, $scope)
        if ($v[0] -eq 0) { $this.done = $v[1]; return }
        if ($item -ge 0) { $path = $this.Child($path, "i$item") }
        if ($v[0] -eq 1) { [void]$this.PushBody([ObjectNode]::new($this.cursor.Position()), '}', $scope, $path); return }
        $f = $this.Push($(if ($v[0] -eq 2) { 'list' } else { 'joined' }), $null, $scope, $path)
        $f.items = [System.Collections.Generic.List[object]]::new(); $f.position = $v[2]
    }

    <# RETURN: nothing; the body has read on: an entry waits on top, or the body has ended. #>
    hidden [void] BodyStep([HwuconFrame]$f) {
        $cur = $this.cursor
        if ($f.phase -ceq 'read') {
            if ($null -ne $f.section) { $this.SectionEntryEnd($f) }
            $this.AfterEntry($f.line)
            $f.phase = 'begin'
        }
        $c = ''
        while ($true) {
            [Hwucon]::SkipBlank($cur)
            if ($this.StepForeign()) { continue }
            if ($cur.AtEnd()) {
                if ($null -ne $f.terminator) { $this.FaultHere("unterminated object: '$($f.terminator)' missing") }
                $this.End($f.node); return
            }
            $c = $cur.Peek()
            if ($c -cne '}') { break }
            if ($null -ne $f.terminator) { $cur.Skip(1); $this.End($f.node); return }
            $this.FaultHere("unmatched '}'")
            $cur.Skip(1)
        }
        $f.line  = $cur.i_line; $f.column = $cur.i_col
        $f.phase = 'read'
        $into    = $f.node
        if ($null -ne $f.section) { $into = $f.section.body; $this.SectionEntryBegin($f, $c -cne '"', $null, $null -ne $f.rows) }
        $e = $this.PushEntry($into, $f.scope, $f.path, $f.owner, $f.owner_path, $f.section, $f.level)
        $e.rows = $f.rows
    }

    <# RETURN: nothing; what follows an entry on its line is checked -- the entry began on line 'line_before'. #>
    hidden [void] AfterEntry([int]$line_before) {
        $cur = $this.cursor
        if ($cur.i_col -eq 0 -and $cur.i_line -gt $line_before) { return }   # it left its line already
        if ($cur.AtEnd()) { return }
        #  A '}' BEHIND A VALUE is no separator's business: it closes this
        #  object, or the body says "unmatched '}'" itself.
        $found = [Hwucon]::RestOfLineFree($cur, '}')
        if ($this.StepForeign()) {
            if ($null -ne [Hwucon]::RestOfLineFree($cur, '}')) { $cur.SkipEntry('}') }
        } elseif ($null -ne $found) {
            [Hwucon]::SeparatorFault($cur, $this.file, $this.fault_list, 'a value', $found)
            $cur.SkipEntry('}')
        }
        if ($cur.mute -eq 0) { $cur.foreign_line = -1 }
    }

    <#
    RETURN: nothing; the key of the section's entry at the cursor is noted, to be
            checked against what the object states ('CheckAdapted'). ONE MISTAKE,
            ONE FAULT: a key stated twice in the section, a path ('a.b') or
            'given' -- refused as written -- is not checked. 'cell': the entry
            is that cell, $null for none; 'row_f': it is a row of a table.
    #>
    hidden [void] SectionEntryBegin([HwuconFrame]$f, [bool]$bare_f, [HwuconCell]$cell, [bool]$row_f) {
        $body = $f.section.body
        $f.entry_n = $body.entry_list.Count
        if ($this.cursor.mute -gt 0) { return }
        $cur      = $this.cursor
        $head_col = -1
        $key      = $null
        $object_f = $false
        if ($null -ne $cell) {
            $key      = $cell.key
            $object_f = $cur.Peek() -ceq '{'
            $bare_f   = -not $cell.quoted_f
        } else {
            $key  = [Hwucon]::ParseKey($cur, $this.file, [System.Collections.Generic.List[ParseFault]]::new())
            #  A key that a foreign character parts from no binder is none: the entry
            #  says that alone (H-83).
            $behind = [Hwucon]::BlankEnd($cur.text, $cur.i_col)
            $cur.i_col = [Hwucon]::GapEnd($cur.text, $cur.i_col)
            if ($cur.i_col -ne $behind -and $cur.Peek() -cne ':' -and $cur.Peek() -cne '{') { $key = $null }
            if (-not $row_f -and $cur.Peek() -ceq '[') { $head_col = $cur.i_col }
            if ($cur.Peek() -ceq ':') { $cur.Skip(1); $cur.i_col = [Hwucon]::GapEnd($cur.text, $cur.i_col) }
            $object_f = $row_f -or $cur.Peek() -ceq '{'
            $this.GoTo($f.line, $f.column)
        }
        if ($null -eq $key -or $null -ne $body.Get($key) -or ($bare_f -and ($key.IndexOf('.') -ge 0 -or [string]::Equals($key, 'given')))) { return }
        if ($head_col -ge 0) {
            #  The columns of a table behind the key are passed over, without a word.
            $loud = $this.fault_list
            $this.fault_list = [System.Collections.Generic.List[ParseFault]]::new()
            $cur.i_col = $head_col
            [void]$this.ParseHead('')
            $this.fault_list = $loud
            if ($cur.Peek() -ceq ':') { $cur.Skip(1); $cur.i_col = [Hwucon]::GapEnd($cur.text, $cur.i_col) }
            $object_f = $cur.Peek() -ceq '{'
            $this.GoTo($f.line, $f.column)
        }
        $this.pending.Add(@{ path = $f.section.owner_path; key = $key; object_f = $object_f; position = $cur.Position(); order = $this.pending.Count })
    }

    <# RETURN: nothing; a value that the section's entry stated is PICKED for its key, where the section applies and no deeper one picks it. #>
    hidden [void] SectionEntryEnd([HwuconFrame]$f) {
        $section = $f.section; $entries = $section.body.entry_list
        if (-not $section.record_f -or $entries.Count -le $f.entry_n) { return }
        $entry = $entries[$entries.Count - 1]
        if ($entry.node -is [ObjectNode]) { return }
        $member = $this.Child($section.owner_path, 'k' + $entry.key)
        $pick   = $null
        if ($this.picks.TryGetValue($member, [ref]$pick) -and $pick.depth -ge $section.depth) { return }
        $this.picks[$member] = @{ line = $f.line; column = $f.column; body_path = $section.body_path; depth = $section.depth; context = $section.context
                                  cell = $(if ($f.kind -ceq 'row') { $f.cell } else { $null }) }
    }

    <#
    RETURN: nothing. A VARIANT ADAPTS WHAT STANDS (ruled 2026-12-21, README
            H-73): every key a section states must be stated by its object
            generally, an object as an object and a value as a value; a fault
            each, else -- the same in every reading.
    #>
    hidden [void] CheckAdapted() {
        $refused = [System.Collections.Generic.HashSet[int]]::new()       # no second fault below it
        foreach ($p in ($this.pending | Sort-Object { $_.position.line }, { $_.position.column }, { $_.order })) {
            $member  = $this.Child($p.path, 'k' + $p.key)
            $kind    = $this.KindOf($member)
            $under_f = $refused.Contains($p.path)
            $k       = $p.key
            $message = if ($kind -ceq '')                                { "'$k': the object states no '$k'; a variant adapts what stands" }
                       elseif ($kind -ceq 'object' -and -not $p.object_f) { "'$k' is an object; a variant adapts its members: '$k { ... }'" }
                       elseif ($kind -ceq 'value' -and $p.object_f)       { "'$k' is a value, not an object; a variant replaces it as a value" }
                       else { $null }
            if ($null -ne $message -and -not $under_f) { $this.Fault($p.position, $message) }
            if ($p.object_f -and ($under_f -or $kind -cne 'object')) { [void]$refused.Add($member) }
        }
    }

    # --------------------------------------------------------------- the lists

    <# RETURN: bool, what follows an item on its line may; $false, not: one fault, the junk stepped over to the next ',', closer or line end (python hwucon, 2026-12-20). #>
    hidden [bool] ItemEnds() {
        $cur = $this.cursor
        if ($cur.AtEnd()) { return $true }
        if ($this.StepForeign()) {
            $rest = [Hwucon]::RestOfLineFree($cur, ']')
            if ($null -ne $rest -and $rest -cne '}') { $cur.SkipUnquoted() }
            return $false
        }
        $found = [Hwucon]::RestOfLineFree($cur, ']')
        if ($null -eq $found -or $found -ceq '}') { return $true }
        [Hwucon]::SeparatorFault($cur, $this.file, $this.fault_list, 'an item', $found)
        $this.SkipBlanks()
        $cur.SkipUnquoted()
        return $false
    }

    <# RETURN: nothing; where an item was refused and nothing consumed, the refused character is stepped over. #>
    hidden [void] StepOver([HwuconFrame]$f) {
        $cur = $this.cursor
        if ($cur.i_line -eq $f.line -and $cur.i_col -eq $f.column) { $cur.Skip($cur.Peek().Length) }
    }

    <# RETURN: bool, the list goes on; $false, it has ended -- 'faulty_f' where it never closes. #>
    hidden [bool] ListGoesOn([HwuconFrame]$f) {
        $cur = $this.cursor
        while ($true) {
            [Hwucon]::SkipBlank($cur)
            if ($this.StepForeign()) { if ($f.kind -ceq 'joined') { $f.faulty_f = $true }; continue }
            if ($cur.AtEnd()) { $this.FaultHere("unterminated list: ']' missing"); $f.faulty_f = $true; return $false }
            $c = $cur.Peek()
            if ($c -ceq ']') { $cur.Skip(1); return $false }
            if ($c -ceq '}') {
                #  A BRACE CLOSES THE OBJECT AROUND THE LIST: the ']' was forgotten.
                $this.FaultHere("unterminated list: ']' missing before '}'"); $f.faulty_f = $true; return $false
            }
            if ($c -cne ',') { return $true }
            $cur.Skip(1)
        }
        return $false
    }

    <# RETURN: nothing; the list has read on: an item waits, or the list has ended. #>
    hidden [void] ListStep([HwuconFrame]$f) {
        if ($f.phase -ceq 'read') {
            if ($null -eq $this.done) { $this.StepOver($f) } else { $f.items.Add($this.done); [void]$this.ItemEnds() }
        }
        if (-not $this.ListGoesOn($f)) { $this.End([ListNode]::new($f.items.ToArray(), $f.position)); return }
        $f.line  = $this.cursor.i_line; $f.column = $this.cursor.i_col
        $f.phase = 'read'
        $this.Value($true, $f.scope, $f.path, $f.items.Count)
    }

    <#
    RETURN: nothing; the LIST RELATION '~[ ... ]' has read on (ruled 2026-12-21):
            its items in the order written, every '{name}' replaced by the items
            of the LIST the key 'name' holds above. It joins, and nothing else.
            It ends in $null where it is faulty.
    #>
    hidden [void] JoinedStep([HwuconFrame]$f) {
        $cur = $this.cursor
        if ($f.phase -ceq 'read') {
            $f.phase = 'begin'
            if ($null -eq $this.done) { $f.faulty_f = $true; $this.StepOver($f) }
            else { $f.items.Add($this.done); if (-not $this.ItemEnds()) { $f.faulty_f = $true } }
        }
        while ($true) {
            if (-not $this.ListGoesOn($f)) {
                $this.End($(if ($f.faulty_f) { $null } else { [ListNode]::new($f.items.ToArray(), $f.position) }))
                return
            }
            if ($cur.Peek() -cne '{') { break }
            $at       = $cur.Position()
            $line     = $cur.line_list[$cur.i_line]
            $place_of = { param($i) [Hwucon]::PlaceAt($line, $i) }.GetNewClosure()
            $found    = [Hwucon]::NameAt($cur.text, $cur.i_col, $this.file, $this.fault_list, $place_of)
            $cur.i_col = $found[1]
            if ($null -eq $found[0]) { $f.faulty_f = $true }
            else {
                $node = [Hwucon]::Lookup([string[]]$found[2], $f.scope)
                if ($node -is [ListNode]) { $f.items.AddRange($node.item_list) }
                else {
                    $f.faulty_f = $true
                    $this.Fault($at, $(if ($null -eq $node) { [Hwucon]::NoKey($found[0], [string[]]$found[2], $f.scope) }
                                       else { "'{$($found[0])}' holds $([Hwucon]::KindText($node)); a list relation joins lists only" }))
                }
            }
            if (-not $this.ItemEnds()) { $f.faulty_f = $true }
        }
        $f.line  = $cur.i_line; $f.column = $cur.i_col
        $f.phase = 'read'
        $this.Value($true, $f.scope, $f.path, $f.items.Count)
    }

    # --------------------------------------------------------------- the entry

    <# RETURN: nothing; the entry has gone on, or ended. #>
    hidden [void] EntryStep([HwuconFrame]$f) {
        switch ($f.phase) {
            'begin'     { $this.EntryBegin($f); return }
            'discarded' { $this.Overridden($f); return }
            'picked'    {
                $this.cursor.mute--; $this.fault_list = $f.loud
                $this.self_key = $null; $this.self_node = $null
                $this.around   = $f.around
                $this.GoTo($f.after_line, $f.after_col)
            }
            'given'     { $this.Fault($f.key_position, "'given' holds the keys that templates and expressions name; it is written 'given { ... }'") }
            'object'    { if (-not [object]::ReferenceEquals($f.standing, $f.into)) { $this.Enter($f, $f.into) } }
            'value'     {
                if ($null -ne $this.done) {                              # else the value parser has recovered already
                    if ($f.general_f) { $this.general[$f.member] = if ($this.done -is [ObjectNode]) { 'object' } else { 'value' } }
                    $this.Enter($f, $this.done)
                }
            }
        }
        $this.End($null)
    }

    <# RETURN: nothing; 'node' is the value of the entry's member -- or refused, where one stands already: the first stands. #>
    hidden [void] Enter([HwuconFrame]$f, [object]$node) {
        if ($null -ne $f.standing) { $this.Fault($f.key_position, "duplicate key '$($f.key)'; the first stands, this one is refused") }
        else { $f.node.entry_list.Add([Entry]::new($f.name[$f.name_n - 1], $f.key_position, $node)) }
    }

    <# RETURN: nothing; the entry has ended in a fault at 'position' -- $null, said already --, the parse recovers behind it. #>
    hidden [void] Refused([Position]$position, [string]$message) {
        if ($null -ne $position) { $this.Fault($position, $message) }
        $this.cursor.SkipEntry('}')
        $this.End($null)
    }

    <# RETURN: nothing; the entry at the cursor is begun: it has ended -- a fault recorded, the parse recovered -- or it waits for what it needs read, in the phase that takes it. #>
    hidden [void] EntryBegin([HwuconFrame]$f) {
        $cur  = $this.cursor
        $c    = $cur.Peek()
        $cell = $f.cell
        $rows = $f.rows
        $head = $null
        if ($c -ceq '@' -and $null -eq $cell) {
            if ($null -ne $rows) { $this.RefusedSection($rows); $this.End($null); return }
            $f.phase = 'done'
            $s = $this.Push('section', $null, $f.scope, $f.path)
            $s.owner = $f.owner; $s.owner_path = $f.owner_path; $s.level = $f.level
            return
        }
        $quoted_f       = $c -ceq '"'
        $begin_line     = $cur.i_line; $begin_col = $cur.i_col
        $entry_scope    = $f.scope; $entry_path = $f.path
        $f.key_position = $cur.Position()
        if ($null -ne $cell) {
            #  A CELL: its key stands in the table's head, its value here.
            $f.key = $cell.key; $quoted_f = $cell.quoted_f
        } else {
            $f.key = [Hwucon]::ParseKey($cur, $this.file, $this.fault_list)
        }
        $key            = $f.key
        if ($null -eq $key) { $this.Refused($null, ''); return }
        if (-not $quoted_f -and [string]::Equals($key, 'include')) {
            #  'include' BARE IS REFUSED, IN QUOTES IT IS A KEY (2026-12-20).
            [Hwucon]::Fault($this.fault_list, 'REFUSED', $this.file, $f.key_position,
                           "'include' is not supported: a specification refers to nothing outside its file; a key of that name carries quotes: `"include`"")
            $this.Refused($null, ''); return
        }
        #  Blanks only: a comment between a key and its binder leaves the key without one.
        if ($null -eq $cell) { $this.SkipBlanks() }
        #  A FOREIGN CHARACTER IS NAMED AND STEPPED OVER: where the binder stands
        #  behind it, the entry is read on (README H-83).
        if ($null -eq $cell -and $this.StepForeign()) {
            $c = $cur.Peek()
            if ($c -cne ':' -and $c -cne '{' -and -not ($c -ceq '[' -and ($quoted_f -or -not [string]::Equals($key, 'given')))) { $this.Refused($null, ''); return }
        }
        if (-not $quoted_f -and [string]::Equals($key, 'variants')) {
            $this.Declaration($f.key_position, $f.path -eq 0 -and $null -eq $f.section -and $null -eq $this.around -and $this.discard -eq 0)
            $this.End($null); return
        }
        #  A FOLDED TABLE (README H-85): the columns stand behind the key.
        if ($null -ne $rows) {
            if ($cur.Peek() -cne ':') {
                $shown = if ($quoted_f) { "`"$key`"" } else { $key }
                $this.FaultHere("a row of a table is written '$($shown): [ ... ]'")
                $this.SkipBlock('}'); $this.End($null); return
            }
        } elseif ($null -eq $cell -and $cur.Peek() -ceq '[' -and ($quoted_f -or -not [string]::Equals($key, 'given'))) {
            $head = $this.ParseHead($key)
            if ($null -eq $head) { $this.Refused($null, ''); return }
        }
        if ($null -eq $cell -and -not [Hwucon]::EntryBinder($cur, $this.file, $this.fault_list, $key, $begin_col)) { $this.End($null); return }
        if ($null -ne $rows -and $cur.Peek() -cne '[') {
            $this.FaultHere("a row of a table is written '[ ... ]', a cell per column")
            $this.SkipBlock('}'); $this.End($null); return
        }

        #  A DOT IN A BARE KEY IS A PATH, as in HOCON (intend/61 o-10): a key in quotes is one key, dots and all.
        [string[]]$path = if ($quoted_f -or $key.IndexOf('.') -lt 0) { ,$key } else { $key.Split('.') }
        foreach ($part in $path) { if (-not $part) { $this.Refused($f.key_position, "'$key' is no path: a name is missing beside a dot"); return } }
        $f.name = $path; $f.name_n = $path.Length
        if ($null -ne $f.section -and ($path.Length -gt 1 -or (-not $quoted_f -and [string]::Equals($key, 'given')))) {
            #  A SECTION ADAPTS ITS OBJECT MEMBER BY MEMBER, an object in it the
            #  members of the object of that name: written as the object is.
            $this.Refused($f.key_position, $(if ($path.Length -eq 1) { "'given' stands in no variant section" }
                else { "a variant section states keys as its object does, not '$key': '$($path -join ' { '): ... }'$(' }' * ($path.Length - 2))" }))
            return
        }
        $f.general_f = $null -eq $f.section -and $this.cursor.mute -eq 0
        $may_apply_f = $this.apply_f -and $this.discard -eq 0 -and $null -eq $f.section
        for ($k = 0; ; $k++) {
            $last_f = $k + 1 -eq $path.Length
            if (-not $quoted_f -and [string]::Equals($path[$k], 'given')) { $f.member = $this.Child($f.path, 'g') }
            else {
                $f.member = $this.Child($f.path, 'k' + $path[$k])
                if ($f.general_f -and -not $last_f) { $this.general[$f.member] = 'object' }
                if ($may_apply_f -and $this.picks.ContainsKey($f.member)) {
                    #  A SECTION THAT APPLIES OVERRIDES IT: the statement is read
                    #  into nothing -- its faults remain faults.
                    $this.GoTo($begin_line, $begin_col)
                    $this.discard++
                    $f.name_n = $k + 1
                    $f.into   = [ObjectNode]::new($cur.Position())
                    $f.phase  = 'discarded'
                    $again = $this.PushEntry($f.into, $entry_scope, $entry_path, $f.into, $entry_path, $null, [System.Collections.Generic.List[object]]::new())
                    $again.cell = $cell; $again.rows = $rows
                    return
                }
            }
            if ($last_f) { break }
            $inner = [Hwucon]::MemberObject($f.node, $path[$k], $quoted_f, $key, $f.key_position, $this.file, $this.fault_list)
            if ($null -eq $inner) { $this.Refused($null, ''); return }
            $f.node  = $inner
            $f.scope = [HwuconScope]::new($f.scope, $inner, $null, $false)
            $f.path  = $f.member
        }
        $name = $path[$path.Length - 1]

        if (-not $quoted_f -and [string]::Equals($name, 'given')) {
            # THE AUTHOR'S OWN KEYS (intend/61 o-7): seen by the templates and
            # expressions below, part of no result.
            if ($cur.Peek() -cne '{') { $f.phase = 'given'; $this.Value($false, $f.scope, 0, -1); return }
            if ($null -eq $f.node.private_keys) { $f.node.private_keys = [ObjectNode]::new($f.key_position) }
            $cur.Skip(1)
            $f.phase = 'done'
            [void]$this.PushBody($f.node.private_keys, '}', $f.scope, $f.member)
            return
        }
        if ($null -ne $f.section) {
            $f.scope = [HwuconScope]::new($f.scope, $this.GeneralValue($f, $name), $name, $false)
            $this.self_key = $null; $this.self_node = $null
        }
        $standing   = $f.node.Get($name)
        $f.standing = if ($null -ne $standing) { $standing.node } else { $null }
        $stands_f   = $f.standing -is [ObjectNode]
        $brace_f    = $cur.Peek() -ceq '{'
        #  AN OBJECT, HOWEVER IT IS WRITTEN: '{ }', a table of named rows, a row.
        $object_f   = $brace_f -or $null -ne $rows
        if ($null -ne $rows -and $this.discard -eq 0) {
            $before = $null
            if ($this.row_of.TryGetValue($f.member, [ref]$before) -and [object]::ReferenceEquals($before, $rows)) {
                #  ONE MISTAKE, ONE FAULT: a row stated twice is refused whole.
                $this.Fault($f.key_position, "duplicate key '$key'; the first stands, this one is refused")
                $this.SkipBlock('}'); $this.End($null); return
            }
            $this.row_of[$f.member] = $rows
        }
        if ($null -ne $f.section -and $object_f) {
            #  AN OBJECT IN A SECTION ADAPTS THE MEMBERS of the general object of
            #  its name (ruled 2026-12-21): read as a section of that object.
            $cur.Skip(1)
            $outer   = $f.section
            $f.into  = if ($stands_f) { $f.standing } else { [ObjectNode]::new($f.key_position) }
            $f.phase = 'object'
            $inner   = [HwuconSection]::new($this.Child($outer.owner_path, "k$name"), $f.into, $f.member, $outer.depth, $outer.context, $outer.record_f)
            if ($null -ne $rows) { [void]$this.PushRow($rows, $f.into, $f.scope, $f.member, $inner) }
            else {
                $this.PushSectionBody($f.into, $f.scope, $f.member, $null, $inner)
                $this.stack[$this.stack.Count - 1].rows = $head
            }
            return
        }
        if ($f.general_f) { $this.general[$f.member] = if ($object_f -or $stands_f) { 'object' } else { 'value' } }
        if ($object_f -and $stands_f) {
            #  FURTHER MEMBERS OF AN OBJECT THAT STANDS: described, not merged.
            $cur.Skip(1)
            $f.phase = 'done'
            if ($null -ne $rows) { [void]$this.PushRow($rows, $f.standing, $f.scope, $f.member, $null) }
            else { $b = $this.PushBody($f.standing, '}', $f.scope, $f.member); $b.rows = $head }
            return
        }
        $f.phase = 'value'
        if ($null -ne $head -and -not $object_f) {
            #  THE ROWS STAND IN A LIST, an object each.
            $position = $cur.Position()
            $cur.Skip(1)
            $r = $this.Push('rows', $null, $f.scope, $f.member)
            $r.items = [System.Collections.Generic.List[object]]::new(); $r.position = $position; $r.rows = $head
        } elseif ($null -ne $head -or $null -ne $rows) {
            $cur.Skip(1)
            $node = [ObjectNode]::new($cur.Position())
            if ($null -ne $rows) { [void]$this.PushRow($rows, $node, $f.scope, $f.member, $null) }
            else { $b = $this.PushBody($node, '}', $f.scope, $f.member); $b.rows = $head }
        } else {
            $this.Value($null -ne $cell, $f.scope, $f.member, -1)
        }
    }

    # ------------------------------------------------------------ folded tables

    <# RETURN: nothing; what is left of a faulty entry is stepped over as 'SkipEntry' does -- and the '{ }' and '[ ]' it opens, over as many lines as they take, texts and comments passed over. #>
    hidden [void] SkipBlock([string]$closer_set) {
        $cur = $this.cursor; $depth = 0
        while (-not $cur.AtEnd()) {
            $t = $cur.text; $n = $t.Length; $k = $cur.i_col
            while ($k -lt $n) {
                $c = $t[$k]
                if ($c -ceq '"') {
                    $k++
                    while ($k -lt $n -and $t[$k] -cne '"') { if ($t[$k] -ceq '\') { $k += 2 } else { $k++ } }
                    $k++
                    continue
                }
                if ($c -ceq '#' -or ($c -ceq '/' -and $k + 1 -lt $n -and $t[$k + 1] -ceq '/')) { break }
                if ($c -ceq '{' -or $c -ceq '[') { $depth++ }
                elseif ($c -ceq '}' -or $c -ceq ']') {
                    if ($depth -eq 0 -and $closer_set.IndexOf($c) -ge 0) { $cur.i_col = $k; return }
                    $depth--
                }
                elseif ($c -ceq ',' -and $depth -le 0) { $cur.i_col = $k; return }
                $k++
            }
            $cur.SkipLine()
            if ($depth -le 0) { return }
        }
    }

    <# RETURN: nothing; a variant section stands inside the folded table of 'rows': a fault that names the form that adapts it, and the section is stepped over (README H-86). #>
    hidden [void] RefusedSection([HwuconRows]$rows) {
        $cur   = $this.cursor
        $named = '@' + [regex]::Match($cur.text.Substring($cur.i_col + 1), '^[A-Z0-9_.]*').Value
        if ($rows.list_f) {
            $this.FaultHere("a table holds rows only; a variant adapts the list of rows from outside, as a whole: '$named { <table> [ ... ]: [ ... ] }'")
        } else {
            $this.FaultHere("a table holds rows only; a variant adapts a cell from outside: '$named { <table> { <row> { <column>: ... } } }'")
        }
        $this.SkipBlock('}]')
    }

    <# RETURN: bool, what begins at the cursor is the table's next row and no cell: 'key: [' -- or a bare '[' where 'bare_f' says that no cell is due: behind a fault, behind the last column. The cursor stays. #>
    hidden [bool] RowBegins([bool]$bare_f) {
        $cur = $this.cursor
        $c   = $cur.Peek()
        if ($c -ceq '[') { return $bare_f }
        if ($c -ceq '' -or $c -ceq "`n" -or ']}@$!~{'.IndexOf($c, [System.StringComparison]::Ordinal) -ge 0) { return $false }
        $line = $cur.i_line; $col = $cur.i_col
        $key  = [Hwucon]::ParseKey($cur, $this.file, [System.Collections.Generic.List[ParseFault]]::new())
        $t    = $cur.text
        $k    = [Hwucon]::BlankEnd($t, $cur.i_col)
        $result = $null -ne $key -and $k -lt $t.Length -and $t[$k] -ceq ':'
        if ($result) {
            $k      = [Hwucon]::BlankEnd($t, $k + 1)
            $result = $k -lt $t.Length -and $t[$k] -ceq '['
        }
        $this.GoTo($line, $col)
        return $result
    }

    <# RETURN: bool, the path of 'shorter' is the beginning of the path of 'longer', or the whole of it. #>
    static hidden [bool] PathBegins([HwuconCell]$longer, [HwuconCell]$shorter) {
        if ($shorter.path.Length -gt $longer.path.Length) { return $false }
        for ($i = 0; $i -lt $shorter.path.Length; $i++) { if (-not [string]::Equals($shorter.path[$i], $longer.path[$i])) { return $false } }
        return $true
    }

    <# RETURN: string, why the key of 'cell' is no column beside those of 'column' that are one; $null, it is one, and 'cell' holds its path. #>
    hidden [object] ColumnRefused([HwuconCell]$cell, [object]$column) {
        $key = $cell.key
        [string[]]$path = if ($cell.quoted_f -or $key.IndexOf('.') -lt 0) { ,$key } else { $key.Split('.') }
        if (-not $cell.quoted_f -and ([string]::Equals($path[0], 'given') -or [string]::Equals($path[0], 'variants') -or [string]::Equals($path[0], 'include'))) {
            return "'$key' is no column; a key of that name carries quotes: `"$key`""
        }
        foreach ($part in $path) { if (-not $part) { return "'$key' is no path: a name is missing beside a dot" } }
        $cell.path = $path
        foreach ($other in $column) {
            if ($null -ne $other -and $other.path.Length -eq $path.Length -and [HwuconParse]::PathBegins($other, $cell)) { return "column '$key' stands twice" }
        }
        #  THE FIRST COLUMN THAT LEADS THROUGH ITS PATH -- or, where none does, the
        #  one whose path is the shortest beginning of it.
        $found = $null
        foreach ($other in $column) {
            if ($null -ne $other -and [HwuconParse]::PathBegins($other, $cell)) { $found = $other; break }
        }
        if ($null -eq $found) {
            foreach ($other in $column) {
                if ($null -ne $other -and [HwuconParse]::PathBegins($cell, $other) -and ($null -eq $found -or $other.path.Length -lt $found.path.Length)) { $found = $other }
            }
        }
        if ($null -ne $found) { return "column '$key' and column '$($found.key)' state the same member" }
        return $null
    }

    <# RETURN: nothing; the cursor stands past what follows a cell -- or a column, a row: 'what' -- on its line: a fault where something stands there that is no ',', comment or ']', the junk stepped over. 'brace_f': a '}' may stand there, it is its owner's. #>
    hidden [void] AfterCell([string]$what, [bool]$brace_f) {
        $cur   = $this.cursor
        $found = [Hwucon]::RestOfLineFree($cur, ']')
        if ($this.StepForeign()) {
            $rest = [Hwucon]::RestOfLineFree($cur, ']')
            if ($null -ne $rest -and -not ($brace_f -and $rest -ceq '}')) { $cur.SkipUnquoted() }
            return
        }
        if ($null -eq $found -or ($brace_f -and $found -ceq '}')) { return }
        [Hwucon]::SeparatorFault($cur, $this.file, $this.fault_list, $what, $found)
        $this.SkipBlanks()
        $cur.SkipUnquoted()
    }

    <#
    RETURN: HwuconRows, the columns of the folded table 'key', the cursor on the
            '{' or ':' that opens its rows; $null, no table stands here (fault
            recorded). A column is a key, written as a key. A COLUMN THAT IS NONE
            is a fault, and the rows are read all the same: one mistake, one
            fault. Its faults are said only where rows follow: '[ 1, 2 ]' behind a
            key is a list whose ':' was forgotten.
    #>
    hidden [HwuconRows] ParseHead([string]$key) {
        $cur    = $this.cursor
        $said   = $this.fault_list
        $found  = [System.Collections.Generic.List[ParseFault]]::new()
        $column = [System.Collections.Generic.List[object]]::new()
        $this.fault_list = $found
        $cur.Skip(1)
        while ($true) {
            [Hwucon]::SkipBlank($cur)
            if ($this.StepForeign()) { continue }
            if ($cur.AtEnd()) {
                $this.fault_list = $said
                $this.FaultHere("unterminated columns of '$key': ']' missing")
                return $null
            }
            if ($cur.Peek() -ceq ']') { $cur.Skip(1); break }
            $position = $cur.Position()
            $quoted_f = $cur.Peek() -ceq '"'
            $name     = [Hwucon]::ParseKey($cur, $this.file, $this.fault_list)
            if ($null -eq $name) { $column.Add($null); $cur.SkipEntry(']'); continue }
            $this.AfterCell('a column', $false)
            $cell = [HwuconCell]::new($name, $quoted_f)
            $why  = $this.ColumnRefused($cell, $column)
            if ($null -ne $why) { $this.Fault($position, $why); $column.Add($null) } else { $column.Add($cell) }
        }
        $this.fault_list = $said
        $t = $cur.text
        $k = [Hwucon]::BlankEnd($t, $cur.i_col)
        $cur.i_col = $k
        if ($k -lt $t.Length -and $t[$k] -ceq ':')     { $k = [Hwucon]::BlankEnd($t, $k + 1) }
        elseif ($k -lt $t.Length -and $t[$k] -ceq '[') { $k = $t.Length }
        if ($k -ge $t.Length -or ($t[$k] -cne '{' -and $t[$k] -cne '[')) {
            $this.FaultHere("behind the columns of '$key' stand its rows, '{' or ': ['; a list is written '$($key): [ ... ]'")
            return $null
        }
        if ($column.Count -eq 0) { $found.Add([ParseFault]::new('SYNTAX', $this.file, $cur.Position(), 'a table has a column')) }
        $rows = [HwuconRows]::new($column.ToArray(), $found.Count -gt 0, $t[$k] -ceq '[')
        $said.AddRange($found)
        return $rows
    }

    <#
    RETURN: HwuconFrame, the new top frame: the cells up to ']' -- the cursor
            stands behind the '[' -- as the members of 'node' that the columns
            name. A CELL IS READ AS AN ENTRY, its column as the key: only so does
            a variant reach it (README H-86). 'section': the one the row is read
            in, $null for none.
    #>
    hidden [HwuconFrame] PushRow([HwuconRows]$rows, [ObjectNode]$node, [HwuconScope]$outer, [int]$path, [HwuconSection]$section) {
        $cur = $this.cursor
        $at  = $cur.Position()
        $f   = $this.Push('row', $node, [HwuconScope]::new($outer, $node, $null, $false), $path)
        $f.rows       = $rows
        $f.position   = [Position]::new($at.line, $at.column - 1)
        $f.owner      = if ($null -ne $section) { $null } else { $node }
        $f.owner_path = if ($null -ne $section) { $section.owner_path } else { $path }
        $f.section    = $section
        $f.level      = [System.Collections.Generic.List[object]]::new()
        $f.fault_f    = $rows.fault_f
        $f.line       = $cur.i_line
        return $f
    }

    <# RETURN: nothing; the row has ended: the cells it lacks are a fault, where its count is held against it. #>
    hidden [void] RowEnded([HwuconFrame]$f) {
        $rows = $f.rows
        if ($f.cell_n -lt $rows.cell.Length -and -not $f.fault_f) {
            $lacking = @(for ($i = $f.cell_n; $i -lt $rows.cell.Length; $i++) { "'$($rows.cell[$i].key)'" }) -join ', '
            $this.Fault($f.position, "the row lacks $lacking; a cell that holds nothing is written 'null'")
        }
        $this.End($f.node)
    }

    <# RETURN: nothing; the row has read on: a cell waits on top, or the row has ended. #>
    hidden [void] RowStep([HwuconFrame]$f) {
        $cur = $this.cursor; $rows = $f.rows; $n = $rows.cell.Length
        $after_f = $false
        if ($f.phase -ceq 'read') {
            if ($f.silent_f) { $this.fault_list = $f.fault }         # what stands in no column is read into nothing, without a word
            elseif ($null -ne $f.section) { $this.SectionEntryEnd($f) }
            $after_f = $true
        } else {
            [Hwucon]::SkipBlank($cur)
            if ($this.StepForeign()) { return }
            if ($cur.Peek() -ceq ']') { $cur.Skip(1); $this.RowEnded($f); return }
            $lost_f = $cur.i_line -gt $f.line -and $this.RowBegins($f.fault_f -or $f.cell_n -ge $n)
            if ($cur.AtEnd() -or $cur.Peek() -ceq '}' -or $lost_f) {
                #  THE NEXT ROW, or what holds the table, begins: the ']' is missing
                #  -- said once, and never where a fault ate it.
                if (-not ($lost_f -and $f.fault_f -and -not $rows.fault_f)) { $this.Fault($f.position, "unterminated row: ']' missing") }
                if ($lost_f) { $cur.i_col = 0 }
                $f.fault_f = $true
                $this.RowEnded($f); return
            }
            $f.fault      = $this.fault_list; $f.fault_n = $this.fault_list.Count
            $f.after_line = $cur.i_line; $f.after_col = $cur.i_col
            $f.line       = $cur.i_line; $f.column = $cur.i_col
            $cell         = if ($f.cell_n -lt $n) { $rows.cell[$f.cell_n] } else { $null }
            $f.cell       = $cell
            $f.silent_f   = $false
            if ($cur.Peek() -ceq '@') {
                $this.RefusedSection($rows)
                $after_f = $true
            } elseif ($null -eq $cell) {
                if ($f.cell_n -ge $n -and -not $f.fault_f) { $this.FaultHere("the row has more cells than the table columns ($n)") }
                $f.silent_f      = $true
                $this.fault_list = [System.Collections.Generic.List[ParseFault]]::new()
                $f.phase         = 'read'
                $this.Value($true, $f.scope, 0, -1)
                return
            } else {
                $into = if ($null -ne $f.section) { $f.section.body } else { $f.node }
                if ($null -ne $f.section) { $this.SectionEntryBegin($f, $false, $cell, $false) }
                $f.phase = 'read'
                $e = $this.PushEntry($into, $f.scope, $f.path, $f.owner, $f.owner_path, $f.section, $f.level)
                $e.cell = $cell
                return
            }
        }
        if ($after_f) {
            $f.phase = 'begin'
            $f.cell_n++
            if ($cur.i_line -eq $f.after_line -and $cur.i_col -eq $f.after_col) { $cur.Skip([Math]::Max(1, $cur.Peek().Length)) }
            elseif ($f.fault.Count -eq $f.fault_n -and -not $cur.AtEnd()) { $this.AfterCell('a cell', $true) }
            if ($f.fault.Count -gt $f.fault_n) { $f.fault_f = $true }
        }
    }

    <# RETURN: nothing; the rows of a table that stand in a list have read on: a row waits on top, or the list has ended. #>
    hidden [void] RowsStep([HwuconFrame]$f) {
        $cur = $this.cursor
        if ($f.phase -ceq 'read') {
            $f.items.Add($this.done)
            $f.phase = 'begin'
            if (-not $cur.AtEnd() -and -not ($cur.i_col -eq 0 -and $cur.i_line -gt $f.line)) {
                $found = [Hwucon]::RestOfLineFree($cur, ']')
                if ($null -ne $found -and $found -cne '}' -and -not [Hwucon]::ForeignF($cur.text, [Hwucon]::BlankEnd($cur.text, $cur.i_col))) {
                    [Hwucon]::SeparatorFault($cur, $this.file, $this.fault_list, 'a row', $found)
                    $this.SkipBlanks()
                    $cur.SkipUnquoted()
                }
            }
        }
        [Hwucon]::SkipBlank($cur)
        if ($this.StepForeign()) { return }
        $c = $cur.Peek()
        if ($cur.AtEnd() -or $c -ceq '}') {
            $this.FaultHere($(if ($cur.AtEnd()) { "unterminated table: ']' missing" } else { "unterminated table: ']' missing before '}'" }))
            $this.End([ListNode]::new($f.items.ToArray(), $f.position)); return
        }
        if ($c -ceq ']') { $cur.Skip(1); $this.End([ListNode]::new($f.items.ToArray(), $f.position)); return }
        if ($c -ceq '@') { $this.RefusedSection($f.rows); return }
        if ($c -cne '[') {
            $this.FaultHere("a row of a table is written '[ ... ]', a cell per column")
            $this.SkipBlock(']'); return
        }
        $cur.Skip(1)
        $f.line  = $cur.i_line
        $f.phase = 'read'
        [void]$this.PushRow($f.rows, [ObjectNode]::new($cur.Position()), $f.scope, $this.Child($f.path, "i$($f.items.Count)"), $null)
    }

    <#
    RETURN: object, the value that '{name}' names in the section's entry for
            'name' (ruled 2026-12-21): what the object states generally ABOVE the
            section (H-23) -- or, where the entry is read in the general key's
            place, the value standing there; $null, none.
    #>
    hidden [object] GeneralValue([HwuconFrame]$f, [string]$name) {
        if ($null -ne $this.self_key -and [string]::Equals($this.self_key, $name)) { return $this.self_node }
        $stated = $f.owner
        if ($null -eq $stated) {
            #  An object in a section: its general object is the value the
            #  enclosing entry names, the innermost in scope.
            $s = $f.scope
            while ($null -ne $s -and $null -eq $s.key) { $s = $s.outer }
            if ($null -eq $s -or $s.object -isnot [ObjectNode]) { return $null }
            $stated = $s.object
        }
        $entry = $stated.Get($name)
        if ($null -eq $entry) { return $null }
        return $entry.node
    }

    <#
    RETURN: nothing; the general statement is read into nothing, and, where it
            states its key the first time, THE ENTRY OF THE DEEPEST SECTION THAT
            APPLIES IS READ HERE, with the scope of this place: every relation
            below sees the variant's value (README H-73). Its faults were said
            where the section stands; here it is read without a word, '{name}'
            standing for the general value.
    #>
    hidden [void] Overridden([HwuconFrame]$f) {
        $this.discard--
        if (-not $this.applied.Add($f.member)) { $this.End($null); return }
        #  THE GENERAL VALUE: the statement just read into nothing holds it,
        #  perhaps down a path.
        $held = $f.into
        for ($k = 0; $k -lt $f.name_n; $k++) {
            $entry = if ($held -is [ObjectNode]) { $held.Get($f.name[$k]) } else { $null }
            $held  = if ($null -ne $entry) { $entry.node } else { $null }
        }
        $pick         = $this.picks[$f.member]
        $f.after_line = $this.cursor.i_line; $f.after_col = $this.cursor.i_col
        $f.around     = $this.around; $f.loud = $this.fault_list
        $f.phase      = 'picked'
        $this.GoTo($pick.line, $pick.column)
        $this.around     = $pick.context
        $this.self_key   = $f.name[$f.name_n - 1]; $this.self_node = $held
        $this.fault_list = [System.Collections.Generic.List[ParseFault]]::new()
        $this.cursor.mute++
        $section = [HwuconSection]::new($f.path, $f.node, $pick.body_path, $pick.depth, $pick.context, $false)
        $e = $this.PushEntry($f.node, $f.scope, $pick.body_path, $f.node, $f.path, $section, [System.Collections.Generic.List[object]]::new())
        $e.cell = $pick.cell
    }

    # ------------------------------------- the variant sections and the declaration

    <# RETURN: string, the variant named at the cursor, which stands behind its '@'; '' where none is; it is stepped over, and the blanks behind it. #>
    hidden [string] SectionWord() {
        $word = [Hwucon]::VariantPath($this.cursor.text, $this.cursor.i_col)
        $this.cursor.Skip($word.Length)
        $this.SkipBlanks()
        return $word
    }

    <# RETURN: object, the section for 'word' that stands at this level; $null, none. #>
    static hidden [object] OfLevel([object]$level, [string]$word) {
        foreach ($s in $level) { if ($s.word -ceq $word) { return $s } }
        return $null
    }

    <# RETURN: string, what is wrong with a section for the variant 'word' at this place; $null, nothing. #>
    hidden [object] SectionWrong([string]$word, [object]$level) {
        if (-not $word) { return "'@' alone names no variant: a section is '@<NAMESPACE>.<VARIANT> { ... }'" }
        $namespace = [Hwucon]::NamespaceOf($word)
        if ($namespace -ceq $word) {
            $full = @(foreach ($v in $this.declared) { if ($v.EndsWith(".$word", [System.StringComparison]::Ordinal)) { "'@$v'" } })
            $text = if ($full.Count -gt 0) { $full -join ' or ' } else { "'@<NAMESPACE>.$word'" }
            return "'@$word' names no variant: a section names a variant with its namespace, $text"
        }
        if (-not $this.declared.Contains($word)) {
            $sisters = [Hwucon]::AtList(@(foreach ($v in $this.declared) { if ([Hwucon]::NamespaceOf($v) -ceq $namespace) { $v } }))
            if ($sisters) { return "'@$word' is not declared; '$namespace' has $sisters" }
            return "'@$word' is not declared: 'variants [ ... ]' above declares no namespace '$namespace'"
        }
        if ($level.Count -gt 0 -and [Hwucon]::NamespaceOf($level[0].word) -cne $namespace) {
            return "'@$word' stands beside '@$($level[0].word)': the sections of one level select within one namespace"
        }
        if ($null -ne [HwuconParse]::OfLevel($level, $word)) { return "'@$word' stands twice at this level" }
        for ($a = $this.around; $null -ne $a; $a = $a.outer) {
            if ($a.word.Split('.')[0] -cne $word.Split('.')[0]) { continue }
            if ($word.StartsWith($a.word + '.', [System.StringComparison]::Ordinal)) { return $null }
            return "'@$word' inside '@$($a.word)' can never apply"
        }
        return $null
    }

    <# RETURN: string, what is wrong with the relation of a section for 'word' to 'base'; $null, nothing. #>
    hidden [object] RelationWrong([string]$word, [object]$level, [string]$base) {
        if (-not $base) { return "'@$word :' relates to a section: '@$word : @<NAMESPACE>.<VARIANT> { ... }'" }
        if ([Hwucon]::NamespaceOf($base) -cne [Hwucon]::NamespaceOf($word)) {
            return "'@$base' lies in another namespace than '@$word': a variant relates to one of its own namespace"
        }
        if ($null -eq [HwuconParse]::OfLevel($level, $base)) {
            return "'@$word : @$base': no section '@$base' stands above at this level; a variant relates to one stated before it"
        }
        return $null
    }

    <#
    RETURN: nothing; the head of the variant section '@NAMESPACE.NAME { ... }' at
            the cursor is read: the frame has ended (fault recorded), or waits to
            read its bodies. It applies where its variant is read for and every
            section around it applies; every section is read for its faults in
            every reading (README H-70 .. H-74).
    #>
    hidden [void] SectionBegin([HwuconFrame]$f) {
        $cur        = $this.cursor
        $f.position = $cur.Position()
        $base_at    = $null; $base = $null
        $cur.Skip(1)
        $foreign_f  = $this.StepForeign()
        $word       = $this.SectionWord()
        $foreign_f  = $this.StepForeign() -or $foreign_f
        #  A VARIANT RELATION (ruled 2026-12-21): '@OS.MACOS : @OS.BSD { ... }' --
        #  here MACOS reads as BSD does, and as its own entries say.
        if ($cur.Peek() -ceq ':') {
            $cur.Skip(1); $this.SkipBlanks()
            $foreign_f = $this.StepForeign() -or $foreign_f
            $base_at = $cur.Position()
            $base    = if ($cur.Peek() -ceq '@') { $cur.Skip(1); $this.SectionWord() } else { '' }
            $foreign_f = $this.StepForeign() -or $foreign_f
        }
        if ($cur.Peek() -cne '{') {
            $shown = if ($word) { $word } else { '<NAMESPACE>.<VARIANT>' }
            $this.Refused($(if ($foreign_f) { $null } else { $cur.Position() }), "a variant section is written '@$shown { ... }'")
            return
        }
        $cur.Skip(1)
        $f.after_line = $cur.i_line; $f.after_col = $cur.i_col
        $f.member     = $this.Child($f.path, "@$word")
        $wrong        = $this.SectionWrong($word, $f.level)
        $applies      = $false
        if ($null -ne $wrong) { $this.Fault($f.position, $wrong) }
        else {
            if ($null -ne $base) {
                $faulty = $this.RelationWrong($word, $f.level, $base)
                if ($null -ne $faulty) { $this.Fault($base_at, $faulty); $base = $null }
            }
            $f.level.Add(@{ word = $word; line = $f.after_line; column = $f.after_col; body_path = $f.member; base = $base })
            [void]$this.seen.Add($word)
            $applies = $this.discard -eq 0 -and $this.names -ccontains $word -and ($null -eq $this.around -or $this.around.applies)
            if ($applies) { [void]$this.triggered.Add($word) }
        }
        $this.around = [HwuconAround]::new($this.around, $word, $applies)
        #  THE SECTIONS IT RELATES TO apply here as well, beneath it, in the
        #  reading that picks.
        $f.base  = if ($applies -and -not $this.apply_f -and $null -ne $base) { [HwuconParse]::OfLevel($f.level, $base) } else { $null }
        $f.loud  = $this.fault_list
        $f.phase = 'base'
    }

    <#
    RETURN: nothing; the section has gone on: a body waits on top -- of one it
            relates to, read again in silence, picking, each a step shallower than
            the one that names it; then its own -- or it has ended.
    #>
    hidden [void] SectionStep([HwuconFrame]$f) {
        if ($f.phase -ceq 'begin') { $this.SectionBegin($f); return }
        $a = $this.around
        if ($f.phase -ceq 'body') { $this.around = $a.outer; $this.End($null); return }
        if ($f.base_k -gt 0) { $this.cursor.mute--; $this.fault_list = $f.loud }
        $body = [ObjectNode]::new($f.position)
        if ($null -ne $f.base) {
            $s      = $f.base
            $f.base = if ($null -ne $s.base) { [HwuconParse]::OfLevel($f.level, $s.base) } else { $null }
            $f.base_k++
            $section = [HwuconSection]::new($f.owner_path, [ObjectNode]::new($f.position), $s.body_path, $a.depth - $f.base_k / 1000.0, $a, $true)
            $this.GoTo($s.line, $s.column)
            $this.cursor.mute++
            $this.fault_list = [System.Collections.Generic.List[ParseFault]]::new()
            $this.PushSectionBody($body, $f.scope, $s.body_path, $f.owner, $section)
            return
        }
        $this.GoTo($f.after_line, $f.after_col)
        $f.phase = 'body'
        $this.PushSectionBody($body, $f.scope, $f.member, $f.owner,
                              [HwuconSection]::new($f.owner_path, $body, $f.member, $a.depth, $a, ($a.applies -and -not $this.apply_f)))
    }

    <#
    RETURN: nothing; 'variants [ ... ]' read at the cursor (behind the key) -- a
            tree of names, '@' before each namespace -- into the declared variants
            where it is the text's one declaration at its outermost level
            ('top_f'); read for its faults alone, else (README H-70).
    #>
    hidden [void] Declaration([Position]$key_position, [bool]$top_f) {
        $cur = $this.cursor
        if ($cur.Peek() -ceq ':') { $cur.Skip(1); $this.SkipBlanks(); [void]$this.StepForeign() }
        if ($cur.Peek() -cne '[') {
            $this.Fault($key_position, "'variants' declares the variants of a text: 'variants [ @OS [ WINDOWS, LINUX ] ]'")
            $cur.SkipEntry('}')
            return
        }
        $keep_f = $false
        if (-not $top_f)          { $this.Fault($key_position, "'variants' is declared at the outermost level of a text") }
        elseif ($this.declared_f) { $this.Fault($key_position, "'variants' is declared once in a text") }
        else                      { $keep_f = $true; $this.declared_f = $true }
        $cur.Skip(1)

        #  THE LISTS OPEN: what the innermost declares members of -- a path, '' the
        #  outermost; $null, the name was refused, and so is what its '[' holds.
        $open = [System.Collections.Generic.List[object]]::new(); $open.Add('')
        $last_f = $false; $last = $null                 # a name was just read, and its path
        $bare = $null; $bare_at = $null                 # a namespace whose '[' has not come yet
        while ($true) {
            [Hwucon]::SkipBlank($cur)
            if ($this.StepForeign()) { continue }
            $c  = $cur.Peek()
            $at = $cur.Position()
            if ($null -ne $bare -and $c -and $c -cne '[') { $this.Fault($bare_at, "'@$bare' declares no variant: '@$bare [ <NAME>, ... ]'") }
            $bare = $null
            if (-not $c) { $this.Fault($at, "unterminated declaration: ']' missing"); return }
            if ($c -ceq ']') {
                $cur.Skip(1)
                $open.RemoveAt($open.Count - 1)
                if ($open.Count -eq 0) { return }
                $last_f = $false
                continue
            }
            if ($c -ceq '[') {
                $cur.Skip(1)
                if (-not $last_f) { $this.Fault($at, "'[' follows a name: '<NAME> [ ... ]'"); $last = $null }
                $open.Add($last)
                $last_f = $false
                continue
            }
            $at_f = $c -ceq '@'
            if ($at_f) { $cur.Skip(1); [void]$this.StepForeign() }
            $word = [Hwucon]::VariantName($cur.text, $cur.i_col)
            if (-not $word) {
                $shown = $cur.Peek()
                $this.Fault($at, "$([Hwucon]::WhatItIs($shown.Trim())) cannot stand in 'variants [ ... ]'")
                $cur.Skip($shown.Length)
                $last_f = $false
                continue
            }
            $cur.Skip($word.Length)
            $last_f = $true
            $last   = $this.DeclaredName($open[$open.Count - 1], $word, $at_f, $keep_f, $at)
            if ($null -ne $last -and $open.Count -eq 1) { $bare = $word; $bare_at = $at }
            $behind = $cur.i_col
            $this.SkipBlanks()
            $c = $cur.Peek()
            if (-not $c -or ",[]#`n".IndexOf($c, [System.StringComparison]::Ordinal) -ge 0 -or ($c -ceq '/' -and $cur.Peek(1) -ceq '/') -or [Hwucon]::ForeignF($cur.text, $cur.i_col)) { $cur.i_col = $behind; continue }
            $this.Fault($at, "after a name stands ',', '[', ']' or the line's end, not $([Hwucon]::WhatItIs($c))")
            $cur.SkipUnquoted()
        }
    }

    <# RETURN: string, the path that 'word' declares as a member of 'of'; $null, it is written wrongly (fault recorded) or stands in a list already refused ('of' $null). #>
    hidden [object] DeclaredName([object]$of, [string]$word, [bool]$at_f, [bool]$keep_f, [Position]$at) {
        if ($null -eq $of) { return $null }
        if ($word -cmatch '[a-z]')     { $this.Fault($at, "'$word': a variant is written in capitals, digits and '_'"); return $null }
        if (-not $of -and -not $at_f)  { $this.Fault($at, "'$word': a namespace is written '@$word'"); return $null }
        if ($of -and $at_f)            { $this.Fault($at, "'@$word': a member is written without '@'"); return $null }
        $path = if ($of) { "$of.$word" } else { $word }
        if (-not $keep_f) { return $path }
        if (-not $this.own.Add($path)) { $this.Fault($at, "'@$path' is declared twice") }
        #  A NAME A TABLE HANDED IN DECLARES TOO is the same name: the
        #  declarations meet, they do not collide.
        elseif (-not $this.declared.Contains($path)) { $this.declared.Add($path) }
        return $path
    }
}


<#
The expression of '!{ ... }', read by descent on its own stack:
    expression = term   { ("+" | "-") term }
    term       = factor { "*" factor }
    factor     = ("+" | "-") factor | "(" expression ")" | "{" name "}" | integer
#>
[NoRunspaceAffinity()]
class HwuconDerived {
    [string] $text; [int] $i = 0; [object] $scope; [string] $file; [object] $fault_list
    [scriptblock] $place_of; [bool] $faulty_f = $false
    static hidden [System.Numerics.BigInteger] $MIN = [System.Numerics.BigInteger][long]::MinValue
    static hidden [System.Numerics.BigInteger] $MAX = [System.Numerics.BigInteger][long]::MaxValue

    HwuconDerived([string]$text, [object]$scope, [string]$file, [object]$fault_list, [scriptblock]$place_of) {
        $this.text = $text; $this.scope = $scope; $this.file = $file; $this.fault_list = $fault_list; $this.place_of = $place_of
    }

    <# RETURN: BigInteger, the whole expression's value; $null, faulty. #>
    [object] Result() {
        $this.Blank()
        if ($this.i -ge $this.text.Length) { return $this.Fault($this.i, 'an expression is empty') }
        $value = $this.Expression()
        if ($null -eq $value) { return $null }
        $this.Blank()
        if ($this.i -lt $this.text.Length) { return $this.Unexpected() }
        return $value
    }

    <# RETURN: $null; the expression's first fault recorded; where a foreign character stands at 'at', that is the fault (H-83). #>
    [object] Fault([int]$at, [string]$message) {
        if ([Hwucon]::ForeignF($this.text, $at)) { $message = [Hwucon]::ForeignText($this.text[$at]) }
        if (-not $this.faulty_f) { $this.fault_list.Add([ParseFault]::new('SYNTAX', $this.file, (& $this.place_of $at), $message)) }
        $this.faulty_f = $true
        return $null
    }

    <# RETURN: $null; the character here has no place. #>
    [object] Unexpected() {
        if ($this.i -ge $this.text.Length) { return $this.Fault($this.i, 'the expression ends too early') }
        $c = if ([char]::IsHighSurrogate($this.text[$this.i]) -and $this.i + 1 -lt $this.text.Length) { $this.text.Substring($this.i, 2) } else { [string]$this.text[$this.i] }
        if ($c -ceq '/') { return $this.Fault($this.i, "'/' does not exist here: there is no division") }
        return $this.Fault($this.i, "'$c' has no place in an expression")
    }

    [void] Blank() { while ($this.i -lt $this.text.Length -and ($this.text[$this.i] -ceq ' ' -or $this.text[$this.i] -ceq "`t" -or $this.text[$this.i] -ceq "`n")) { $this.i++ } }

    <# RETURN: 'value' where it lies in 64-bit signed; $null else. #>
    [object] Checked([int]$at, [System.Numerics.BigInteger]$value) {
        if ($value -ge [HwuconDerived]::MIN -and $value -le [HwuconDerived]::MAX) { return $value }
        return $this.Fault($at, "the expression leaves the 64-bit signed integers ($([long]::MinValue) .. $([long]::MaxValue))")
    }

    <#
    RETURN: BigInteger, a sum of terms; $null, faulty.
    THE EXPRESSION KEEPS ITS OWN STACK (python hwucon, ruled 2026-12-20):
    one frame per rule the descent would call -- a sum, a product, a sign, a
    bracket -- on the heap, so that brackets nest as deep as memory allows.
    The order of the steps, and so the fault said first, is the descent's.
    #>
    [object] Expression() {
        $stack = [System.Collections.Generic.List[hashtable]]::new()
        $stack.Add(@{ rule = 'sum'; phase = 0; op = ''; at = 0; value = $null })
        $v = $null                              # what the frame that ended computed
        while ($stack.Count -gt 0) {
            $f = $stack[$stack.Count - 1]
            $factor_f = $false
            if ($f.rule -ceq 'sum' -or $f.rule -ceq 'product') {
                $product_f = $f.rule -ceq 'product'
                if ($f.phase -eq 0) {
                    $f.phase = 1
                    if (-not $product_f) { $stack.Add(@{ rule = 'product'; phase = 0; op = ''; at = 0; value = $null }); continue }
                    $factor_f = $true
                } else {
                    if ($f.phase -eq 1) { $f.value = $v }
                    else {
                        if ($product_f)          { $f.value = $this.Checked($f.at, [System.Numerics.BigInteger]$f.value * [System.Numerics.BigInteger]$v) }
                        elseif ($f.op -ceq '+')  { $f.value = $this.Checked($f.at, [System.Numerics.BigInteger]$f.value + [System.Numerics.BigInteger]$v) }
                        else                     { $f.value = $this.Checked($f.at, [System.Numerics.BigInteger]$f.value - [System.Numerics.BigInteger]$v) }
                        if ($null -eq $f.value) { return $null }
                    }
                    $this.Blank()
                    $next = if ($this.i -lt $this.text.Length) { [string]$this.text[$this.i] } else { '' }
                    $goes_on_f = if ($product_f) { $next -ceq '*' } else { $next -ceq '+' -or $next -ceq '-' }
                    if (-not $goes_on_f) { $v = $f.value; $stack.RemoveAt($stack.Count - 1); continue }
                    $f.at = $this.i; $f.op = $next; $this.i++; $f.phase = 2
                    if (-not $product_f) { $stack.Add(@{ rule = 'product'; phase = 0; op = ''; at = 0; value = $null }); continue }
                    $factor_f = $true
                }
            } elseif ($f.rule -ceq 'sign') {
                $stack.RemoveAt($stack.Count - 1)
                if ($f.op -ceq '-') { $v = $this.Checked($f.at, -([System.Numerics.BigInteger]$v)); if ($null -eq $v) { return $null } }
            } else {
                $stack.RemoveAt($stack.Count - 1)
                $this.Blank()
                if ($this.i -ge $this.text.Length -or $this.text[$this.i] -cne ')') { return $this.Fault($this.i, "'(' is not closed: ')' missing") }
                $this.i++
            }
            if (-not $factor_f) { continue }
            #  A FACTOR: '+' or '-' and a factor, '(' a sum ')', or a leaf.
            while ($true) {
                $this.Blank()
                if ($this.i -ge $this.text.Length) { return $this.Unexpected() }
                $at = $this.i
                $c  = [string]$this.text[$at]
                if ($c -ceq '+' -or $c -ceq '-') { $this.i++; $stack.Add(@{ rule = 'sign'; phase = 0; op = $c; at = $at; value = $null }); continue }
                if ($c -ceq '(') {
                    $this.i++
                    $stack.Add(@{ rule = 'bracket'; phase = 0; op = ''; at = $at; value = $null })
                    $stack.Add(@{ rule = 'sum'; phase = 0; op = ''; at = 0; value = $null })
                    break
                }
                $v = $this.Leaf($c, $at)
                if ($null -eq $v) { return $null }
                break
            }
        }
        return $v
    }

    <# RETURN: BigInteger, the factor at 'at' that is no sign and no '(' -- a '{name}' or an integer literal; $null, faulty (recorded). #>
    [object] Leaf([string]$c, [int]$at) {
        if ($c -ceq '{') {
            $found = [Hwucon]::NameAt($this.text, $at, $this.file, $this.fault_list, $this.place_of)
            $this.i = $found[1]
            if ($null -eq $found[0]) { $this.faulty_f = $true; return $null }
            $name = $found[0]
            $node = [Hwucon]::Lookup([string[]]$found[2], $this.scope)
            if ($null -eq $node) { return $this.Fault($at, [Hwucon]::NoKey($name, [string[]]$found[2], $this.scope)) }
            if ($node -isnot [ScalarNode] -or $node.py_type -cne 'int') {
                return $this.Fault($at, "'{$name}' holds $([Hwucon]::KindText($node)); an expression computes with integers only")
            }
            return [System.Numerics.BigInteger][long]$node.value
        }
        $end = $at
        while ($end -lt $this.text.Length -and ([char]::IsAsciiLetterOrDigit($this.text[$end]) -or $this.text[$end] -ceq '_' -or $this.text[$end] -ceq '.')) { $end++ }
        if ($end -eq $at) { return $this.Unexpected() }
        $raw = $this.text.Substring($at, $end - $at)
        $this.i = $end
        $n = [Hwucon]::NumberOf($raw)
        if ($null -eq $n)          { return $this.Fault($at, "'$raw' is no integer") }
        if ($n[1] -ceq 'range')    { return $this.Fault($at, $n[0]) }
        if ($n[1] -ceq 'float')    { return $this.Fault($at, "'$raw' is a float; an expression computes with integers only") }
        return [System.Numerics.BigInteger][long]$n[0]
    }
}
