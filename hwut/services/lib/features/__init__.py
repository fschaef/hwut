"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

THE FEATURE FACES -- 'hwut.features.<verb>' <=> 'services/lib/features/
<verb>.py' (the naming law's dotted clause, as 'hwut.labels.*'). hwut knows
the feature ids of 'HWUT_ROOT/feature_db.csv' and offers services on them
(spec/47 section 2); the feature tree and its faces are hwuf's.

    report      per id its state, verdict and linking runs; the links
                that name no feature; '--format json' for scripts and hwuf
    rename      feature ids renamed in the links, one pair or a list

'_common.py' holds what they share. The engine reads ('feature_db',
'feature_relation') and judges ('feature_link', 'link_rename'); a face
only asks and prints.
______________________________________________________________________________
"""
