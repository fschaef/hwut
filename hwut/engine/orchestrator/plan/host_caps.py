"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: WHAT A HOST STATES STANDS OVER THE LIMITS OF ITS CASES (intend/85
laws 31, 33; ruled 2026-12-29: "caps are not a matter of the toolbox they are
a matter of the host").

    in the test    caps { timeout_sec: 600, memory_mb: 1024 }
    at the host    r1 { caps { timeout_sec: 30, memory_mb: 2048 } }
    on r1          600 s, 2048 MB

Field by field the larger counts ('Caps.with_host'): for the run of a case, for
its build and its deploy, and for the scripts of its directory.

ONE PLACE: the explored tree is rewritten before a host's plan is determined
from it; whoever reads a limit afterwards reads the one that holds.

    tree_with_caps(tree, caps)    the tree for a host that states 'caps'
______________________________________________________________________________
"""
from dataclasses import replace

from ..exploration.configuration_tree import Caps


def tree_with_caps(tree, caps):
    """RETURN: CTreeExploration, 'tree' as a host that states the Caps 'caps'
    runs it; 'tree' itself, where it states none."""
    if caps is None: return tree
    return replace(tree, result_tuple=tuple(
        (directory, replace(result, app_set=_app_set(result.app_set, caps)))
        for directory, result in tree.result_tuple))


def _app_set(app_set, caps):
    """RETURN: CTestAppSet, 'app_set' with 'caps' over every limit in it."""
    spec = app_set.directory_spec
    return replace(
        app_set,
        app_db={name: _app(app, caps) for name, app in app_set.app_db.items()},
        directory_spec=replace(spec, script_caps=_over(spec.script_caps,
                                                       caps)))


def _app(app, caps):
    """RETURN: CTestApp, 'app' with 'caps' over the limits of the application,
    of each choice, of its build and its deploy. These two state what differs
    from the application's: they are folded onto it first."""
    own = None if app.root is None else app.root.caps

    def scope(stated):
        """RETURN: the 'build' or 'deploy' record 'stated', its limits
        those that hold; as it is, where it states none."""
        if stated is None or stated.caps is None: return stated
        whole = stated.caps if own is None else own.merged_with(stated.caps)
        return replace(stated, caps=whole.with_host(caps))

    def over(parameters):
        """RETURN: TestParameters, 'parameters' with the limits that hold."""
        return replace(parameters, caps=_over(parameters.caps, caps),
                       build=scope(parameters.build),
                       deploy=scope(parameters.deploy))

    return replace(app,
                   root=None if app.root is None else over(app.root),
                   choice_db={choice: over(parameters) for choice, parameters
                              in app.choice_db.items()})


def _over(stated, caps):
    """RETURN: Caps, what holds where 'stated' (Caps, or None) meets the Caps
    'caps' of the host."""
    return (Caps() if stated is None else stated).with_host(caps)
