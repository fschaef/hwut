"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE 'hwut.config.ignore' COMMAND LINE -- the answer to the run's
         closing NOTE (X-SILENT). A file carrying no 'hwut { }' and named
         under no 'apps' is no test application; where it is a HELPER,
         this face says so once and for good, by writing the file's name
         into its directory's 'hwut.conf' under 'ignore'.

    hwut.config.ignore <path>...   whitespace separated, relative to
                                   where you stand
    --wishlist <file>              the file's lines as paths, read as every
                                   '--wishlist' is: '#' comments and blanks
                                   dropped, './' meaning the file's own
                                   directory. May stand several times.
    --wallflowers                  every wallflower list below here
                                   ('**/TMP/wallflowers.txt', the run's
                                   NOTE): all of them ignored, and each
                                   list removed once its files are
    --dont-ask                     write without showing and asking
    --help                         this text

THE AUTHOR'S FILE STAYS THE AUTHOR'S (E-48). Only the 'ignore' key is
touched: every other key, every comment and the whole layout are left as
they stand. Paths are grouped by directory, one 'hwut.conf' written per
directory, and a name already ignored is not written twice. Where no
'hwut.conf' stands, one is written holding the block and nothing else.

A path naming a directory, or naming a file that does not exist, is
REFUSED by name and nothing is written for that directory: an ignore
entry for a file nobody can see would be a lie that never expires.
______________________________________________________________________________
"""
import os
import sys

from   ..._exit  import E_ExitCode, guarded
from   ...lib.wallflowers                import (wallflower_list_paths,
                                                  WALLFLOWERS_GLOB)
from hwut.auxiliary.shown_path import shown_path
from ....engine.orchestrator.plan.wish import (wishlist_target_tuple,
                                                  WishError)


USAGE = ("usage: hwut.config.ignore [<path>...] [--wishlist <file>]...\n"
         "                          [--wallflowers] [--dont-ask] [--help]")


def _entry_text(name_list):
    """RETURN: str, the 'ignore' block as it is written into a
              'hwut.conf' that holds none -- the names in the order
              given, one statement, nothing else.
    """
    return ("hwut {\n    ignore: [%s]\n}\n"
            % ", ".join('"%s"' % name for name in name_list))


def _ignored_set_of(text):
    """RETURN: set, the names an existing 'ignore: [...]' already holds;
              empty where the file states none.

    Read as text, not as a parse tree: this face must put a name back
    where the author wrote his, and a re-rendered file would lose his
    comments and his layout.
    """
    start = text.find("ignore")
    if start < 0: return set()
    open_i = text.find("[", start)
    close_i = text.find("]", open_i)
    if open_i < 0 or close_i < 0: return set()
    return {word.strip().strip('",\' ')
            for word in text[open_i + 1:close_i].split(",")
            if word.strip()}


def _amended(text, name_list):
    """RETURN: str,  'text' with 'name_list' added to its 'ignore' key --
                     the key extended where it stands, a new key beside
                     the other directory keys where it does not.
              None, where the file holds no 'hwut { ... }' block to
                     extend, so the caller may refuse rather than guess.

    The amending is 'exploration/amend.py''s, shared with every face that
    writes into an author's file.
    """
    from ....engine.orchestrator.exploration import amend
    ignored = _ignored_set_of(text)
    fresh   = [name for name in name_list if name not in ignored]
    if not fresh: return text
    container = amend.conf_container(text)
    if container is None: return None
    return amend.list_extend(text, container, "ignore", fresh)


def do(path_list, ask_f=True, write=print, ask=input):
    """
    RETURN: E_ExitCode.OK,      every named file is ignored by its
                                directory now -- written, or standing
                                there already.
            E_ExitCode.REFUSED, a path names no file that stands, or a
                                'hwut.conf' holds no block to extend, or
                                the answer to the question was no.

    'path_list' as the run's NOTE prints them: relative to where the
    caller stands. Grouped by directory, one file written per directory.
    """
    if not path_list:
        write("REFUSED: 'hwut.config.ignore' names no path")
        write(USAGE)
        return E_ExitCode.REFUSED
    group_db = {}
    for path in path_list:
        #  A LIST'S './' IS A PLACE, not the reader's standpoint: shown
        #  as seen from here, like every other path this face names.
        if os.path.isabs(path): path = shown_path(os.path.relpath(path))
        if not os.path.isfile(path):
            write("REFUSED: '%s' is no file that stands" % path)
            return E_ExitCode.REFUSED
        directory, name = os.path.split(path)
        group_db.setdefault(directory or ".", []).append(name)

    plan_list = []
    for directory in sorted(group_db):
        conf_path = os.path.join(directory, "hwut.conf")
        name_list = sorted(set(group_db[directory]))
        if os.path.exists(conf_path):
            text = open(conf_path, encoding="utf-8").read()
            amended = _amended(text, name_list)
            if amended is None:
                write("REFUSED: '%s' holds no 'hwut { ... }' block to "
                      "extend" % conf_path)
                return E_ExitCode.REFUSED
            #  THE PLAN NAMES WHAT IS WRITTEN: a name already ignored is
            #  neither written nor said.
            ignored   = _ignored_set_of(text)
            name_list = [name for name in name_list if name not in ignored]
        else:
            amended = _entry_text(name_list)
        if not os.path.exists(conf_path) or amended != text:
            plan_list.append((conf_path, amended, name_list))

    if not plan_list:
        write("Nothing to do: every name stands under 'ignore' already.")
        return E_ExitCode.OK
    for conf_path, _, name_list in plan_list:
        write("%s:  ignore %s" % (shown_path(conf_path), " ".join(name_list)))
    if ask_f:
        answer = ask("write? [y/N] ")
        if answer.strip().lower() not in ("y", "yes"):
            write("Nothing written.")
            return E_ExitCode.REFUSED
    for conf_path, amended, _ in plan_list:
        with open(conf_path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(amended)
    return E_ExitCode.OK


def main(argv):
    """RETURN: E_ExitCode, as 'do' gives it; REFUSED where the command
               line itself is not understood or a list cannot be read.
    """
    if "--help" in argv:
        write = print
        from ..._core import man_page
        write(man_page("hwut.config.ignore",
                       __doc__.split("PURPOSE:", 1)[1].rstrip(),
                       usage=USAGE))
        return E_ExitCode.OK
    ask_f         = True
    wallflowers_f = False
    path_list     = []
    list_path_list = []
    word_list     = argv[1:]
    i = 0
    while i < len(word_list):
        word = word_list[i]; i += 1
        if   word == "--dont-ask":          ask_f = False
        elif word == "--wallflowers":       wallflowers_f = True
        elif word == "--wishlist":
            if i >= len(word_list):
                print("REFUSED: '--wishlist' stands without a file")
                print(USAGE)
                return E_ExitCode.REFUSED
            list_path_list.append(word_list[i]); i += 1
        elif word.startswith("--wishlist="):
            list_path_list.append(word[len("--wishlist="):])
        elif word.startswith("-"):
            print("REFUSED: '%s' is no option of 'hwut.config.ignore'"
                  % word)
            print(USAGE)
            return E_ExitCode.REFUSED
        else:
            path_list.append(word)
    wallflower_list = list(wallflower_list_paths(".")) if wallflowers_f \
                      else []
    if wallflowers_f and not wallflower_list:
        print("Nothing to do: no '%s' stands below here."
              % WALLFLOWERS_GLOB)
        if not path_list and not list_path_list: return E_ExitCode.OK
    for list_path in list_path_list + wallflower_list:
        try:
            path_list.extend(wishlist_target_tuple(list_path))
        except WishError as error:
            print("REFUSED: %s" % error)
            return E_ExitCode.REFUSED
    status = do(path_list, ask_f=ask_f)
    #  A LIST SETTLED IS A LIST GONE: its files are ignored now, so it
    #  names no wallflower any more.
    if status is E_ExitCode.OK:
        for list_path in wallflower_list:
            os.remove(list_path)
            print("removed: %s" % shown_path(os.path.relpath(list_path)))
    return status


if __name__ == "__main__":
    sys.exit(guarded("hwut.config.ignore", main, sys.argv))
