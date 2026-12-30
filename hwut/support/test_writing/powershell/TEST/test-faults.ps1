# @hwut {
#     title:      "HWUCON parser: faults"
#     choices {
#         faults    { requirements: ["test_writing_support.powershell.hwucon_faults"] }
#         fuzz      { requirements: ["test_writing_support.powershell.hwucon_faults"] }
#         room      { requirements: ["test_writing_support.powershell.hwucon_faults"] }
#         refused   { requirements: ["test_writing_support.powershell.hwucon_faults"] }
#         unclosed  { requirements: ["test_writing_support.powershell.hwucon_faults"] }
#     }
#     caps { file_size_mb: 2097152 }
#     interactive: true
# }
#
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#_____________________________________________________________________________
#
# PURPOSE: The PowerShell port of 'python/TEST/test-faults.py', choice
#          for choice, held against its GOOD files by '.link'. 'fuzz' bounds
#          each parse by running it in a second runspace, waited for at most
#          FUZZ_BOUND_MS and abandoned past it -- where Python sets an
#          interval timer.
#_____________________________________________________________________________
using module ../hwut_runner.psm1
using module ../hwut_pytext.psm1
using module ../hwucon.psm1
using module ../deterministic_random.psm1

<# RETURN: nothing; a section heading on [Console]::Out. #>
function banner([string]$label) { Out-Py ''; Out-Py "--- $label ---" }

<# RETURN: string, every argument followed by a newline -- one text of lines. #>
function L { -join @(foreach ($a in $args) { $a + "`n" }) }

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

$refused = {
    run 'refused, each by name' (L 'include "other.conf"' '"include": "a.conf"' 'a: ${outside.value}' 'b += appended' 'd: survives')
}

$faults = {
    run 'faults accumulate' (L 'a: 1' 'a: 2' 'b: "unterminated' '}' 'c {' '    d: 3')
    run 'a fault inside an object on one line: one fault each' (L 'a { c++: 1 }' 'b { c = 1 }' 'd { e: 1 f: 2 }' 'g { h: ${x} }' 'i { j { k: 1 x } }' 'l: [1, ${y}, 2]' 'm: 1 }' 'n: 2')
    run 'one mistake, one fault: an unquoted string is one' (L 'a: xx 1' 'b: [1 zz, 2]' 'c: [k: 1]' 'd: =1' 'e:1' 'f: [1, 2]' 'g: yes please' 'h: 99999999999999999999 x' 'i: [xx yy, 2]' 'j: 3')
}

$unclosed = {
    run 'a list closed by the object''s brace' (L '"@hwut" { title: "B", choices: [ }' 'after: 1')
    run 'a stray character in a list' (L 'a: [1, ; 2]')
}

$FUZZ_SEED_TUPLE = @(
    (L '"@hwut" {' '    title:    "T"' '    choices:  ["a", "b"]' '    tolerance { eq_pattern: ["x.*"] }' '    n:        -1.5e3' '    f:        true' '}'),
    (L 'hwut {' '    target     { clean: "./c.sh" }' '    dependency { "a.py": ["b.py one"] }' '    ignore:     ["x"]   // comment' '    # comment' '}'))
