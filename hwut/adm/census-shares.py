#! /usr/bin/env python3
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
"""
______________________________________________________________________________

PURPOSE: THE CENSUS IN SHARES, UNTIL hwut SPREADS IT ITSELF (intend/63 S-5b).

         Writes wishlists 'adm/census/share-<k>.wish' that together name every
         directory of 'HWUT_ROOT/directories.txt' once. Each is run by

             bin/hwut.run --wishlist adm/census/share-<k>.wish

         started in the tree's root 'hwut/'.

         '.github/workflows/census.yml' runs every one of them, one job
         each. 'share-00' may be given more or less by '--local-weight'.

USAGE:   adm/census-shares.py <n> [--local-weight=<f>]

             <n>                  the shares for the jobs elsewhere; one more,
                                  'share-00', is written for this machine
             --local-weight=<f>   'share-00' gets <f> times the work of one
                                  of the others (default 1)

HOW:     a directory weighs what its cases last took on THIS machine
         ('TMP/hwut-traces.csv', the newest duration of each case); one
         without a trace weighs the mean of the others. The heaviest
         directory goes to the share that is lightest for its weight, and so
         on down. Every case weighs PER_CASE_S more than its trace says:
         what it costs beside its own run. A directory that alone is
         heavier than a share is CUT into shares of its own, by its pages
         and, where one page alone is heavier than a piece, by that page's
         cases: a wishlist's directory line and its page lines narrow each
         other, so such a piece stands alone.

         WHERE THE RUNNER IS SLOWER THAN THIS MACHINE for one directory,
         'adm/census/runner-factor.txt' says by how much: a line
         '<directory> <factor>', the measurement behind it in a comment.
         That directory weighs <factor> times its trace. Without the file,
         or for a directory it does not name, the factor is 1.

         The traces are this machine's, so the wishlists are written here
         and committed. Run it again where the roster or the times moved.
______________________________________________________________________________
"""
import csv
import os
import sys

HERE       = os.path.dirname(os.path.abspath(__file__))
ROOT       = os.path.dirname(HERE)
ROSTER     = os.path.join(ROOT, "HWUT_ROOT", "directories.txt")
SHARE_DIR  = os.path.join(HERE, "census")
TRACE_NAME = "hwut-traces.csv"
FACTOR_FILE = os.path.join(SHARE_DIR, "runner-factor.txt")
PER_CASE_S = 0.25


def runner_factor_db():
    """
    RETURN: dict[str, float], directory -> how many times its trace it
            weighs on the runner, as 'adm/census/runner-factor.txt' states
            it ('<directory> <factor>' a line; '#' begins a comment).
            Empty, where the file does not stand.

    Raises SystemExit where a line of the file does not read.
    """
    if not os.path.isfile(FACTOR_FILE): return {}
    result = {}
    with open(FACTOR_FILE, encoding="utf-8") as fh:
        for n, line in enumerate(fh, start=1):
            word_list = line.partition("#")[0].split()
            if not word_list: continue
            try:
                directory, factor = word_list
                result[directory.rstrip("/")] = float(factor)
            except ValueError:
                raise SystemExit("%s:%i: expected '<directory> <factor>'"
                                 % (FACTOR_FILE, n))
    return result


def roster_list():
    """
    RETURN: list[str], the TEST directories of the tree relative to its
            root, as 'HWUT_ROOT/directories.txt' names them, without './'.
    """
    with open(ROSTER, encoding="utf-8") as fh:
        return [line.strip()[2:] if line.startswith("./") else line.strip()
                for line in fh if line.strip() and not line.startswith("#")]


def page_seconds_db(directory, factor=1.0):
    """
    RETURN: dict[str, dict[str, float]], for each test page of 'directory'
            its cases and the seconds each last took on this machine: the
            newest duration of each (test, choice, operation) of its
            'TMP/hwut-traces.csv', summed per case, times 'factor'. The
            case of a page without choices is named '';
            None, where the directory has no trace.
    """
    path = os.path.join(ROOT, directory, "TMP", TRACE_NAME)
    if not os.path.isfile(path): return None
    newest_db, test = {}, ""
    with open(path, encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh, delimiter=";"):
            #  A ROW WITHOUT A TEST IS OF THE TEST ABOVE IT.
            test = row.get("test") or test
            try:               ms = float(row.get("duration_ms") or 0)
            except ValueError: continue
            key = (test, row.get("choice"), row.get("operation"))
            day = row.get("day") or ""
            if key not in newest_db or day >= newest_db[key][0]:
                newest_db[key] = (day, ms)
    #  WHAT A CASE COSTS BESIDE ITS OWN RUN, on a runner: measured
    #  2026-12-26, a share of 1287 light cases weighed 130 s and ran 342 s.
    result = {}
    for (page, choice, _), (_, ms) in newest_db.items():
        case_db = result.setdefault(page, {})
        case_db[choice or ""] = case_db.get(choice or "", 0.0) \
                                + (ms / 1000.0 + PER_CASE_S) * factor
    return result


def unit_db_of(page_db, piece_aim):
    """
    RETURN: dict[str, float], wishlist line -> seconds, of what one
            directory is cut by: a page by its name; a page that alone is
            heavier than 'piece_aim' and has more than one case, by its
            cases, each '<page> <choice>'.
    """
    result = {}
    for page, case_db in page_db.items():
        weight = sum(case_db.values())
        if weight > piece_aim and len(case_db) > 1 and "" not in case_db:
            for choice, seconds in case_db.items():
                result["%s %s" % (page, choice)] = seconds
        else:
            result[page] = weight
    return result


