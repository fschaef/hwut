"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE 'hwut.execute' COMMAND LINE -- run one user-defined target
         over every directory that binds targets (E-7), or one
         command line in every test directory.

    hwut.execute <option-list> <target> <passed-through>
    hwut.execute <option-list> -c "<command line>"

OPTIONS STAND BEFORE THE TARGET NAME. Everything after the target
belongs to each directory's target -- appended to its first call,
argv-style and untouched -- so '--dir' names directories where it
stands first, and is a word for the call where it stands second.

Everything before the target name is this service's vocabulary;
everything after it is appended to the FIRST call of each directory's
target, argv-style, untouched (intend/65 o-2). One target per
invocation.

A TARGET IS A CALL (intend/65): '$( <program> <argument>... )', or a
list of them -- a chain, run in order until one exits non-zero. hwut
starts the program itself, no shell; no file is started by its '#!',
no execute bit is asked (intend/59 o-9, closed).

TWO PHASES. Phase one explores every directory below the root and
settles the plan; a refusal there costs ZERO executions. Per walked
directory: the target is bound (or '--default="$( <call> )"' stands in)
and the program of its first call is found ('command.argv': env.path,
PATH; a name with a separator from the directory). A later call's
program is found when its turn comes: an earlier one may make it.
A refusal refuses the COMPLETE target execution, except under '-i,
--ignore', which skips the directory.

A TARGET MAY NAME A TOOL OF 'HWUT_ROOT/tools.conf', '%{call.<tool>}', as an
'execute' or a handler does (intend/85 S-1): what was built in a container is
started in it, '$( %{call.execute} ./fixture.exe )'. It states no 'tools:';
the name is the need. What must be launched for it is launched before the
first directory that needs it, once ('lib/run/target_place.py').

TARGETS ARE NOT TESTS. Exit codes are informational: reported per
call, never deciding. The service succeeds iff phase one accepted and
every planned call was started -- however it exited.

A call's cwd is its directory; the environment is inherited
unchanged. Every execution stands under the directory's lock: a target
run never collides with a test run, or another target run, on the same
directory.
______________________________________________________________________________
"""
from hwut.auxiliary.shown_path import shown_path
import os
import sys


from ..engine.bookkeeper.api import DirectoryLock
from ..engine.orchestrator.exploration import finder
from ..engine.orchestrator.exploration import reader
from   hwut.engine.orchestrator.exploration.task_list_query \
                                            import dir_ruled_out_f
from   hwut.engine.orchestrator.exploration.tree_explorer \
                                            import (explore_tree_stream,
                                                    ascended_spec,
                                                    inherited_spec,
                                                    root_conf_directory,
                                                    RootConfMissing)
from ..engine.orchestrator.plan.wish import WishError, parse_wish

#  THE WISH WORDS THIS FACE TAKES, read by the wish's own reader: a face
#  whose SUBJECT is directories takes the walk's words, and a person who
#  learnt '--dir' on 'hwut.run' has learnt it here (disc-10, E-202).
_WISH_TAKE_TUPLE = ("--dir", "--exclude-dir", "--no-bubbles",
                    "--no-boundary")       # the last two: refused by name
from ..auxiliary.no_entry import entered
from ..auxiliary          import command as command_line
from ..auxiliary.hwucon_facade import call_line
from ._exit import E_ExitCode
from ..engine.procsitter.api import spawn
from ..engine.orchestrator.run.adapter import script_config_of
from .lib.run.target_place import CTargetPlaces


#  THE WISH'S SHARE IS THE WISH'S TABLE (2026-11-15): derived, never
#  copied -- 'usage_token_tuple' filters 'plan/wish.py's tokens by what
#  this face takes.
from ._core import usage_line as _usage_line
from ..engine.orchestrator.plan.wish import usage_token_tuple as _wish_tokens
USAGE = "\n".join((
    _usage_line("usage: hwut.execute",
                ("[-i]", '[--default="$( <call> )"]', "[-q]")
                + _wish_tokens(_WISH_TAKE_TUPLE)
                + ("[--directory=<path>]", "<target>", "[<argument> ...]")),
    _usage_line("       hwut.execute",
                ("[-q]",) + _wish_tokens(_WISH_TAKE_TUPLE)
                + ("[--directory=<path>]", '-c "<command line>"'))))

HELP = """hwut.execute -- run one user-defined target over the tree

    hwut.execute <option-list> <target> <passed-through>
    hwut.execute <option-list> -c "<command line>"

