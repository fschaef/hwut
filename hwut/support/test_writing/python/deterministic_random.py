# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
import math
# from   typeguard import typechecked -- too costly in most applications


class SelectionMarker:
    """Remembers which candidate OBJECTS have been chosen at one selection site.

    Keyed by object identity (id), never equality: two structurally equal
    candidates are still distinct alternatives. The marker is caller-owned, so
    'prefer unchosen' is reproducible regardless of container address reuse --
    the marker, not id(container), is the memory. One marker per logical site
    (e.g. one per grammar ALT node) gives coverage-style spread across a walk.

    Safe to key on id() because the caller holds the candidate objects alive
    for the marker's lifetime (e.g. grammar branches are long-lived nodes).
    """
    def __init__(self):
        """RETURN: None. Starts with an empty chosen-set."""
        self.chosen = set()      # set of id(candidate)

    def reset(self):
        """RETURN: None. Forgets all chosen candidates; the next cycle restarts."""
        self.chosen.clear()



def _range_checked(v_min, v_max):
    """RETURN: None, where [v_min, v_max] is a range the stream can draw
    from: v_min <= v_max, at most 2147483646 values. Raises ValueError,
    else (B-17): a reversed range drew from nowhere, a wider one was cut
    by the modulo without a word."""
    if v_min > v_max:
        raise ValueError("next_int: v_min %r > v_max %r" % (v_min, v_max))
    if v_max - v_min + 1 > 2147483646:
        raise ValueError("next_int: [%r, %r] holds more than 2147483646 "
                         "values" % (v_min, v_max))

