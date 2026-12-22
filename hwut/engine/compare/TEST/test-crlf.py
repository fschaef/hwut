#! /usr/bin/env python3
#
# @hwut {
#     title:      "A line end CR LF is a line end, on either side"
#     choices {
#         regions { requirements: ["engine.compare.crlf_is_line_end"] }
#     }
# }
#
"""A program on Windows ends its lines CR LF (compare C-29, 2026-12-21).

MEASURED before (d2477cf): the CR stood IN the line, where the reading
takes a line as it stands -- a 'verbatim' region compared 'a: 1\\r' with
'a: 1' and failed; a Windows run of support/demo/python 'chamber.py'
failed both choices. Now the reading takes CR LF for LF on both sides; a
lone CR, inside a line, stays text.
"""
import sys
import os
import io
import asyncio

sys.path.insert(0, os.path.join(os.path.dirname(sys.argv[0]), "../../../../"))

from hwut.engine.configuration.compare import Configuration      # noqa: E402
import hwut.engine.compare.main          as     main             # noqa: E402

CONFIG = Configuration()


async def verdict_pair(subject_txt, nominal_txt):
    """RETURNS: (bool, bool), Judge and Lawyer verdict -- THE LAW requires
                agreement.
    """
    judge = await main.is_equivalent(CONFIG, io.StringIO(subject_txt),
                                             io.StringIO(nominal_txt))
    lawyer = await main.is_equivalent_by_association(
                                     CONFIG, io.StringIO(subject_txt),
                                             io.StringIO(nominal_txt))
    return judge, lawyer


def show(title, subject_txt, nominal_txt):
    judge, lawyer = asyncio.run(verdict_pair(subject_txt, nominal_txt))
    agree = "ok" if judge == lawyer else "LAW-BROKEN"
    print("%-42s judge: %-5s lawyer: %-5s [%s]"
          % (title + ":", judge, lawyer, agree))


def crlf(text):
    """RETURN: str, 'text' as a program on Windows writes it."""
    return text.replace("\n", "\r\n")


if "regions" in sys.argv:
    verbatim = "##! verbatim\n  a: 1\n  b: [x, y]\n####\n"
    table    = "##! table key=0 numeric={1:0.1}\nb 2.05\na 1.0\n####\n"
    nominal  = "##! table key=0 numeric={1:0.1}\na 1.0\nb 2.0\n####\n"
    show("verbatim, subject CR LF",   crlf(verbatim), verbatim)
    show("verbatim, nominal CR LF",   verbatim, crlf(verbatim))
    show("table, subject CR LF",      crlf(table), nominal)
    show("plain lines, subject CR LF", crlf("x 1\ny 2\n"), "x 1\ny 2\n")
    show("a lone CR stays text",       "x\r1\n", "x1\n")
    show("a CR inside verbatim stays", "##! verbatim\na\rb\n####\n",
                                       "##! verbatim\nab\n####\n")
print("<hwut-end>")
