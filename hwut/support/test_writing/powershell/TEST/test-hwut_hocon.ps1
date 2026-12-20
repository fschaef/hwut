# @hwut {
#     title:      "HOCON parser: subset (A), annotated tree"
#     choices {
#         comments  { features: ["test_writing_support.powershell.hocon"] }
#         own-keys  { features: ["test_writing_support.powershell.hocon"] }
#         named     { features: ["test_writing_support.powershell.hocon"] }
#         binding   { features: ["test_writing_support.powershell.hocon"] }
#         paths     { features: ["test_writing_support.powershell.hocon"] }
#         derived   { features: ["test_writing_support.powershell.hocon"] }
#         escapes   { features: ["test_writing_support.powershell.hocon"] }
#         operators { features: ["test_writing_support.powershell.hocon"] }
#         range     { features: ["test_writing_support.powershell.hocon"] }
#         template  { features: ["test_writing_support.powershell.hocon"] }
#         faults    { features: ["test_writing_support.powershell.hocon"] }
#         fuzz      { features: ["test_writing_support.powershell.hocon"] }
#         numbers   { features: ["test_writing_support.powershell.hocon"] }
#         oneline   { features: ["test_writing_support.powershell.hocon"] }
#         positions { features: ["test_writing_support.powershell.hocon"] }
#         quoting   { features: ["test_writing_support.powershell.hocon"] }
#         refused   { features: ["test_writing_support.powershell.hocon"] }
#         scalars   { features: ["test_writing_support.powershell.hocon"] }
#         structure { features: ["test_writing_support.powershell.hocon"] }
#         triple    { features: ["test_writing_support.powershell.hocon"] }
#         unclosed  { features: ["test_writing_support.powershell.hocon"] }
#     }
#     caps { platform { linux { file_size_mb: 2097152 } } }
#     interactive: true
# }
#
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#_____________________________________________________________________________
#
# PURPOSE: The PowerShell port of 'python/TEST/test-hwut_hocon.py', choice
#          for choice, held against its GOOD files by '.link'. 'fuzz' bounds
#          each parse by running it in a second runspace, waited for at most
#          FUZZ_BOUND_MS and abandoned past it -- where Python sets an
#          interval timer.
#_____________________________________________________________________________
using module ../hwut_runner.psm1
using module ../hwut_pytext.psm1
using module ../hwut_hocon.psm1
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
    $document, $faultList = [Hocon]::Parse((lines $text $lineOffset $columnOffset), 'f.hocon')
    show $document
    foreach ($fault in $faultList) { Out-Py "FAULT $fault" }
}

$scalars = {
    run 'scalars' (L 'a: bare' 'b: "quoted \"x\" and \n"' 'c: 42' 'd: -3.14' 'e: 1e-6' 'f: true' 'g: no' 'h: make %.exe' 'i: "colon-bound"' 'j: null' 'k: nihil' 'l: ')
}

$numbers = {
    run 'decimal, with sign and exponent' (L 'a: 42' 'b: -0.12' 'c: +7e212' 'd: 6.02e23' 'e: .5')
    run 'the visual helper enters no value' (L 'a: 1_000' 'b: 7_000.5_5')
    run 'hexadecimal, binary, octal' (L 'a: 0xDEAD_BEEF' 'b: 0b0111_11_01' 'c: 0o3124' 'd: 0XFF' 'e: -0b1010')
    run 'roman' (L 'a: 0rIV' 'b: 0rMCMLXXXIV' 'c: -0rX')
    run 'a sign standing apart from its digits' (L 'a: - 0.12' 'b: + 7' 'c: - 0xFF' 'd: - -1.5e3')
    run 'what spells no number is a string, and carries quotes' (L 'a: 1.2.3' 'b: 0x' 'c: 0b012' 'd: 1__0' 'e: 0rIIII' 'f: 0rVX')
    run 'no arithmetic: this language computes nothing' (L 'a: 5 - 1')
}

$quoting = {
    run 'quoted: blanks, comment markers and binders are content' (L 'a: "make %.exe"' 'b: "not # a comment"' 'c: "x = y"' 'd: "yes"')
    run 'unquoted: refused, and shown in the quotes it wants' (L 'a: make' 'b: strip.pype' 'c: [one, two]' 'd: 1')
}

