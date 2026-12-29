"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: WHAT A CASE NEEDS, as it is written: the tools it states, and those
         that its calls name. Who has them is 'place.py's to say.

    case_required_tuple(...)          a case, beyond its directory
    application_required_tuple(...)   what all its choices share
    handler_required_tuple(...)       a handler, beyond its directory
    preparing_required_tuple(...)     the handlers that run before a case
    call_text_list(...)               what starts the case
    path_tuple_of(texts)              the tools that tool calls name
    line_text_of(call)                the line inside a call of a handler
______________________________________________________________________________
"""
from ....auxiliary.hwucon_facade import CText, call_line, tool_path_of


def case_required_tuple(app_set, test, choice):
    """
    RETURN: tuple of str, the tools the case 'test' 'choice' of 'app_set'
            needs beyond its directory's: its application's, those the
            choice states itself (intend/63 H-25), and the paths that its
            tool calls name -- A REFERENCE STATES THE NEED (spec/85 3.3);
            empty where there are none, or 'test' is no application of
            'app_set'.
    """
    own = application_required_tuple(app_set, test)
    app = app_set.app_db.get(test)
    parameters = None if app is None else app.choice_db.get(choice)
    return tuple(dict.fromkeys(own + (getattr(parameters, "requires", None)
                                      or ())
                               + named_path_tuple(app_set, test, choice)))


def named_path_tuple(app_set, test, choice):
    """RETURN: tuple of str, the paths of the tools that the tool calls of the
    case 'test' 'choice' name ('call_text_list')."""
    return path_tuple_of(call_text_list(app_set, app_set.app_db.get(test),
                                        choice))


#  THE HANDLERS THAT RUN BEFORE A CASE.
PREPARING_ROLE_TUPLE = ("on_entry", "on_before_test")


def handler_required_tuple(directory_spec, role):
    """RETURN: tuple of str, the tools that the handler 'role' needs beyond
    its directory's: those it states, and those that its tool calls name;
    empty, where 'directory_spec' states no such handler."""
    handler = (directory_spec.handler_db or {}).get(role)
    command = getattr(directory_spec, role, None)
    if isinstance(command, str): command = (command,)
    return tuple(dict.fromkeys(
        (() if handler is None else tuple(handler.tools))
        + path_tuple_of(map(line_text_of, command or ()))))


def preparing_required_tuple(app_set):
    """RETURN: tuple of str, the tools of the handlers of the directory of
    'app_set' that run before a case: WHAT PREPARES A CASE, IT NEEDS (ruled
    2026-12-28, 10:01: a dependency failure is no result; book D-121)."""
    spec = getattr(app_set, "directory_spec", None)
    return () if spec is None else tuple(dict.fromkeys(
        tool for role in PREPARING_ROLE_TUPLE
        for tool in handler_required_tuple(spec, role)))


def path_tuple_of(text_iterable):
    """RETURN: tuple of str, the path of every tool call among the lines
    'text_iterable' of CText, each once."""
    return tuple(dict.fromkeys(
        path for text in text_iterable
        for path in [tool_path_of(text.raw)] if path is not None))


def line_text_of(call):
    """RETURN: CText, the line inside the one call 'call' of a handler or a
    target, a tool call as 'call_line' answers it; 'call' itself, where it is
    none."""
    line = call_line(call)
    return CText(call if line is None else line)


def application_required_tuple(app_set, test):
    """
    RETURN: tuple of str, the tools the APPLICATION 'test' of 'app_set'
            needs: those of its language ('language-setup') and those of
            its header, its choices' own left out; empty where there are
            none, or 'test' is no application of 'app_set'.
    """
    app = app_set.app_db.get(test)
    if app is None: return ()
    language_db = getattr(getattr(app_set, "directory_spec", None),
                          "language_setup", None) or {}
    setup = language_db.get(app.language)
    return tuple(dict.fromkeys((() if setup is None else setup.tools)
                               + tuple(getattr(app.root, "requires", None)
                                       or ())))


def built_f(app):
    """RETURN: bool, True where the application 'app' states a build; False,
    where 'app' is None: it is no application."""
    return app is not None and any(p is not None and p.build is not None
               and p.build.framework is not None
               for p in (app.root, *app.choice_db.values()))


def call_text_list(app_set, app, choice):
    """
    RETURN: list of CText, what starts the case 'choice' of the application
            'app' (None: it is none): its 'execute', else the interpreter of
            its language, where it is not built. Asked for the application
            itself (choice None beside choices): of each of them.
    """
    if app is None: return []
    setup = (getattr(getattr(app_set, "directory_spec", None),
                     "language_setup", None)
             or {}).get(app.language)
    interpreter = None if setup is None or built_f(app) else setup.interpreter
    if choice is None and None not in app.choice_db:
        parameters_list = list(app.choice_db.values())
    else:
        parameters_list = [app.choice_db.get(choice) or app.root]
    text_list = [parameters.execute if parameters.execute is not None
                 else None if interpreter is None else CText(interpreter)
                 for parameters in parameters_list]
    return [text for text in text_list if text is not None]