def pieces_of(directory, unit_db, piece_n):
    """
    RETURN: list[(float, list[str])], 'piece_n' pieces of ONE directory:
            the weight of each and its wishlist lines. Every piece names
            the directory and, but the last, its units ('unit_db_of': a
            page, or one case of a heavy page) by name; the LAST names the
            units of the others with '!' -- so a page or a case that has no
            trace yet is in it, and nothing of the directory is in none.

    A directory line and page lines in one wishlist narrow each other:
    such a piece stands in a wishlist ALONE.
    """
    bin_list = [[0.0, []] for _ in range(piece_n)]
    for page in sorted(unit_db, key=lambda p: (-unit_db[p], p)):
        lightest = min(bin_list, key=lambda each: each[0])
        lightest[0] += unit_db[page]
        lightest[1].append(page)
    result, named = [], []
    for weight, page_list in bin_list[:-1]:
        result.append((weight, ["%s/" % directory] + sorted(page_list)))
        named += page_list
    result.append((bin_list[-1][0], ["%s/" % directory]
                   + ["!%s" % page for page in sorted(named)]))
    return result


def weight_of(page_db):
    """RETURN: float, the seconds of every case of every page of 'page_db'."""
    return sum(sum(case_db.values()) for case_db in page_db.values())


def shares_of(page_db_db, mean, share_n, local_weight):
    """
    RETURN: list[(float, list[str])], 'share_n' + 1 shares, each its weight
            and its wishlist lines; the first is this machine's and weighs
            'local_weight' times an other one. Every directory of
            'page_db_db' (directory -> its pages' cases' seconds, None
            without a trace: weighed 'mean') stands in one share -- or,
            where it alone is heavier than a share, cut by pages and by
            the cases of a heavy page into shares of its own.
    """
    weight_db = {d: (mean if db is None else weight_of(db))
                 for d, db in page_db_db.items()}
    aim       = sum(weight_db.values()) / (share_n + local_weight)
    alone_list, whole_db = [], {}
    for directory, weight in weight_db.items():
        page_db = page_db_db[directory]
        piece_n = int(weight / aim + 0.5) if aim > 0 else 1
        unit_db = {} if page_db is None or piece_n < 2 \
                  else unit_db_of(page_db, weight / piece_n)
        if len(unit_db) < max(piece_n, 2):
            whole_db[directory] = weight
        else:
            alone_list += pieces_of(directory, unit_db, piece_n)
    #  THIS MACHINE'S SHARE AND AT LEAST ONE OTHER TAKE WHOLE DIRECTORIES.
    alone_list = sorted(alone_list, key=lambda each: -each[0])
    if len(alone_list) > share_n - 1:
        raise SystemExit("too few shares for the pieces of the heavy "
                         "directories: ask for more than %i" % share_n)
    capacity = [local_weight] + [1.0] * (share_n - len(alone_list))
    result   = [[0.0, []] for _ in capacity]
    for directory in sorted(whole_db, key=lambda d: (-whole_db[d], d)):
        k = min(range(len(capacity)),
                key=lambda i: ((result[i][0] + whole_db[directory])
                               / capacity[i]) if capacity[i] > 0
                              else float("inf"))
        result[k][0] += whole_db[directory]
        result[k][1].append("%s/" % directory)
    return [(weight, sorted(line_list)) for weight, line_list in result] \
           + alone_list


def main(argv):
    """RETURN: int, 0 where the wishlists were written; 2 where the command
    line does not read."""
    local_weight, word_list = 1.0, []
    for word in argv:
        if word.startswith("--local-weight="):
            local_weight = float(word.partition("=")[2])
        else:
            word_list.append(word)
    if len(word_list) != 1 or not word_list[0].isdigit() \
       or int(word_list[0]) < 1:
        sys.stderr.write("usage: adm/census-shares.py <n> "
                         "[--local-weight=<f>]\n")
        return 2
    share_n   = int(word_list[0])
    directory_list = roster_list()
    factor_db  = runner_factor_db()
    for directory in sorted(set(factor_db) - set(directory_list)):
        sys.stderr.write("NOTE: '%s' names '%s', which the roster does not "
                         "hold\n" % (os.path.relpath(FACTOR_FILE, ROOT),
                                     directory))
    page_db_db = {d: page_seconds_db(d, factor_db.get(d, 1.0))
                  for d in directory_list}
    traced     = [weight_of(db) for db in page_db_db.values()
                  if db is not None]
    mean       = (sum(traced) / len(traced)) if traced else 1.0

    os.makedirs(SHARE_DIR, exist_ok=True)
    for name in os.listdir(SHARE_DIR):
        if name.startswith("share-") and name.endswith(".wish"):
            os.remove(os.path.join(SHARE_DIR, name))
    share_list = shares_of(page_db_db, mean, share_n, local_weight)
    for k, (weight, line_list) in enumerate(share_list):
        path = os.path.join(SHARE_DIR, "share-%02i.wish" % k)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("#  Written by 'adm/census-shares.py %i'; share %i of "
                     "%i. Not edited by hand.\n"
                     "#  A directory line is as '--dir' takes it: from the "
                     "tree's root, where the run starts.\n"
                     "#  Weighs %.1f s by the traces of the machine that "
                     "wrote it.\n"
                     % (share_n, k, len(share_list), weight))
            for line in line_list: fh.write(line + "\n")
        directory_n = sum(1 for line in line_list if line.endswith("/"))
        page_n      = len(line_list) - directory_n
        print("share-%02i  %7.1f s  %2i director%s%s%s"
              % (k, weight, directory_n, "y" if directory_n == 1 else "ies",
                 (", cut by %i page lines" % page_n) if page_n else "",
                 "   (this machine)" if k == 0 else ""))
    print("%i directories, %i without a trace (weighed %.1f s each)"
          % (len(directory_list), len(directory_list) - len(traced), mean))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
