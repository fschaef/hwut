#! /usr/bin/env pwsh
<#
______________________________________________________________________________
THE SHOP'S FIXTURE -- no test, a helper the directory's 'hwut.conf' calls.

    fixture.ps1 open           a fresh 'TMP/stock.txt', stocked as below,
                               an empty 'TMP/journal.txt' and an empty
                               'TMP/frame.log' ('on_entry', and
                               'hwut.execute fixture open')
    fixture.ps1 close          the three removed ('on_exit')
    fixture.ps1 check <when> <app> [<choice>]
                               'when' is 'before' or 'after': whether the
                               stock adds up around the test run '<app>
                               <choice>', appended to 'TMP/frame.log'
                               ('on_before_test', 'on_after_test')

'hwut.conf' passes '<app>' and '<choice>' as '$HWUT_TEST $HWUT_CHOICE',
which hwut sets for the run the check stands around; a test without
choices has none. 'check' concerns the shop's tests alone. The stock ADDS UP where every item's quantity is its opening quantity plus
every movement of the journal. 'check' needs no lock:
hwut runs it inside the test run it stands around, and 'collision'
keeps the shop's two writers apart.
______________________________________________________________________________
#>
$ErrorActionPreference = 'Stop'
$HERE         = $PSScriptRoot
$STOCK_PATH   = Join-Path $HERE 'TMP/stock.txt'      # 'item quantity'
$JOURNAL_PATH = Join-Path $HERE 'TMP/journal.txt'    # 'item change source'
$LOG_PATH     = Join-Path $HERE 'TMP/frame.log'
$OPENING_DB = [ordered]@{ apple = 10; pear = 5; plum = 5 }
$SHOP_TEST_SET = @('delivery.json', 'shop.ps1')

<# RETURN: nothing. Writes the opening stock, an empty journal and an empty log. #>
function open_shop {
    [void](New-Item -ItemType Directory -Force -Path (Split-Path $STOCK_PATH))
    $line_list = foreach ($item in $OPENING_DB.Keys) { "$item $($OPENING_DB[$item])`n" }
    [System.IO.File]::WriteAllText($STOCK_PATH, -join $line_list)
    [System.IO.File]::WriteAllText($JOURNAL_PATH, '')
    [System.IO.File]::WriteAllText($LOG_PATH, '')
}

<# RETURN: nothing. Removes stock, journal and log. #>
function close_shop {
    foreach ($path in $STOCK_PATH, $JOURNAL_PATH, $LOG_PATH) { if (Test-Path $path) { Remove-Item $path } }
}

<#
RETURN: hashtable, per item the sum of the second words of its lines in the
        file 'path'.
#>
function summed([string]$path) {
    $sum = @{}
    foreach ($line in [System.IO.File]::ReadAllLines($path)) { $word = $line.Split(' '); $sum[$word[0]] += [int]$word[1] }
    return $sum
}

<#
RETURN: $true, if every item's stock is its opening quantity plus its
               journal's movements;
        $false, else.
#>
function adds_up {
    $stock, $journal = (summed $STOCK_PATH), (summed $JOURNAL_PATH)
    foreach ($item in $OPENING_DB.Keys) { if ($stock[$item] -ne $OPENING_DB[$item] + $journal[$item]) { return $false } }
    return $true
}

<# RETURN: nothing. Appends one line to the log for a shop test run. #>
function check([string]$when, [string]$test, [string]$choice = '') {
    if ($SHOP_TEST_SET -cnotcontains $test) { return }
    $run  = "$test $choice".Trim()
    $said = if (adds_up) { 'stock adds up' } else { 'STOCK BROKEN' }
    [System.IO.File]::AppendAllText($LOG_PATH, ('{0,-6} {1,-15} {2}' -f $when, $run, $said) + "`n")
}

$command = if ($args.Count -gt 0) { [string]$args[0] } else { '' }
switch -CaseSensitive ($command) {
    'open'  { open_shop }
    'close' { close_shop }
    'check' { $rest = @($args | Select-Object -Skip 1); check @rest }
    default {
        [Console]::Error.WriteLine('usage: fixture.ps1 open | close | check before|after <app> <choice>')
        exit 2
    }
}
