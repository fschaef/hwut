"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

THE FEATURE FACES -- 'hwut.features.<verb>' <=> 'services/lib/features/
<verb>.py' (the naming law's dotted clause, as 'hwut.labels.*'): they act on
the feature tree 'HWUT_ROOT/FEATURES/' (spec/46). '_common.py' holds what
they share, '_document.py' the feature document, '_stage.py' the refusal
of the faces stage 2 brings back.

    init        begins the tree: FEATURES/, GENERIC_FEATURES/, RETIRED_FEATURES/
    tree        prints the tree as written, collapsed or expanded
    report      the tree joined with the runs that prove it
    rename      refused until stage 2: a 'git mv', then 'report'
    retire      refused until stage 2: a move into RETIRED_FEATURES/

The engine reads ('feature_tree', 'feature_view'), judges
('feature_detector') and writes ('feature_act'); a face only asks and
prints. A feature is created, edited, moved and deleted as a file (S-z).
______________________________________________________________________________
"""
