#! /usr/bin/env python3
#
# @hwut {
#     title:      "DeterministicStream RNG and SelectionMarker spread"
#     choices {
#         gauss      { requirements: ["test_writing_support.python.random_gauss"] }
#         primitives { requirements: ["test_writing_support.python.random_stream_reproducible"] }
#         ranges     { requirements: ["test_writing_support.python.random_stream_reproducible"] }
#         sample     { requirements: ["test_writing_support.python.random_sampling"] }
#         seed_sweep { requirements: ["test_writing_support.python.random_stream_reproducible"] }
#         select     { requirements: ["test_writing_support.python.random_sampling"] }
#         unchosen   { requirements: ["test_writing_support.python.random_spread_selection"] }
#         refused    { requirements: ["test_writing_support.python.random_stream_reproducible"] }
#         refused_wide { requirements: ["test_writing_support.python.random_stream_reproducible"] }
#     }
#     interactive: true
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: Pin the DeterministicStream RNG and the SelectionMarker spread so any
         drift in the number stream -- the substrate the monkey fuzzer and every
         other reproducible walk stands on -- shows up as a binary diff.

CHOICES: primitives, ranges, gauss, sample, select, unchosen, seed_sweep,
         refused, refused_wide;

DESCRIPTION:

The stream is a Park-Miller MINSTD generator: 'state = 48271 * state mod
(2^31 - 1)'. It is pure integer arithmetic with no platform-dependent floats in
the core, so the recorded numbers MUST be identical on every machine. The Gauss
path is the only one that touches libm (log/cos/sqrt); it is recorded too, so a
libm-induced last-ULP difference would surface here rather than silently in a
downstream walk.

    primitives   raw next_int stream, next_float, coin -- the bare generator.
    ranges       next_int over small and degenerate [v,v] ranges.
    gauss        gauss, gauss clamped to a band, gauss_int -- the libm path.
                 THE ONLY TOLERATED CHOICE: the two full-precision blocks
                 are framed as a 'table' region with 'numeric={1:1e-12}',
                 so a differing libm's last bits pass while real drift in
                 the Box-Muller path fails. The integer draws stay exact.
    sample       sample_indices (Fisher-Yates) and sample over a list.
    select       stateless select: same state + same pool -> same element.
    unchosen     select_unchosen with a caller-owned SelectionMarker: spread is
                 reproducible across FRESH containers and coherent across
                 differing sub-pools, because memory is keyed on candidate
                 identity (NOT container address). This is the property the
                 monkey fuzzer's per-ALT marker relies on.
    seed_sweep   the first draw for the seeds 1..16 -- pins seed handling.
    refused      what freezes or cuts the stream, refused with the range
                 (B-17, ruled 2026-12-12 (a)): seed 0 and 2^31-1 (MINSTD
                 stands at 0 for ever), arguments out of their range (B-18).
                 Shared with every port: the words are the port's message,
                 not the name of Python's exception (T-28)
    refused_wide the same for values that some ports cannot write down:
                 2^31 and 2^32 (once cut to 31 bits, another seed's
                 stream), a negative count, -1, a reversed range, a range of
                 more than 2^31-2 values. MEASURED before (07afff0 + bundle
                 47): seed 0 drew 0 for ever, seeds 0, 2^32, 2^64 the same
                 stream; next_int(5, 1) drew 4.
                 Then the arguments out of their range (B-18): choice([]),
                 sample beyond the population, coin outside [0, 1], a
                 negative sigma, lower > upper. MEASURED before (b1a59b7 +
                 bundle 50): an AssertionError without a word, sample(-1)
                 gave [], coin(2) True, gauss(0, -1) drew.
