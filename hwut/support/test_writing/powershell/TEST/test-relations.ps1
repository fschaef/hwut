# @hwut {
#     title:      "HWUCON parser: relations"
#     choices {
#         own-keys  { requirements: ["test_writing_support.powershell.hwucon_relations"] }
#         derived   { requirements: ["test_writing_support.powershell.hwucon_relations"] }
#         template  { requirements: ["test_writing_support.powershell.hwucon_relations"] }
#         relations         { requirements: ["test_writing_support.powershell.hwucon_relations"] }
#         relation-faults   { requirements: ["test_writing_support.powershell.hwucon_relations"] }
#     }
#     caps { toolbox { linux { file_size_mb: 2097152 } } }
#     interactive: true
# }
#
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#_____________________________________________________________________________
#
# PURPOSE: The PowerShell port of 'python/TEST/test-relations.py', choice for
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

$template = {
    run 'names filled in, from the enclosing object outwards' (L 'root: "/opt/gateway"' 'caps {' '    log:  $"{root}/log"' '    deep: $"{log}/deep"' '}' 'plain: "{root} stays as written"' 'brace: $"{{root}} and }}"' 'esc:   $"\t{root}\n"' 'list:  [$"{root}/a", "{root}"]')
    run 'several lines: laid out first, then filled in' (L 'two: "x\ny"' 'doc: $"""' '    head {two}' '      tail {{ok}}' '    """')
    run 'faults: each at its place' (L 'port: 8080' 'a: $"{a}"' 'b: $"{nowhere}"' 'c: $"port {port}"' 'd: $"lone } brace"' 'e: $"{ root }"' 'f: $"{open"' 'g: $"{}"' 'h: $"{-}"' '$"k": 1' 'later: "L"' 'i: $"{caps}"' 'caps { x: 1 }' 'j: $"{caps}"')
}

$derived = {
    run 'computed from keys above' (L 'vga_base:  0x4000_1000' 'adr_hsync: !{ {vga_base} + 0x10 }' 'adr_vsync: !{ {vga_base} + 0x14 }' 'stride:    !{ {vga_base} + 4 * (2 + 1) }' 'seconds:   !{ 5 * 60 * 60 }' 'negative:  !{ -(1 + 2) * - 0rIII }' 'pattern:   !{ 0xFFFF_FFFF_FFFF_FFFF + 2 }' 'list:      [!{ 1 + 1 }, !{ {adr_vsync} - {adr_hsync} }]')
    run 'over several lines: a line end is a blank' (L 'base: 0x4000_0000' 'adr:  !{' '          {base}' '        + 4 * ( 2' '              + 1 ) }' 'next: !{ {"adr"} + 1 }, last: 1')
    run 'the ends of 64-bit signed: reached, and left' (L 'max:  9223372036854775807' 'a: !{ {max} }' 'b: !{ {max} + 1 }' 'c: !{ - {max} - 1 }' 'd: !{ - {max} - 2 }' 'e: !{ {max} * 2 }' 'f: !{ - 0x8000_0000_0000_0000 }')
    run 'faults: each at its place' (L 'text: "x"' 'flag: true' 'a: !{ 10 / 2 }' 'b: !{ 1.5 + 1 }' 'c: !{ {text} + 1 }' 'd: !{ {flag} + 1 }' 'e: !{ {nowhere} }' 'f: !{}' 'g: !{ 1 + }' 'h: !{ (1 + 2 }' 'i: !{ 1 2 }' 'j: !{ 0x }' 'k: !"1 + 1"' 'l: !{ 1 + 1' 'l: 1')
}


$ownkeys = {
    run 'named below; no entry of the object' (L 'given {' '    root: "/opt/rig"' '    base: 0x4000_0000' '    log:  $"{root}/log"' '}' 'title: $"{root} probe"' 'hsync: !{ {base} + 0x10 }' 'caps { deep: $"{log}/deep" }')
    run 'an entry of the object stands before its given key' (L 'given { x: "given" }' 'x: "entry"' 'y: $"{x}"')
    run 'seen from inside the object only; stated above only' (L 'a: $"{later}"' 'given { later: "now" }' 'inner { given { own: "mine" } }' 'b: $"{own}"')
    run 'no braces: a fault; a second block describes further keys' (L 'given: 5' 'given { a: "1" }' 'given { b: "2" }' 'c: $"{a}"' 'd: $"{b}"')
}

$relationText = (@(
    'variants [ @OS [ WINDOWS, LINUX, BSD, MACOS ] ]'
    'base:  ["-Wall"]'
    'extra: ["-g", "-O0"]'
    'all:   ~[ {base}, "-O2", {extra} ]'
    'none:  ~[]'
    'tool {'
    '    flags: ~[ {base}, "-c" ]'
    '    exe:   "hwut"'
    '    @OS.WINDOWS { flags: ~[ {flags}, "/utf-8" ], exe: $"{exe}.exe" }'
    '    license: "free"'
    '    shell:   "sh"'
    '    retries: 1'
    '    port:    !{ {retries} * 2 }'
    '    @OS.BSD   { shell: "csh", retries: 3, port: !{ {port} + 1 } }'
    '    @OS.LINUX : @OS.BSD { }'
    '    @OS.MACOS : @OS.LINUX { license: "commercial" }'
    '}'
    'env { PATH: "/bin" }'
    '@OS.WINDOWS { env { PATH: $"{PATH};C:/rig" } }') -join "`n") + "`n"

$relationFaultText = (@(
    'variants [ @OS [ WINDOWS, LINUX, BSD, MACOS, SOLARIS ], @CPU [ ARM ] ]'
    'n: 3'
    'a: ~[ {n} ]'
    'b: ~[ {nowhere} ]'
    'c: ~[ "x" "y" ]'
    'd: ~[ {d} ]'
    't { k: 1'
    '    @OS.LINUX : @OS.BSD { k: 2 }'
    '    @OS.BSD { k: 3 }'
    '    @OS.WINDOWS : @CPU.ARM { k: 4 }'
    '    @OS.MACOS : { k: 5 }'
    '    @OS.SOLARIS { k: $"{k}", j: $"{j}" }'
    '    j: "late" }') -join "`n") + "`n"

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

<# List and variant relations, read for no variant and each one. #>
$relations = {
    foreach ($names in @(), @('OS.WINDOWS'), @('OS.BSD'), @('OS.LINUX'), @('OS.MACOS')) { [void](run_for 'read for ' $relationText $names) }
}

<# The faults of relations, the same for every reading. #>
$relationFaults = {
    foreach ($names in @(), @('OS.LINUX'), @('OS.WINDOWS'), @('OS.SOLARIS')) { [void](run_for 'faults, read for ' $relationFaultText $names) }
}


[HwutRunner]::new(@{
    argv       = @($PSCommandPath) + $args
    title      = 'HWUCON parser: relations;'
    choice_map = @{
        template = $template
        derived  = $derived
        'own-keys' = $ownkeys
        relations         = $relations
        'relation-faults' = $relationFaults
    }
}).Run()
