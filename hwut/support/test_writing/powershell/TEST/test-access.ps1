# @hwut {
#     title:      "HWUCON parser: access"
#     choices {
#         positions { requirements: ["test_writing_support.powershell.hwucon_access"] }
#         symbol-tables     { requirements: ["test_writing_support.powershell.hwucon_access"] }
#     }
#     caps { toolbox { linux { file_size_mb: 2097152 } } }
#     interactive: true
# }
#
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#_____________________________________________________________________________
#
# PURPOSE: The PowerShell port of 'python/TEST/test-access.py', choice for
#          choice, held against its GOOD files by '.link'.
#_____________________________________________________________________________
using module ../hwut_runner.psm1
using module ../hwut_pytext.psm1
using module ../hwucon.psm1
using module ../deterministic_random.psm1

<# RETURN: nothing; a section heading on [Console]::Out. #>
function banner([string]$label) { Out-Py ''; Out-Py "--- $label ---" }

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

$positions = {
    $text = "hwut {`n    title: `"T`"`n}"
    run 'plain: as its own file' $text
    run 'offset: same text, region begins at line 40, 3 columns stripped' $text 39 3
}

$sharedText = (@(
    'variants [ @OS [ WINDOWS, LINUX ] ]'
    'given { root: "/opt/rig"'
    '        base: 0x4000_0000'
    '        @OS.WINDOWS { root: "C:/rig" } }'
    'title: "shared"') -join "`n") + "`n"

$usingText = (@(
    'log:   $"{root}/log"'
    'hsync: !{ {base} + 0x10 }'
    'run:   $"{test} {choice}"'
    'given { base: 7 }'
    'own:   !{ {base} }'
    'shell: "sh"'
    '@OS.WINDOWS { shell: "pwsh" }'
    'lost:  $"{nowhere}"') -join "`n") + "`n"

<# RETURN: string, the names, ', ' between them; 'none' where there are none. #>
function joined([string[]]$names, [string]$none) { if ($names.Count -eq 0) { $none } else { $names -join ', ' } }

<# RETURN: string[], the variants that triggered -- none where the reading was refused; 'text' is read for the variants 'names' and with the tables 'given', and printed as 'run' prints it. #>
function run_for([string]$label, [string]$text, [string[]]$names, [object[]]$given = @()) {
    [void](banner "$label$(joined $names 'no variant')")
    $reading = [HwuconReading]::new($names, $given)
    try { $document, $faultList = [Hwucon]::ParseFor((lines $text), 'f.hocon', $reading) }
    catch [System.ArgumentException] { Out-Py "ValueError: $($_.Exception.Message)"; return }
    show $document
    foreach ($fault in $faultList) { Out-Py "FAULT $fault" }
    $reading.triggered
}

<# A text's givens extracted and handed to another parse. #>
$symbolTables = {
    run 'the shared text' $sharedText
    foreach ($names in @(), @('OS.WINDOWS')) {
        $shared, $null = [Hwucon]::ParseFor((lines $sharedText), 'shared.conf', [HwuconReading]::new($names, @()))
        $table = [Hwucon]::Givens($shared)
        banner "its givens, read for $(joined $names 'no variant')"
        show $table
        Out-Py "variants declared: $(joined $table.variants 'none')"
        [void](run_for 'handed in, with {test, choice}, read for ' $usingText $names @($table, [Hwucon]::SymbolTable([ordered]@{ test = 'test-a.py'; choice = 'fast' })))
    }
    run 'nothing handed in' $usingText
    $document, $null = [Hwucon]::Parse((lines "a: 1`n"), 'f.hocon')
    banner 'a text without givens'
    Out-Py $(if ($null -eq [Hwucon]::Givens($document)) { 'None' } else { 'a table' })
}

[HwutRunner]::new(@{
    argv       = @($PSCommandPath) + $args
    title      = 'HWUCON parser: access;'
    choice_map = @{
        positions = $positions
        'symbol-tables'   = $symbolTables
    }
}).Run()
