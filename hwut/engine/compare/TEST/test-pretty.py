#! /usr/bin/env python3
#
# @hwut {
#     title      = "ChunkPair.description()"
#     features   = ["engine.compare.chunk_pair_description"]
#     choices    = ["line-sequence", "potpourri"]
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: Testing the .__pretty__() - print member function.

DESCRIPTION:

Testing pretty printing of 'ChunkPair', which is the only
object communicated through the main API.

The receiver of an object through the main API, shall be able to reflect on the
objects contents conveniently. Thus, all objects communicated through the main
API shall provide a pretty print functionality through a member function:

            def __pretty__(self):
                ...

An object providing this operator can be transformed into a nice-looking
string by means of

            hwut.engine.pretty.do(object)

The requirements on the return value of '__pretty__()' are described in the
aforementioned module.
______________________________________________________________________________
"""
import sys
from   io import StringIO
sys.path.insert(0, "../../../../")

import hwut.engine.compare.engine.pretty as     pretty
from hwut.engine.configuration.compare import Configuration
import hwut.engine.compare.main          as     main

import asyncio

if "--hwut-info" in sys.argv:
    print("ChunkPair.description();")
    print("CHOICES: line-sequence, potpourri;")
    sys.exit()

config = Configuration()
config = config.finder_changed(analogy_f=True)
config = config.finder_changed(whitespace_f=True)
config = config.finder_changed(numeric_tolerance_ratio=0.1)
config = config.finder_changed(equivalent_pattern_list=["number|Zahl"])

async def test(table):
    subject_line_list = [ x for x, y in table ]
    nominal_line_list = [ y for x, y in table ]
    subject = StringIO("\n".join(subject_line_list))
    nominal = StringIO("\n".join(nominal_line_list))
    print()
    print("=> ")
    print()
    async for chunk in main.associate(config, subject, nominal):
        print(pretty.do(chunk))
    print()


# Test wether a failed analogy does not clear the analogies of 'good' lines.
if "line-sequence" in sys.argv:
    asyncio.run(test([
         ["((A)) is good.",             "((1)) is good."],
         ["((A)) is bad.",              "((2)) is not so good."],
         ["4711 ((is)) ((a)) number.",  "4712 ((ist)) ((eine)) Zahl."],
    ]))
else:
    asyncio.run(test([
         ["##! potpourri",              "##! potpourri"],
         ["((A)) is good.",             "4712 ((ist)) ((eine)) Zahl."],
         ["9.9 is good.",               "((1)) is good."],
         ["((A)) is bad.",              "((1)) is not so good."],
         ["0.815 ((is)) ((a)) number.",  "9.99 good."],
         ["####",                       "####"],
    ]))



#  THE STREAM ENDS WITH ITS OWN TESTIMONY OF COMPLETENESS (R-70).
print("<hwut-end>")