OPTIONS STAND BEFORE THE TARGET NAME. Everything after the target
belongs to each directory's target, argv-style and untouched -- so
'--dir' names directories where it stands first, and is a word for
the target where it stands second.

Every directory below the root whose 'hwut.conf' binds targets --

    hwut {
        target {
            clean:   "$( bash clean.sh )"
            rebuild: [ "$( make clean )", "$( make all )" ]
        }
    }

-- takes part; definition is membership. A target is a CALL, or a chain
of calls run in order until one exits non-zero (intend/65): hwut starts
the program itself, no shell, and reads no '#!'. Everything after the
target name is appended to its FIRST call, argv-style, untouched.

'-c "<command line>"' stands where the target would: ONE PROGRAM AND ITS
ARGUMENTS, started by hwut itself in EVERY TEST DIRECTORY -- every
directory hwut finds tests in, as 'hwut.run' walks them -- under the
same lock, from the same cwd, reported the same way. NO SHELL stands
between: a pipe, ';', '&&', a redirection, a wildcard, '$NAME' are
refused, and '${NAME}' expands as in a conf. Who wants a shell names it:
'-c "sh -c 'ls; pwd'"'. No target: '--default' is refused beside it,
and no word may follow it.

PHASE ONE settles the plan; a refusal costs zero executions. Per
directory, the target is bound (or '--default' stands in), and the
program of its first call is found ('env.path', PATH; a name with a
separator from the directory). A later call's program is found when
its turn comes: an earlier one may make it.

A TOOL OF 'HWUT_ROOT/tools.conf' is named '%{call.<tool>}', as in an
'execute': "$( %{call.execute} ./fixture.exe )" starts the program inside the
container that built it. The container is launched once, and shut down at the
end.

PHASE TWO executes, each directory under its lock, cwd the directory
itself, environment inherited unchanged. Exit codes are informational:
reported, never deciding; a non-zero exit ends the directory's chain.

OPTIONS
    -i, --ignore        skip a directory whose target is not bound,
                        or whose first call names no program found
    --default="$( <call> )"
                        run <call> where the target is absent
    -q, --quiet         no per-directory output recording
    --directory=<path>  the root to walk; the current one else
    --dir <glob>        only directories the glob names (the wish's
                        matching); may stand several times
    --exclude-dir <glob>  not the directories the glob names; with
                        '--dir', the LAST one matching decides (grep's
                        rule)
    -c "<command line>" start the program of <command line> in every
                        test directory, instead of a target; no shell
    --help              this text

