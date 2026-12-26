# @hwut {
#     title:      "HWUCON parser: variants"
#     choices {
#         "variants"        { requirements: ["test_writing_support.powershell.hwucon_variants"] }
#         variant-faults    { requirements: ["test_writing_support.powershell.hwucon_variants"] }
#     }
#     caps { toolbox { linux { file_size_mb: 2097152 } } }
#     interactive: true
# }
#
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#_____________________________________________________________________________
#
# PURPOSE: The PowerShell port of 'python/TEST/test-variants.py', choice for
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

$variantText = (@(
    'variants ['
    '    @OS        [ WINDOWS [ 10 [ SERVER, DESKTOP ], 11 [ SERVER, DESKTOP ] ],'
    '                 LINUX, MACOS, BSD, QNX ]'
    '    @TRANSPORT [ TCP, UDP, CAN, MOST ]'
    ']'
    '# general first, the sections of an object at its end'
    'env { PYTHON:  "python3"'
    '      path:    ["adm/tools"]'
    '      command: $"{PYTHON} -m hwut"'
    '      @OS.WINDOWS { PYTHON: "python"'
    '                    @OS.WINDOWS.10 { @OS.WINDOWS.10.SERVER  { PYTHON: "py -3.9" }'
    '                                     @OS.WINDOWS.10.DESKTOP { PYTHON: "py" } } }'
    '      @OS.LINUX   { path: ["/usr/local/bin"] } }'
    '# an object in a section adapts the members it names, no more'
    'greeting { x: "Hi", y: "world" }'
    '@OS.WINDOWS { greeting { x: "Hallo" } }'
    'line: $"{greeting.x} {greeting.y}"'
    '# a section above the key it overrides'
    '@OS.BSD { tmp: "/var/tmp" }'
    'tmp: "/tmp"'
    'log: $"{tmp}/hwut.log"'
    'link { port: 5000, retries: 0'
    '       @OS.BSD { @TRANSPORT.TCP { port: 7000 }'
    '                 @TRANSPORT.UDP { port: 7001, retries: 3 } } }'
    '# an object in a list; a given block'
    'step: [ { run: "make", @OS.WINDOWS { run: "nmake" } }, { run: "test" } ]'
    'given { root: "/opt"'
    '        @OS.WINDOWS { root: "C:/hwut" } }'
    'bin: $"{root}/bin"') -join "`n") + "`n"

$variantFaultText = (@(
    'variants [ @OS [ WINDOWS [ 10, 11 ], LINUX ], @TRANSPORT [ TCP, UDP ] ]'
    'a: 1'
    '@OS.WINDOWS.12 { a: 2 }'
    '@WINDOWS { a: 2 }'
    '@OS.WINDOWS a: 2'
    'b { x: 0, @TRANSPORT.TCP { x: 1 }'
    '          @OS.WINDOWS    { x: 2 } }'
    'c { x: 0, @OS.LINUX { x: 1 }'
    '          @OS.LINUX { x: 2 } }'
    'd { x: 0, @OS.LINUX { @OS.WINDOWS.10 { x: 1 } } }'
    'e { b { c: 0 }, @OS.WINDOWS { b.c: 1 }'
    '                @OS.LINUX { given { p: 1 } } }'
    '# a variant adapts what stands: no new key, an object as an object'
    'g { x: 1, h { y: 2 } }'
    '@OS.LINUX { g { z: 3, x { q: 1 }, h: 5, h2 { y: 4 } } }'
    'variants [ @X [ Y ] ]'
    'f { variants [ @X [ Y ] ] }'
    'variants: 5') -join "`n") + "`n"

$declarationFaultText = (@(
    'variants [ @os [ windows ], OS [ A ], @B, @C [ D, D, @E ] ]') -join "`n") + "`n"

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

<# One text read for no variant and three sets. #>
$variants = {
    foreach ($names in @(), @('OS.WINDOWS'), @('OS.WINDOWS', 'OS.WINDOWS.10', 'OS.WINDOWS.10.SERVER'), @('OS.BSD', 'TRANSPORT.UDP')) {
        $found = @(run_for 'read for ' $variantText $names)
        Out-Py "triggered: $(joined $found 'none')"
    }
}

<# The faults of sections and declarations, the sets refused. #>
$variantFaults = {
    foreach ($names in @(), @('OS.LINUX')) { [void](run_for 'faults, read for ' $variantFaultText $names) }
    run 'faults of a declaration' $declarationFaultText
    foreach ($names in @('OS.LINUX', 'OS.WINDOWS'), @('OS.WINDOWS.12'), @('WINDOWS')) { [void](run_for 'handed in: ' $variantFaultText $names) }
    banner 'a text that declares nothing, read for OS.WINDOWS'
    $reading = [HwuconReading]::new(@('OS.WINDOWS'), @())
    $document, $faultList = [Hwucon]::ParseFor((lines "a: 1`n"), 'f.hocon', $reading)
    show $document
    Out-Py "faults: $($faultList.Count); triggered: $(joined $reading.triggered 'none')"
}

[HwutRunner]::new(@{
    argv       = @($PSCommandPath) + $args
    title      = 'HWUCON parser: variants;'
    choice_map = @{
        variants          = $variants
        'variant-faults'  = $variantFaults
    }
}).Run()