$structure = {
    run 'nesting and key-brace' (L 'outer {' '    inner: { deep: 1 }' '    braced { x: 2 }' '}')
    run 'lists' (L 'commas:   [one, two, three]' 'newlines: [' '    1' '    2' ']' 'objects:  [ { a: 1 }, { a: 2 } ]' 'empty:    []')
}

$oneline = {
    run 'two entries, one line, no comma' (L 'caps { timeout_sec: 30, network: false }')
    run 'a quoted value with blanks, beside a following key' (L 'a { build: "make %.exe", timeout_sec: 5 }')
    run 'three entries, one line' (L 'x { a: 1, b: "two", c: { d: 3 } }')
}

$comments = {
    run 'comments' (L '# whole line' 'a: 1   # trailing' '// slashes too' 'b: 2   // trailing slashes' 'c: bare value # comment cut')
}

$refused = {
    run 'refused, each by name' (L 'include "other.conf"' '"include": "a.conf"' 'a: ${outside.value}' 'b += appended' 'd: survives')
}

$triple = {
    run 'several lines: indentation and blank ends go' (L 'doc: """' '    First line.' '' '      indented more' '    last line' '    """' 'after: 1')
    run 'on one line; beside another entry; in a list' (L 'a: """one line""", b: 2' 'c: ["""x""", "y"]')
    run 'as written: a quote, a backslash-n, a comment marker' (L 'a: """says "no" \n # not a comment"""')
    run 'never closed: a fault, at its beginning' (L 'a: 1' 'b: """open' 'c: 2')
}

$faults = {
    run 'faults accumulate' (L 'a: 1' 'a: 2' 'b: "unterminated' '}' 'c {' '    d: 3')
    run 'a fault inside an object on one line: one fault each' (L 'a { c++: 1 }' 'b { c = 1 }' 'd { e: 1 f: 2 }' 'g { h: ${x} }' 'i { j { k: 1 x } }' 'l: [1, ${y}, 2]' 'm: 1 }' 'n: 2')
}

$unclosed = {
    run 'a list closed by the object''s brace' (L '"@hwut" { title: "B", choices: [ }' 'after: 1')
    run 'a stray character in a list' (L 'a: [1, ; 2]')
}

$FUZZ_SEED_TUPLE = @(
    (L '"@hwut" {' '    title:    "T"' '    choices:  ["a", "b"]' '    tolerance { eq_pattern: ["x.*"] }' '    n:        -1.5e3' '    f:        true' '}'),
    (L 'hwut {' '    target     { clean: "./c.sh" }' '    dependency { "a.py": ["b.py one"] }' '    ignore:     ["x"]   // comment' '    # comment' '}'))
#  WHAT A TYPO IS MADE OF: the characters HOCON gives meaning to, a few
#  that it refuses by name, and some ordinary ones.
$FUZZ_ALPHABET = [string[]]@(foreach ($c in "{}[]`",=:#/\$ `n`t-+.eE0a".ToCharArray()) { [string]$c }) + @('"""', '${', '//', '+=')
$FUZZ_INPUT_N  = 3000
$FUZZ_BOUND_MS = 500                 # one parse takes well under a millisecond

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
            `$part = `$text.Split(`"``n`")
            `$out  = [SourceLine[]]::new(`$part.Count)
            for (`$i = 0; `$i -lt `$part.Count; `$i++) { `$out[`$i] = [SourceLine]::new(`$part[`$i], `$i + 1, 0) }
            `$document, `$faultList = [Hocon]::Parse(`$out, 'f.hocon')
            `$faultList.Count
        }")
    [void]$setup.Invoke()
    $setup.Dispose()
    return $runspace
}

$fuzz = {
    #  THE BOUND: each parse runs in a second runspace, abandoned where it
    #  outlasts FUZZ_BOUND_MS -- PowerShell's counterpart of Python's SIGALRM.
    $module   = Join-Path $PSScriptRoot '../hwut_hocon.psm1'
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

$positions = {
    $text = "hwut {`n    title: `"T`"`n}"
    run 'plain: as its own file' $text
    run 'offset: same text, region begins at line 40, 3 columns stripped' $text 39 3
}

