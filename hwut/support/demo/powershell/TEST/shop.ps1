#! /usr/bin/env pwsh
#
# @hwut {
#     title:     "Demo: a shop's stock -- what the directory's hwut.conf arranges"
#     tolerance { stderr_ignored: true }
#     choices {
#         sell   { requirements: ["$p.region.unordered_table", "$p.compare.stderr_ignored", "$p.conf.collision"] }
#         report { requirements: ["$p.conf.output_file", "$p.region.keyed_table_separator", "$p.conf.dependency",
#                              "$p.conf.frame_scripts", "$p.conf.test_scripts", "$p.compare.stderr_ignored"]
#                  output:   ["<stdout>", "stock.csv"] }
#     }
# }
#
<#
______________________________________________________________________________
SUBJECT  the stock of a small shop, kept in two text files in 'TMP/': a
         delivery comes in, three clerks sell at once, and the stock is
         reported.
             stock.txt     'item quantity', one line per item
             journal.txt   'item change source', one line per movement
REQUIREMENT  Every movement of the stock is journalled, so that the stock
             always ADDS UP: opening quantity plus the journal's movements.

THE DIRECTORY ARRANGES WHAT NO SINGLE TEST CAN -- in 'hwut.conf' beside
this file, read it first. hwut, when it enters this directory:

    on_entry        'fixture.ps1 open': a fresh stock and journal
    on_before_test  'fixture.ps1 check before $HWUT_TEST $HWUT_CHOICE',
    on_after_test   'fixture.ps1 check after ...': around every test run,
                    whether the stock adds up, into 'TMP/frame.log' --
                    hwut sets the two variables for the run
    on_exit         'fixture.ps1 close'
    apps            'delivery.json' is a test, though it carries no
                    header: JSON has no comment to carry one. 'admit'
                    takes it out of the files hwut ignores by default
                    ('*.json'); 'execute' says how it is run --
                    'shop.ps1 deliver delivery.json'.
    collision       'delivery.json' and 'shop.ps1 sell' both read the
                    stock, change it and write it back. Run at the same
                    time, one would overwrite what the other wrote. The
                    clerks' mutex holds within one process and does not
                    help here: NOTHING BUT 'collision' keeps the two
                    apart. hwut never runs them at once.
    dependency      'shop.ps1 report' runs after both, whatever their
                    verdict: it reports what they left.

STDERR  Every movement of the stock is logged on stderr, as a server would.

A word on stderr fails a run ('unexpected stderr') unless the header says
'stderr_ignored: true': the words there are on purpose, and no error.

CHOICES

sell     three clerks sell at once, each in a runspace of its own; a mutex
         lets one at a time at the stock. The sales are printed as '##!
         table unordered sep={;}': rows of 'item;qty', in any order -- and
         no column is a key, 'apple;1' stands four times.

report   the stock, as '##! table key=0 sep={;}', and the same rows
         written to 'stock.csv': 'output' names the file, hwut reads it
         after the run and compares it with its own GOOD. Then the frame
         log of the shop's tests: what 'on_before_test' and 'on_after_test'
         found around the delivery and the sale ('##! potpourri': which
         ran first is free), and before this report.

deliver  (no choice -- 'execute' of 'delivery.json' calls it) books a
         delivery note: every line on the stock and into the journal.
______________________________________________________________________________
#>
. "$PSScriptRoot/hwut_support.ps1"

$HERE         = $PSScriptRoot
$STOCK_PATH   = Join-Path $HERE 'TMP/stock.txt'
$JOURNAL_PATH = Join-Path $HERE 'TMP/journal.txt'
$LOG_PATH     = Join-Path $HERE 'TMP/frame.log'

#  What each clerk sells, one item per sale.
$CLERK_DB = [ordered]@{ anna  = @('apple', 'apple', 'pear')
                        ben   = @('apple', 'plum')
                        chloe = @('apple') }

<#
RETURN: ordered dictionary, the quantity of every item in stock. Exits 1
        where there is no stock: 'on_entry' writes it.
#>
function stock_read([string]$path) {
    if (-not (Test-Path -LiteralPath $path)) {
        [Console]::Error.WriteLine("shop.ps1: no $path -- 'on_entry' writes it; by hand: 'hwut.execute fixture open'")
        exit 1
    }
    $stock = [ordered]@{}
    foreach ($line in [System.IO.File]::ReadAllLines($path)) { $item, $qty = $line.Split(' '); $stock[$item] = [int]$qty }
    return $stock
}