______________________________________________________________________________
"""
import sys
import config                                                       # noqa: F401

from hwut.support.test_writing.python.hwut_runner import HwutRunner
from hwut.support.test_writing.python.deterministic_random import (DeterministicStream,
                                                              SelectionMarker)

SEED = 0x42

#  THE ONE PLACE THE LIBM PATH IS TOLERATED. Every other choice compares
#  exactly: the generator is integer arithmetic and owes byte identity on
#  any machine. 'gauss' alone touches log/cos/sqrt, so its two
#  full-precision blocks carry a per-column band -- stated in the output
#  itself, since a region frames BOTH streams or neither.
TOLERANCE_REGION_BEGIN = "##! table numeric={1:1e-12}"
REGION_END             = "####"


def banner(label):
    """RETURN: None. Section heading."""
    print()
    print("--- %s ---" % label)


def run_primitives():
    """RETURN: None. The bare generator: next_int, next_float, coin."""
    banner("next_int(0, 1000000) -- first 20")
    s = DeterministicStream(SEED)
    for i in range(20):
        print("[%02d] %d" % (i, s.next_int(0, 1000000)))

    banner("next_float -- first 10 (full precision)")
    s = DeterministicStream(SEED)
    for i in range(10):
        print("[%02d] %r" % (i, s.next_float()))

    banner("coin(0.5) -- 40 draws")
    s = DeterministicStream(SEED)
    print(" ".join("T" if s.coin(0.5) else "F" for _ in range(40)))


def run_ranges():
    """RETURN: None. next_int over small and degenerate ranges."""
    banner("next_int(0, 9) -- 30 draws")
    s = DeterministicStream(SEED)
    print(" ".join(str(s.next_int(0, 9)) for _ in range(30)))

    banner("next_int(5, 5) -- degenerate range returns the bound")
    s = DeterministicStream(SEED)
    print(" ".join(str(s.next_int(5, 5)) for _ in range(5)))

    banner("next_int(-3, 3) -- spanning zero")
    s = DeterministicStream(SEED)
    print(" ".join("%+d" % s.next_int(-3, 3) for _ in range(20)))


def run_gauss():
    """RETURN: None. The libm path: gauss, clamped gauss, gauss_int.

    THE TWO FULL-PRECISION BLOCKS ARE FRAMED AS A 'table' REGION with a
    per-column numeric tolerance. Column 1 is the value; 1e-12 is some
    four thousand ULP at unit magnitude, so a libm that differs in the
    last bits is tolerated while any real drift in the Box-Muller path
    -- which moves a value in its leading digits -- still fails. The
    labels in column 0 and the integer draws below stay exact.
    """
    banner("gauss(0, 1) -- 10 draws (full precision)")
    s = DeterministicStream(SEED)
    print(TOLERANCE_REGION_BEGIN)
    for i in range(10):
        print("[%02d] %r" % (i, s.gauss(0.0, 1.0)))
    print(REGION_END)

    banner("gauss(0, 1) clamped to [-1, 1]")
    s = DeterministicStream(SEED)
    print(TOLERANCE_REGION_BEGIN)
    for i in range(10):
        print("[%02d] %r" % (i, s.gauss(0.0, 1.0, -1.0, 1.0)))
    print(REGION_END)

    banner("gauss_int(100, 15) -- 20 draws")
    s = DeterministicStream(SEED)
    print(" ".join(str(s.gauss_int(100.0, 15.0)) for _ in range(20)))


def run_sample():
    """RETURN: None. sample_indices (Fisher-Yates) and sample over a list."""
    banner("sample_indices(10, 10) -- full permutation")
    s = DeterministicStream(SEED)
    print(s.sample_indices(10, 10))

    banner("sample_indices(20, 5) -- partial draw")
    s = DeterministicStream(SEED)
    print(s.sample_indices(20, 5))

    banner("choice from a list -- 20 draws")
    s = DeterministicStream(SEED)
    pool = ["alpha", "beta", "gamma", "delta", "epsilon"]
    print(" ".join(s.choice(pool) for _ in range(20)))

    banner("sample(list, 4) -- unique elements")
    s = DeterministicStream(SEED)
    print(s.sample(list("ABCDEFGH"), 4))


def run_select():
    """RETURN: None. Stateless select: same state + same pool -> same element."""
    banner("select over a list -- 20 draws")
    s = DeterministicStream(SEED)
    pool = ["a", "b", "c", "d"]
    print(" ".join(s.select(pool) for _ in range(20)))

    banner("select over a tuple -- 12 draws")
    s = DeterministicStream(SEED)
    branches = ("p", "q", "r")
    print(" ".join(s.select(branches) for _ in range(12)))


def run_unchosen():
    """RETURN: None. select_unchosen spread is identity-keyed, not address-keyed.

    Records three properties the monkey fuzzer's per-ALT marker depends on:
    a clean cycle over a stable pool, the SAME cycle when the container is
    rebuilt fresh every call (proving memory is not keyed on container address),
    and coherence when the pool composition changes between calls (a candidate
    chosen via a sub-pool is remembered when the full pool is offered).
    """
    banner("stable pool -- three full cycles of 4 elements")
    s = DeterministicStream(SEED)
    pool = ["a", "b", "c", "d"]
    m = SelectionMarker()
    print(" ".join(s.select_unchosen(pool, m) for _ in range(12)))

    banner("FRESH container each call -- identical to the stable pool above")
    s = DeterministicStream(SEED)
    m = SelectionMarker()
    out = []
    for _ in range(12):
        fresh = ["a", "b", "c", "d"]      # new list object every call
        out.append(s.select_unchosen(fresh, m))
    print(" ".join(out))

    banner("sub-pool coherence -- draw from [a,b] then the full [a,b,c,d]")
    s = DeterministicStream(SEED)
    m = SelectionMarker()
    full = ["a", "b", "c", "d"]
    sub  = ["a", "b"]
    first = s.select_unchosen(sub, m)
    rest  = [s.select_unchosen(full, m) for _ in range(3)]
    print("first(from sub):", first, " then(from full):", " ".join(rest))

    banner("reset() restarts the cycle")
    s = DeterministicStream(SEED)
    pool = ["a", "b", "c", "d"]
    m = SelectionMarker()
    before = [s.select_unchosen(pool, m) for _ in range(4)]
    m.reset()
    after  = [s.select_unchosen(pool, m) for _ in range(4)]
    print("before reset:", " ".join(before))
    print("after  reset:", " ".join(after))


def run_seed_sweep():
    """RETURN: None. First next_int per seed 1..16 -- pins seed handling; 0 is refused (B-17)."""
    banner("first next_int(0, 1000000) per seed 1..16")
    for seed in range(1, 17):
        s = DeterministicStream(seed)
        print("seed=%2d -> %d" % (seed, s.next_int(0, 1000000)))


def attempt(label, call, done="draws"):
    """RETURN: None. 'label' and what became of 'call()': 'done', or
    'refused:' and the message -- the message alone, since every port refuses
    in its own language's way (T-1) and all share this GOOD file."""
    try:
        call()
    except ValueError as error:
        print("%s: refused: %s" % (label, error))
    else:
        print("%s: %s" % (label, done))


