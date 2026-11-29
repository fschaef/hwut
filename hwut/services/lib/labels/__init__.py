"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

THE LABEL FACES -- 'hwut.labels.<verb>' <=> 'services/lib/labels/<verb>.py'
(the naming law's dotted clause, disc-8): 'create', 'add', 'remove',
'list', four acts on one file, 'HWUT_ROOT/labels.txt'; 'query' is gone
and only says so -- 'hwut.report.list -l <expr>' is the one way (intend/46
S-ar). The underscore modules are theirs alone: '_file.py' reads and
writes the file, '_faces.py' holds what the four share. The GRAMMAR lives with
the engine ('plan/label.py'), because the selection evaluates it.

'view_at(directory)' is the ONE DOOR through which any other face
obtains the label view it hands to a selection -- 'hwut.run',
'hwut.plan', 'hwut.report.list', 'hwut.accept', 'hwut.report' and what
rides them. The engine never opens 'HWUT_ROOT/labels.txt'; a face builds
the view here and hands it down.
______________________________________________________________________________
"""

from hwut.engine.orchestrator.exploration.tree_explorer \
                        import root_conf_directory
from .          import _file


def view_at(directory):
    """
    RETURN: CLabelView (plan/label.py), what 'HWUT_ROOT/labels.txt'
            assigns in the tree 'directory' stands in -- an EMPTY view
            where the file is absent, which imposes nothing: no label
            exists, no silence, and a selection behaves as one with no
            view at all. ONE PROJECT, ONE FILE (intend/45 R-1, R-3): an
            inner 'HWUT_ROOT/setup.conf' is another project, its file not read
            here.

    Raises RootConfMissing (tree_explorer) where the tree has no
    boundary, and LabelFileError (_file) where a file cannot be
    meant -- a face answers the first REFUSED and the second FAULT,
    and does not run: a selection whose silence cannot be determined
    must not guess at it.
    """
    boundary = root_conf_directory(directory)
    return _file.view_of(boundary, _file.read_entry_db(boundary))

