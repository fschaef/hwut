"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE FACES BETWEEN THE STAGES (spec/46 7.4, s-2 (refused)):
         'hwut.features.rename' and 'hwut.features.retire' come back in
         stage 2; until then each refuses and names the way by hand.
______________________________________________________________________________
"""
import sys

from ..._exit import E_ExitCode


def place_text(feature_id):
    """RETURN: str, where the feature 'feature_id' stands below
    'HWUT_ROOT/FEATURES/': '<a>/<b>.txt' (or '<a>/<b>/' with children);
    '<path>' where no id is given."""
    if not feature_id or feature_id.startswith("-"): return "<path>.txt"
    return feature_id.split(":")[0].replace(".", "/") + ".txt"


def refused_main(name, help_text, argv, write, text_of):
    """
    RETURN: E_ExitCode, REFUSED: the face is refused between the stages;
            'text_of(place)' says the way by hand, 'place' the feature's
            path from the first word of 'argv'. OK where '--help' asks.
    """
    if write is None: write = print
    if argv is None:  argv  = sys.argv[1:]
    if "--help" in argv:
        from ..._core import man_page
        write(man_page(name, help_text))
        return E_ExitCode.OK
    word_list = [each for each in argv if not each.startswith("-")]
    write("REFUSED: '%s' comes back in stage 2 of the feature tree "
          "(spec/46 7.4). %s"
          % (name, text_of(*[place_text(each) for each in
                             (word_list + ["", ""])[:2]])))
    return E_ExitCode.REFUSED
