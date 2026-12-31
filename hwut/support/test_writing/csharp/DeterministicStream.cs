// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
//_____________________________________________________________________________
//
// PURPOSE: A RANDOM STREAM THAT IS THE SAME EVERYWHERE -- the port of
//          'python/deterministic_random.py', seed for seed, draw for draw.
//
//     var s = new DeterministicStream(0x42);
//     s.NextInt(0, 9);  s.NextFloat();  s.Coin(0.5);  s.Select(list);
//     s.SelectUnchosen(list, marker);  s.SampleIndices(10, 3);  s.Gauss(0, 1);
//
// The generator is Park-Miller MINSTD, 'state = 48271 * state mod (2^31 - 1)'
// -- pure integer arithmetic, here in 'long' (the product needs 47 bits), so
// every draw equals Python's. 'Gauss' alone touches 'log', 'cos' and 'sqrt',
// which are this platform's: it may differ from Python's in the last bit.
//_____________________________________________________________________________
#nullable disable
using System;
using System.Collections.Generic;
using System.Linq;

namespace Hwut
{
    /// REMEMBERS WHICH CANDIDATE OBJECTS HAVE BEEN CHOSEN at one selection site.
    /// Keyed by object IDENTITY, never 'Equals': two equal candidates are still
    /// distinct alternatives. The marker is the caller's, so 'prefer unchosen'
    /// is reproducible whatever container holds the candidates. One marker per
    /// logical site.
    public sealed class SelectionMarker
    {
        internal readonly HashSet<object> Chosen = new(ReferenceEqualityComparer.Instance);

        /// RETURN: nothing; every chosen candidate is forgotten, the next cycle
        ///         restarts.
        public void Reset() => Chosen.Clear();
    }

    public sealed class DeterministicStream
    {
        long state;

        /// RETURN: DeterministicStream, seeded with 'seed', in 1..2147483646;
        ///         another seed throws ArgumentException (B-17): 0 and 2^31-1
        ///         freeze the stream, a larger one repeated another's.
        public DeterministicStream(long seed = 0x42)
        {
            if (seed < 1 || seed > 2147483646L)
                throw new ArgumentException($"DeterministicStream: seed {seed} outside 1..2147483646 -- "
                    + "0 and 2147483647 freeze the stream, a larger seed would repeat another's");
            state = seed;
        }

        /// RETURN: bool, true with 'probabilityOfTrue', false else. THE FLOOR
        ///         (TW-1): 'NextFloat' takes 1000001 values, so any 0 <
        ///         probability <= 1/1000001 comes out as exactly 1/1000001;
        ///         throws ArgumentException outside [0, 1] (B-18).
        public bool Coin(double probabilityOfTrue)
        {
            if (!(0 <= probabilityOfTrue && probabilityOfTrue <= 1))
                throw new ArgumentException($"coin: probability {PyText.FloatRepr(probabilityOfTrue)} outside [0, 1]");
            return NextFloat() < probabilityOfTrue;
        }

        /// RETURN: T, a uniformly random element of 'candidates' -- the same one
        ///         for the same stream state and the same candidates.
        public T Select<T>(IReadOnlyList<T> candidates) => candidates[NextInt(0, candidates.Count - 1)];

        /// RETURN: string, one uniformly random character (code point) of
        ///         'text', as Python's 'select' over a str.
        public string Select(string text) => Select(text.EnumerateRunes().ToArray()).ToString();

        /// RETURN: T, a random element of 'candidates' whose IDENTITY 'marker'
        ///         has not seen -- drawn uniformly among those and recorded in
        ///         'marker'; where every candidate was seen, 'marker' is reset
        ///         and the draw is among all of them. A value type has no
        ///         identity, so 'T' is a class.
        public T SelectUnchosen<T>(IReadOnlyList<T> candidates, SelectionMarker marker) where T : class
        {
            List<T> unchosen = candidates.Where(c => !marker.Chosen.Contains(c)).ToList();
            if (unchosen.Count == 0)
            {
                marker.Reset();
                unchosen = candidates.ToList();
            }
            T choice = Select(unchosen);
            marker.Chosen.Add(choice);
            return choice;
        }