EXIT STATUS
    0    phase one accepted; every planned call executed
    1    a refusal, a fault, or a call not executed
    2    the command line cannot be read
    3    no directory below the root binds any target -- or, under
         '-c', holds any test"""


def main(argv=None, write=None):
    """
    RETURN: E_ExitCode, the exit status (E-1): OK where phase one
            accepted and every planned script was found and executed,
            FAULT where a refusal, a fault or a non-execution stands,
            REFUSED where the command line cannot be read, EMPTY where
            no directory below the root binds any target.

    'write' takes one line at a time; 'print' where none is given, so
    a test may capture the face without a process.
    """
    if write is None: write = print
    if argv  is None: argv  = sys.argv[1:]

    arguments = _read_command_line(argv, write)
    if arguments is None:          return E_ExitCode.REFUSED
    if arguments == "help":        return E_ExitCode.OK
    #  A DIRECTORY THAT IS NOT IS REFUSED, as 'hwut.run' refuses it; and
    #  '-c', which walks the TEST directories as 'hwut.run' walks them,
    #  needs the tree's boundary as 'hwut.run' does. A target needs none:
    #  it is bound by a directory's own 'hwut.conf'. MEASURED before: '-c'
    #  died in a traceback (FileNotFoundError, RootConfMissing out of the
    #  walk); a target in a directory that is not was answered "no
    #  directory below 'nowhere' binds any target".
    if not os.path.isdir(arguments["directory"]):
        write("REFUSED: the directory '%s' does not exist"
              % shown_path(arguments["directory"]))
        return E_ExitCode.REFUSED
    if arguments["command"] is not None:
        try:
            root_conf_directory(arguments["directory"])
        except RootConfMissing as error:
            write("REFUSED: %s" % error)
            return E_ExitCode.REFUSED

    places = CTargetPlaces(arguments["wish"], write)
    if arguments["command"] is not None:
        plan = _test_directory_plan(arguments)
        if not plan:
            write("no directory below '%s' holds any test."
                  % arguments["directory"])
            return E_ExitCode.EMPTY
        return _phase_two(arguments, plan, 0, write, places)

    plan, refusal_list, skipped_n, empty_f = _phase_one(arguments, places)
    for line in refusal_list:
        write(line)
    if refusal_list:
        write("REFUSED: nothing has run.")
        return E_ExitCode.FAULT
    if empty_f:
        write("no directory below '%s' binds any target."
              % arguments["directory"])
        return E_ExitCode.EMPTY

    return _phase_two(arguments, plan, skipped_n, write, places)


def _read_command_line(argv, write):
    """
    RETURN: dict,   the read command line -- target, passed-through
                    arguments, options, root directory.
            "help", '--help' stood before the target name.
            None,   the command line cannot be read (refusal written).

    Everything before the first bare token is this service's
    vocabulary; the bare token is the target; everything after it is
    passed through untouched.

    THE WISH'S WORDS ARE THE WISH'S: '--dir', '--exclude-dir' and
    '--no-bubbles' are read by 'parse_wish', before the target only
    ('operand_ends_f') -- everything after the target belongs to the
    SCRIPT, argv-style and untouched, this face's oldest law. The two
    dir words are decided in command-line order by grep's rule
    (services E-15). Every other wish word is left to this reader,
    which refuses it as it refuses any word it does not know.
    """
    try:
        wish, argv = parse_wish(argv, take_tuple=_WISH_TAKE_TUPLE,
                                operand_ends_f=True)
    except WishError as error:
        write("REFUSED: %s" % error); write(USAGE)
        return None
    result = {"target": None, "pass_through": [], "ignore_f": False,
              "default": None, "quiet_f": False,
              "directory": ".", "dir_tuple": wish.dir_tuple,
              "dir_rule_tuple": wish.dir_rule_tuple,
              "command": None, "wish": wish,
              "boundary_f": wish.no_bubbles_f}
    i = 0
    while i < len(argv):
        argument = argv[i]
        if   argument == "--help":
            from ._core import man_page
            write(man_page("hwut.execute", HELP, usage=USAGE))
            return "help"
        elif argument in ("-i", "--ignore"):  result["ignore_f"] = True
        elif argument in ("-q", "--quiet"):   result["quiet_f"]  = True
        elif argument.startswith("--default="):
            value = argument[len("--default="):]
            #  A CALL, AS A TARGET IS (intend/65).
            from ..engine.orchestrator.exploration.validator \
                 import call_fault, COMMAND
            said = call_fault("--default", value, COMMAND)
            if said is not None:
                write("REFUSED: %s" % said)
                write(USAGE)
                return None
            result["default"] = (value,)
        elif argument.startswith("--directory="):
            result["directory"] = argument[len("--directory="):]
        elif argument == "-c":
            i += 1
            if i >= len(argv):
                write("REFUSED: '-c' stands without a command line")
                write(USAGE)
                return None
            result["command"] = argv[i]
            if i + 1 < len(argv):
                write("REFUSED: '-c' runs its command line and nothing "
                      "follows it: '%s'" % argv[i + 1])
                write(USAGE)
                return None
            return _command_checked(result, write)
        elif argument.startswith("-") or argument.startswith("+"):
            write("REFUSED: unknown option '%s'" % argument)
            write(USAGE)
            return None
        else:
            result["target"]       = argument
            result["pass_through"] = list(argv[i+1:])
            return result
        i += 1
    write("REFUSED: no target named, and no '-c'")
    write(USAGE)
    return None


def _command_checked(result, write):
    """
    RETURN: dict, 'result' where the options beside '-c' belong to it.
            None, where one belongs to a TARGET -- '--default' --
                  (refusal written).
    """
    if result["default"]:
        write("REFUSED: '--default' belongs to a target, not to '-c'")
        write(USAGE)
        return None
    #  NO SHELL (intend/59 N-2, o-5 ruled 2026-12-17): the line's syntax
    #  is read HERE, before the walk -- a refusal costs zero executions.
    try:
        command_line.word_list(result["command"])
    except command_line.CommandRefused as refusal:
        for i, text in enumerate(str(refusal).splitlines()):
            write(("REFUSED: '-c': %s" if i == 0 else "         %s")
                  % text.strip())
        return None
    return result


def _test_directory_plan(arguments):
    """
    RETURN: list, (directory, None, None) per TEST DIRECTORY below the
            root -- every directory hwut finds tests in, walked as
            'hwut.run' walks them -- that '--dir' leaves standing, walk
            order.
    """
    wanted_f = _wanted_f_of(arguments["dir_rule_tuple"])
    return [(relative, None, None)
            for relative, _result in explore_tree_stream(
                                         arguments["directory"],
                                         boundary_f=arguments["boundary_f"])
            if wanted_f(relative.replace(os.sep, "/"))]


def _phase_one(arguments, places):
    """
    RETURN: [0] list, the plan: (directory, chain, values) per
                participating directory, walk order -- 'chain' the target's
                calls as written ('$( ... )' each), 'values' (CValues) what
                the names in them stand for by 'places' (CTargetPlaces),
                None where they name none; the directories skipped under
                '-i' are not in it.
            [1] list[str], the refusal lines; non-empty refuses the
                COMPLETE execution.
            [2] int, the directories skipped under '-i'.
            [3] bool, True where no directory binds any target.

    A directory PARTICIPATES where its 'hwut.conf' binds any target;
    definition is membership. Per directory the target is bound and the
    program of its FIRST call found. '-i' turns any refusal of a
    directory, absence included, into a skip.
    """
    root         = arguments["directory"]
    name         = arguments["target"]
    plan         = []
    refusal_list = []
    skipped_n    = 0
    found_any_f  = False

    wanted_f = _wanted_f_of(arguments["dir_rule_tuple"])
    for relative in _walk(root, arguments.get("boundary_f", False)):
        if not wanted_f(relative): continue
        directory = os.path.normpath(os.path.join(root, relative))
        text      = finder.conf_text(directory)
        if text is None: continue
        conf_name = "%s/%s" % (relative, finder.CONF_NAME)
        spec, _app_db, fault_list = reader.read_conf(text, conf_name)
        if fault_list:
            refusal_list.extend(str(fault) for fault in fault_list)
            continue
        if not spec.target_db: continue
        found_any_f = True

        chain = spec.target_db.get(name)
        if chain is None and arguments["default"] is not None:
            chain = arguments["default"]
        if chain is None:
            if arguments["ignore_f"]:
                skipped_n += 1
                continue
            refusal_list.append(
                "REFUSED: %s: target '%s' is not bound"
                % (relative, name))
            continue

        values, reason = places.settled(directory, chain)
        if reason is None:
            reason = _first_call_refusal(directory, chain, values)
        if reason is not None:
            if arguments["ignore_f"]:
                skipped_n += 1
                continue
            refusal_list.append("REFUSED: %s: %s" % (relative, reason))
            continue
        plan.append((relative, chain, values))

    return plan, refusal_list, skipped_n, not found_any_f


def _phase_two(arguments, plan, skipped_n, write, places):
    """
    RETURN: E_ExitCode -- OK where every planned call executed,
            FAULT where one did not: its lock was held, a tool it names
            did not start, or its execution failed. However a call EXITED
            never decides. What 'places' launched is shut down.

    Each directory runs under its DirectoryLock; cwd is the directory;
    the environment is inherited unchanged; the passed-through
    arguments are the one channel this service adds.
    """
    root        = arguments["directory"]
    failed_list = []
    try:
        executed_n = sum([_directory_run(arguments, root, planned, places,
                                         failed_list, write)
                          for planned in plan])
    finally:
        places.shut()

    for line in failed_list:
        write("FAILED: %s" % line)
    write("directories: %d  executed: %d  skipped: %d"
          % (len(plan) + skipped_n, executed_n, skipped_n))
    return E_ExitCode.FAULT if failed_list else E_ExitCode.OK


def _directory_run(arguments, root, planned, places, failed_list, write):
    """
    RETURN: bool, True where every call planned for one directory --
                  'planned', (directory below 'root', chain, values) -- was
                  started, under the directory's lock;
                  False, else: why is appended to 'failed_list'.
    """
    relative, chain, values = planned
    directory = os.path.normpath(os.path.join(root, relative))
    down      = places.down_text(directory)
    if down is not None:
        failed_list.append("%s: cannot execute '%s': %s"
                           % (relative, chain[0], down))
        return False
    lock = DirectoryLock(directory)
    if lock.acquire() is False:
        failed_list.append("%s: another live run holds the directory"
                           % relative)
        return False
    try:
        if arguments["command"] is not None:
            #  ONE PROGRAM AND ITS ARGUMENTS, resolved per directory
            #  ('env.path', PATH; a relative name from the directory).
            call_list = [(arguments["command"], arguments["command"], [])]
        else:
            call_list = [(call_line(element), element,
                          arguments["pass_through"] if i == 0 else [])
                         for i, element in enumerate(chain)]
        return _chain_run(relative, directory, call_list, values,
                          arguments["quiet_f"], failed_list, write)
    finally:
        if lock.taken: lock.release()


def _spec_of(directory):
    """RETURN: DirectorySpec, what governs 'directory' -- every conf from
    the root down to it folded ('tree_explorer.ascended_spec'); None where
    it cannot be read, and the script's caps are then the default."""
    try:
        above = ascended_spec(directory)[0]
        text  = finder.conf_text(directory)
        if text is None: return above
        own, _, _ = reader.read_conf(text, finder.CONF_NAME)
        return above if own is None else inherited_spec(above, own)
    except Exception:                                    # noqa: BLE001
        return None


