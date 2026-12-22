"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

THE REQUIREMENT FACES -- 'hwut.requirements.<verb>' <=> 'services/lib/
features/<verb>.py' (the naming law's dotted clause, as 'hwut.labels.*';
the module keeps its old name, intend/64 T-1). hwut knows
the requirement ids of 'HWUT_ROOT/requirement_db.csv' and offers services on them
(spec/47 section 2); the requirement tree and its faces are hwurq's.

    report      per id its state, verdict and linking runs; the links
                that name no requirement; '--format json' for scripts and hwurq
    rename      requirement ids renamed in the links, one pair or a list

'_common.py' holds what they share. The engine reads ('feature_db',
'feature_relation') and judges ('feature_link', 'link_rename'); a face
only asks and prints.
______________________________________________________________________________
"""
