#! /usr/bin/env python3
"""
______________________________________________________________________________
THE SHOP'S FIXTURE -- no test, a helper the directory's 'hwut.conf' calls.

    fixture.py open            a fresh 'TMP/stock.txt', stocked as below,
                               an empty 'TMP/journal.txt' and an empty
                               'TMP/frame.log' ('on_entry', and
                               'hwut.execute fixture open')
    fixture.py close           the three removed ('on_exit')
    fixture.py check <when> <app> [<choice>]
                               'when' is 'before' or 'after': whether the
                               stock adds up around the test run '<app>
                               <choice>', appended to 'TMP/frame.log'
                               ('on_before_test', 'on_after_test')

'hwut.conf' passes '<app>' and '<choice>' as '$HWUT_TEST $HWUT_CHOICE',
which hwut sets for the run the check stands around; a test without
choices has none. 'check' concerns the shop's tests alone. The stock
ADDS UP where every item's quantity is its opening quantity plus every
movement of the journal. 'check' needs no lock: hwut runs it inside the
test run it stands around, and 'collision' keeps the shop's two writers
apart.
______________________________________________________________________________
"""
import os
import sys

TMP          = os.path.join(os.path.dirname(os.path.abspath(__file__)), "TMP")
STOCK_PATH   = os.path.join(TMP, "stock.txt")      # 'item quantity'
JOURNAL_PATH = os.path.join(TMP, "journal.txt")    # 'item change source'
LOG_PATH     = os.path.join(TMP, "frame.log")
OPENING_DB = {"apple": 10, "pear": 5, "plum": 5}
SHOP_TEST_SET = ("delivery.json", "shop.py")


def open_shop():
    """RETURN: None. Writes the opening stock, an empty journal and an empty
    log."""
    os.makedirs(TMP, exist_ok=True)
    with open(STOCK_PATH, "w") as fh:
        for item, qty in OPENING_DB.items():
            fh.write("%s %d\n" % (item, qty))
    for path in (JOURNAL_PATH, LOG_PATH):
        open(path, "w").close()


def close_shop():
    """RETURN: None. Removes stock, journal and log."""
    for path in (STOCK_PATH, JOURNAL_PATH, LOG_PATH):
        if os.path.exists(path): os.remove(path)


def adds_up():
    """
    RETURN: True, if every item's stock is its opening quantity plus its
                  journal's movements;
            False, else.
    """
    with open(STOCK_PATH) as fh:
        got = {item: int(qty) for item, qty in map(str.split, fh)}
    expected = dict(OPENING_DB)
    with open(JOURNAL_PATH) as fh:
        for item, delta, _ in map(str.split, fh):
            expected[item] += int(delta)
    return got == expected


def check(when, test, choice=""):
    """RETURN: None. Appends one line to the log for a shop test run."""
    if test not in SHOP_TEST_SET: return
    run = ("%s %s" % (test, choice)).strip()
    with open(LOG_PATH, "a") as fh:
        fh.write("%-6s %-15s %s\n" % (when, run, "stock adds up" if adds_up() else "STOCK BROKEN"))


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if   command == "open":  open_shop()
    elif command == "close": close_shop()
    elif command == "check": check(*sys.argv[2:5])
    else:
        print("usage: fixture.py open | close | check before|after <app> <choice>",
              file=sys.stderr)
        sys.exit(2)