<#
RETURN: nothing. The stock of 'item' is changed by 'delta', the movement
        journalled as from 'source' and logged on stderr. Throws where the
        shop has no such item; nothing is changed then.

READ, CHANGE, WRITE BACK: who calls it sees to it that nobody else does so
meanwhile -- the clerks by their mutex, two test runs by 'collision'. The two
paths are parameters: a runspace knows no variable of this script.
#>
function stock_moved([string]$stock_path, [string]$journal_path, [string]$item, [int]$delta, [string]$source) {
    $stock = stock_read $stock_path
    if (-not $stock.Contains($item)) { throw "the shop has no '$item'" }
    $stock[$item] += $delta
    [System.IO.File]::WriteAllText($stock_path, -join $(foreach ($name in $stock.Keys) { "$name $($stock[$name])`n" }))
    $movement = '{0} {1:+0;-0} {2}' -f $item, $delta, $source
    [System.IO.File]::AppendAllText($journal_path, "$movement`n")
    [Console]::Error.WriteLine("moved: $movement")
}

<# RETURN: nothing. Books the delivery note in 'path' and prints it. #>
function deliver([string]$path) {
    $note = Get-Content -Raw -LiteralPath $path | ConvertFrom-Json
    foreach ($line in $note.lines) { stock_moved $STOCK_PATH $JOURNAL_PATH $line.item $line.qty $note.note }
    Out-Py ('delivery note {0} from {1}:' -f $note.note, $note.supplier)
    foreach ($line in $note.lines) { Out-Py ('    {0,-6} +{1}' -f $line.item, $line.qty) }
}

<# RETURN: nothing. Three clerks sell at once; prints every sale. #>
function sell {
    [void](stock_read $STOCK_PATH)       # exits here where there is no shop
    $sale_list = [System.Collections.Generic.List[string]]::new()
    $mutex     = [System.Threading.Mutex]::new()
    #  A runspace knows no function of this script: the two go along as text.
    $text_of   = @{ stock_read = ${function:stock_read}.ToString(); stock_moved = ${function:stock_moved}.ToString() }
    $CLERK_DB.GetEnumerator() | ForEach-Object -ThrottleLimit 3 -Parallel {
        foreach ($name in ($using:text_of).Keys) { Set-Item "function:$name" ($using:text_of)[$name] }
        $ErrorActionPreference = 'Stop'
        foreach ($item in $_.Value) {
            [void]($using:mutex).WaitOne()
            try {
                stock_moved $using:STOCK_PATH $using:JOURNAL_PATH $item -1 $_.Key
                ($using:sale_list).Add("$item;1")
            } finally {
                ($using:mutex).ReleaseMutex()
            }
        }
    }
    Out-Py 'sales, item;qty -- in the order the clerks booked them:'
    Out-Py '##! table unordered sep={;}'
    foreach ($row in $sale_list) { Out-Py $row }
    Out-Py '####'
}

<# RETURN: nothing. Prints the stock and the frame log; writes 'stock.csv'. #>
function report {
    $stock = stock_read $STOCK_PATH
    $csv = [System.Text.StringBuilder]::new("item;qty`n")
    foreach ($item in ($stock.Keys | Sort-Object -Culture '')) { [void]$csv.Append("$item;$($stock[$item])`n") }
    [System.IO.File]::WriteAllText((Join-Path $HERE 'stock.csv'), $csv.ToString())
    Out-Py 'stock, item;qty (also written to stock.csv):'
    Out-Py '##! table key=0 sep={;}'
    foreach ($row in ($stock.GetEnumerator() | Sort-Object -Culture '' Value, Key)) { Out-Py "$($row.Key);$($row.Value)" }
    Out-Py '####'
    $line_list = @(foreach ($line in [System.IO.File]::ReadAllLines($LOG_PATH)) { $line.TrimEnd() })
    Out-Py 'the frame, around the delivery and the sale:'
    Out-Py '##! potpourri'
    foreach ($line in $line_list) { if (-not $line.Contains('shop.ps1 report')) { Out-Py $line } }
    Out-Py '####'
    foreach ($line in $line_list) { if ($line.Contains('shop.ps1 report')) { Out-Py $line } }
}

$command = if ($args.Count -gt 0) { [string]$args[0] } else { '' }
switch -CaseSensitive ($command) {
    'deliver' { deliver $args[1] }
    'sell'    { sell }
    'report'  { report }
    default   { Out-Py 'choices: sell, report'; exit 1 }
}
Out-Py '<hwut-end>'