        /// RETURN: int, a random integer in [vMin, vMax]; 'vMin' where both are
        ///         equal (the stream steps all the same); throws
        ///         ArgumentException where the range is upside down or holds
        ///         more values than the stream has (B-17).
        public int NextInt(int vMin, int vMax)
        {
            if (vMin > vMax) throw new ArgumentException($"next_int: v_min {vMin} > v_max {vMax}");
            long span = (long)vMax - vMin + 1;
            if (span > 2147483646L)
                throw new ArgumentException($"next_int: [{vMin}, {vMax}] holds more than 2147483646 values");
            state = 48271L * state % 2147483647L;
            return (int)(vMin + state % span);
        }

        /// RETURN: double, a random value in [0.0, 1.0): one of 1000001 steps.
        public double NextFloat() => NextInt(0, 1000000) / 1000001.0;

        /// RETURN: double, a draw of the normal distribution (mu, sigma) by the
        ///         Box-Muller transform, clipped to [lower, upper]. NOT
        ///         BIT-PORTABLE: 'log', 'cos', 'sqrt' are the platform's. Throws
        ///         ArgumentException where 'sigma' is negative or 'lower' above
        ///         'upper' (B-18).
        public double Gauss(double mu, double sigma, double lower = double.NegativeInfinity,
                            double upper = double.PositiveInfinity)
        {
            if (sigma < 0)     throw new ArgumentException($"gauss: sigma {PyText.FloatRepr(sigma)} is negative");
            if (lower > upper) throw new ArgumentException($"gauss: lower {PyText.FloatRepr(lower)} > upper {PyText.FloatRepr(upper)}");
            double u1 = NextFloat() + 1e-9;                         // avoid log(0)
            double u2 = NextFloat();
            double z0 = Math.Sqrt(-2.0 * Math.Log(u1)) * Math.Cos(2.0 * Math.PI * u2);
            return Math.Clamp(z0 * sigma + mu, lower, upper);
        }

        /// RETURN: long, 'Gauss' of the same arguments rounded to the nearest
        ///         integer, a half to the even one (Python's 'round').
        public long GaussInt(double mu, double sigma, double lower = double.NegativeInfinity,
                             double upper = double.PositiveInfinity) =>
            (long)Math.Round(Gauss(mu, sigma, lower, upper), MidpointRounding.ToEven);

        /// RETURN: T, a random element of 'sequence' (the draw 'Select' makes);
        ///         throws ArgumentException where it is empty (B-18).
        public T Choice<T>(IReadOnlyList<T> sequence)
        {
            if (sequence.Count == 0) throw new ArgumentException("choice: the sequence is empty");
            return Select(sequence);
        }

        /// RETURN: List<int>, 'k' distinct indices of range(populationSize) by
        ///         Fisher-Yates, in the order drawn; throws ArgumentException
        ///         where k lies outside 0 .. populationSize (B-18).
        public List<int> SampleIndices(int populationSize, int k)
        {
            if (k < 0 || k > populationSize)
                throw new ArgumentException($"sample: {k} of {populationSize} -- the count lies outside 0..{populationSize}");
            List<int> index = Enumerable.Range(0, populationSize).ToList();
            for (int i = 0; i < k; ++i)
            {
                int j = NextInt(i, populationSize - 1);
                (index[i], index[j]) = (index[j], index[i]);
            }
            return index.GetRange(0, k);
        }

        /// RETURN: List<T>, 'n' distinct elements of 'population', drawn as
        ///         'SampleIndices' draws their indices; throws
        ///         ArgumentException where n > its size.
        public List<T> Sample<T>(IReadOnlyList<T> population, int n) =>
            SampleIndices(population.Count, n).Select(i => population[i]).ToList();
    }
}
