# @hwut {
#     title:      "HWUCON parser: access"
#     choices {
#         positions { requirements: ["test_writing_support.powershell.hwucon_access"] }
#         sources   { requirements: ["test_writing_support.powershell.hwucon_access"] }
#         symbol-tables     { requirements: ["test_writing_support.powershell.hwucon_access"] }
#     }
#     caps { file_size_mb: 2097152 }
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
function run([string]$label, [string]$text) {
    banner $label
    $document, $faultList = [Hwucon]::Parse($text, 'f.hocon')
    show $document
    foreach ($fault in $faultList) { Out-Py "FAULT $fault" }
}

$positions = {
    $text = "hwut {`n    title: `"T`"`n}"
    run 'plain: as its own file' $text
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
    $document, $faultList = [Hwucon]::Parse($text, 'f.hocon', $reading)
    show $document
    foreach ($fault in $faultList) { Out-Py "FAULT $fault" }
    $reading.triggered
}

<# A text's givens extracted and handed to another parse. #>
$symbolTables = {
    run 'the shared text' $sharedText
    foreach ($names in @(), @('OS.WINDOWS')) {
        $shared, $null = [Hwucon]::Parse($sharedText, 'shared.conf', [HwuconReading]::new($names, @()))
        $table = [Hwucon]::Givens($shared)
        banner "its givens, read for $(joined $names 'no variant')"
        show $table
        Out-Py "variants declared: $(joined $table.variants 'none')"
        [void](run_for 'handed in, with {test, choice}, read for ' $usingText $names @($table, [Hwucon]::SymbolTable([ordered]@{ test = 'test-a.py'; choice = 'fast' })))
    }
    run 'nothing handed in' $usingText
    $document, $null = [Hwucon]::Parse("a: 1`n", 'f.hocon')
    banner 'a text without givens'
    Out-Py $(if ($null -eq [Hwucon]::Givens($document)) { 'None' } else { 'a table' })
}

<# RETURN: string, what reading 'source' gives: the tree and the faults, as 'run' prints them. #>
function shown($source) {
    $held = [System.IO.StringWriter]::new()
    $held.NewLine = "`n"
    $out  = [Console]::Out
    [Console]::SetOut($held)
    try {
        $document, $faultList = [Hwucon]::Parse($source, 'f.hocon')
        show $document
        foreach ($fault in $faultList) { Out-Py "FAULT $fault" }
    } finally { [Console]::SetOut($out) }
    return $held.ToString()
}

<# One text in eighteen forms reads alike; bytes that are no text are one fault. #>
$sources = {
    $sourceText = "name: `"probe`"`ncity: `"K`u{f6}ln `u{1F600}`"`nport = 7`nlast: [1, 2]`n"
    $utf8 = [System.Text.UTF8Encoding]::new($false)
    banner 'the text, lines ended by LF, a string'
    $first = shown $sourceText
    [Console]::Out.Write($first)
    banner 'the same text in every form'
    foreach ($end in @('LF', "`n"), @('CR LF', "`r`n"), @('CR', "`r")) {
        $text  = $sourceText.Replace("`n", $end[1])
        $forms = [ordered]@{
            'a string'        = $text
            'UTF-8'           = $utf8.GetBytes($text)
            'UTF-8 with mark' = [byte[]](@(0xEF, 0xBB, 0xBF) + $utf8.GetBytes($text))
            'UTF-16 LE'       = [byte[]](@(0xFF, 0xFE) + [System.Text.Encoding]::Unicode.GetBytes($text))
            'UTF-16 BE'       = [byte[]](@(0xFE, 0xFF) + [System.Text.Encoding]::BigEndianUnicode.GetBytes($text))
            'a stream'        = [System.IO.MemoryStream]::new($utf8.GetBytes($text))
        }
        foreach ($name in $forms.Keys) {
            $answer = shown $forms[$name]
            $said   = if ($answer -ceq $first) { 'as the first' } else { "DIFFERS:`n$answer" }
            Out-Py ("{0,-6} {1,-16} {2}" -f $end[0], $name, $said)
        }
    }
    banner 'bytes that are no text'
    $noUtf8  = [byte[]]([System.Text.Encoding]::ASCII.GetBytes("a: 1`nb: `"") + @(0xFF) + [System.Text.Encoding]::ASCII.GetBytes("`"`n"))
    $noUtf16 = [byte[]](@(0xFF, 0xFE) + [System.Text.Encoding]::Unicode.GetBytes("a: 1`nb") + @(0x00, 0xD8, 0x63, 0x00))
    foreach ($data in $noUtf8, $noUtf16) {
        $document, $faultList = [Hwucon]::Parse($data, 'f.hocon')
        foreach ($fault in $faultList) { Out-Py "FAULT $fault" }
        Out-Py "entries: $($document.entry_list.Count)"
    }
}

[HwutRunner]::new(@{
    argv       = @($PSCommandPath) + $args
    title      = 'HWUCON parser: access;'
    choice_map = @{
        positions = $positions
        'symbol-tables'   = $symbolTables
        sources           = $sources
    }
}).Run()
