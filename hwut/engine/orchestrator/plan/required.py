"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: '--toolbox <path>' AND '--exclude-toolbox <path>' ARE A WISH (intend/85
laws 34, 35; Frank-Rene, 2026-12-29: "it defines those tests that require the
toolbox element <name>"). The query asks here ('exploration/task_list_query.py'),
where '--glob' and '--dir' are asked, and nothing after it.

    CRequired(directory, app_set)   what the cases of a directory require
        .wanted_f(wish, test, choice)
    refusal_text(wish, root)        a path that names nothing, a host that the
                                    run does not know
______________________________________________________________________________
"""
from ..exploration.tools_conf    import tool_db_of
from ..exploration.tree_explorer import ascended_spec, own_requires
from .need                       import (case_required_tuple,
                                         preparing_required_tuple)
from .wish                       import LOCAL_PLATFORM


def directory_required_tuple(directory):
    """RETURN: tuple of str, the tools 'directory' requires: inherited down
    the hwut.conf files, then its own; a tool said twice stands twice."""
    return tuple(ascended_spec(directory)[0].requires_tuple or ()) \
           + tuple(own_requires(directory))


class CRequired:
    """What the cases of the test directory 'directory', whose tests are
    'app_set', require: the directory's tools, inherited ones among them; the
    case's own, those of its calls and of its build; those of the handlers
    that prepare it (D-121)."""

    def __init__(self, directory, app_set):
        self._app_set = app_set
        self._common  = set(directory_required_tuple(directory)) \
                        | set(preparing_required_tuple(app_set))

    def wanted_f(self, wish, test, choice):
        """RETURN: bool, True where the case 'test' 'choice' requires an
        element that '--toolbox' names, or that word does not stand; and none
        that '--exclude-toolbox' names."""
        required = self._common | set(case_required_tuple(self._app_set, test,
                                                          choice))
        def met_f(path_tuple):
            """RETURN: bool, a tool of 'required' is one of 'path_tuple' or
            stands in it."""
            return any(tool == path or tool.startswith(path + ".")
                       for path in path_tuple for tool in required)
        return (not wish.toolbox_tuple or met_f(wish.toolbox_tuple)) \
               and not met_f(wish.excluded_toolbox_tuple)


def refusal_text(wish, root):
    """
    RETURN: str, why the words of 'wish' cannot be asked of the project at
                 'root': a path names no tool and no namespace of its
                 toolbox; or, in a face that runs, '--host' names a host that
                 the hosts file has not -- each with what to write;
            None, where they can.
    """
    tree = tool_db_of(root)[0] if wish.asks_toolbox_f() else None
    for word, path_tuple in (("--toolbox", wish.toolbox_tuple),
                             ("--exclude-toolbox",
                              wish.excluded_toolbox_tuple)):
        for path in path_tuple:
            if path == LOCAL_PLATFORM:
                return "'%s local': 'local' is a host, no toolbox => '%s " \
                       "local'" % (word, word.replace("toolbox", "host"))
            if path not in tree.namespace_db and tree.tool(path) is None:
                return "'%s %s': %s" % (word, path, tree.fault_text(path))
    if not wish.cut_f: return None
    known = (LOCAL_PLATFORM,) if wish.hosts is None else \
            (LOCAL_PLATFORM,) + tuple(host.name for host
                                      in wish.hosts.host_tuple)
    for name in wish.host_tuple:
        if name not in known:
            return "'--host %s': %s" % (name, "there is no hosts file"
                       if wish.hosts is None else
                       "the hosts file names no such host => one of: %s"
                       % ", ".join(known))
    return None
