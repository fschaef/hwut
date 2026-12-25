# @hwut {
#     title:      "HWUCON parser: folded tables"
#     choices {
#         reads      { requirements: ["test_writing_support.powershell.hwucon_tables"] }
#         "variants" { requirements: ["test_writing_support.powershell.hwucon_tables"] }
#         faults     { requirements: ["test_writing_support.powershell.hwucon_tables"] }
#     }
#     caps { toolbox { linux { file_size_mb: 2097152 } } }
#     interactive: true
# }
#
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#_____________________________________________________________________________
#
# PURPOSE: FOLDED TABLES, the one subject of this page (ruled 2026-12-25:
#          tests are grouped by subject, in every language): the PowerShell port of
#          'python/TEST/test-tables.py', choice for choice, held against its
#          GOOD files by '.link'.
#_____________________________________________________________________________
using module ../hwut_runner.psm1
using module ../hwut_pytext.psm1
using module ../hwucon.psm1

$tableText = (@(
    'variants [ @OS [ LINUX, WINDOWS ], @T [ TCP ] ]'
    'given { root: "/opt", one: 1, base: [ "-g" ] }'
    'address [ street, house_number, zip, country ] {'
    '    "Heinz": [ "Normalstreet", 5,    89123, "West Carolina" ]'
    '    "Otto":  [ "Otherstreet",  4711, 64021, "East Cologne"  ]'
    '}'
    'person [ name, parents ]: ['
    '    [ "Gerald", "Erwin&Marry"  ]'
    '    [ "Claire", "Klaus&Martha" ]'
    ']'
    'line [ a, b ]: { r: [ 1, 2 ], s: [ 3, 4 ] }'
    'wide [ a      # the first'
    '       b ] {'
    '    r: [ 1,    # one'
    ('         "' + [char]0x00FC + '" ]   // two')
    '}'
    'kind [ dir, log, n, m, flags, sub, none ] {'
    '    r: [ "rig", $"{root}/{dir}/log", 0x10, !{ {n} + {one} }, ~[ {base}, "-c" ], { x: 1, y: [ 2 ] }, null ]'
    '}'
    'name [ "a.b", c.d, c.e, "given" ] {'
    '    x.y:   [ 1, 2, 3, 4 ]'
    '    "x.y": [ 5, 6, 7, 8 ]'
    '}'
    'more [ a ] { r: [ 1 ] }'
    'more [ b ] { r: [ 2 ] }'
    'more { r { c: 3 }, s: 4 }'
    'empty [ a ] { }'
    'none [ a ]: [ ]'
    'deep { y.z [ a ] { r: [ 1 ] } }'
    'tool [ exe, call ] {'
    '    cc: [ "gcc", $"{exe} -c" ]'
    '    ld: [ "ld",  $"{exe} -o" ]'
    '}'
    'box {'
    '    @OS.WINDOWS { early { cc { exe: "cl" } } }'
    '    early [ exe, call ] {'
    '        cc: [ "gcc", $"{exe} -c" ]'
    '    }'
    '}'
    'both [ exe, n ] {'
    '    cc: [ "gcc", 1 ]'
    '    ld: [ "ld",  2 ]'
    '}'
    'nest [ exe, n ] { cc: [ "gcc", 1 ] }'
    'rows [ a, b ]: [ [ 1, 2 ], [ 3, 4 ] ]'
    'cell [ a, sub ] {'
    '    r: [ 1, { x: 1'
    '              @OS.WINDOWS { x: 2 } } ]'
    '}'
    '@OS.WINDOWS {'
    '    tool { cc { exe: $"{exe}.exe" } }'
    '    both [ exe ] {'
    '        cc: [ "cl" ]'
    '        ld: [ $"{exe}.exe" ]'
    '    }'
    '    nest { cc { exe: "cl", n: 2 } }'
    '    @T.TCP { nest { cc { n: 3 } } }'
    '    rows [ a, b ]: [ [ 5, 6 ] ]'
    '}'
    'end: true'
) -join "`n") + "`n"