class DeterministicStream:
    """
    A platform-independent random number generator using a
    Linear Congruential Generator (LCG).
    """
    def __init__(self, seed: int = 0x42):
        """RETURN: DeterministicStream standing at 'seed' -- an int in
        1..2147483646; anything else raises ValueError (B-17, ruled
        2026-12-12 (a): 0 and 2^31-1 freeze MINSTD at 0, a larger seed
        was cut to 31 bits and repeated another's stream)."""
        if isinstance(seed, bool) or not isinstance(seed, int) \
           or not 1 <= seed <= 2147483646:
            raise ValueError("DeterministicStream: seed %r outside "
                             "1..2147483646 -- 0 and 2147483647 freeze the "
                             "stream, a larger seed would repeat another's"
                             % (seed,))
        self.state = seed

    def coin(self, probability_of_true) -> bool:
        """RETURN: bool, True with 'probability_of_true', if success;
                   False, else.

        THE FLOOR (TW-1): 'next_float' takes 1000001 values, so the
        probability is resolved in steps of 1/1000001 -- any 0 <
        'probability_of_true' <= 1/1000001 comes out as exactly
        1/1000001.

        Raises ValueError where 'probability_of_true' lies outside
        [0, 1] (B-18): a probability of 2 is a slip, not a certainty.
        """
        if not 0 <= probability_of_true <= 1:
            raise ValueError("coin: probability %r outside [0, 1]"
                             % (probability_of_true,))
        return bool(self.next_float() < probability_of_true)

    # @typechecked -- too costly
    def select(self, candidates: list|tuple|str):
        """RETURN: object, a uniformly random candidate from 'candidates'.

        Stateless: the same stream state and the same 'candidates' always yield
        the same element. For spread that prefers not-yet-chosen candidates, use
        'select_unchosen' with a caller-owned SelectionMarker.
        """
        return candidates[self.next_int(0, len(candidates) - 1)]

    # @typechecked -- too costly
    def select_unchosen(self, candidates: list|tuple|str, marker: "SelectionMarker"):
        """RETURN: object, a random candidate whose identity 'marker' has not seen.

        Draws uniformly among the candidates absent from 'marker' (by object
        identity), records the choice, and returns it. When every candidate has
        been seen, resets 'marker' and draws from the full pool.

        Identity-keyed, so the result is independent of pool composition: a
        candidate counts as 'the same' across differing sub-pools of one site
        (e.g. a branch seen via a 'recursive' sub-list is remembered when the
        full branch list is offered next). Determinism does not depend on the
        container's address -- only on the stream state and the marker.
        """
        unchosen = [c for c in candidates if id(c) not in marker.chosen]
        if not unchosen:
            marker.reset()
            unchosen = list(candidates)
        choice = unchosen[self.next_int(0, len(unchosen) - 1)]
        marker.chosen.add(id(choice))
        return choice

    # @typechecked -- too costly
    def next_int(self, v_min: int, v_max: int) -> int:
        """Returns a random integer in [v_min, v_max]."""
        # Park-Miller "Minimal Standard" (MINSTD) generator.
        # Uses Mersenne prime 2^31 - 1 to avoid low-bit correlations found in power-of-2 LCGs.
        # Multiplier 48271 is the modern standard (improved over original 16807).
        _range_checked(v_min, v_max)
        self.state = (48271 * self.state) % 2147483647
        if v_min == v_max:
            return v_min
        return v_min + (self.state % (v_max - v_min + 1))

    def next_float(self) -> float:
        """Returns a random float in [0.0, 1.0)."""
        return self.next_int(0, 1000000) / 1000001.0

    def gauss(self, mu: float, sigma: float, lower: float=-math.inf, upper: float=math.inf) -> float:
        """RETURN: float, a draw of the normal distribution (mu, sigma),
                   clipped to [lower, upper], by the Box-Muller transform.

        NOT BIT-PORTABLE (S3): the uniform draws are, but 'log', 'cos' and
        'sqrt' are the platform's libm -- another platform or language
        may differ in the last bit (measured: node against Python, 6191
        of 100000 draws). A GOOD that prints a draw rounds it.

        Raises ValueError where 'sigma' is negative or 'lower' > 'upper'
        (B-18).
        """
        if sigma < 0:
            raise ValueError("gauss: sigma %r is negative" % (sigma,))
        if lower > upper:
            raise ValueError("gauss: lower %r > upper %r" % (lower, upper))
        u1 = self.next_float() + 1e-9 # Avoid log(0)
        u2 = self.next_float()
        z0 = math.sqrt(-2.0 * math.log(u1)) * math.cos(2.0 * math.pi * u2)

        result = z0 * sigma + mu
        if   result < lower: return lower
        elif result > upper: return upper
        else:                return result

    def gauss_int(self, mu: float, sigma: float, lower: int=-math.inf, upper: int=math.inf) -> int:
        """RETURN: int, 'gauss' rounded to the nearest integer."""
        return int(round(self.gauss(mu, sigma, float(lower), float(upper))))

    def choice(self, seq: list):
        """RETURN: object, a uniformly random element of 'seq'.

        Raises ValueError where 'seq' is empty (B-18)."""
        if len(seq) == 0:
            raise ValueError("choice: the sequence is empty")
        return seq[self.next_int(0, len(seq) - 1)]

    def sample_indices(self, population_size: int, k: int) -> list[int]:
        """RETURN: list of int, k unique indices from
        range(population_size), in the order drawn.

        Raises ValueError where 'k' lies outside 0..population_size
        (B-18)."""
        if not 0 <= k <= population_size:
            raise ValueError("sample: %r of %r -- the count lies outside "
                             "0..%r" % (k, population_size, population_size))
        indices = list(range(population_size))
        result = []
        for i in range(k):
            # Swap current index with a random remaining one (Fisher-Yates)
            idx = self.next_int(i, population_size - 1)
            indices[i], indices[idx] = indices[idx], indices[i]
            result.append(indices[i])
        return result

    # @typechecked -- to costly
    def sample(self, population: list, n: int):
        """RETURN: list, 'n' distinct elements of 'population', in the
        order drawn. Raises ValueError as 'sample_indices' does."""
        return [
            population[i] for i in self.sample_indices(len(population), n)
        ]