#  WHAT A TYPO IS MADE OF: the characters HWUCON gives meaning to, a few
#  that it refuses by name, and some ordinary ones.
$FUZZ_ALPHABET = [string[]]@(foreach ($c in "{}[]`",=:#/\$ `n`t-+.eE0a".ToCharArray()) { [string]$c }) + @('"""', '${', '//', '+=')
$FUZZ_INPUT_N  = 3000
#  One parse takes well under a millisecond. MEASURED 2026-12-22, three pages at
#  once on two cores: a runtime's pause of more than the 500 ms that stood here was
#  counted as a hang, in 4 of 9 runs before the variants came and in 8 of 9 since.
$FUZZ_BOUND_MS = 60000           # no parse comes near it: it only ends one that never would

<# RETURN: string, 'text' edited by one to four random insertions, deletions and duplications of a short stretch. #>
function mutated([DeterministicStream]$stream, [string]$text) {
    $n = $stream.NextInt(1, 4)
    for ($k = 0; $k -lt $n; $k++) {
        $i = [int]$stream.NextInt(0, $text.Length)
        switch ($stream.NextInt(0, 2)) {
            0       { $text = $text.Substring(0, $i) + $stream.Select($FUZZ_ALPHABET) + $text.Substring($i) }
            1       { $text = $text.Substring(0, $i) + $text.Substring([Math]::Min($i + 1, $text.Length)) }
            default {
                $j = [int]$stream.NextInt(0, $text.Length)
                $text = $text.Substring(0, $i) + $text.Substring($j, [Math]::Min(5, $text.Length - $j)) + $text.Substring($i)
            }
        }
    }
    return $text
}

<#
RETURN: Runspace, open, its global 'Parse-Text' parsing a text as the fuzz
        does -- returning the number of faults. The parser's classes carry
        [NoRunspaceAffinity()], so they run on the thread that calls them.
#>
function New-ParseRunspace([string]$module) {
    $runspace = [runspacefactory]::CreateRunspace()
    $runspace.Open()
    $setup = [powershell]::Create()
    $setup.Runspace = $runspace
    [void]$setup.AddScript("using module '$module'
        function global:Parse-Text([string]`$text) {
            `$document, `$faultList = [Hwucon]::Parse(`$text, 'f.hocon')
            `$faultList.Count
        }")
    [void]$setup.Invoke()
    $setup.Dispose()
    return $runspace
}

$fuzz = {
    #  THE BOUND: each parse runs in a second runspace, abandoned where it
    #  outlasts FUZZ_BOUND_MS -- PowerShell's counterpart of Python's SIGALRM.
    $module   = Join-Path $PSScriptRoot '../hwucon.psm1'
    $runspace = New-ParseRunspace $module

    $stream  = [DeterministicStream]::new(4711)
    $tally   = [ordered]@{ 'clean' = 0; 'with faults' = 0; 'hang' = 0; 'exception' = 0 }
    $example = [ordered]@{}
    for ($k = 0; $k -lt $FUZZ_INPUT_N; $k++) {
        $text = mutated $stream $stream.Select($FUZZ_SEED_TUPLE)
        $ps = [powershell]::Create()
        $ps.Runspace = $runspace
        [void]$ps.AddCommand('Parse-Text').AddArgument($text)
        $async = $ps.BeginInvoke()
        if (-not $async.AsyncWaitHandle.WaitOne($FUZZ_BOUND_MS)) {
            #  A parse that loops is abandoned with its runspace, unwaited
            #  for; the next parse gets a fresh one.
            [void]$ps.BeginStop($null, $null)
            $runspace = New-ParseRunspace $module
            $tally['hang']++
            if (-not $example.Contains('hang')) { $example['hang'] = $text }
        } else {
            try {
                $result = $ps.EndInvoke($async)
                if ($ps.Streams.Error.Count -gt 0) { throw $ps.Streams.Error[0].Exception }
                if ([int]$result[0] -gt 0) { $tally['with faults']++ } else { $tally['clean']++ }
            } catch {
                $tally['exception']++
                if (-not $example.Contains('exception')) { $example['exception'] = "$($_.Exception.GetType().Name): $($_.Exception.Message)`n$text" }
            }
        }
        if ($async.IsCompleted) { $ps.Dispose() }
    }
    $runspace.Dispose()
    banner "$FUZZ_INPUT_N mutated headers"
    foreach ($key in $tally.Keys) { Out-Py ('    {0,-12} {1}' -f $key, $tally[$key]) }
    foreach ($key in $example.Keys) { Out-Py "FIRST $($key.ToUpper()):`n$($example[$key])" }
}

<# The room for faults is the caller's to give: with none given every fault is
   collected; with N the reading stops at the N-th, and there is no document. #>
$room = {
    $text = "a: 1`nb = 2`nc: yes`nd: [1, `${x}]`ne: 5`n"
    foreach ($n in 0, 1, 2, 3, 9) {
        banner $(if ($n -eq 0) { 'room for every fault' } else { "room for $n" })
        $reading = [HwuconReading]::new(@(), @())
        $reading.fault_max = $n
        $document, $faultList = [Hwucon]::Parse($text, 'f.hocon', $reading)
        foreach ($fault in $faultList) { Out-Py "FAULT $fault" }
        Out-Py "entries: $($document.entry_list.Count)"
    }
}

[HwutRunner]::new(@{
    argv       = @($PSCommandPath) + $args
    title      = 'HWUCON parser: faults;'
    choice_map = @{
        refused   = $refused
        unclosed  = $unclosed
        fuzz      = $fuzz
        faults    = $faults
        room      = $room
    }
}).Run()
