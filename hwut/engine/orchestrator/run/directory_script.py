"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE DIRECTORY'S HANDLERS, CALLED ONE WAY -- by 'hwut.run' (the
         dispatcher) and by 'hwut.play' alike (services E-207).

    on_entry, on_exit               before the directory's tests / after
    on_before_test, on_after_test   around each test run, told which by
                                    'HWUT_TEST' and 'HWUT_CHOICE' ('' for
                                    none)

A HANDLER IS A CHAIN OF CALLS (intend/65): one '$( <command line> )',
or a list of them, as the validator read and checked it (CmdScheme
COMMANDS). Each is started in the directory WITHOUT A SHELL
('auxiliary/command.py'), one after the other; the first that does not
exit 0 ends the handler. The two variables expand where the line names
them, and stand in the command's environment --

    on_entry       = ["$( make -s fixture.exe )", "$( ./fixture.exe open )"]
    on_before_test = "$( ./fixture.exe check ${HWUT_TEST} ${HWUT_CHOICE} )"

EVERY HANDLER IS SUPERVISED (B-17): under the directory's 'script_caps'
('adapter.script_config_of'). An end other than exit 0 is no verdict
(E-158): the caller says it, and the tests run.
______________________________________________________________________________
"""
from ....auxiliary      import command as command_line
from ....auxiliary.hwucon_facade import call_line
from ...procsitter.api import Procsitter
from .adapter          import script_config_of

FRAME_ROLE_TUPLE  = ("on_entry", "on_exit")
HELPER_ROLE_TUPLE = ("on_before_test", "on_after_test")


def helper_env(app, choice):
    """
    RETURN: dict, the environment that tells 'on_before_test' and
            'on_after_test' which test run they stand around: 'HWUT_TEST'
            the test application's file name, 'HWUT_CHOICE' the choice,
            '' for a test without choices.
    """
    return {"HWUT_TEST": app, "HWUT_CHOICE": choice or ""}


def shown(command):
    """RETURN: str, the handler 'command' (a chain, tuple of its calls as
    written) as the configuration writes it: one call as its string, a
    chain as its list -- '["$( a )", "$( b )"]' -- ready to paste."""
    if isinstance(command, str): return command
    if len(command) == 1:        return command[0]
    import json
    return "[%s]" % ", ".join(json.dumps(element) for element in command)


async def run(directory_spec, directory, command, env=None, place=None):
    """
    RETURN: None, every call of the handler 'command' -- a tuple of
                  '$( <command line> )', as read -- ran to exit 0, in
                  'directory', in order, supervised, no shell, 'env'
                  overlaid and expanding as '${NAME}';
            str, how it ended, or why it did not start, else -- 'exited <n>', the last stderr
                 line beside ('exited <n> -- <line>'); 'ended: <how>'
                 where the supervisor ended it; 'refused: <why>' where
                 a line cannot be started as stated, or a tool it needs is
                 nowhere.

    'place' is (CValues, str): what its '%{call.<tool>}' stand for, and why
    it cannot run, None where it can ('CToolWords.of_handler').
    """
    def refused(refusal):
        return "refused: %s" % " ".join(part.strip() for part
                                        in str(refusal).splitlines())
    values, nowhere = place or (None, None)
    if nowhere is not None: return refused(nowhere)
    if isinstance(command, str): command = (command,)
    try:
        line_list = [call_line(element) for element in command]
    except command_line.CommandRefused as refusal:
        return refused(refusal)
    if None in line_list:
        return refused(command_line.CommandRefused(
            "'%s' states no '$( )'" % shown(command)))
    #  SYNTAX BEFORE ANY EFFECT: a handler one of whose lines cannot be
    #  started as stated runs none of them. A program is RESOLVED only
    #  when its turn comes -- an earlier line may have built it.
    try:
        for line in line_list: command_line.word_list(line)
    except command_line.CommandRefused as refusal:
        return refused(refusal)
    procsitter = Procsitter(script_config_of(directory_spec, env),
                            work_dir=directory)
    for line in line_list:
        try:
            argv = command_line.argv(line, str(directory), call_db=env,
                                     values=values)
        except command_line.CommandRefused as refusal:
            return refused(refusal)
        record = await procsitter.run(argv)
        name   = record.containment.name
        if name == "OK_COMPLETED" and record.exit_code == 0: continue
        if name in ("OK_COMPLETED", "FAIL_COMPLETED"):
            #  WHY, where the script said it: its last line on stderr.
            said = [text.strip() for text in
                    (getattr(record, "stderr_last_100_lines", "") or "")
                    .splitlines() if text.strip()]
            reason = (" -- %s" % said[-1][:100]) if said else ""
            return "exited %s%s" % (record.exit_code, reason)
        return "ended: %s" % name[len("FAIL_"):].lower().replace("_", " ")
    return None
