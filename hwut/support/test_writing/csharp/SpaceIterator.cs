// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
//_____________________________________________________________________________
//
// PURPOSE: EVERY COMBINATION OF A PARAMETER BASIS -- the port of
//          'python/space_iterator.py'.
//
//     foreach (object[] point in SpaceIterator.Product(new[] { 0, 2, 4 },
//                                                      new[] { "otto", "heinz" },
//                                                      new[] { 1, 2 })) { ... }
//
//     yields  [0, otto, 1], [0, otto, 2], [0, heinz, 1], ... -- the RIGHTMOST
//     dimension changes fastest (itertools.product's order).
//
// An EMPTY basis yields exactly one point, the empty one; a basis with an EMPTY
// dimension yields nothing.
//_____________________________________________________________________________
#nullable disable
using System.Collections;
using System.Collections.Generic;
using System.Linq;

namespace Hwut
{
    public static class SpaceIterator
    {
        /// YIELD: object[], each point of the cartesian product of 'basis', one
        ///        value per dimension, the rightmost dimension fastest. A
        ///        dimension is an array or a list of any type ('IList': a
        ///        'string[]' alone must not read as a basis of strings).
        public static IEnumerable<object[]> Product(params IList[] basis)
        {
            object[][] pool = basis.Select(dimension => dimension.Cast<object>().ToArray()).ToArray();
            if (pool.Any(values => values.Length == 0)) yield break;
            int[] index = new int[pool.Length];
            while (true)
            {
                yield return pool.Select((values, d) => values[index[d]]).ToArray();
                int i = index.Length - 1;
                while (i >= 0 && ++index[i] == pool[i].Length) index[i--] = 0;
                if (i < 0) yield break;
            }
        }
    }
}
