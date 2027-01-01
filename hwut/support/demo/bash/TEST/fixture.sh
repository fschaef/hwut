#! /usr/bin/env bash
#______________________________________________________________________________
# THE SHOP'S FIXTURE -- no test, a helper the directory's 'hwut.conf' calls.
# 'fixture.py' of the Python demonstration, in bash.
#
#     fixture.sh open            a fresh 'TMP/stock.txt', stocked as below,
#                                an empty 'TMP/journal.txt' and an empty
#                                'TMP/frame.log' ('on_entry', and
#                                'hwut.execute fixture open')
#     fixture.sh close           the three removed ('on_exit')
#     fixture.sh check <when> <app> [<choice>]
#                                'when' is 'before' or 'after': whether the
#                                stock adds up around the test run '<app>
#                                <choice>', appended to 'TMP/frame.log'
#                                ('on_before_test', 'on_after_test')
#
# The stock ADDS UP where every item's quantity is its opening quantity plus
# every movement of the journal. 'check' needs no lock: hwut runs it inside
# the test run it stands around, and 'collision' keeps the shop's two writers
# apart.
#______________________________________________________________________________
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
STOCK_PATH=$HERE/TMP/stock.txt        # 'item quantity'
JOURNAL_PATH=$HERE/TMP/journal.txt    # 'item change source'
LOG_PATH=$HERE/TMP/frame.log
OPENING_TEXT=$'apple 10\npear 5\nplum 5'
SHOP_TEST_LIST=(delivery.json shop.sh)

open_shop() {
    #  RETURN: 0; the opening stock, an empty journal and an empty log stand.
    mkdir -p "$HERE/TMP"
    echo "$OPENING_TEXT" > "$STOCK_PATH"
    : > "$JOURNAL_PATH"
    : > "$LOG_PATH"
}

close_shop() {
    #  RETURN: 0; stock, journal and log are removed.
    rm -f "$STOCK_PATH" "$JOURNAL_PATH" "$LOG_PATH"
}

adds_up() {
    #  RETURN: 0, if every item's stock is its opening quantity plus its
    #             journal's movements;
    #          1, else.
    local item qty delta source
    local -A expected=() got=()
    while read -r item qty; do expected[$item]=$qty; done <<< "$OPENING_TEXT"
    while read -r item delta source; do (( expected[$item] += delta )); done < "$JOURNAL_PATH"
    while read -r item qty; do got[$item]=$qty; done < "$STOCK_PATH"
    for item in "${!expected[@]}"; do
        [[ ${got[$item]-} == "${expected[$item]}" ]] || return 1
    done
    return 0
}

check() {
    #  RETURN: 0; one line appended to the log for a run of a shop test
    #          '$2' (choice '$3') at '$1' -- nothing for any other test.
    local test=${2-} run verdict
    [[ " ${SHOP_TEST_LIST[*]} " == *" $test "* ]] || return 0
    run="$test ${3-}"; run=${run% }
    if adds_up; then verdict="stock adds up"; else verdict="STOCK BROKEN"; fi
    printf '%-6s %-15s %s\n' "$1" "$run" "$verdict" >> "$LOG_PATH"
}

case ${1-} in
    open)  open_shop ;;
    close) close_shop ;;
    check) check "${@:2:3}" ;;
    *)     echo "usage: fixture.sh open | close | check before|after <app> <choice>" >&2
           exit 2 ;;
esac