$range = {
    run 'decimal: the ends of 64-bit signed, and one beyond each' (L 'a: 9223372036854775807' 'b: -9223372036854775808' 'c: - 9223372036854775808' 'd: 9223372036854775808' 'e: -9223372036854775809')
    run 'hexadecimal, binary, octal: a 64-bit pattern, two''s complement' (L 'a: 0xFFFF_FFFF_FFFF_FFFF' 'b: 0x8000_0000_0000_0000' 'c: 0x7FFF_FFFF_FFFF_FFFF' 'd: - 0xFFFF_FFFF_FFFF_FFFF' 'e: 0b1111111111111111111111111111111111111111111111111111111111111111' 'f: 0o1777777777777777777777' 'g: 0x1_0000_0000_0000_0000' 'h: 0o2000000000000000000000' 'i: -0x8000_0000_0000_0000')
    run 'float: beyond a double is a fault, never inf' (L 'a: 1.7976931348623157e308' 'b: 1e999' 'c: -1e999' 'd: 1e-999')
    banner 'the unsigned reading'
    $document, $faultList = [Hocon]::Parse((lines (L 'a: -1' 'b: 0x8000_0000_0000_0000' 'c: 42' 'd: 0' 'e: 9223372036854775807' 'f: 1.5' 'g: true' 'h: "7"')), 'f.hocon')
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

$template = {
    run 'names filled in, from the enclosing object outwards' (L 'root: "/opt/gateway"' 'caps {' '    log:  $"{root}/log"' '    deep: $"{log}/deep"' '}' 'plain: "{root} stays as written"' 'brace: $"{{root}} and }}"' 'esc:   $"\t{root}\n"' 'list:  [$"{root}/a", "{root}"]')
    run 'several lines: laid out first, then filled in' (L 'two: "x\ny"' 'doc: $"""' '    head {two}' '      tail {{ok}}' '    """')
    run 'faults: each at its place' (L 'port: 8080' 'a: $"{a}"' 'b: $"{nowhere}"' 'c: $"port {port}"' 'd: $"lone } brace"' 'e: $"{ root }"' 'f: $"{open"' 'g: $"{}"' 'h: $"{-}"' '$"k": 1' 'later: "L"' 'i: $"{caps}"' 'caps { x: 1 }' 'j: $"{caps}"')
}

$derived = {
    run 'computed from keys above' (L 'vga_base:  0x4000_1000' 'adr_hsync: !"{vga_base} + 0x10"' 'adr_vsync: !"{vga_base} + 0x14"' 'stride:    !"{vga_base} + 4 * (2 + 1)"' 'seconds:   !"5 * 60 * 60"' 'negative:  !"-(1 + 2) * - 0rIII"' 'pattern:   !"0xFFFF_FFFF_FFFF_FFFF + 2"' 'list:      [!"1 + 1", !"{adr_vsync} - {adr_hsync}"]')
    run 'the ends of 64-bit signed: reached, and left' (L 'max:  9223372036854775807' 'a: !"{max}"' 'b: !"{max} + 1"' 'c: !"- {max} - 1"' 'd: !"- {max} - 2"' 'e: !"{max} * 2"' 'f: !"- 0x8000_0000_0000_0000"')
    run 'faults: each at its place' (L 'text: "x"' 'flag: true' 'a: !"10 / 2"' 'b: !"1.5 + 1"' 'c: !"{text} + 1"' 'd: !"{flag} + 1"' 'e: !"{nowhere}"' 'f: !""' 'g: !"1 +"' 'h: !"(1 + 2"' 'i: !"1 2"' 'j: !"0x"' 'k: !"1 + 1' 'l: 1')
}


$ownkeys = {
    run 'named below; no entry of the object' (L 'private {' '    root: "/opt/rig"' '    base: 0x4000_0000' '    log:  $"{root}/log"' '}' 'title: $"{root} probe"' 'hsync: !"{base} + 0x10"' 'caps { deep: $"{log}/deep" }')
    run 'an entry of the object stands before its private key' (L 'private { x: "private" }' 'x: "entry"' 'y: $"{x}"')
    run 'seen from inside the object only; stated above only' (L 'a: $"{later}"' 'private { later: "now" }' 'inner { private { own: "mine" } }' 'b: $"{own}"')
    run 'no braces: a fault; a second block describes further keys' (L 'private: 5' 'private { a: "1" }' 'private { b: "2" }' 'c: $"{a}"' 'd: $"{b}"')
}

$named = {
    run 'in quotes: template, text of several lines, expression' (L '"shop.sh report": "red"' '"base addr": 0x20' 'base: 0x10' 'a: $"{"shop.sh report"} failed"' 'b: !"{"base addr"} + {base}"' 'c: $"""' '    {"shop.sh report"} twice' '    """')
    run 'a key is its text however written; an escape in the name' (L 'root: "/opt"' '"say \"hi\"": "hello"' 'a: $"{"root"}/x"' 'b: $"{"say \"hi\""} there"')
    run 'by path' (L 'caps.log: "/var"' 'caps.deep.n: 3' '"caps.log": "one key"' 'a: $"{caps.log}/x"' 'b: !"{caps.deep.n} * 2"' 'c: $"{"caps.log"}"')
    run 'faults' (L 'k: "v"' 'n: 3' 'a: $"{"nope"}"' 'b: $"{"n"}"' 'c: $"{"k" }"' 'd: $"{""}"' 'e: $"{"a\qb"}"' 'f: $"{k.x}"' 'g: $"{k..x}"' 'h: !"{"k"} + 1"' 'i: $"{"k}"' 'j: !"{"k} + 1"')
}

$binding = {
    run ''':'' binds, a brace binds; ''='' and ''+='' are refused' (L 'a: 1' 'b = 2' 'c { x: 1 }' 'd: { y: 2 }' 'f += 1')
    run ''','' and the line''s end separate, a blank never does' (L 'a: 1, b: 2' 'c: 3  d: 4' 'e { x: 1 } f: 2' 'l: [1, 2' '    3]' 'm: [1 2]' 'n: true # comment' 'o: 1 // comment')
    run 'the retired words, a binder without value' (L 'a: yes' 'b: no' 'c: nil' 'd: none' 'e: nihil' 'f: null' 'g: [null, true, false]' 'h:' 'i: # comment' 'j { k: }')
    run 'a bare key: blanks inside belong to it; ''+'' wants quotes' (L 'a b c: "abc"' 'objective-c: 1' 'c++: 2' '"c++": 3' 'k: $"{a b c}!"')
}

$paths = {
    run 'a dot parts a path; a key in quotes is one key' (L 'caps.timeout_sec: 30' 'caps.log: "/var"' '"delivery.json": 1' 'a.b.c: true')
    run 'further members: by a path, by a second brace, mixed' (L 'caps { deep.x: 1 }' 'caps.deep.y: 2' 'caps { log: "/var" }' 'caps { deep { z: 3 } }')
    run 'a member stands once' (L 'a: 12' 'a: 13' 'b.x: 1' 'b.x: 2' 'b { x: 3 }' 'b: 4')
    run 'what stands above is seen from a later brace of the object' (L 'a { q: "Q" }' 'a { y: $"{q}" }' 'b.r: "R"' 'b.s: $"{r}"')
    run 'private: a second block and a path describe further keys' (L 'private { r: "R" }' 'private { s: "S" }' 'private.t: "T"' 'u: $"{r}{s}{t}"')
    run 'faults: no object there, a name missing, three quotes, empty' (L 'a: 12' 'a.z: 1' 'c..d: 1' '.e: 1' 'f.: 1' '"""k""": 1' '"": 2' 'ok: 3')
}


[HwutRunner]::new(@{
    argv       = @($PSCommandPath) + $args
    title      = 'HOCON parser: subset (A), annotated tree;'
    choice_map = @{
        scalars   = $scalars
        numbers   = $numbers
        quoting   = $quoting
        structure = $structure
        oneline   = $oneline
        comments  = $comments
        refused   = $refused
        triple    = $triple
        unclosed  = $unclosed
        fuzz      = $fuzz
        faults    = $faults
        positions = $positions
        range    = $range
        escapes  = $escapes
        operators= $operators
        template = $template
        derived  = $derived
        'own-keys' = $ownkeys
        named      = $named
        binding    = $binding
        paths      = $paths
    }
}).Run()
