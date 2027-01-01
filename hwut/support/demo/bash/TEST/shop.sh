#! /usr/bin/env bash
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
#______________________________________________________________________________
# SUBJECT  the stock of a small shop, kept in two text files in 'TMP/': a
#          delivery comes in, three clerks sell at once, and the stock is
#          reported.
#              stock.txt     'item quantity', one line per item
#              journal.txt   'item change source', one line per movement
# REQUIREMENT  Every movement of the stock is journalled, so that the stock
#              always ADDS UP: opening quantity plus the journal's movements.
#
# 'shop.py' of the Python demonstration, in bash. THE DIRECTORY ARRANGES WHAT
# NO SINGLE TEST CAN -- in 'hwut.conf' beside this file, read it first:
# 'on_entry'/'on_exit' ('fixture.sh open'/'close'), 'on_before_test'/
# 'on_after_test' ('fixture.sh check ...', into 'TMP/frame.log'), 'apps'
# ('delivery.json' is a test without a header: 'shop.sh deliver
# delivery.json'), 'collision' (the delivery and the sale never run at once),
# 'dependency' ('shop.sh report' runs after both).
#
# NOTHING BUT 'collision' keeps the delivery and the sale apart: both read the
# stock, change it and write it back, and run at the same time one would
# overwrite what the other wrote. The clerks' mutex is a directory of one run
# and does not help there.
#
# STDERR  every movement of the stock is logged on stderr, as a server would;
# the header says 'stderr_ignored: true'.
#
# CHOICES
#
# sell     three clerks sell at once, each in a background subshell. The
#          mutex is 'mkdir': of all who try at once, one makes the directory.
#          The sales are printed as '##! table unordered sep={;}'.
# report   the stock, as '##! table key=0 sep={;}', and the same rows written
#          to 'stock.csv' ('output' names it; its GOOD is its own); then the
#          frame log of the shop's tests.
# deliver  (no choice -- 'execute' of 'delivery.json' calls it) books a
#          delivery note: every line on the stock and into the journal.
#______________________________________________________________________________
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
STOCK_PATH=$HERE/TMP/stock.txt
JOURNAL_PATH=$HERE/TMP/journal.txt
LOG_PATH=$HERE/TMP/frame.log

#  What each clerk sells, one item per sale.
CLERK_NAMES=(anna ben chloe)
declare -A CLERK_MAP=([anna]="apple apple pear" [ben]="apple plum" [chloe]="apple")

shop_stands() {
    #  RETURN: 0, there is a stock;
    #          exits 1 where there is none: 'on_entry' writes it.
    [[ -f $STOCK_PATH ]] && return 0
    echo "shop.sh: no $STOCK_PATH -- 'on_entry' writes it; by hand: 'hwut.execute fixture open'" >&2
    exit 1
}

move() {
    #  RETURN: 0, the stock of item '$1' is changed by '$2' ('+6', '-1'), the
    #             movement journalled as from '$3' and logged on stderr;
    #          1, the shop has no such item, and nothing is changed.
    #
    #  READ, CHANGE, WRITE BACK: who calls it sees to it that nobody else does
    #  so meanwhile -- the clerks by their mutex, two test runs by 'collision'.
    local item qty text= found_f=
    while read -r item qty; do
        [[ $item == "$1" ]] && { qty=$(( qty + $2 )); found_f=1; }
        text+="$item $qty"$'\n'
    done < "$STOCK_PATH"
    [[ $found_f ]] || { echo "shop.sh: the shop has no '$1'" >&2; return 1; }
    printf '%s' "$text" > "$STOCK_PATH"
    echo "$1 $2 $3" >> "$JOURNAL_PATH"
    echo "moved: $1 $2 $3" >&2
}

deliver() {
    #  RETURN: 0; the delivery note in file '$1' is booked and printed.
    #  JSON IS READ BY PATTERN: bash has no JSON parser, and the note has
    #  one shape -- 'note', 'supplier', 'lines' of '{ "item", "qty" }'.
    local text note supplier rest
    local -a item_list=() qty_list=()
    text=$(< "$1")
    [[ $text =~ \"note\":[[:space:]]*\"([^\"]*)\" ]]     && note=${BASH_REMATCH[1]}
    [[ $text =~ \"supplier\":[[:space:]]*\"([^\"]*)\" ]] && supplier=${BASH_REMATCH[1]}
    rest=$text
    while [[ $rest =~ \"item\":[[:space:]]*\"([^\"]*)\"[[:space:]]*,[[:space:]]*\"qty\":[[:space:]]*([0-9]+) ]]; do
        item_list+=("${BASH_REMATCH[1]}") qty_list+=("${BASH_REMATCH[2]}")
        rest=${rest#*"${BASH_REMATCH[0]}"}
    done
    shop_stands
    local i
    for (( i = 0; i < ${#item_list[@]}; ++i )); do
        move "${item_list[i]}" "+${qty_list[i]}" "$note" || exit 1
    done
    echo "delivery note $note from $supplier:"
    for (( i = 0; i < ${#item_list[@]}; ++i )); do
        printf '    %-6s +%d\n' "${item_list[i]}" "${qty_list[i]}"
    done
}

sell() {
    #  RETURN: 0; three clerks sold at once, every sale printed; exits 1
    #          where a sale failed.
    local scratch name item
    shop_stands
    scratch=$(mktemp -d "${TMPDIR:-/tmp}/tmp.XXXXXXXXXX")
    : > "$scratch/sales"
    for name in "${CLERK_NAMES[@]}"; do
        (   for item in ${CLERK_MAP[$name]}; do
                until mkdir "$scratch/mutex" 2> /dev/null; do sleep 0.01; done
                if move "$item" -1 "$name"; then echo "$item;1" >> "$scratch/sales"
                else : > "$scratch/failed"
                fi
                rmdir "$scratch/mutex"
            done ) &
    done
    wait
    if [[ -e $scratch/failed ]]; then rm -rf "$scratch"; exit 1; fi
    echo "sales, item;qty -- in the order the clerks booked them:"
    echo "##! table unordered sep={;}"
    cat "$scratch/sales"
    echo "####"
    rm -rf "$scratch"
}

report() {
    #  RETURN: 0; the stock and the frame log printed, 'stock.csv' written.
    local -a row_list line_list
    local line
    shop_stands
    mapfile -t row_list < <(LC_ALL=C sort -k2,2n -k1,1 "$STOCK_PATH")
    { echo "item;qty"; LC_ALL=C sort -k1,1 "$STOCK_PATH" | tr ' ' ';'; } > "$HERE/stock.csv"
    echo "stock, item;qty (also written to stock.csv):"
    echo "##! table key=0 sep={;}"
    for line in "${row_list[@]}"; do echo "${line/ /;}"; done
    echo "####"
    mapfile -t line_list < "$LOG_PATH"
    echo "the frame, around the delivery and the sale:"
    echo "##! potpourri"
    for line in "${line_list[@]}"; do [[ $line == *"shop.sh report"* ]] || echo "${line%"${line##*[! ]}"}"; done
    echo "####"
    for line in "${line_list[@]}"; do [[ $line == *"shop.sh report"* ]] && echo "${line%"${line##*[! ]}"}"; done
}

case ${1-} in
    deliver) deliver "$2" ;;
    sell)    sell ;;
    report)  report ;;
    *)       echo "choices: sell, report"; exit 1 ;;
esac
echo "<hwut-end>"
