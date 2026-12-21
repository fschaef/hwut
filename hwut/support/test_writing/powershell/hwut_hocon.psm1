# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#_____________________________________________________________________________
#
# PURPOSE: Parse the HOCON subset of the specification language into the
#          ANNOTATED TREE -- the port of 'python/hwut_hocon.py' (read
#          '../python/README-hwut_hocon.txt'): every key, every value and
#          every block carries its file-relative position.
#
#     using module ../hwut_hocon.psm1
#     $lineList = for ($i = 0; ...) { [SourceLine]::new($text, $i + 1, 0) }
#     $document, $faultList = [Hocon]::Parse($lineList, 'f.hocon')
#     $document.Get('a').node.value;  "$($faultList[0])"   # 'f.hocon:3:5: SYNTAX: ...'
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
# 'parse' and 'cleandoc' are '[Hocon]::Parse' and '[Hocon]::Cleandoc',
# 'ObjectNode.get' and '.keys' are 'Get' and 'Keys'.
#_____________________________________________________________________________
using module ./hwut_pytext.psm1
Set-StrictMode -Version 3.0

enum E_ParseFault { SYNTAX; REFUSED }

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

    <# RETURN: string, 'file:line:column: KIND: message'. #>
    [string] ToString() { return "$($this.file):$($this.position): $($this.kind): $($this.message)" }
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
            'bool'     { return [PyText]::BoolText($this.value) }
            'str'      { return [PyText]::StrRepr($this.value) }
            'float'    { return [PyText]::FloatRepr($this.value) }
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

    <# RETURN: ObjectNode at 'position', no entries yet. #>
    ObjectNode([Position]$position) { $this.position = $position; $this.entry_list = [System.Collections.Generic.List[Entry]]::new() }

    <# RETURN: Entry, the entry named 'key' (compared by case); $null, no such entry. #>
    [Entry] Get([string]$key) {
        foreach ($entry in $this.entry_list) { if ($entry.key -ceq $key) { return $entry } }
        return $null
    }

    <# RETURN: string[], the keys in written order. #>
    [string[]] Keys() { return [string[]]@(foreach ($entry in $this.entry_list) { $entry.key }) }
}

[NoRunspaceAffinity()]
class HoconCursor {
    [object[]] $line_list
    [int]      $line_n
    [int]      $i_line
    [int]      $i_col
    [string]   $text

    <# RETURN: HoconCursor at the first character of the SourceLine list 'line_list'. #>
    HoconCursor([object[]]$line_list) {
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
            return [Position]::new($last.line, $last.column_offset + [Hocon]::CodePointLength($last.text) + 1)
        }
        $line = $this.line_list[$this.i_line]
        return [Position]::new($line.line, $line.column_offset + [Hocon]::CodePointLength($this.text.Substring(0, $this.i_col)) + 1)
    }
}

