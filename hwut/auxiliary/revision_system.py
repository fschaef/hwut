"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE ADAPTER BETWEEN hwut AND A REVISION SYSTEM (intend/74).

hwut's code names no revision system. What a system is asked stands as
COMMANDS, '$( ... )', one per key (R-1); this module is fed such a table
and offers functions. It is the one place that runs them.

    adapter = RevisionSystem(command_db, directory)

    adapter.revision()             the revision the tree stands on
    adapter.local_change_list()    the paths that differ from it
    adapter.tracked_f(path)        True, False -- None: cannot be asked

    adapter.move(source, target)   )
    adapter.add(path)              ) a CPlan: nothing is done yet
    adapter.remove(path)           )

AN ACT IS A PLAN OF STEPS, AND EVERY STEP KNOWS ITS WAY BACK (the pattern
'command'):

    plan.dry_line_list()    what would be done, step by step, every command
                            as it would be started; what stands in the way;
                            which step could not be taken back.
                            NOTHING IS CHANGED.
    plan.fault_list()       what stands in the way, alone
    plan.run()              the steps in order. Where one fails, those done
                            are taken back, last first: the tree is as it
                            was, and False is returned
    plan.undo()             a plan that ran is taken back

A MOVE THE SYSTEM HAS NO COMMAND FOR IS MADE OF STEPS (R-10): copy, add the
copy, remove the source.

WHAT A DRY RUN CANNOT KNOW: whether the system's program, once started,
succeeds. It checks what can be checked without it -- the files, the
tracking, that each command names a program that can be started.

THE KEYS: 'get_revision', 'has_local_changes' (one path per line; a tuple
of commands gives all their lines, R-8, R-11), 'is_tracked', 'move', 'add',
'remove', 'forget' (out of the system, the file stays: the way back of
'add'). A key that is absent is an act the system is not asked for.

