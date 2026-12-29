"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE TREE OF A 'HWUT_ROOT/toolbox.conf' AS IT IS HANDED ON (spec/85
         section 3): which path is a tool, in which place, and what is said of
         one that is none. 'toolbox_conf.py' reads the file into it.

    CToolTree   a dict, key -> CTool, in the form of 'tools.conf': whoever
                reads that reads this
        'make'      a tool of this machine, under its path
        'lab'       a PLACE under its path; 'held_tuple' the tools at it, each
                    under ITS path: 'lab.gcc', 'lab.old.gcc'
        'lab.dev'   a place inside another; 'outer_tuple' ('lab',)
______________________________________________________________________________
"""
from ....auxiliary.no_entry import TOOLBOX_FILE_NAME, TOOLS_FILE_NAME

HERE = "local"             # the source that is the host itself
#  THE START WORD of a tool that holds others: its call starts, inside it, the
#  program that follows (intend/85 o-1, ruled 2026-12-29).
START_WORD = "execute"


class CToolTree(dict):
    """The tools of a 'toolbox.conf', key -> CTool: a tool of this machine
    under its path, a place under its path. 'namespace_db' is path of a
    namespace -> tuple of str, the paths of what stands directly in it; ''
    is the outer toolbox."""

    def __init__(self, *argument):
        dict.__init__(self, *argument)
        self.namespace_db = {"": ()}

    def place(self, path):
        """RETURN: str, the place of the tool 'path': the path of a
        namespace, HERE for this machine; None, where no tool has the path."""
        if path in self: return None if self[path].namespace_f else HERE
        return next((name for name, tool in self.items()
                     if tool.namespace_f
                     and any(held.name == path for held in tool.held_tuple)),
                    None)

    def tool(self, path):
        """RETURN: CTool, the tool 'path'; None, where there is none."""
        place = self.place(path)
        return None if place is None else self[path] if place == HERE \
               else self[place].held(path)

    def path_tuple(self):
        """RETURN: tuple of str, the path of every tool: those of this
        machine, then those of each place."""
        return tuple(path for path, tool in self.items()
                     if not tool.namespace_f) \
               + tuple(held.name for tool in self.values()
                       if tool.namespace_f for held in tool.held_tuple)

    def box_tuple(self):
        """RETURN: tuple of (str, tuple of str), what 'toolboxes { }' of
        'setup.conf' says for a 'tools.conf': 'local' and the tools of this
        machine, then each place."""
        return ((HERE, tuple(path for path, tool in self.items()
                             if not tool.namespace_f)),) \
               + tuple((path, (path,)) for path, tool in self.items()
                       if tool.namespace_f)

    def below(self, path):
        """RETURN: tuple of str, the path of every tool in the namespace
        'path', any depth."""
        return tuple(each for each in self.path_tuple()
                     if each.startswith(path + "."))

    def fault_text(self, path):
        """RETURN: str, why 'path' names no tool, and what stands there;
        None, where it names one. NOTHING IS TAKEN FOR IT (law 6): a tool of
        its name elsewhere is said."""
        if self.place(path) is not None: return None
        if path in self.namespace_db:
            return "'%s' is a namespace => one of: %s" \
                   % (path, self._names(path))
        outer, _dot, name = path.rpartition(".")
        while outer not in self.namespace_db:
            #  THE FIRST PART THAT IS NOT THERE is what is wrong.
            outer, _dot, name = outer.rpartition(".")
        said = "'%s' has no '%s'" % (outer, name) if outer \
               else "no '%s' in the outer toolbox" % name
        last = path.rpartition(".")[2]
        near = [each for each in self.path_tuple()
                if each.rpartition(".")[2] == last]
        if near:
            return "%s; '%s' is one" % (said, "' or '".join(near))
        return "%s => one of: %s" % (said, self._names(outer))

    def _names(self, path):
        """RETURN: str, the paths of what stands in the namespace 'path'."""
        return ", ".join(self.namespace_db[path]) or "nothing stands there"


def file_name_of(tool_db):
    """RETURN: str, the file that defines the tools 'tool_db', as a message
    names it."""
    return TOOLBOX_FILE_NAME if isinstance(tool_db, CToolTree) \
           else TOOLS_FILE_NAME
