#! /usr/bin/env python3
#
# @hwut {
#     title      = "CSP Backtracking MRV: Friends Pairing Stress Test"
#     features   = ["engine.compare.potpourri.solver.consistent_pairing"]
#     #  TWO OF THE FOUR ARE STRESS TESTS AND SAY SO (C-6). Measured
#     #  UNCONSTRAINED they need 1069 MB, so the 512 MB default kills
#     #  them; the cap is raised where it is needed and NOWHERE ELSE
#     #  (O-20: caps travel by inheritance, a choice's word standing
#     #  over the application's). 'backtracking' and 'lane-trap' keep
#     #  the default, so a regression that makes THEM grow is caught.
#     #
#     #  READ THE KILL MESSAGE WITH CARE: its 'peak' is where the
#     #  process STOOD WHEN KILLED, not what it needs -- at cap 512 it
#     #  reports 518, at cap 1024 it reports 1048. Only an
#     #  unconstrained run tells you the requirement.
#     choices {
#         backtracking { }
#         lane-trap    { }
#         massive-pipe { caps { platform { local { memory_mb = 2048 } } } }
#         soduko       { caps { platform { local { memory_mb = 2048 } } } }
#     }
# }
#
import sys
import os
import time

# Standard VUT path injection
this_directory = os.path.join(os.path.dirname(sys.argv[0]), "../../../../../../../")
sys.path.insert(0, this_directory)
from hwut.engine.compare.contract.frozen_analogy_db import FrozenAnalogyDb      # noqa E402
import scenario_generator_adb as gen                                           # noqa E402

# Import your algorithm module
from hwut.engine.compare.region.potpourri.solver.csp_backtracking_mrv import do # noqa E402

if "--hwut-info" in sys.argv:
    print("CSP Backtracking MRV: Friends Pairing Stress Test;")
    print("CHOICES: soduko, backtracking, massive-pipe, lane-trap;")
    sys.exit()

def test(name, potential_db):
    print(f"--- CSP Scenario: {name} ---")
    # Initial state: Empty analogy DB, empty pair DB
    global_adb = FrozenAnalogyDb()
    global_pdb = {}
    required_n = len(potential_db)

    start = time.time()
    res = do(potential_db, global_adb, global_pdb, required_n)
    end = time.time()

    print(f"  Success:  {not res.aborted_f}")
    print(f"  Matching: {len(res.pair_db)}/{required_n}")
    print(f"##Time:     {end - start} [sec]")

    # In HWUT, we print results for the golden master
    if not res.aborted_f:
        c = 0
        for s_i in sorted(res.pair_db.keys()):
            print(f"    [{s_i}] -> {res.pair_db[s_i]}")
            c += 1
            if c == 10: print("..."); break

    else:
        print("    FAILED to find full consistent matching.")

if "soduko" in sys.argv:
    test("Sudoku MRV Trap (5000 nodes)", gen.mrv_trap(5000))

elif "backtracking" in sys.argv:
    test("Backtracking Lock (15 depth)", gen.combinatorial_explosion(15))

elif "massive-pipe" in sys.argv:
    test("Massive Pipe (5k)", gen.analogy_pipe(5000))

elif "lane-trap" in sys.argv:
    try:              n = int(sys.argv[2])
    except Exception: n = 10000

    test(f"Lane Trap {n}:", gen.lane_trap(n))

#  THE STREAM ENDS WITH ITS OWN TESTIMONY OF COMPLETENESS (R-70).
print("<hwut-end>")
