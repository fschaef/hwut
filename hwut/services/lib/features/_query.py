"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: A QUERY OF THE FEATURE TREE, ANSWERED FOR A FACE: the tree read,
         the runs joined only where a state word asks for them, each
         refusal written with its remedy. One place, so 'find', 'set',
         'tree' and 'report' answer one query alike.
______________________________________________________________________________
"""
from hwut.engine.orchestrator.exploration.feature_query \
                                import (parse_query, hit_tuple,
                                        state_needed_f, QueryError)
from hwut.engine.orchestrator.exploration.feature_view \
                                import (features_of, view_of, ViewRefused,
                                        old_table_of)
from hwut.engine.orchestrator.exploration.tree_explorer \
                                import RootConfMissing
from ..._exit                   import E_ExitCode
from ._common                   import Refused

#  SAID WHERE THE SHELL LEFT NO WORD: '**[open]' unquoted is a glob.
QUOTE_HINT = "quote a query: '**[open]' is a glob to the shell"


def tree_of(root, write):
    """RETURN: CTree, the features of the tree 'root' stands in. Raises
    Refused (REFUSED) where it cannot be read; the reason is written."""
    try:
        return features_of(root)
    except (ViewRefused, RootConfMissing) as error:
        write("REFUSED: %s" % error)
        raise Refused(E_ExitCode.REFUSED) from None


def hits_of(root, text_list, write, tree=None):
    """
    RETURN: [0] CTree, the tree
            [1] tuple of str, the implementation ids the queries
                'text_list' find, each once, in tree order -- empty where
                they find none
            [2] dict, id -> CState where a query asked a state (the view
                built), None else
    Raises Refused (REFUSED) where a query cannot be meant or does not
    fit the tree; the reason is written.
    """
    tree = tree or tree_of(root, write)
    #  AN OLD SPELLING the migration's table knows is named with the new.
    old_db = old_table_of(tree)
    for text in text_list:
        if text in old_db and text not in tree.entry_db:
            write("REFUSED: '%s' names no feature -- renamed '%s'"
                  % (text, old_db[text]))
            raise Refused(E_ExitCode.REFUSED)
    try:
        query_list = [parse_query(text) for text in text_list]
    except QueryError as error:
        write("REFUSED: %s" % error)
        raise Refused(E_ExitCode.REFUSED) from None
    state_db = None
    if any(state_needed_f(each) for each in query_list):
        state_db = {node.id: node.state for node in view_of(root).node_list()}
    found = []
    for query in query_list:
        try:
            found += hit_tuple(query, tree,
                               state_db.get if state_db else None)
        except QueryError as error:
            write("REFUSED: %s" % error)
            raise Refused(E_ExitCode.REFUSED) from None
    order = {each: i for i, each in enumerate(tree.entry_db)}
    return tree, tuple(sorted(set(found),
                              key=lambda e: order.get(e, len(order)))), \
           state_db