[NoRunspaceAffinity()]
class Hocon {
    static hidden [regex] $TOKEN_RE        = [regex]::new('\G[^ \t{}\[\]=,:"#]*', 'Compiled')   # A BLANK IS ' ' OR TAB (2026-12-20)
    static hidden [regex] $QUOTED_PLAIN_RE = [regex]::new('\G([^"\\\n]*)"', 'Compiled')
    static hidden [regex] $DECIMAL_RE      = [regex]::new('^[-+]?(?:[0-9](?:_?[0-9])*(?:\.(?:[0-9](?:_?[0-9])*)?)?|\.[0-9](?:_?[0-9])*)(?:[eE][-+]?[0-9](?:_?[0-9])*)?$', 'Compiled')
    static hidden [regex] $ROMAN_RE        = [regex]::new('^M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})$', 'Compiled')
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
        if ([Hocon]::AllIn($text, [Hocon]::OPERATOR_SET))     { return "the operator '$text'" }
        if ([Hocon]::AllIn($text, [Hocon]::DELIMITER_SET))    { return "the delimiter '$text'" }
        return "'$text'"
    }

    <# RETURN: Position of character index 'i' of source line 'line' -- columns in code points. #>
    static hidden [Position] PlaceAt([object]$line, [int]$i) {
        return [Position]::new($line.line, $line.column_offset + [Hocon]::CodePointLength($line.text.Substring(0, [Math]::Min($i, $line.text.Length))) + 1)
    }

    <# RETURN: int, the number of code points of 's'. #>
    static [int] CodePointLength([string]$s) {
        $n = $s.Length
        foreach ($c in $s.ToCharArray()) { if ([char]::IsLowSurrogate($c)) { $n-- } }
        return $n
    }

    <# RETURN: string, the bare key that begins at 'i' -- HOCON's unquoted text: up to the first character of KEY_STOP, a '//' or the line's end, blanks at its end dropped; empty where none begins there. #>
    static hidden [string] BareKey([string]$text, [int]$i) {
        $i = [Math]::Min($i, $text.Length)
        $k = $i
        while ($k -lt $text.Length -and [Hocon]::KEY_STOP.IndexOf($text[$k]) -lt 0 -and -not ($text[$k] -ceq '/' -and $k + 1 -lt $text.Length -and $text[$k + 1] -ceq '/')) { $k++ }
        while ($k -gt $i -and ($text[$k - 1] -ceq ' ' -or $text[$k - 1] -ceq "`t")) { $k-- }
        return $text.Substring($i, $k - $i)
    }

    <# RETURN: string, the run of token characters in 'text' from index 'i' on (possibly empty). #>
    static hidden [string] TokenAt([string]$text, [int]$i) { return [Hocon]::TOKEN_RE.Match($text, $i).Value }

    <#
    RETURN: object[], @(ObjectNode, ParseFault[]) -- the document, every
            entry of the outermost level (possibly empty), and every fault
            found (empty on a clean parse). 'line_list' are SourceLines;
            'file' names the file for faults. Never throws on any text.
    #>
    static [object[]] Parse([object[]]$line_list, [string]$file) {
        if ($null -eq $line_list) { $line_list = @() }
        #  A BYTE ORDER MARK before the first line's text is no part of it
        #  (python hwut_hocon, ruled 2026-12-20).
        if ($line_list.Count -gt 0 -and $line_list[0].text.StartsWith([string][char]0xFEFF, [System.StringComparison]::Ordinal)) {
            $first = $line_list[0]
            $copy  = [object[]]::new($line_list.Count)
            [array]::Copy([object[]]$line_list, $copy, $line_list.Count)
            $copy[0] = [SourceLine]::new($first.text.Substring(1), $first.line, $first.column_offset)
            $line_list = $copy
        }
        $fault_list = [System.Collections.Generic.List[ParseFault]]::new()
        $cursor     = [HoconCursor]::new($line_list)
        $document   = [Hocon]::ParseDocument($cursor, $file, $fault_list)
        return @($document, $fault_list.ToArray())
    }

    <# RETURN: nothing; a fault of 'kind' at 'position' appended. #>
    static hidden [void] Fault([System.Collections.Generic.List[ParseFault]]$fault_list, [E_ParseFault]$kind,
                               [string]$file, [Position]$position, [string]$message) {
        $fault_list.Add([ParseFault]::new($kind, $file, $position, $message))
    }

    <#
    THE PARSE KEEPS ITS OWN STACK (python hwut_hocon, ruled 2026-12-20: "a
    'stack' instead of recursion ... so that I would not rely on the call
    stack size"): one frame per object or list being read, on the heap. A
    value that opens one pushes its frame; the frame below waits -- a body
    with its entry, a list with its item -- and takes what it reads. The
    scope is one list for the whole parse: a body adds its object while it
    reads, an entry the objects of its path. MEASURED before: 1000 nested
    objects ended in "Stack overflow".
    #>
    static hidden [ObjectNode] ParseDocument([HoconCursor]$cursor, [string]$file,
                                             [System.Collections.Generic.List[ParseFault]]$fault_list) {
        $scope = [System.Collections.Generic.List[ObjectNode]]::new()
        $stack = [System.Collections.Generic.List[hashtable]]::new()
        $root  = [ObjectNode]::new($cursor.Position())
        $stack.Add(@{ body = $true; node = $root; terminator = $null; wait = $null; line = 0 })
        $scope.Add($root)
        $done  = $null
        $ended = $false
        while ($true) {
            $f     = $stack[$stack.Count - 1]
            $ends  = $false
            $opens = $null
            if ($f.body) {
                if ($ended) {
                    $ended = $false
                    [Hocon]::EntryEnd($f.wait, $done, $file, $fault_list, $scope)
                    $f.wait = $null
                    [Hocon]::AfterEntry($cursor, $file, $fault_list, $f.line)
                }
                while ($true) {
                    [Hocon]::SkipBlank($cursor)
                    if ($cursor.AtEnd()) {
                        if ($null -ne $f.terminator) {
                            [Hocon]::Fault($fault_list, 'SYNTAX', $file, $cursor.Position(), "unterminated object: '$($f.terminator)' missing")
                        }
                        $ends = $true; break
                    }
                    $c = $cursor.Peek()
                    if ($null -ne $f.terminator -and $c -ceq $f.terminator) { $cursor.Skip(1); $ends = $true; break }
                    if ($c -ceq '}') {
                        [Hocon]::Fault($fault_list, 'SYNTAX', $file, $cursor.Position(), "unmatched '}'")
                        $cursor.Skip(1)
                        continue
                    }
                    $f.line = $cursor.i_line
                    $w = [Hocon]::EntryBegin($cursor, $f.node, $file, $fault_list, $scope)
                    if ($null -eq $w) { [Hocon]::AfterEntry($cursor, $file, $fault_list, $f.line); continue }
                    if ($w.step -ceq 'into') {
                        $f.wait = $w
                        $opens  = @{ body = $true; node = $w.into; terminator = '}'; wait = $null; line = 0 }
                        break
                    }
                    $v = [Hocon]::ValueBegin($cursor, $file, $fault_list, $false, $scope)
                    if ($v[0] -eq 0) {
                        [Hocon]::EntryEnd($w, $v[1], $file, $fault_list, $scope)
                        [Hocon]::AfterEntry($cursor, $file, $fault_list, $f.line)
                        continue
                    }
                    $f.wait = $w
                    $opens  = [Hocon]::Opened($cursor, $v)
                    break
                }
            } else {
                if ($ended) { $ended = $false; [Hocon]::AfterItem($cursor, $file, $fault_list, $f, $done) }
                while ($true) {
                    [Hocon]::SkipBlank($cursor)
                    if ($cursor.AtEnd()) {
                        [Hocon]::Fault($fault_list, 'SYNTAX', $file, $cursor.Position(), "unterminated list: ']' missing")
                        $ends = $true; break
                    }
                    $c = $cursor.Peek()
                    if ($c -ceq ']') { $cursor.Skip(1); $ends = $true; break }
                    if ($c -ceq ',') { $cursor.Skip(1); continue }
                    if ($c -ceq '}') {
                        #  A BRACE CLOSES THE OBJECT AROUND THE LIST: the ']' was forgotten.
                        [Hocon]::Fault($fault_list, 'SYNTAX', $file, $cursor.Position(), "unterminated list: ']' missing before '}'")
                        $ends = $true; break
                    }
                    $f.before_line = $cursor.i_line; $f.before_col = $cursor.i_col
                    $v = [Hocon]::ValueBegin($cursor, $file, $fault_list, $true, $scope)
                    if ($v[0] -eq 0) { [Hocon]::AfterItem($cursor, $file, $fault_list, $f, $v[1]); continue }
                    $opens = [Hocon]::Opened($cursor, $v)
                    break
                }
            }
            if ($ends) {
                #  THE FRAME ENDS: what it read goes to the frame below.
                $stack.RemoveAt($stack.Count - 1)
                if ($f.body) { $done = $f.node; $scope.RemoveAt($scope.Count - 1) }
                else         { $done = [ListNode]::new($f.items.ToArray(), $f.position) }
                if ($stack.Count -eq 0) { return $done }
                $ended = $true
            } else {
                #  THE VALUE OPENS AN OBJECT OR A LIST: its frame goes on top.
                $stack.Add($opens)
                if ($opens.body) { $scope.Add($opens.node) }
            }
        }
        return $null
    }

    <# RETURN: hashtable, the frame of what the value 'v' of 'ValueBegin' opens -- an object or a list. #>
    static hidden [hashtable] Opened([HoconCursor]$cursor, [object[]]$v) {
        if ($v[0] -eq 1) { return @{ body = $true; node = [ObjectNode]::new($cursor.Position()); terminator = '}'; wait = $null; line = 0 } }
        return @{ body = $false; items = [System.Collections.Generic.List[object]]::new(); position = $v[2]; before_line = 0; before_col = 0 }
    }

    <# RETURN: nothing; what follows an entry on its line is checked -- the entry began on line 'line_before'. #>
    static hidden [void] AfterEntry([HoconCursor]$cursor, [string]$file, [System.Collections.Generic.List[ParseFault]]$fault_list, [int]$line_before) {
        if ($cursor.i_col -eq 0 -and $cursor.i_line -gt $line_before) { return }   # it left its line already
        if ($cursor.AtEnd()) { return }
        #  A '}' BEHIND A VALUE is no separator's business: it closes this
        #  object, or the body says "unmatched '}'" itself.
        $found = [Hocon]::RestOfLineFree($cursor, '}')
        if ($null -ne $found) {
            [Hocon]::SeparatorFault($cursor, $file, $fault_list, 'a value', $found)
            $cursor.SkipEntry('}')
        }
    }

    <# RETURN: nothing; the item read ($null: none) entered the list of frame 'f', and what follows it on its line checked. #>
    static hidden [void] AfterItem([HoconCursor]$cursor, [string]$file, [System.Collections.Generic.List[ParseFault]]$fault_list,
                                   [hashtable]$f, [object]$item) {
        if ($null -ne $item) { $f.items.Add($item) }
        #  NO VALUE READ AND NOTHING CONSUMED: step over the refused character.
        if ($null -eq $item -and $cursor.i_line -eq $f.before_line -and $cursor.i_col -eq $f.before_col) {
            $cursor.Skip($cursor.Peek().Length)
        } elseif ($null -ne $item -and -not $cursor.AtEnd()) {
            $found = [Hocon]::RestOfLineFree($cursor, ']')
            if ($null -ne $found -and $found -cne '}') {
                [Hocon]::SeparatorFault($cursor, $file, $fault_list, 'an item', $found)
                #  THE JUNK IS ONE FAULT: stepped over to the next ',', closer
                #  or line end (python hwut_hocon, 2026-12-20).
                $cursor.i_col = [Hocon]::BlankEnd($cursor.text, $cursor.i_col)
                $cursor.SkipUnquoted()
            }
        }
    }

    <# RETURN: nothing; what the entry 'w' waited for is entered -- 'node' its value ($null: the value parser recorded a fault and recovered) -- and the objects of its path leave the scope. #>
    static hidden [void] EntryEnd([hashtable]$w, [object]$node, [string]$file,
                                  [System.Collections.Generic.List[ParseFault]]$fault_list, [System.Collections.Generic.List[ObjectNode]]$scope) {
        if ($w.step -ceq 'private') {
            [Hocon]::Fault($fault_list, 'SYNTAX', $file, $w.key_position, "'given' holds the keys that templates and expressions name; it is written 'given { ... }'")
        } elseif ($w.step -ceq 'value' -and $null -ne $node) {
            if ($null -ne $w.standing) {
                [Hocon]::Fault($fault_list, 'SYNTAX', $file, $w.key_position, "duplicate key '$($w.key)'; the first stands, this one is refused")
            } else {
                $w.object.entry_list.Add([Entry]::new($w.name, $w.key_position, $node))
            }
        }
        if ($scope.Count -gt $w.depth) { $scope.RemoveRange($w.depth, $scope.Count - $w.depth) }   # the objects of a path stand no more
    }

    <# RETURN: string, what follows a value on its line where it is no ',', line end, comment or 'closer'; $null, else. A BLANK NEVER SEPARATES (intend/61 o-10, ruled 2026-12-19). #>
    static hidden [object] RestOfLineFree([HoconCursor]$cursor, [object]$closer) {
        $t = $cursor.text
        $k = [Hocon]::BlankEnd($t, $cursor.i_col)
        if ($k -ge $t.Length -or $t[$k] -ceq '#' -or $t[$k] -ceq ',' -or ($t[$k] -ceq '/' -and $k + 1 -lt $t.Length -and $t[$k + 1] -ceq '/')) { return $null }
        $c = if ([char]::IsHighSurrogate($t[$k]) -and $k + 1 -lt $t.Length) { $t.Substring($k, 2) } else { [string]$t[$k] }
        if ($null -ne $closer -and $c -ceq $closer) { return $null }
        return $c
    }

    <# RETURN: nothing; "after <what> stands ',' or the line's end, not ..." recorded where the stray text begins. #>
    static hidden [void] SeparatorFault([HoconCursor]$cursor, [string]$file, [System.Collections.Generic.List[ParseFault]]$fault_list, [string]$what, [string]$found) {
        $at = $cursor.Position()
        [Hocon]::Fault($fault_list, 'SYNTAX', $file,
                       [Position]::new($at.line, $at.column + [Hocon]::BlankEnd($cursor.text, $cursor.i_col) - $cursor.i_col),
                       "after $what stands ',' or the line's end, not $([Hocon]::WhatItIs($found))")
    }

    <# RETURN: bool, nothing but blanks, a comment, or a ',', '}' or ']' follows 'i' on the line: a binder stands without its value. #>
    static hidden [bool] ValueMissing([string]$t, [int]$i) {
        $k = [Hocon]::BlankEnd($t, $i)
        return $k -ge $t.Length -or '#,}]'.IndexOf($t[$k]) -ge 0 -or ($t[$k] -ceq '/' -and $k + 1 -lt $t.Length -and $t[$k + 1] -ceq '/')
    }

    <# RETURN: ObjectNode, the object the member 'name' of 'object_node' holds -- made, and empty, where none stands yet; $null, the member stands and holds no object (fault recorded). #>
    static hidden [object] MemberObject([ObjectNode]$object_node, [string]$name, [bool]$quoted_f, [string]$key,
                                        [Position]$key_position, [string]$file, [System.Collections.Generic.List[ParseFault]]$fault_list) {
        if ($name -ceq 'given' -and -not $quoted_f) {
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
        [Hocon]::Fault($fault_list, 'SYNTAX', $file, $key_position, "'$name' holds $([Hocon]::KindText($standing.node)); '$key' cannot describe a member of it")
        return $null
    }

    <# RETURN: hashtable, what the entry waits for -- 'step' value or private (its value, the cursor before it) or into (a body read into 'into', the cursor behind its '{') -- with its state for 'EntryEnd'; $null, the entry is done: a fault recorded, the parse recovers at the next line. #>
    static hidden [hashtable] EntryBegin([HoconCursor]$cursor, [ObjectNode]$object_node, [string]$file,
                                         [System.Collections.Generic.List[ParseFault]]$fault_list, [System.Collections.Generic.List[ObjectNode]]$scope) {
        $depth        = $scope.Count
        $key_position = $cursor.Position()
        $quoted_f     = $cursor.Peek() -ceq '"'
        $key_col      = $cursor.i_col
        $key          = [Hocon]::ParseKey($cursor, $file, $fault_list)
        if ($null -eq $key) { $cursor.SkipEntry('}'); return $null }

        if (-not $quoted_f -and $key -ceq 'include') {
            #  'include' BARE IS REFUSED, IN QUOTES IT IS A KEY (2026-12-20).
            [Hocon]::Fault($fault_list, 'REFUSED', $file, $key_position,
                           "'include' is not supported: a specification refers to nothing outside its file; a key of that name carries quotes: `"include`"")
            $cursor.SkipEntry('}')
            return $null
        }

        #  Blanks only: a comment between a key and its binder leaves the key without one.
        $cursor.i_col = [Hocon]::BlankEnd($cursor.text, $cursor.i_col)
        $c = $cursor.Peek()
        if ($c -ceq ':') {
            $cursor.Skip(1)
            if ([Hocon]::ValueMissing($cursor.text, $cursor.i_col)) {
                #  A BINDER WITH NO VALUE (intend/61 o-10): nothing is written 'null'.
                [Hocon]::Fault($fault_list, 'SYNTAX', $file, $cursor.Position(), "a value is missing after ':'; nothing is written 'null'")
                $k = [Hocon]::BlankEnd($cursor.text, $cursor.i_col)
                if ($k -lt $cursor.text.Length -and ',}]'.IndexOf($cursor.text[$k]) -ge 0) { $cursor.i_col = $k } else { $cursor.SkipEntry('}') }
                return $null
            }
            [Hocon]::SkipSpace($cursor)
        } elseif ($c -ceq '{') {
            #  a brace binds without a sign
        } elseif ($c -ceq '+' -and $cursor.Peek(1) -ceq '=') {
            [Hocon]::Fault($fault_list, 'REFUSED', $file, $cursor.Position(), "'+=' does not exist here")
            $cursor.SkipEntry('}')
            return $null
        } elseif ($c -ceq '=') {
            #  ONLY ':' BINDS (intend/61 o-10, ruled 2026-12-19).
            [Hocon]::Fault($fault_list, 'REFUSED', $file, $cursor.Position(), "'=' does not exist here: a key is bound with ':'")
            $cursor.SkipEntry('}')
            return $null
        } elseif ($c -and $c -cne "`n" -and $c.Length -eq 1 -and [Hocon]::KEY_STOP.IndexOf($c) -ge 0 -and ',}]#'.IndexOf($c) -lt 0) {
            $written = ($cursor.text.Substring($key_col) -split '[:{=]', 2)[0].Trim()
            [Hocon]::Fault($fault_list, 'SYNTAX', $file, $cursor.Position(), "'$c' cannot stand in a bare key: a key with it carries quotes: `"$written`"")
            $cursor.SkipEntry('}')
            return $null
        } else {
            [Hocon]::Fault($fault_list, 'SYNTAX', $file, $cursor.Position(), "expected ':' or '{' after key '$key'")
            $cursor.SkipEntry('}')
            return $null
        }

        #  A DOT IN A BARE KEY IS A PATH, as in HOCON (intend/61 o-10): a key in quotes is one key, dots and all.
        [string[]]$path = if ($quoted_f -or $key.IndexOf('.') -lt 0) { ,$key } else { $key.Split('.') }
        foreach ($part in $path) {
            if (-not $part) {
                [Hocon]::Fault($fault_list, 'SYNTAX', $file, $key_position, "'$key' is no path: a name is missing beside a dot")
                $cursor.SkipEntry('}')
                return $null
            }
        }
        for ($k = 0; $k + 1 -lt $path.Length; $k++) {
            $object_node = [Hocon]::MemberObject($object_node, $path[$k], $quoted_f, $key, $key_position, $file, $fault_list)
            if ($null -eq $object_node) {
                $cursor.SkipEntry('}')
                if ($scope.Count -gt $depth) { $scope.RemoveRange($depth, $scope.Count - $depth) }
                return $null
            }
            $scope.Add($object_node)
        }
        $name = $path[$path.Length - 1]

        if ($name -ceq 'given' -and -not $quoted_f) {
            # THE AUTHOR'S OWN KEYS (intend/61 o-7): seen by the templates and
            # expressions below, part of no result.
            if ($cursor.Peek() -cne '{') {
                return @{ step = 'private'; key = $key; key_position = $key_position; object = $object_node; name = $name; standing = $null; depth = $depth; into = $null }
            }
            if ($null -eq $object_node.private_keys) { $object_node.private_keys = [ObjectNode]::new($key_position) }
            $cursor.Skip(1)
            return @{ step = 'into'; key = $key; key_position = $key_position; object = $object_node; name = $name; standing = $null; depth = $depth; into = $object_node.private_keys }
        }

        $standing = $object_node.Get($name)
        if ($cursor.Peek() -ceq '{' -and $null -ne $standing -and $standing.node -is [ObjectNode]) {
            #  FURTHER MEMBERS OF AN OBJECT THAT STANDS: described, not merged.
            $cursor.Skip(1)
            return @{ step = 'into'; key = $key; key_position = $key_position; object = $object_node; name = $name; standing = $null; depth = $depth; into = $standing.node }
        }
        return @{ step = 'value'; key = $key; key_position = $key_position; object = $object_node; name = $name; standing = $standing; depth = $depth; into = $null }
    }

    <# RETURN: string, the key; $null, no key stands here (fault recorded). #>
    static hidden [object] ParseKey([HoconCursor]$cursor, [string]$file, [System.Collections.Generic.List[ParseFault]]$fault_list) {
        if ($cursor.Peek() -ceq '"') {
            $begin = $cursor.Position()
            if ($cursor.Peek(1) -ceq '"' -and $cursor.Peek(2) -ceq '"') {
                [Hocon]::Fault($fault_list, 'SYNTAX', $file, $begin, "a text of several lines is no key: a key stands in one pair of double quotes")
                return $null
            }
            $key = [Hocon]::ParseQuoted($cursor, $file, $fault_list)
            if ($null -ne $key -and $key.Length -eq 0) {
                [Hocon]::Fault($fault_list, 'SYNTAX', $file, $begin, 'a key is not empty')
                return $null
            }
            return $key
        }
        $t = [Hocon]::BareKey($cursor.text, $cursor.i_col)
        if (-not $t -or $t -ceq '$' -or [Hocon]::AllIn($t, [Hocon]::OPERATOR_SET)) {
            $shown = if ($t) { $t } else { $cursor.Peek().Trim() }
            [Hocon]::Fault($fault_list, 'SYNTAX', $file, $cursor.Position(), "expected a key, found $([Hocon]::WhatItIs($shown))")
            return $null
        }
        $cursor.Skip($t.Length)
        return $t
    }

    <#
    RETURN: object[], @(step, node, position) -- step 0, 'node' the value
            here, a scalar, or $null where nothing usable stands here (fault
            recorded); step 1 or 2, a '{' or '[' opens an object or a list,
            stepped over: the caller pushes its frame. 'in_list_f' says an
            empty value is a fault rather than null.
    #>
    static hidden [object[]] ValueBegin([HoconCursor]$cursor, [string]$file,
                                        [System.Collections.Generic.List[ParseFault]]$fault_list, [bool]$in_list_f,
                                        [System.Collections.Generic.List[ObjectNode]]$scope) {
        [Hocon]::SkipSpace($cursor)
        $position = $cursor.Position()
        $c = $cursor.Peek()
        if ($c -ceq '{') { $cursor.Skip(1); return @(1, $null, $position) }
        if ($c -ceq '[') { $cursor.Skip(1); return @(2, $null, $position) }
        $node = $null
        if ($c -ceq '$' -and $cursor.Peek(1) -ceq '"') { $node = [Hocon]::ParseTemplate($cursor, $position, $file, $fault_list, $scope) }
        elseif ($c -ceq '!' -and $cursor.Peek(1) -ceq '{') { $node = [Hocon]::ParseDerived($cursor, $position, $file, $fault_list, $scope) }
        elseif ($c -ceq '!' -and $cursor.Peek(1) -ceq '"') { $node = [Hocon]::RefusedQuotedExpression($cursor, $position, $file, $fault_list) }
        elseif ($c -ceq '"' -and $cursor.Peek(1) -ceq '"' -and $cursor.Peek(2) -ceq '"') {
            $value = [Hocon]::ParseTripleQuoted($cursor, $file, $fault_list)
            if ($null -ne $value) { $node = [ScalarNode]::new($value, $position, 'str') }
        }
        elseif ($c -ceq '"') {
            $value = [Hocon]::ParseQuoted($cursor, $file, $fault_list)
            if ($null -ne $value) { $node = [ScalarNode]::new($value, $position, 'str') }
        }
        elseif ($c -ceq '$' -and $cursor.Peek(1) -ceq '{') {
            [Hocon]::Fault($fault_list, 'REFUSED', $file, $position,
                           "substitutions '`${...}' do not exist here: a specification refers to nothing outside its file")
            $cursor.SkipEntry('}]')
        }
        else { $node = [Hocon]::ParseBare($cursor, $position, $file, $fault_list, $in_list_f) }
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
        $lines = [System.Collections.Generic.List[string]]::new([string[]][Hocon]::ExpandTabs($doc).Split("`n"))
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
    static hidden [object] ParseTripleQuoted([HoconCursor]$cursor, [string]$file, [System.Collections.Generic.List[ParseFault]]$fault_list) {
        $begin = $cursor.Position()
        $cursor.Skip(3)
        $piece_list = [System.Collections.Generic.List[string]]::new()
        while (-not $cursor.AtEnd()) {
            $t   = $cursor.text
            $end = $t.IndexOf('"""', $cursor.i_col, [System.StringComparison]::Ordinal)
            if ($end -ge 0) {
                $piece_list.Add($t.Substring($cursor.i_col, $end - $cursor.i_col))
                $cursor.i_col = $end + 3
                return [Hocon]::Cleandoc($piece_list -join "`n")
            }
            $piece_list.Add($t.Substring($cursor.i_col))
            $cursor.SkipLine()
        }
        [Hocon]::Fault($fault_list, 'SYNTAX', $file, $begin, "unterminated triple-quoted string: closing '`"`"`"' missing")
        return $null
    }

    <#
    RETURN: string, the quoted string's content, escapes ('\n', '\t', '\"',
            '\\'; any other escaped character stands for itself) resolved;
            $null, the string is unterminated at its line's end (fault
            recorded).
    #>
    static hidden [object] ParseQuoted([HoconCursor]$cursor, [string]$file, [System.Collections.Generic.List[ParseFault]]$fault_list) {
        return [Hocon]::ParseQuotedReference($cursor, $file, $fault_list, $false)
    }

    <# RETURN: as 'ParseQuoted' -- with 'reference_f' (a template) what stands between '{' and its '}' AS WRITTEN: there a double quote opens a key and ends no string (intend/61, ruled 2026-12-19). #>
    static hidden [object] ParseQuotedReference([HoconCursor]$cursor, [string]$file, [System.Collections.Generic.List[ParseFault]]$fault_list, [bool]$reference_f) {
        $begin = $cursor.Position()
        $t     = $cursor.text
        $i     = $cursor.i_col + 1               # past the opening quote
        $match = [Hocon]::QUOTED_PLAIN_RE.Match($t, $i)
        if ($match.Success -and -not ($reference_f -and $match.Groups[1].Value.IndexOf('{') -ge 0)) {
            $cursor.i_col = $match.Index + $match.Length
            return $match.Groups[1].Value
        }
        $sb = [System.Text.StringBuilder]::new()
        $faulty_f = $false
        while ($true) {
            if ($i -ge $t.Length) {
                [Hocon]::Fault($fault_list, 'SYNTAX', $file, $begin, 'unterminated string')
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
                        [Hocon]::Fault($fault_list, 'SYNTAX', $file, [Hocon]::PlaceAt($cursor.line_list[$cursor.i_line], $i),
                                       "'\$escaped' is no escape; a backslash is written '\\'")
                        $faulty_f = $true
                    }
                }
                $i += 1 + $escaped.Length
            } elseif ($c -ceq '\') {
                $i++                                     # at the line's end: unterminated
            } elseif ($c -ceq '{' -and $reference_f -and -not ($i + 1 -lt $t.Length -and $t[$i + 1] -ceq '{')) {
                $end = [Hocon]::ReferenceEnd($t, $i)
                if ($end -lt 0) {
                    [Hocon]::Fault($fault_list, 'SYNTAX', $file, [Hocon]::PlaceAt($cursor.line_list[$cursor.i_line], $i), "'{' opens no name: '}' missing; a brace is written '{{'")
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

    <#
    RETURN: ScalarNode, the bare token here: a boolean, a number, or
            'null' (an empty value outside a list is null);
            $null, the token is none of those (fault recorded) -- a string is
            written in double quotes.
    #>
    static hidden [object] ParseBare([HoconCursor]$cursor, [Position]$position, [string]$file,
                                     [System.Collections.Generic.List[ParseFault]]$fault_list, [bool]$in_list_f) {
        $raw = [Hocon]::TokenAt($cursor.text, $cursor.i_col)

        #  A SIGN STANDING APART from its digits: '- 0.12'.
        if ($raw -ceq '+' -or $raw -ceq '-') {
            $t     = $cursor.text
            $after = [Hocon]::TokenAt($t, [Hocon]::BlankEnd($t, $cursor.i_col + 1))
            #  The two must make ONE number: '- -1.5e3' does not (services E-213).
            if ($after -and $null -ne [Hocon]::Number($after) -and $null -ne [Hocon]::Number($raw + $after)) {
                $cursor.i_col = [Hocon]::BlankEnd($t, $cursor.i_col + 1) + $after.Length
                $n = [Hocon]::Number($raw + $after)
                if ($n[1] -ceq 'range') { [Hocon]::Fault($fault_list, 'SYNTAX', $file, $position, $n[0]); return $null }
                return [ScalarNode]::new($n[0], $position, $n[1])
            }
        }
        if ($raw.StartsWith('${', [System.StringComparison]::Ordinal)) {
            [Hocon]::Fault($fault_list, 'REFUSED', $file, $cursor.Position(), "substitutions '`${...}' do not exist here")
            $cursor.SkipEntry('}]')
            return $null
        }
        $iComment = $raw.IndexOf('//', [System.StringComparison]::Ordinal)
        if ($iComment -ge 0) { $raw = $raw.Substring(0, $iComment) }
        $begin = $cursor.i_col
        $cursor.Skip($raw.Length)

        if (-not $raw) {
            #  NO VALUE STANDS HERE, in a list or behind a key: an empty value is
            #  no 'null' (python hwut_hocon, 2026-12-20).
            [Hocon]::Fault($fault_list, 'SYNTAX', $file, $position, "expected a value, found $([Hocon]::WhatItIs($cursor.Peek()))")
            $cursor.SkipUnquoted()
            return $null
        }
        switch -CaseSensitive ($raw) {
            'null'  { return [ScalarNode]::new($null, $position, 'NoneType') }
            'true'  { return [ScalarNode]::new($true, $position, 'bool') }
            'false' { return [ScalarNode]::new($false, $position, 'bool') }
            #  WORDS THAT ARE NO VALUE ANY MORE (intend/61 o-10, ruled 2026-12-19):
            #  'yes' and 'no' -- the Norway problem -- and the other spellings of nothing.
            'yes'   { [Hocon]::Fault($fault_list, 'SYNTAX', $file, $position, "'yes' is no value here: write true"); $cursor.SkipUnquoted(); return $null }
            'no'    { [Hocon]::Fault($fault_list, 'SYNTAX', $file, $position, "'no' is no value here: write false"); $cursor.SkipUnquoted(); return $null }
            'nil'   { [Hocon]::Fault($fault_list, 'SYNTAX', $file, $position, "'nil' is no value here: write null"); $cursor.SkipUnquoted(); return $null }
            'none'  { [Hocon]::Fault($fault_list, 'SYNTAX', $file, $position, "'none' is no value here: write null"); $cursor.SkipUnquoted(); return $null }
            'nihil' { [Hocon]::Fault($fault_list, 'SYNTAX', $file, $position, "'nihil' is no value here: write null"); $cursor.SkipUnquoted(); return $null }
        }
        $number = [Hocon]::Number($raw)
        if ($null -eq $number) {
            #  WHAT HOCON READS AS ONE UNQUOTED STRING is one fault, named whole.
            $cursor.SkipUnquoted()
            $shown = $cursor.text.Substring($begin, $cursor.i_col - $begin).TrimEnd([char[]]@(' ', "`t"))
            [Hocon]::Fault($fault_list, 'SYNTAX', $file, $position, "a string is written in double quotes: `"$shown`"")
            return $null
        }
        if ($number[1] -ceq 'range') { [Hocon]::Fault($fault_list, 'SYNTAX', $file, $position, $number[0]); $cursor.SkipUnquoted(); return $null }
        return [ScalarNode]::new($number[0], $position, $number[1])
    }

    <# RETURN: object[], @([long] value, 'int') where 'value' lies in 64-bit signed; @(the fault's message, 'range') else. #>
    static hidden [object[]] Signed([string]$raw, [System.Numerics.BigInteger]$value) {
        if ($value -ge [long]::MinValue -and $value -le [long]::MaxValue) { return @([long]$value, 'int') }
        return @("'$raw' lies beyond the 64-bit signed integers $([Hocon]::RANGE_TEXT)", 'range')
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
            $value = [Hocon]::Roman($body.Substring(2))
            if ($value -lt 0) { return $null }
            if ($negF) { $value = -$value }
            return @([long]$value, 'int')
        }
        $radix = switch -CaseSensitive ($prefix) { '0x' { 16 } '0X' { 16 } '0b' { 2 } '0B' { 2 } '0o' { 8 } '0O' { 8 } default { 0 } }
        if ($radix -ne 0) {
            $digits = [Hocon]::WithoutHelper($body.Substring(2), $radix)
            if ($null -eq $digits) { return $null }
            $big = [System.Numerics.BigInteger]::Zero
            foreach ($c in $digits.ToCharArray()) {
                $big = $big * $radix + [System.Convert]::ToInt32([string]$c, 16)
            }
            $top = [System.Numerics.BigInteger]::One * [System.Numerics.BigInteger]::Pow(2, 64)
            if ($big -ge $top) { return @("'$raw' has more than 64 bits", 'range') }
            if ($big -gt [long]::MaxValue) { $big = $big - $top }      # two's complement
            if ($negF) { $big = -$big }
            return [Hocon]::Signed($raw, $big)
        }
        if (-not [Hocon]::DECIMAL_RE.IsMatch($raw)) { return $null }
        $text = $raw.Replace('_', '')
        if ($text.IndexOfAny([char[]]'.eE') -ge 0) {
            $value = [double]::Parse($text, [System.Globalization.NumberStyles]::Float, [System.Globalization.CultureInfo]::InvariantCulture)
            if ([double]::IsInfinity($value)) { return @("'$raw' lies beyond the range of a float", 'range') }
            return @($value, 'float')
        }
        $big = [System.Numerics.BigInteger]::Parse($text.TrimStart('+', '-'), [System.Globalization.CultureInfo]::InvariantCulture)
        if ($negF) { $big = -$big }
        return [Hocon]::Signed($raw, $big)
    }

    # ----------------------------------- '$"..."' and '!{ ... }' (intend/61)

    <# RETURN: Entry, the member 'name' of 'object_node': an entry of it first, then a key of its 'given { }' block; $null, neither. #>
    static hidden [object] Member([ObjectNode]$object_node, [string]$name) {
        $entry = $object_node.Get($name)
        if ($null -eq $entry -and $null -ne $object_node.private_keys) { $entry = $object_node.private_keys.Get($name) }
        return $entry
    }

    <# RETURN: object, the node of the key the path names, stated ABOVE this place, looked up from the innermost object outwards -- THE FIRST NAME decides where the path begins; $null where none. #>
    static hidden [object] Lookup([string[]]$path, [System.Collections.Generic.List[ObjectNode]]$scope) {
        for ($k = $scope.Count - 1; $k -ge 0; $k--) {
            $entry = [Hocon]::Member($scope[$k], $path[0])
            if ($null -eq $entry) { continue }
            for ($j = 1; $j -lt $path.Length; $j++) {
                if ($entry.node -isnot [ObjectNode]) { return $null }
                $entry = [Hocon]::Member($entry.node, $path[$j])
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
        $end = [Hocon]::ReferenceEnd($text, $i)
        if ($end -lt 0) {
            [Hocon]::Fault($fault_list, 'SYNTAX', $file, (& $place_of $i), "'{' opens no name: '}' missing; a brace is written '{{'")
            return @($null, $text.Length, $null)
        }
        $shown = $text.Substring($i + 1, $end - $i - 1)
        $path = $null
        if ($shown.Length -ge 2 -and $shown.StartsWith('"') -and $shown.EndsWith('"')) {
            $key = [Hocon]::Unescaped($shown.Substring(1, $shown.Length - 2))
            if ($key) { $path = [string[]]@($key) }
        } elseif ($shown -and $shown[0] -cne ' ' -and $shown[0] -cne "`t" -and [Hocon]::BareKey($shown, 0) -ceq $shown -and -not [Hocon]::AllIn($shown, [Hocon]::OPERATOR_SET)) {
            $parts = [string[]]$shown.Split('.')
            $empty_f = $false
            foreach ($part in $parts) { if (-not $part) { $empty_f = $true } }
            if (-not $empty_f) { $path = $parts }
        }
        if ($null -eq $path) {
            [Hocon]::Fault($fault_list, 'SYNTAX', $file, (& $place_of $i), "'{$shown}' names no key: between the braces stands a key and nothing else")
            return @($null, ($end + 1), $null)
        }
        return @($shown, ($end + 1), $path)
    }

    <# RETURN: ScalarNode, the string '$"..."' or '$"""..."""' spells, every '{name}' replaced by the STRING the key 'name' holds above; $null where faulty (fault recorded). '{{' and '}}' are one brace. #>
    static hidden [object] ParseTemplate([HoconCursor]$cursor, [Position]$position, [string]$file, [System.Collections.Generic.List[ParseFault]]$fault_list, [System.Collections.Generic.List[ObjectNode]]$scope) {
        $begin_line = $cursor.i_line; $begin_col = $cursor.i_col
        $line = $cursor.line_list[$begin_line]
        $cursor.Skip(1)
        $place_of = { param($i) $position }.GetNewClosure()
        if ($cursor.Peek(1) -ceq '"' -and $cursor.Peek(2) -ceq '"') {
            $text = [Hocon]::ParseTripleQuoted($cursor, $file, $fault_list)
        } else {
            $before = $fault_list.Count
            $text = [Hocon]::ParseQuotedReference($cursor, $file, $fault_list, $true)
            if ($null -ne $text -and $fault_list.Count -eq $before -and $cursor.i_line -eq $begin_line `
                -and $cursor.i_col - $begin_col - 3 -eq $text.Length) {
                $place_of = { param($i) [Hocon]::PlaceAt($line, $begin_col + 2 + $i) }.GetNewClosure()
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
                [Hocon]::Fault($fault_list, 'SYNTAX', $file, (& $place_of $i), "a lone '}': a brace is written '}}'")
                $faulty_f = $true; $i++; continue
            }
            if ($c -cne '{') { [void]$out.Append($c); $i++; continue }
            $found = [Hocon]::NameAt($text, $i, $file, $fault_list, $place_of)
            $name = $found[0]; $next = $found[1]
            if ($null -eq $name) { $faulty_f = $true; $i = $next; continue }
            $node = [Hocon]::Lookup([string[]]$found[2], $scope)
            if ($null -eq $node) {
                [Hocon]::Fault($fault_list, 'SYNTAX', $file, (& $place_of $i), "'{$name}': no key '$($found[2] -join '.')' stands above, in this file")
                $faulty_f = $true
            } elseif ($node -isnot [ScalarNode] -or $node.py_type -cne 'str') {
                [Hocon]::Fault($fault_list, 'SYNTAX', $file, (& $place_of $i), "'{$name}' holds $([Hocon]::KindText($node)); a template fills in strings only")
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
    static hidden [object] RefusedQuotedExpression([HoconCursor]$cursor, [Position]$position, [string]$file, [System.Collections.Generic.List[ParseFault]]$fault_list) {
        $k = $cursor.i_col + 2
        while ($k -lt $cursor.text.Length -and $cursor.text[$k] -cne '"') {
            if ($cursor.text[$k] -ceq '{') {
                $close = [Hocon]::ReferenceEnd($cursor.text, $k)
                if ($close -lt 0) { $k = $cursor.text.Length; break }
                $k = $close
            }
            $k++
        }
        [Hocon]::Fault($fault_list, 'SYNTAX', $file, $position, "an expression is written '!{ ... }', not '!`"...`"'")
        $cursor.i_col = if ($k -lt $cursor.text.Length) { $k + 1 } else { $cursor.text.Length }
        return $null
    }

    <# RETURN: ScalarNode, the INTEGER '!{ ... }' computes -- '+', '-', '*' and parentheses over integer literals of any radix and '{name}' of integer keys above, 64-bit signed at every step; $null where faulty (fault recorded). There is no division. THE BRACES BOUND IT (ruled 2026-12-21): it closes at the first '}' that closes no name, on this line or a later one; a line end inside is a blank. #>
    static hidden [object] ParseDerived([HoconCursor]$cursor, [Position]$position, [string]$file, [System.Collections.Generic.List[ParseFault]]$fault_list, [System.Collections.Generic.List[ObjectNode]]$scope) {
        $i_line = $cursor.i_line
        $k = $cursor.i_col + 2
        $joined = [System.Text.StringBuilder]::new()
        $piece_list = [System.Collections.Generic.List[object]]::new()
        while ($true) {
            if ($i_line -ge $cursor.line_n) {
                [Hocon]::Fault($fault_list, 'SYNTAX', $file, $position, "unterminated expression: '}' missing")
                $cursor.i_line = $i_line; $cursor.i_col = 0; $cursor.text = ''
                return $null
            }
            $line = $cursor.line_list[$i_line]
            $text = $line.text
            $start = $k; $end = -1
            for (; $k -lt $text.Length; $k++) {
                if ($text[$k] -ceq '}') { $end = $k; break }
                if ($text[$k] -ceq '{') {
                    $close = [Hocon]::ReferenceEnd($text, $k)
                    if ($close -lt 0) {
                        [Hocon]::Fault($fault_list, 'SYNTAX', $file, [Hocon]::PlaceAt($line, $k), "'{' opens no name: '}' missing")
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
        $d = [HoconDerived]::new($joined.ToString(), $scope, $file, $fault_list, {
            param($i)
            $piece = $piece_list[0]
            foreach ($p in $piece_list) { if ($p[0] -le $i) { $piece = $p } }
            [Hocon]::PlaceAt($piece[1], $piece[2] + ($i - $piece[0]))
        }.GetNewClosure())
        $value = $d.Result()
        if ($null -eq $value) { return $null }
        return [ScalarNode]::new([long]$value, $position, 'int')
    }

    <# RETURN: object[], what 'Number' says of 'raw' -- for the expression's literals. #>
    static [object[]] NumberOf([string]$raw) { return [Hocon]::Number($raw) }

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
        if (-not $text -or -not [Hocon]::ROMAN_RE.IsMatch($text)) { return -1 }
        $total = 0; $previous = 0
        for ($i = $text.Length - 1; $i -ge 0; $i--) {
            $value = switch -CaseSensitive ([string]$text[$i]) { 'I' { 1 } 'V' { 5 } 'X' { 10 } 'L' { 50 } 'C' { 100 } 'D' { 500 } 'M' { 1000 } }
            if ($value -lt $previous) { $total -= $value } else { $total += $value }
            $previous = [Math]::Max($previous, $value)
        }
        return $total
    }

    <# RETURN: nothing. Skips blanks and comments on the current line. #>
    static hidden [void] SkipSpace([HoconCursor]$cursor) {
        $t = $cursor.text
        $n = $t.Length
        $i = $cursor.i_col
        while ($i -lt $n -and ($t[$i] -eq ' ' -or $t[$i] -eq "`t")) { $i++ }
        $cursor.i_col = $i
        if ($i -lt $n -and ($t[$i] -eq '#' -or ($t[$i] -eq '/' -and $i + 1 -lt $n -and $t[$i + 1] -eq '/'))) { $cursor.SkipLine() }
    }

    <# RETURN: nothing. Skips blanks, newlines, commas and comments. #>
    static hidden [void] SkipBlank([HoconCursor]$cursor) {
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


<#
The expression of '!{ ... }', read by descent on its own stack:
    expression = term   { ("+" | "-") term }
    term       = factor { "*" factor }
    factor     = ("+" | "-") factor | "(" expression ")" | "{" name "}" | integer
#>
[NoRunspaceAffinity()]
class HoconDerived {
    [string] $text; [int] $i = 0; [object] $scope; [string] $file; [object] $fault_list
    [scriptblock] $place_of; [bool] $faulty_f = $false
    static hidden [System.Numerics.BigInteger] $MIN = [System.Numerics.BigInteger][long]::MinValue
    static hidden [System.Numerics.BigInteger] $MAX = [System.Numerics.BigInteger][long]::MaxValue

    HoconDerived([string]$text, [object]$scope, [string]$file, [object]$fault_list, [scriptblock]$place_of) {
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

    <# RETURN: $null; the expression's first fault recorded. #>
    [object] Fault([int]$at, [string]$message) {
        if (-not $this.faulty_f) { $this.fault_list.Add([ParseFault]::new('SYNTAX', $this.file, (& $this.place_of $at), $message)) }
        $this.faulty_f = $true
        return $null
    }

    <# RETURN: $null; the character here has no place. #>
    [object] Unexpected() {
        if ($this.i -ge $this.text.Length) { return $this.Fault($this.i, 'the expression ends too early') }
        $c = [string]$this.text[$this.i]
        if ($c -ceq '/') { return $this.Fault($this.i, "'/' does not exist here: there is no division") }
        return $this.Fault($this.i, "'$c' has no place in an expression")
    }

    [void] Blank() { while ($this.i -lt $this.text.Length -and ($this.text[$this.i] -ceq ' ' -or $this.text[$this.i] -ceq "`t" -or $this.text[$this.i] -ceq "`n")) { $this.i++ } }

    <# RETURN: 'value' where it lies in 64-bit signed; $null else. #>
    [object] Checked([int]$at, [System.Numerics.BigInteger]$value) {
        if ($value -ge [HoconDerived]::MIN -and $value -le [HoconDerived]::MAX) { return $value }
        return $this.Fault($at, "the expression leaves the 64-bit signed integers ($([long]::MinValue) .. $([long]::MaxValue))")
    }

    <#
    RETURN: BigInteger, a sum of terms; $null, faulty.
    THE EXPRESSION KEEPS ITS OWN STACK (python hwut_hocon, ruled 2026-12-20):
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
            $found = [Hocon]::NameAt($this.text, $at, $this.file, $this.fault_list, $this.place_of)
            $this.i = $found[1]
            if ($null -eq $found[0]) { $this.faulty_f = $true; return $null }
            $name = $found[0]
            $node = [Hocon]::Lookup([string[]]$found[2], $this.scope)
            if ($null -eq $node) { return $this.Fault($at, "'{$name}': no key '$($found[2] -join '.')' stands above, in this file") }
            if ($node -isnot [ScalarNode] -or $node.py_type -cne 'int') {
                return $this.Fault($at, "'{$name}' holds $([Hocon]::KindText($node)); an expression computes with integers only")
            }
            return [System.Numerics.BigInteger][long]$node.value
        }
        $end = $at
        while ($end -lt $this.text.Length -and ([char]::IsLetterOrDigit($this.text[$end]) -or $this.text[$end] -ceq '_' -or $this.text[$end] -ceq '.')) { $end++ }
        if ($end -eq $at) { return $this.Unexpected() }
        $raw = $this.text.Substring($at, $end - $at)
        $this.i = $end
        $n = [Hocon]::NumberOf($raw)
        if ($null -eq $n)          { return $this.Fault($at, "'$raw' is no integer") }
        if ($n[1] -ceq 'range')    { return $this.Fault($at, $n[0]) }
        if ($n[1] -ceq 'float')    { return $this.Fault($at, "'$raw' is a float; an expression computes with integers only") }
        return [System.Numerics.BigInteger][long]$n[0]
    }
}
