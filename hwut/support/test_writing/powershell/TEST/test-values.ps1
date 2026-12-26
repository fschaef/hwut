# @hwut {
#     title:      "HWUCON parser: values"
#     choices {
#         escapes   { requirements: ["test_writing_support.powershell.hwucon_values"] }
#         operators { requirements: ["test_writing_support.powershell.hwucon_values"] }
#         range     { requirements: ["test_writing_support.powershell.hwucon_values"] }
#         numbers   { requirements: ["test_writing_support.powershell.hwucon_values"] }
#         quoting   { requirements: ["test_writing_support.powershell.hwucon_values"] }
#         scalars   { requirements: ["test_writing_support.powershell.hwucon_values"] }
#         triple    { requirements: ["test_writing_support.powershell.hwucon_values"] }
#     }
#     caps { toolbox { linux { file_size_mb: 2097152 } } }
#     interactive: true
# }
#
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#_____________________________________________________________________________
#
# PURPOSE: The PowerShell port of 'python/TEST/test-values.py', choice for
#          choice, held against its GOOD files by '.link'.
#_____________________________________________________________________________
using module ../hwut_runner.psm1
using module ../hwut_pytext.psm1
using module ../hwucon.psm1
using module ../deterministic_random.psm1

<# RETURN: nothing; a section heading on [Console]::Out. #>
function banner([string]$label) { Out-Py ''; Out-Py "--- $label ---" }

<# RETURN: string, every argument followed by a newline -- one text of lines. #>
function L { -join @(foreach ($a in $args) { $a + "`n" }) }

<# RETURN: SourceLine[], 'text' split at "`n", offsets applied uniformly. #>
function lines([string]$text, [int]$lineOffset = 0, [int]$columnOffset = 0) {
    $part = $text.Split("`n")
    $out  = [SourceLine[]]::new($part.Count)
    for ($i = 0; $i -lt $part.Count; $i++) { $out[$i] = [SourceLine]::new($part[$i], $i + 1 + $lineOffset, $columnOffset) }
    return ,$out
}

<# RETURN: nothing. Prints the annotated tree, positions included. #>
function show([object]$node, [int]$indent = 0) {
    $pad = '    ' * $indent
    if ($node -is [ObjectNode]) {
        Out-Py "$pad{ at $($node.position)"
        foreach ($entry in $node.entry_list) {
            Out-Py "$pad  key '$($entry.key)' at $($entry.key_position) ->"
            show $entry.node ($indent + 1)
        }
        Out-Py "$pad}"
    } elseif ($node -is [ListNode]) {
        Out-Py "$pad[ at $($node.position)"
        foreach ($item in $node.item_list) { show $item ($indent + 1) }
        Out-Py "$pad]"
    } else {
        Out-Py "$pad$($node.Repr()) ($($node.py_type)) at $($node.position)"
    }
}

<# RETURN: nothing. Parses 'text' and prints tree and faults. #>
function run([string]$label, [string]$text, [int]$lineOffset = 0, [int]$columnOffset = 0) {
    banner $label
    $document, $faultList = [Hwucon]::Parse((lines $text $lineOffset $columnOffset), 'f.hocon')
    show $document
    foreach ($fault in $faultList) { Out-Py "FAULT $fault" }
}

$scalars = {
    run 'scalars' (L 'a: bare' 'b: "quoted \"x\" and \n"' 'c: 42' 'd: -3.14' 'e: 1e-6' 'f: true' 'g: no' 'h: make %.exe' 'i: "colon-bound"' 'j: null' 'k: nihil' 'm: True' 'n: NULL' 'l: ')
}

$numbers = {
    run 'decimal, with sign and exponent' (L 'a: 42' 'b: -0.12' 'c: +7e212' 'd: 6.02e23' 'e: .5')
    run 'the visual helper enters no value' (L 'a: 1_000' 'b: 7_000.5_5')
    run 'hexadecimal, binary, octal' (L 'a: 0xDEAD_BEEF' 'b: 0b0111_11_01' 'c: 0o3124' 'd: 0XFF' 'e: -0b1010')
    run 'roman' (L 'a: 0rIV' 'b: 0rMCMLXXXIV' 'c: -0rX' 'd: 0rMMMCMXCIX')
    run 'a sign standing apart from its digits' (L 'a: - 0.12' 'b: + 7' 'c: - 0xFF' 'd: - -1.5e3')
    run 'what spells no number is a string, and carries quotes' (L 'a: 1.2.3' 'b: 0x' 'c: 0b012' 'd: 1__0' 'e: 0rIIII' 'f: 0rVX' 'g: 0rMMMM')
    run 'no arithmetic: this language computes nothing' (L 'a: 5 - 1')
}

