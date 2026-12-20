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
    # The object of its 'private { }' block (intend/61 o-7): keys that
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
    static hidden [regex] $TOKEN_RE        = [regex]::new('\G[^\s\x1c-\x1f{}\[\]=,:"#]*', 'Compiled')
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
        $fault_list = [System.Collections.Generic.List[ParseFault]]::new()
        $cursor     = [HoconCursor]::new($line_list)
        $document   = [Hocon]::ParseBody($cursor, $null, $file, $fault_list, [System.Collections.Generic.List[ObjectNode]]::new())
        return @($document, $fault_list.ToArray())
    }

    <# RETURN: nothing; a fault of 'kind' at 'position' appended. #>
    static hidden [void] Fault([System.Collections.Generic.List[ParseFault]]$fault_list, [E_ParseFault]$kind,
                               [string]$file, [Position]$position, [string]$message) {
        $fault_list.Add([ParseFault]::new($kind, $file, $position, $message))
    }

    <# RETURN: ObjectNode, the entries up to 'terminator' ('}', or $null for the end of the text). 'outer' are the objects around it, outermost first: where a name of '$"..."' or '!"..."' is looked up (intend/61). #>
    static hidden [ObjectNode] ParseBody([HoconCursor]$cursor, [object]$terminator, [string]$file,
                                         [System.Collections.Generic.List[ParseFault]]$fault_list, [System.Collections.Generic.List[ObjectNode]]$outer) {
        return [Hocon]::ParseBodyInto($cursor, $terminator, $file, $fault_list, $outer, [ObjectNode]::new($cursor.Position()))
    }

    <# RETURN: ObjectNode, 'into' holding the entries up to 'terminator' -- a new object, or one that stands: the body then DESCRIBES FURTHER MEMBERS of it (intend/61 o-10, ruled 2026-12-19). #>
    static hidden [ObjectNode] ParseBodyInto([HoconCursor]$cursor, [object]$terminator, [string]$file,
                                             [System.Collections.Generic.List[ParseFault]]$fault_list, [System.Collections.Generic.List[ObjectNode]]$outer, [ObjectNode]$into) {
        $result = $into
        $scope  = [System.Collections.Generic.List[ObjectNode]]::new($outer)
        $scope.Add($result)
        while ($true) {
            [Hocon]::SkipBlank($cursor)
            if ($cursor.AtEnd()) {
                if ($null -ne $terminator) {
                    [Hocon]::Fault($fault_list, 'SYNTAX', $file, $cursor.Position(), "unterminated object: '$terminator' missing")
                }
                return $result
            }
            $c = $cursor.Peek()
            if ($null -ne $terminator -and $c -ceq $terminator) { $cursor.Skip(1); return $result }
            if ($c -ceq '}') {
                [Hocon]::Fault($fault_list, 'SYNTAX', $file, $cursor.Position(), "unmatched '}'")
                $cursor.Skip(1)
            } else {
                $line_before = $cursor.i_line
                [Hocon]::ParseEntry($cursor, $result, $file, $fault_list, $scope)
                if ($cursor.i_col -eq 0 -and $cursor.i_line -gt $line_before) { continue }   # it left its line already
                if ($cursor.AtEnd()) { continue }
                #  A '}' BEHIND A VALUE is no separator's business: it closes this
                #  object, or the body says "unmatched '}'" itself.
                $found = [Hocon]::RestOfLineFree($cursor, '}')
                if ($null -ne $found) {
                    [Hocon]::SeparatorFault($cursor, $file, $fault_list, 'a value', $found)
                    $cursor.SkipEntry('}')
                }
            }
        }
        return $result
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
        if ($name -ceq 'private' -and -not $quoted_f) {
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

    <# RETURN: nothing. Parses one 'key: value' pair into 'object_node'; faults recover at the next line. #>
    static hidden [void] ParseEntry([HoconCursor]$cursor, [ObjectNode]$object_node, [string]$file,
                                    [System.Collections.Generic.List[ParseFault]]$fault_list, [System.Collections.Generic.List[ObjectNode]]$scope) {
        $key_position = $cursor.Position()
        $quoted_f     = $cursor.Peek() -ceq '"'
        $key_col      = $cursor.i_col
        $key          = [Hocon]::ParseKey($cursor, $file, $fault_list)
        if ($null -eq $key) { $cursor.SkipEntry('}'); return }

        if (-not $quoted_f -and $key -ceq 'include') {
            #  'include' BARE IS REFUSED, IN QUOTES IT IS A KEY (2026-12-20).
            [Hocon]::Fault($fault_list, 'REFUSED', $file, $key_position,
                           "'include' is not supported: a specification refers to nothing outside its file; a key of that name carries quotes: `"include`"")
            $cursor.SkipEntry('}')
            return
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
                return
            }
            [Hocon]::SkipSpace($cursor)
        } elseif ($c -ceq '{') {
            #  a brace binds without a sign
        } elseif ($c -ceq '+' -and $cursor.Peek(1) -ceq '=') {
            [Hocon]::Fault($fault_list, 'REFUSED', $file, $cursor.Position(), "'+=' does not exist here")
            $cursor.SkipEntry('}')
            return
        } elseif ($c -ceq '=') {
            #  ONLY ':' BINDS (intend/61 o-10, ruled 2026-12-19).
            [Hocon]::Fault($fault_list, 'REFUSED', $file, $cursor.Position(), "'=' does not exist here: a key is bound with ':'")
            $cursor.SkipEntry('}')
            return
        } elseif ($c -and $c -cne "`n" -and $c.Length -eq 1 -and [Hocon]::KEY_STOP.IndexOf($c) -ge 0 -and ',}]#'.IndexOf($c) -lt 0) {
            $written = ($cursor.text.Substring($key_col) -split '[:{=]', 2)[0].Trim()
            [Hocon]::Fault($fault_list, 'SYNTAX', $file, $cursor.Position(), "'$c' cannot stand in a bare key: a key with it carries quotes: `"$written`"")
            $cursor.SkipEntry('}')
            return
        } else {
            [Hocon]::Fault($fault_list, 'SYNTAX', $file, $cursor.Position(), "expected ':' or '{' after key '$key'")
            $cursor.SkipEntry('}')
            return
        }

        #  A DOT IN A BARE KEY IS A PATH, as in HOCON (intend/61 o-10): a key in quotes is one key, dots and all.
        [string[]]$path = if ($quoted_f -or $key.IndexOf('.') -lt 0) { ,$key } else { $key.Split('.') }
        foreach ($part in $path) {
            if (-not $part) {
                [Hocon]::Fault($fault_list, 'SYNTAX', $file, $key_position, "'$key' is no path: a name is missing beside a dot")
                $cursor.SkipEntry('}')
                return
            }
        }
        $scope = [System.Collections.Generic.List[ObjectNode]]::new($scope)
        for ($k = 0; $k + 1 -lt $path.Length; $k++) {
            $object_node = [Hocon]::MemberObject($object_node, $path[$k], $quoted_f, $key, $key_position, $file, $fault_list)
            if ($null -eq $object_node) { $cursor.SkipEntry('}'); return }
            $scope.Add($object_node)
        }
        $name = $path[$path.Length - 1]

        if ($name -ceq 'private' -and -not $quoted_f) {
            # THE AUTHOR'S OWN KEYS (intend/61 o-7): seen by the templates and
            # expressions below, part of no result.
            if ($cursor.Peek() -cne '{') {
                [void][Hocon]::ParseValue($cursor, $file, $fault_list, $false, $scope)
                [Hocon]::Fault($fault_list, 'SYNTAX', $file, $key_position, "'private' holds the keys that templates and expressions name; it is written 'private { ... }'")
                return
            }
            if ($null -eq $object_node.private_keys) { $object_node.private_keys = [ObjectNode]::new($key_position) }
            $cursor.Skip(1)
            [void][Hocon]::ParseBodyInto($cursor, '}', $file, $fault_list, $scope, $object_node.private_keys)
            return
        }

        $standing = $object_node.Get($name)
        if ($cursor.Peek() -ceq '{' -and $null -ne $standing -and $standing.node -is [ObjectNode]) {
            #  FURTHER MEMBERS OF AN OBJECT THAT STANDS: described, not merged.
            $cursor.Skip(1)
            [void][Hocon]::ParseBodyInto($cursor, '}', $file, $fault_list, $scope, $standing.node)
            return
        }

        $node = [Hocon]::ParseValue($cursor, $file, $fault_list, $false, $scope)
        if ($null -eq $node) { return }          # the value parser has recovered already
        if ($null -ne $standing) {
            [Hocon]::Fault($fault_list, 'SYNTAX', $file, $key_position, "duplicate key '$key'; the first stands, this one is refused")
            return
        }
        $object_node.entry_list.Add([Entry]::new($name, $key_position, $node))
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
    RETURN: ScalarNode, ListNode or ObjectNode, the value here; $null,
            nothing usable stands here (fault recorded). 'in_list_f' says an
            empty value is a fault rather than null.
    #>
    static hidden [object] ParseValue([HoconCursor]$cursor, [string]$file,
                                      [System.Collections.Generic.List[ParseFault]]$fault_list, [bool]$in_list_f,
                                      [System.Collections.Generic.List[ObjectNode]]$scope) {
        [Hocon]::SkipSpace($cursor)
        $position = $cursor.Position()
        $c = $cursor.Peek()
        if ($c -ceq '{') { $cursor.Skip(1); return [Hocon]::ParseBody($cursor, '}', $file, $fault_list, $scope) }
        if ($c -ceq '[') { $cursor.Skip(1); return [Hocon]::ParseList($cursor, $position, $file, $fault_list, $scope) }
        if ($c -ceq '$' -and $cursor.Peek(1) -ceq '"') { return [Hocon]::ParseTemplate($cursor, $position, $file, $fault_list, $scope) }
        if ($c -ceq '!' -and $cursor.Peek(1) -ceq '"') { return [Hocon]::ParseDerived($cursor, $position, $file, $fault_list, $scope) }
        if ($c -ceq '"' -and $cursor.Peek(1) -ceq '"' -and $cursor.Peek(2) -ceq '"') {
            $value = [Hocon]::ParseTripleQuoted($cursor, $file, $fault_list)
            if ($null -eq $value) { return $null }
            return [ScalarNode]::new($value, $position, 'str')
        }
        if ($c -ceq '"') {
            $value = [Hocon]::ParseQuoted($cursor, $file, $fault_list)
            if ($null -eq $value) { return $null }
            return [ScalarNode]::new($value, $position, 'str')
        }
        if ($c -ceq '$' -and $cursor.Peek(1) -ceq '{') {
            [Hocon]::Fault($fault_list, 'REFUSED', $file, $position,
                           "substitutions '`${...}' do not exist here: a specification refers to nothing outside its file")
            $cursor.SkipEntry('}]')
            return $null
        }
        return [Hocon]::ParseBare($cursor, $position, $file, $fault_list, $in_list_f)
    }

    <# RETURN: ListNode, the items up to ']' (a fault where it is missing). #>
    static hidden [ListNode] ParseList([HoconCursor]$cursor, [Position]$position, [string]$file,
                                       [System.Collections.Generic.List[ParseFault]]$fault_list, [System.Collections.Generic.List[ObjectNode]]$scope) {
        $item_list = [System.Collections.Generic.List[object]]::new()
        while ($true) {
            [Hocon]::SkipBlank($cursor)
            if ($cursor.AtEnd()) {
                [Hocon]::Fault($fault_list, 'SYNTAX', $file, $cursor.Position(), "unterminated list: ']' missing")
                break
            }
            $c = $cursor.Peek()
            if ($c -ceq ']') { $cursor.Skip(1); break }
            if ($c -ceq ',') { $cursor.Skip(1); continue }
            if ($c -ceq '}') {
                #  A BRACE CLOSES THE OBJECT AROUND THE LIST: the ']' was forgotten.
                [Hocon]::Fault($fault_list, 'SYNTAX', $file, $cursor.Position(), "unterminated list: ']' missing before '}'")
                break
            }
            $beforeLine = $cursor.i_line; $beforeCol = $cursor.i_col
            $item = [Hocon]::ParseValue($cursor, $file, $fault_list, $true, $scope)
            if ($null -ne $item) { $item_list.Add($item) }
            #  NO VALUE READ AND NOTHING CONSUMED: step over the refused character.
            if ($null -eq $item -and $cursor.i_line -eq $beforeLine -and $cursor.i_col -eq $beforeCol) {
                $cursor.Skip($cursor.Peek().Length)
            } elseif ($null -ne $item -and -not $cursor.AtEnd()) {
                $found = [Hocon]::RestOfLineFree($cursor, ']')
                if ($null -ne $found -and $found -cne '}') {
                    [Hocon]::SeparatorFault($cursor, $file, $fault_list, 'an item', $found)
                    [Hocon]::SkipSpace($cursor)
                    if (-not $cursor.AtEnd() -and $cursor.Peek() -cne ']' -and $cursor.Peek() -cne '}') {
                        $cursor.i_col = [Hocon]::BlankEnd($cursor.text, $cursor.i_col)
                    }
                }
            }
        }
        return [ListNode]::new($item_list.ToArray(), $position)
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
        $cursor.Skip($raw.Length)

        if (-not $raw) {
            if ($in_list_f) {
                [Hocon]::Fault($fault_list, 'SYNTAX', $file, $position, "expected a value, found '$($cursor.Peek().Trim())'")
                return $null
            }
            return [ScalarNode]::new($null, $position, 'NoneType')     # an empty value is null
        }
        switch -CaseSensitive ($raw) {
            'null'  { return [ScalarNode]::new($null, $position, 'NoneType') }
            'true'  { return [ScalarNode]::new($true, $position, 'bool') }
            'false' { return [ScalarNode]::new($false, $position, 'bool') }
            #  WORDS THAT ARE NO VALUE ANY MORE (intend/61 o-10, ruled 2026-12-19):
            #  'yes' and 'no' -- the Norway problem -- and the other spellings of nothing.
            'yes'   { [Hocon]::Fault($fault_list, 'SYNTAX', $file, $position, "'yes' is no value here: write true"); return $null }
            'no'    { [Hocon]::Fault($fault_list, 'SYNTAX', $file, $position, "'no' is no value here: write false"); return $null }
            'nil'   { [Hocon]::Fault($fault_list, 'SYNTAX', $file, $position, "'nil' is no value here: write null"); return $null }
            'none'  { [Hocon]::Fault($fault_list, 'SYNTAX', $file, $position, "'none' is no value here: write null"); return $null }
            'nihil' { [Hocon]::Fault($fault_list, 'SYNTAX', $file, $position, "'nihil' is no value here: write null"); return $null }
        }
        $number = [Hocon]::Number($raw)
        if ($null -eq $number) {
            [Hocon]::Fault($fault_list, 'SYNTAX', $file, $position, "a string is written in double quotes: `"$raw`"")
            return $null
        }
        if ($number[1] -ceq 'range') { [Hocon]::Fault($fault_list, 'SYNTAX', $file, $position, $number[0]); return $null }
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

    # ----------------------------------- '$"..."' and '!"..."' (intend/61)

    <# RETURN: Entry, the member 'name' of 'object_node': an entry of it first, then a key of its 'private { }' block; $null, neither. #>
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

    <# RETURN: ScalarNode, the INTEGER '!"..."' computes -- '+', '-', '*' and parentheses over integer literals of any radix and '{name}' of integer keys above, 64-bit signed at every step; $null where faulty (fault recorded). There is no division. #>
    static hidden [object] ParseDerived([HoconCursor]$cursor, [Position]$position, [string]$file, [System.Collections.Generic.List[ParseFault]]$fault_list, [System.Collections.Generic.List[ObjectNode]]$scope) {
        $begin_col = $cursor.i_col
        $line = $cursor.line_list[$cursor.i_line]
        #  THE SCAN KNOWS THE BRACES (intend/61, ruled 2026-12-19): a double quote inside '{ }' opens a key.
        $end = -1
        for ($k = $begin_col + 2; $k -lt $cursor.text.Length; $k++) {
            if ($cursor.text[$k] -ceq '"') { $end = $k; break }
            if ($cursor.text[$k] -ceq '{') {
                $close = [Hocon]::ReferenceEnd($cursor.text, $k)
                if ($close -lt 0) {
                    [Hocon]::Fault($fault_list, 'SYNTAX', $file, [Hocon]::PlaceAt($line, $k), "'{' opens no name: '}' missing; a brace is written '{{'")
                    $cursor.i_col = $cursor.text.Length
                    return $null
                }
                $k = $close
            }
        }
        if ($end -lt 0) {
            [Hocon]::Fault($fault_list, 'SYNTAX', $file, $position, 'unterminated expression')
            $cursor.i_col = $cursor.text.Length
            return $null
        }
        $text = $cursor.text.Substring($begin_col + 2, $end - $begin_col - 2)
        $cursor.i_col = $end + 1
        $d = [HoconDerived]::new($text, $scope, $file, $fault_list, { param($i) [Hocon]::PlaceAt($line, $begin_col + 2 + $i) }.GetNewClosure())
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
The expression of '!"..."', read by recursive descent:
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

    [void] Blank() { while ($this.i -lt $this.text.Length -and ($this.text[$this.i] -ceq ' ' -or $this.text[$this.i] -ceq "`t")) { $this.i++ } }

    <# RETURN: 'value' where it lies in 64-bit signed; $null else. #>
    [object] Checked([int]$at, [System.Numerics.BigInteger]$value) {
        if ($value -ge [HoconDerived]::MIN -and $value -le [HoconDerived]::MAX) { return $value }
        return $this.Fault($at, "the expression leaves the 64-bit signed integers ($([long]::MinValue) .. $([long]::MaxValue))")
    }

    [object] Expression() {
        $value = $this.Term()
        while ($null -ne $value) {
            $this.Blank()
            if ($this.i -ge $this.text.Length) { return $value }
            $sign = [string]$this.text[$this.i]
            if ($sign -cne '+' -and $sign -cne '-') { return $value }
            $at = $this.i; $this.i++
            $right = $this.Term()
            if ($null -eq $right) { return $null }
            if ($sign -ceq '+') { $value = $this.Checked($at, [System.Numerics.BigInteger]$value + [System.Numerics.BigInteger]$right) }
            else                { $value = $this.Checked($at, [System.Numerics.BigInteger]$value - [System.Numerics.BigInteger]$right) }
        }
        return $null
    }

    [object] Term() {
        $value = $this.Factor()
        while ($null -ne $value) {
            $this.Blank()
            if ($this.i -ge $this.text.Length -or $this.text[$this.i] -cne '*') { return $value }
            $at = $this.i; $this.i++
            $right = $this.Factor()
            if ($null -eq $right) { return $null }
            $value = $this.Checked($at, [System.Numerics.BigInteger]$value * [System.Numerics.BigInteger]$right)
        }
        return $null
    }

    [object] Factor() {
        $this.Blank()
        if ($this.i -ge $this.text.Length) { return $this.Unexpected() }
        $at = $this.i
        $c  = [string]$this.text[$at]
        if ($c -ceq '+' -or $c -ceq '-') {
            $this.i++
            $value = $this.Factor()
            if ($null -eq $value -or $c -ceq '+') { return $value }
            return $this.Checked($at, -([System.Numerics.BigInteger]$value))
        }
        if ($c -ceq '(') {
            $this.i++
            $value = $this.Expression()
            if ($null -eq $value) { return $null }
            $this.Blank()
            if ($this.i -ge $this.text.Length -or $this.text[$this.i] -cne ')') { return $this.Fault($this.i, "'(' is not closed: ')' missing") }
            $this.i++
            return $value
        }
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