$tableFaultText = (@(
    'variants [ @OS [ LINUX, WINDOWS ] ]'
    '# a column twice'
    't01 [ a, a ] {'
    '  r: [ 1, 2 ]'
    '  s: [ 3, 4 ]'
    '}'
    'ok01: true'
    '# two columns, one member'
    't02 [ a, a.b ] {'
    '  r: [ 1, 2 ]'
    '}'
    'ok02: true'
    '# the same, the longer first'
    't03 [ a.b.c, a.b ] {'
    '  r: [ 1, 2 ]'
    '}'
    'ok03: true'
    '# a column that is no path'
    't04 [ a..b, c ] {'
    '  r: [ 1, 2 ]'
    '}'
    'ok04: true'
    '# a word of the language'
    't05 [ given, b ] {'
    '  r: [ 1, 2 ]'
    '}'
    'ok05: true'
    '# junk behind a column'
    't06 [ a "b", c ] {'
    '  r: [ 1, 2 ]'
    '}'
    'ok06: true'
    '# no column'
    't07 [ ] {'
    '  r: [ ]'
    '}'
    'ok07: true'
    '# a cell missing'
    't08 [ a, b, c ] {'
    '  r: [ 1 ]'
    '  s: [ 2, 3, 4 ]'
    '}'
    'ok08: true'
    '# cells too many'
    't09 [ a ] {'
    '  r: [ 1, 2, 3 ]'
    '  s: [ 4 ]'
    '}'
    'ok09: true'
    '# a cell that is no value'
    't10 [ a, b ] {'
    '  r: [ yes, 1 ]'
    '  s: [ 2, "x ]'
    '  u: [ 3, 4 ]'
    '}'
    'ok10: true'
    '# a blank separates no cells'
    't11 [ a, b ] {'
    '  r: [ 1 2, 3 ]'
    '}'
    'ok11: true'
    '# a cell with a key'
    't12 [ a, b ] {'
    '  r: [ 1, b: 2 ]'
    '}'
    'ok12: true'
    '# a cell names one behind it'
    't13 [ a, b ] {'
    '  r: [ $"{b}", "x" ]'
    '}'
    'ok13: true'
    '# a row does not end'
    't14 [ a, b ] {'
    '  r: [ 1, 2'
    '  s: [ 3, 4 ]'
    '}'
    'ok14: true'
    '# a row of a list does not end'
    't15 [ a ]: ['
    '  [ 1'
    '  [ 2 ]'
    ']'
    'ok15: true'
    '# a row before the brace'
    't16 [ a ] { r: [ 1 }'
    'ok16: true'
    '# a row twice'
    't17 [ a ] {'
    '  r: [ 1 ]'
    '  r: [ 2 ]'
    '}'
    'ok17: true'
    '# a row written as an object'
    't18 [ a ] {'
    '  r { a: 1 }'
    '  s: { a: 1'
    '  }'
    '  u: [ 1 ]'
    '}'
    'ok18: true'
    '# a row that is a value'
    't19 [ a ] {'
    '  r: 1'
    '  s: [ 2 ]'
    '}'
    'ok19: true'
    '# the same in a list'
    't20 [ a ]: ['
    '  { a: 1 }'
    '  1'
    '  [ 2 ]'
    ']'
    'ok20: true'
    '# junk behind a row'
    't21 [ a ]: ['
    '  [ 1 ] 5'
    '  [ 2 ]'
    ']'
    'ok21: true'
    '# a section between the rows'
    't22 [ a ] {'
    '  r: [ 1 ]'
    '  @OS.WINDOWS { r {'
    '    a: 2 } }'
    '  s: [ 3 ]'
    '}'
    'ok22: true'
    '# a section in a row'
    't23 [ a ] {'
    '  r: [ @OS.WINDOWS { a: 1 } ]'
    '}'
    'ok23: true'
    '# a section in a list of rows'
    't24 [ a ]: ['
    '  @OS.WINDOWS { a: 1 }'
    '  [ 1 ]'
    ']'
    'ok24: true'
    '# a value stands under the name'
    't25: 1'
    't25 [ a ] {'
    '  r: [ 1 ]'
    '}'
    'ok25: true'
    '# the '':'' of a list forgotten'
    't26 [ "a", "b" ]'
    'ok26: true'
    '# the '':'' before rows forgotten'
    't27 [ a ] [ [ 1 ] ]'
    'ok27: true'
    '# a no-break space'
    ('t28' + [char]0x00A0 + '[ a,' + [char]0x00A0 + 'b ] {')
    ('  r: [ 1,' + [char]0x00A0 + '2 ]')
    '}'
    'ok28: true'
    '# what the table does not state'
    'o29 {'
    '  t29 [ a ] { r: [ 1 ] }'
    '  @OS.WINDOWS { t29 { r { b: 1 }, s { a: 1 } } }'
    '}'
    'ok29: true'
    '# a cell is a value, and stays one'
    'o30 {'
    '  t30 [ a ] { r: [ 1 ] }'
    '  @OS.WINDOWS { t30 { r { a { x: 1 } } } }'
    '}'
    'ok30: true'
    '# ''given'' is no table'
    'given [ a ]'
    'ok31: true'
) -join "`n") + "`n"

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

<# RETURN: nothing. As 'run', 'text' read for the variants 'names'. #>
function runFor([string]$label, [string]$text, [string[]]$names) {
    banner ($label + $(if ($names.Count -eq 0) { 'no variant' } else { $names -join ', ' }))
    $reading = [HwuconReading]::new($names, @())
    try   { $document, $faultList = [Hwucon]::ParseFor((lines $text), 'f.hocon', $reading) }
    catch [System.ArgumentException] { Out-Py "ValueError: $($_.Exception.Message)"; return }
    show $document
    foreach ($fault in $faultList) { Out-Py "FAULT $fault" }
}

# Every form of a folded table, read for no variant.
$reads = { runFor 'read for ' $tableText @() }

# The same text read for one variant and for two.
$variants = {
    foreach ($names in @(, @('OS.WINDOWS')) + @(, @('OS.WINDOWS', 'T.TCP'))) { runFor 'read for ' $tableText $names }
}

# The faults of folded tables, read for no variant and for one.
$faults = {
    foreach ($names in @(, @()) + @(, @('OS.WINDOWS'))) { runFor 'faults, read for ' $tableFaultText $names }
    run 'the columns do not end' 't [ a, b'
}

[HwutRunner]::new(@{
    argv       = @($PSCommandPath) + $args
    title      = 'HWUCON parser: folded tables;'
    choice_map = @{
        reads    = $reads
        variants = $variants
        faults   = $faults
    }
}).Run()