def run_refused():
    """RETURN: None. Each degenerate seed, range and argument, refused (B-17,
    B-18). Only values every port can write down: VHDL's integers have 32
    bits, a count in C or Rust has no sign -- the others: 'refused_wide'."""
    banner("seeds and ranges that freeze or cut the stream")
    for seed in (0, 2147483647, -1, 1, 2147483646):
        attempt("seed %d" % seed, lambda: DeterministicStream(seed), "stands")
    s = DeterministicStream(1)
    for v_min, v_max in ((5, 1), (-1, 2147483647), (0, 2147483645)):
        attempt("next_int(%d, %d)" % (v_min, v_max),
                lambda: s.next_int(v_min, v_max))
    banner("arguments out of their range")
    attempt("choice([])",               lambda: s.choice([]))
    attempt("sample([1, 2], 5)",        lambda: s.sample([1, 2], 5))
    attempt("coin(1.5)",                lambda: s.coin(1.5))
    attempt("coin(-0.5)",               lambda: s.coin(-0.5))
    attempt("gauss(0, -1.5)",           lambda: s.gauss(0, -1.5))
    attempt("gauss(0, 1, 5.5, -5.5)",   lambda: s.gauss(0, 1, 5.5, -5.5))
    attempt("coin(0.5)",                lambda: s.coin(0.5))


def run_refused_wide():
    """RETURN: None. What the types of some ports cannot express, refused:
    seeds beyond 32 bits, a negative count. The reference's alone."""
    banner("beyond 32 bits, below zero")
    for seed in (2147483648, 2 ** 32, 2 ** 32 + 1):
        attempt("seed %d" % seed, lambda: DeterministicStream(seed), "stands")
    s = DeterministicStream(1)
    attempt("next_int(0, 2147483648)",  lambda: s.next_int(0, 2 ** 31))
    attempt("sample([1, 2], -1)",       lambda: s.sample([1, 2], -1))


HwutRunner(
    argv       = sys.argv,
    title      = "DeterministicStream RNG and SelectionMarker spread",
    choice_map = {
        "primitives": run_primitives,
        "ranges":     run_ranges,
        "gauss":      run_gauss,
        "sample":     run_sample,
        "select":     run_select,
        "unchosen":   run_unchosen,
        "seed_sweep": run_seed_sweep,
        "refused":      run_refused,
        "refused_wide": run_refused_wide,
    },
).run()