def _wanted_f_of(rule_tuple):
    """
    RETURN: callable, taking a root-relative directory and answering
            whether the directory rules want it -- the wish's own
            matching and grep's order rule ('task_list_query'), so a
            person who learnt them on 'hwut.run' has learnt them here.
    """
    return lambda relative: not dir_ruled_out_f(relative, rule_tuple)


def _walk(root, boundary_f=True):
    """
    YIELD: [0] str  one directory below 'root', root-relative,
                    '/'-separated, '.' for the root itself -- sorted
                    order, names beginning '.' passed over.
    """
    yield "."
    for here, directory_list, _file_list in os.walk(root):
        #  WHERE hwut DOES NOT ITERATE (exploration R-85): a marked
        #  directory, a test directory's 'TMP' and 'OUT'.
        directory_list[:] = entered(here, directory_list, boundary_f)
        for name in directory_list:
            relative = os.path.relpath(os.path.join(here, name), root)
            yield relative.replace(os.sep, "/")


def _first_call_refusal(directory, chain, values):
    """
    RETURN: str,  why the target 'chain' cannot start in 'directory', the
                  names in it standing for what 'values' says: its first
                  call's program is not found ('command.argv'), or a call
                  cannot be started as stated;
            None, where the first call's program is found.
    """
    try:
        line_list = [call_line(element) for element in chain]
        for line in line_list: command_line.word_list(line)
        command_line.argv(line_list[0], directory, values=values)
    except command_line.CommandRefused as refusal:
        return " ".join(part.strip() for part in str(refusal).splitlines())
    return None