$quoting = {
    run 'quoted: blanks, comment markers and binders are content' (L 'a: "make %.exe"' 'b: "not # a comment"' 'c: "x = y"' 'd: "yes"')
    run 'unquoted: refused, and shown in the quotes it wants' (L 'a: make' 'b: strip.pype' 'c: [one, two]' 'd: 1')
}

$triple = {
    run 'several lines: indentation and blank ends go' (L 'doc: """' '    First line.' '' '      indented more' '    last line' '    """' 'after: 1')
    run 'on one line; beside another entry; in a list' (L 'a: """one line""", b: 2' 'c: ["""x""", "y"]')
    run 'as written: a quote, a backslash-n, a comment marker' (L 'a: """says "no" \n # not a comment"""')
    run 'never closed: a fault, at its beginning' (L 'a: 1' 'b: """open' 'c: 2')
}

$range = {
    run 'decimal: the ends of 64-bit signed, and one beyond each' (L 'a: 9223372036854775807' 'b: -9223372036854775808' 'c: - 9223372036854775808' 'd: 9223372036854775808' 'e: -9223372036854775809')
    run 'hexadecimal, binary, octal: a 64-bit pattern, two''s complement' (L 'a: 0xFFFF_FFFF_FFFF_FFFF' 'b: 0x8000_0000_0000_0000' 'c: 0x7FFF_FFFF_FFFF_FFFF' 'd: - 0xFFFF_FFFF_FFFF_FFFF' 'e: 0b1111111111111111111111111111111111111111111111111111111111111111' 'f: 0o1777777777777777777777' 'g: 0x1_0000_0000_0000_0000' 'h: 0o2000000000000000000000' 'i: -0x8000_0000_0000_0000')
    run 'float: beyond a double is a fault, never inf' (L 'a: 1.7976931348623157e308' 'b: 1e999' 'c: -1e999' 'd: 1e-999')
    banner 'the unsigned reading'
    $document, $faultList = [Hwucon]::Parse((lines (L 'a: -1' 'b: 0x8000_0000_0000_0000' 'c: 42' 'd: 0' 'e: 9223372036854775807' 'f: 1.5' 'g: true' 'h: "7"')), 'f.hocon')
    foreach ($entry in $document.entry_list) {
        $u = $entry.node.AsUnsigned64()
        $shown = if ($null -eq $u) { 'None' } else { $u.ToString() }
        Out-Py "    $($entry.key)  $($entry.node.Repr()) -> $shown"
    }
}

$escapes = {
    run 'the four escapes' (L 'a: "tab\there"' 'b: "line\nbreak"' 'c: "say \"so\""' 'd: "back\\slash"' 'e: "C:\\temp"')
    run 'no escape: a fault at the backslash, the string refused' (L 'a: "C:\data"' 'b: "x\qy"' 'c: "\u00e9"' 'd: "two \a and \b"' 'e: "survives"')
    run 'in a key' (L '"a\qb": 1' 'c: 2')
}

$operators = {
    run 'operator signs are no key' (L 'a: 5 - 1' 'b: 5 - = 1' 'c: 2 * 3' '+: 1' '--: 1' 'd: 4')
    run 'a delimiter where a key stands' (L ': 1' '= 2' 'e: 5')
    run 'a key may hold such signs among others' (L 'a-b: 1' '"x+": 2' '"-": 3')
}

[HwutRunner]::new(@{
    argv       = @($PSCommandPath) + $args
    title      = 'HWUCON parser: values;'
    choice_map = @{
        scalars   = $scalars
        numbers   = $numbers
        quoting   = $quoting
        triple    = $triple
        range    = $range
        escapes  = $escapes
        operators= $operators
    }
}).Run()