A COMMAND IS STARTED AS IT STANDS, NO SHELL (intend/59 N-1), in the
adapter's directory. '%{file}', '%{source}', '%{target}' stand for paths.
______________________________________________________________________________
"""
import os
import shlex
import shutil

from . import command as command_line
from . import hwucon_facade as hwucon


class CStep:
    """ONE STEP OF A PLAN.
        .title        what the step does, in words
        .line_tuple   the commands it starts, as they would be started;
                      () for a step hwut does itself
        .back_f       True: the step can be taken back
    """
    title      = ""
    line_tuple = ()
    back_f     = True

    def fault(self):
        """
        RETURN: str,  what stands in the way of the step, seen without
                      doing it
                None, where nothing is seen.
        """
        return None

    def do(self):
        """RETURN: True, the step is done; False, it failed and changed
                   nothing."""
        raise NotImplementedError

    def undo(self):
        """RETURN: True, the step is taken back; False, it could not be."""
        raise NotImplementedError


def _program_fault(directory, line_tuple):
    """
    RETURN: str,  the first of the command lines 'line_tuple' that cannot
                  be started in 'directory', with the reason
            None, where each names a program that can be started.
    """
    for line in line_tuple:
        try:
            command_line.argv(line, directory)
        except command_line.CommandRefused as refusal:
            return "cannot be started: %s -- %s" % (line, refusal)
    return None


def _ran_f(directory, line):
    """
    RETURN: True,  the command line 'line' ran in 'directory' and exited 0
            False, it could not be started or exited otherwise.
    """
    try:
        return command_line.run(line, directory).returncode == 0
    except (command_line.CommandRefused, OSError):
        return False


def _directory_made(path):
    """
    RETURN: str,  the directory of 'path', made now because it did not stand
            None, where it stood already.
            Raises OSError where it cannot be made.
    """
    directory = os.path.dirname(path)
    if os.path.isdir(directory): return None
    os.makedirs(directory)
    return directory


def _directory_unmade(directory):
    """RETURN: None. 'directory' -- one '_directory_made' made -- is gone
               again where it is empty; left where not."""
    if directory is None: return
    try:              os.rmdir(directory)
    except OSError:   pass


class CStepCommand(CStep):
    """A COMMAND OF THE SYSTEM, and the command that takes it back."""
    def __init__(self, directory, title, line, back_line, target=None):
        self.directory  = directory
        self.target     = target      # a path whose directory must stand
        self.title      = title
        self.line_tuple = (line,)
        self.back_line  = back_line
        self.back_f     = back_line is not None

    def fault(self):
        return _program_fault(self.directory, self.line_tuple)

    def do(self):
        self.made = None
        if self.target is not None:
            try:              self.made = _directory_made(self.target)
            except OSError:   return False
        if _ran_f(self.directory, self.line_tuple[0]): return True
        _directory_unmade(self.made)
        return False

    def undo(self):
        if not (self.back_f and _ran_f(self.directory, self.back_line)):
            return False
        if self.target is not None: _directory_unmade(self.made)
        return True


class CStepCopy(CStep):
    """A COPY hwut MAKES ITSELF; taken back by deleting it."""
    def __init__(self, source, target, shown):
        self.source, self.target = source, target
        self.title = "copy %s" % shown

    def do(self):
        try:
            self.made = _directory_made(self.target)
            shutil.copy2(self.source, self.target)
        except OSError:
            return False
        return True

    def undo(self):
        try:              os.remove(self.target)
        except OSError:   return False
        _directory_unmade(self.made)
        return True


class CStepPlainMove(CStep):
    """A MOVE hwut MAKES ITSELF; taken back by moving back."""
    def __init__(self, source, target, shown):
        self.source, self.target = source, target
        self.title = "move plainly %s" % shown

    def do(self):
        try:
            self.made = _directory_made(self.target)
            os.replace(self.source, self.target)
        except OSError:
            return False
        return True

    def undo(self):
        try:              os.replace(self.target, self.source)
        except OSError:   return False
        _directory_unmade(self.made)
        return True


class CStepRemove(CStep):
    """A FILE GOES: by the system's command where 'line' is given, else
       deleted plainly. Its content is kept until the plan is let go; the
       way back writes it again and, where the system removed it, adds it.
    """
    def __init__(self, directory, path, shown, line, add_line):
        self.directory, self.path = directory, path
        self.title      = "%s %s" % ("remove" if line else "delete plainly",
                                     shown)
        self.line_tuple = (line,) if line else ()
        self.add_line   = add_line
        self.back_f     = line is None or add_line is not None
        self.content    = None

    def fault(self):
        return _program_fault(self.directory, self.line_tuple)

    def do(self):
        try:
            with open(self.path, "rb") as handle: self.content = handle.read()
            self.mode = os.stat(self.path).st_mode
        except OSError:
            return False
        if self.line_tuple:
            if not _ran_f(self.directory, self.line_tuple[0]): return False
        try:
            if os.path.lexists(self.path): os.remove(self.path)
        except OSError:
            return False
        return True

    def undo(self):
        if self.content is None: return False
        try:
            with open(self.path, "wb") as handle: handle.write(self.content)
            os.chmod(self.path, self.mode)
        except OSError:
            return False
        if not self.line_tuple:   return True
        if self.add_line is None: return False
        return _ran_f(self.directory, self.add_line)


class CPlan:
    """AN ACT AS STEPS.
        .title       the act, in words
        .step_list   its steps, in order
        .note_list   what the reader should know of how the plan was made
        .otherwise_list  None, or the steps that are tried where the
                     first ones fail and are taken back: the plain way,
                     where the system cannot say whether it holds a file
        .state       'planned', 'done', 'failed' (and taken back),
                     'broken' (a step could not be taken back), 'undone'
    """
    def __init__(self, title, step_list, fault_list=(), note_list=(),
                 otherwise_list=None):
        self.otherwise_list = otherwise_list  # steps tried where these fail
        self.title       = title
        self.step_list   = list(step_list)
        self._fault_list = list(fault_list)
        self.note_list   = list(note_list)
        self.state       = "planned"
        self.done_n      = 0

    def fault_list(self):
        """
        RETURN: list[str], what stands in the way of the plan, seen
                without doing anything; empty where nothing is seen.
        """
        result = list(self._fault_list)
        for step in self.step_list:
            fault = step.fault()
            if fault is not None: result.append(fault)
        return result

    def dry_line_list(self):
        """
        RETURN: list[str], the plan as it would run: its title, a line per
                step with the commands it would start, what cannot be
                taken back, the notes, and what stands in the way.
                NOTHING IS CHANGED.
        """
        line_list = [self.title]
        for index, step in enumerate(self.step_list, 1):
            line_list.append("  %i. %s%s" % (index, step.title,
                             "" if step.back_f else
                             "   (cannot be taken back)"))
            for line in step.line_tuple:
                line_list.append("       $ %s" % line)
        for step in self.otherwise_list or ():
            line_list.append("  where that fails: %s" % step.title)
        for note in self.note_list:
            line_list.append("  note: %s" % note)
        fault_list = self.fault_list()
        for fault in fault_list:
            line_list.append("  IN THE WAY: %s" % fault)
        if not fault_list: line_list.append("  nothing seen in the way")
        return line_list

    def _back(self):
        """
        RETURN: True,  every step done is taken back, last first
                False, one could not be: the tree is left between.
        """
        while self.done_n:
            if not self.step_list[self.done_n - 1].undo(): return False
            self.done_n -= 1
        return True

    def run(self):
        """
        RETURN: True,  every step is done
                False, something stood in the way and nothing was begun; or
                       a step failed and those done were taken back
                       ('failed'), or could not all be ('broken').
        """
        if self.state != "planned" or self.fault_list():
            return False
        for step in self.step_list:
            if not step.do():
                if not self._back():
                    self.state = "broken"
                    return False
                if self.otherwise_list is None:
                    self.state = "failed"
                    return False
                self.note_list.append("the system refused: done plainly")
                self.step_list, self.otherwise_list = self.otherwise_list, None
                return self.run()
            self.done_n += 1
        self.state = "done"
        return True

    def undo(self):
        """
        RETURN: True,  the plan that ran is taken back
                False, it did not run, or a step could not be taken back
                       ('broken').
        """
        if self.state != "done": return False
        self.state = "undone" if self._back() else "broken"
        return self.state == "undone"


_CANNOT_SAY = "the system cannot say whether it holds the file"


class RevisionSystem:
    """THE ADAPTER. 'command_db' maps a key to its '$( ... )' text, or to
       a tuple of them; 'directory' is where the commands are started and
       what a relative path counts from.
    """
    def __init__(self, command_db, directory):
        self.command_db = dict(command_db or {})
        self.directory  = os.path.abspath(directory)

    # -- how a command of the table becomes a line to start ---------------
    def _path(self, path):
        """RETURN: str, 'path' as the commands get it: absolute."""
        return os.path.normpath(os.path.join(self.directory, path))

    def _shown(self, path):
        """RETURN: str, 'path' as a person reads it: from the directory."""
        return os.path.relpath(self._path(path), self.directory) \
                 .replace(os.sep, "/")

    def _line_tuple(self, key, **path_db):
        """
        RETURN: tuple[str], the command lines of 'key', every '%{name}'
                filled by the path 'path_db[name]' set in quotes; () where
                the table has no such key or states a fixed text.
        """
        value = self.command_db.get(key)
        if value is None: return ()
        result = []
        for text in (value if isinstance(value, tuple) else (value,)):
            line = hwucon.call_line(text)
            if line is None: return ()
            for name, path in path_db.items():
                line = line.replace("%%{%s}" % name,
                                    shlex.quote(self._path(path)))
            result.append(line)
        return tuple(result)

    def _line(self, key, **path_db):
        """RETURN: str, the one command line of 'key'; None where absent."""
        line_tuple = self._line_tuple(key, **path_db)
        return line_tuple[0] if line_tuple else None

    # -- questions --------------------------------------------------------
    def revision(self):
        """
        RETURN: str,  the revision the tree stands on: the one line the
                      command of 'get_revision' prints, or its fixed text
                None, where the key is absent or the command fails.
        """
        value = self.command_db.get("get_revision")
        if value is None: return None
        line = self._line("get_revision")
        if line is None: return value
        try:
            answer = command_line.run(line, self.directory)
        except (command_line.CommandRefused, OSError):
            return None
        text = answer.stdout.strip()
        if answer.returncode != 0 or not text or "\n" in text: return None
        return text

    def local_change_list(self):
        """
        RETURN: list[str], the paths that differ from the revision, sorted,
                           each once -- every line of every command of
                           'has_local_changes'; empty: no change
                None,      where the key is absent or a command fails.
        """
        line_tuple = self._line_tuple("has_local_changes")
        if not line_tuple: return None
        path_set = set()
        for line in line_tuple:
            try:
                answer = command_line.run(line, self.directory)
            except (command_line.CommandRefused, OSError):
                return None
            if answer.returncode != 0: return None
            path_set.update(path for path in answer.stdout.splitlines()
                            if path.strip())
        return sorted(path_set)

    def tracked_f(self, path):
        """
        RETURN: True,  the system holds the file 'path'
                False, it does not
                None,  it cannot be asked: no 'is_tracked', or the command
                       cannot be started.
        """
        line = self._line("is_tracked", file=path)
        if line is None: return None
        try:
            return command_line.run(line, self.directory).returncode == 0
        except (command_line.CommandRefused, OSError):
            return None

    # -- acts -------------------------------------------------------------
    def _remove_step(self, path):
        """RETURN: CStepRemove, 'path' out of the system and gone."""
        return CStepRemove(self.directory, self._path(path),
                           self._shown(path), self._line("remove", file=path),
                           self._line("add", file=path))

    def _add_step(self, path):
        """RETURN: CStepCommand, 'path' into the system; None: no 'add'."""
        line = self._line("add", file=path)
        if line is None: return None
        return CStepCommand(self.directory, "add %s" % self._shown(path),
                            line, self._line("forget", file=path))

    def add(self, path):
        """
        RETURN: CPlan, the file 'path' given to the system. Taken back by
                'forget'.
        """
        title = "ADD %s" % self._shown(path)
        fault_list = []
        if not os.path.isfile(self._path(path)):
            fault_list.append("no such file: %s" % self._shown(path))
        step = self._add_step(path)
        if step is None:
            return CPlan(title, [], fault_list + ["the system states no "
                                                  "'add'"])
        if self.tracked_f(path):
            fault_list.append("the system holds it already: %s"
                              % self._shown(path))
        return CPlan(title, [step], fault_list)

    def remove(self, path):
        """
        RETURN: CPlan, the file 'path' out of the system and gone; deleted
                plainly where the system does not hold it or states no
                'remove'.
        """
        title = "REMOVE %s" % self._shown(path)
        fault_list, note_list = [], []
        if not os.path.isfile(self._path(path)):
            fault_list.append("no such file: %s" % self._shown(path))
        tracked = self.tracked_f(path)
        plain   = CStepRemove(self.directory, self._path(path),
                              self._shown(path), None, None)
        if tracked is None: note_list.append(_CANNOT_SAY)
        if "remove" not in self.command_db:
            if tracked: note_list.append("the system states no 'remove'")
        elif tracked is not False:
            return CPlan(title, [self._remove_step(path)], fault_list,
                         note_list, None if tracked else [plain])
        return CPlan(title, [plain], fault_list, note_list)

    def move(self, source, target):
        """
        RETURN: CPlan, the file 'source' at 'target':
                  by the system's 'move' where it holds the file;
                  as copy, 'add', 'remove' where it holds the file and
                  states no 'move' (R-10);
                  plainly where it does not hold the file, or cannot say.
        """
        shown = "%s -> %s" % (self._shown(source), self._shown(target))
        title = "MOVE %s" % shown
        fault_list, note_list = [], []
        if not os.path.isfile(self._path(source)):
            fault_list.append("no such file: %s" % self._shown(source))
        if os.path.lexists(self._path(target)):
            fault_list.append("stands already: %s" % self._shown(target))
        tracked = self.tracked_f(source)
        plain   = [CStepPlainMove(self._path(source), self._path(target),
                                  shown)]
        otherwise_list = None
        if tracked is None:
            note_list.append(_CANNOT_SAY)
            otherwise_list = plain
        if tracked is False:
            note_list.append("the system does not hold the file")
            step_list = plain
        elif tracked is None and not ({"move", "remove"}
                                      & set(self.command_db)):
            step_list, otherwise_list = plain, None
        elif "move" in self.command_db:
            step_list = [CStepCommand(
                self.directory, "move %s" % shown,
                self._line("move", source=source, target=target),
                self._line("move", source=target, target=source),
                self._path(target))]
        else:
            note_list.append("the system states no 'move': copy, add, "
                             "remove")
            step_list = [CStepCopy(self._path(source), self._path(target),
                                   shown)]
            add_step = self._add_step(target)
            if add_step is None:
                note_list.append("the system states no 'add': the copy is "
                                 "left for you to add")
            else:
                step_list.append(add_step)
            step_list.append(self._remove_step(source))
        return CPlan(title, step_list, fault_list, note_list,
                     otherwise_list)