def _chain_run(relative, directory, call_list, values, quiet_f, failed_list,
               write):
    """
    RETURN: bool, True where every call of 'call_list' was started --
            (line, shown, appended words) each, the names in it standing
            for what 'values' says, in order, under the
            directory's caps; a non-zero exit ends the chain, and is
            reported, never a failure. False where one could not be
            started (its line appended to 'failed_list').
    """
    for line, shown, appended_list in call_list:
        try:
            argv = command_line.argv(line, directory, values=values) \
                   + list(appended_list)
        except command_line.CommandRefused as refusal:
            failed_list.append("%s: cannot execute '%s': %s"
                               % (relative, shown,
                                  str(refusal).splitlines()[-1].strip()))
            return False
        #  SUPERVISED, AS EVERY SCRIPT OF THE TREE (B-17): under the
        #  directory's 'script_caps' -- its own 'hwut.conf' folded over
        #  what flows down to it.
        process = spawn(argv, cwd=directory,
                        config=script_config_of(_spec_of(directory)))
        if not process.launched_f():
            failed_list.append("%s: cannot execute '%s': %s"
                               % (relative, shown, process.stderr.strip()))
            return False
        if process.returncode is None:
            failed_list.append("%s: '%s' ended by the supervisor: %s"
                               % (relative, shown,
                                  process.containment.name[len("FAIL_"):]
                                  .lower().replace("_", " ")))
            return False
        if not quiet_f:
            write(":: %s: %s [exit %d]" % (relative, shown,
                                          process.returncode))
            if process.stdout: write(process.stdout.rstrip("\n"))
            if process.stderr:
                write("-- stderr --")
                write(process.stderr.rstrip("\n"))
        if process.returncode != 0: break
    return True


if __name__ == "__main__":
    #  A TERMINAL SIGNAL IS AN ENDING, NOT A CRASH (E-55).
    from ._exit import guarded
    sys.exit(guarded("hwut.execute", main, sys.argv[1:]))
