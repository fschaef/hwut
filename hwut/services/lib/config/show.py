"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE 'hwut.config.show' COMMAND LINE -- what the framework READ. It
         checks the syntax, resolves the defaults, and prints the
         complete configuration as a tree (R-29, P-16); what an author
         wrote he can read himself.

    hwut.config.show                   the whole directory: 'hwut.conf' first,
                                then every test application
    hwut.config.show <source file>     one file's specification
    --no-default                drop every value nobody stated
    --provenance                name the place of every stated value
    --gnu                       name it as 'file:line:column'
    --variant=<NS>.<NAME>[,...] the configuration as it reads for these
                                variants
    --directory=<path>          where to read; the current one else
    --root-conf-template        the 'HWUT_ROOT/setup.conf' the boundary face
                                would write -- the language table
                                (E-25) -- for pasting into a root conf
                                placed by hand; reads nothing
    --get requirements.source       ONE VALUE, for a script and for hwurq
                                (spec/47 s47-4): the ABSOLUTE path of the
                                file of requirement ids governing the
                                directory -- the nearest root's
                                'requirements.source', 'requirement_db.csv'
                                beside 'HWUT_ROOT/setup.conf' where it
                                names none; whether it stands or not
    --help                      this text

The plan -- what the framework INTENDS -- is 'hwut.plan', a face of its
own. Faults print before the tree and set the exit status; a file whose
specification carries a fault yields its faults and no tree, since
exploration refuses rather than guesses.
______________________________________________________________________________
"""
import os
import sys

from ....engine.orchestrator.exploration.hwut_parse import (text_of_directory,
                                                              text_of_file)
from   hwut.engine.orchestrator.exploration.tree_explorer \
                                                      import (RootConfMissing,
                                                              root_conf_directory)
from ....engine.orchestrator.plan.label import exclusive_set
from ..labels import _file
from hwut.auxiliary.shown_path import shown_path
from ....auxiliary.command import (variants_selected, variants_idle_note,
                                    VariantRefused)
from ....engine.bookkeeper.api import (Bookkeeper,
                                                              TestIdFault)
from   ..._exit                                       import E_ExitCode
from   ..._target                                     import entered


USAGE = "usage: hwut.config.show [<source file>] [--no-default] " \
        "[--provenance] [--gnu] [-v|--verbose] " \
        "[--variant=<ns.name,...>] [--directory=<path>] | " \
        "hwut.config.show --root-conf-template | " \
        "hwut.config.show --get requirements.source [--directory=<path>]"

HELP = """hwut.config.show -- the configuration the framework READ

    hwut.config.show                   the whole directory: 'hwut.conf' first,
                                then every test application as a tree
    hwut.config.show <source file>     one file's specification
    hwut.config.show --show-ids        the TEST REGISTER: every registered
                                application and choice with its id;
                                a registered application whose file
                                is ABSENT is marked VANISHED

OPTIONS
    --show-ids          print the register instead of the tree
    --no-default        drop every value nobody stated, leaving what
                        somebody chose
    -v, --verbose       write the NULL parameters too. Absent, a null
                        is not written -- "nothing set here" is what
                        every unwritten line already says -- and a
                        scope ('build', 'caps') whose every member is
                        null is not written either
    --provenance        name the place of every stated value -- the
                        file and the line it stands on
    --gnu               name it in the GNU error format,
                        'file:line:column', which an editor jumps to
    --variant=<NS>.<NAME>[,...]
                        the configuration as it reads for these variants:
                        '--variant=OPT.O3' applies '@OPT.O3 { ... }'
    --directory=<path>  the directory to read; the current one else
    --get requirements.source
                        one value: the absolute path of the file of
                        requirement ids governing the directory (spec/47),
                        whether it stands or not -- a reader of the
                        configuration needs no reader of its own
    --help              this text

What is shown is what the framework READ -- syntax checked, defaults
resolved -- not what was written. A specification carrying a fault
yields its faults and no tree. The printed form is the specification
language itself and can be read back (R-50).

The TEST PLAN -- what the framework intends to run -- is the service
'hwut.plan'.

EXIT STATUS
    0    nothing refused, no fault met
    1    a fault was met
    2    the command line cannot be read"""


def show_register(directory, write):
    """
    RETURN: E_ExitCode, OK -- also for an EMPTY register, which is a
            fresh directory and not a fault. FAULT where the register
            file itself cannot be read.

    Prints every registered application '[id] name', its choices
    beneath as '[id.id] choice'. A registered application whose FILE
    IS ABSENT is marked VANISHED: it left without 'hwut.remove', and
    healing is a service, never a guess.
    """
    try:
        bookkeeper = Bookkeeper(directory)
        roster     = bookkeeper.roster()
    except TestIdFault as fault:
        write("FAULT: %s" % fault)
        return E_ExitCode.FAULT

    write("==[ TEST REGISTER ]%s" % ("=" * 59))
    if not roster:
        write("(empty -- an id is born at first accept)")
        return E_ExitCode.OK

    vanished_db = dict(bookkeeper.vanished())
    for app_id, name, choice_tuple in bookkeeper.app_iterable():
        mark = "   VANISHED: no such file" \
               if app_id in vanished_db else ""
        write("[%i] %s%s" % (app_id, name, mark))
        for choice_id, choice in choice_tuple:
            write("    [%i.%i] %s" % (app_id, choice_id, choice))
    return E_ExitCode.OK


def labels_line_tuple(directory, name):
    """
    RETURN: [0] tuple[str], the '==[ LABELS ]' section for the tests
                of 'directory' -- of the one file 'name', where one is
                named -- each entry as the labels file states it, THE
                SILENT ONES MARKED: the failure mode of every label
                mechanism is a test that silently does not run, and a
                person looking at a test that seems not to exist must
                find the answer in the first place they look (disc-8).
                Empty where no entry concerns what is shown -- the
                feature unused costs no line of output.
            [1] str | None, the fault where 'HWUT_ROOT/labels.txt' cannot
                be read; the section is then the fault's alone.

    NO BOUNDARY, NO SECTION: 'hwut.config.show' works on a bare directory,
    and a tree without a root conf can hold no labels file.
    """
    try:
        boundary = root_conf_directory(directory)
    except RootConfMissing:
        return (), None
    if not os.path.isfile(_file.file_path(boundary)):
        return (), None
    try:
        entry_db = _file.read_entry_db(boundary)
    except _file.LabelFileError as error:
        return (), "FAULT: %s" % error

    where = shown_path(os.path.relpath(os.path.abspath(directory), boundary))
    where = "" if where == "." else where.replace(os.sep, "/")
    def local_f(key):
        head, _, tail = key[0].rpartition("/")
        return head == where and (name is None or tail == name)
    key_list = sorted((key for key in entry_db if local_f(key)),
                      key=_file.sort_key)
    if not key_list: return (), None

    line_list = ["==[ LABELS ]%s" % ("=" * 66)]
    shown = [("%s%s" % (key[0].rpartition("/")[2],
                        "" if key[1] is None else " %s" % key[1]),
              entry_db[key])
             for key in key_list]
    width = max(len(target) for target, _ in shown)
    for target, label_set in shown:
        line = "%-*s : %s" % (width, target,
                              " ".join(sorted(label_set)))
        exclusive = sorted(exclusive_set(label_set))
        if exclusive:
            line += "   -- EXCLUSIVE: runs only where %s named" \
                    % ("'%s' is" % exclusive[0] if len(exclusive) == 1
                       else "%s are" % " and ".join("'%s'" % name
                                                     for name in exclusive))
        line_list.append(line)
    return tuple(line_list), None


#  THE KEYS '--get' ANSWERS: one, today (spec/47 s47-4).
GET_KEY_TUPLE = ("requirements.source",)


def got(argv, write):
    """
    RETURN: E_ExitCode, OK where the one value asked was printed -- for
            'requirements.source' the absolute path of the file of feature
            ids governing '--directory' (the current directory where none
            is named); REFUSED where the key is none '--get' answers, a
            word stands besides, or no root bounds the directory.
    """
    from ....engine.orchestrator.exploration.feature_db import source_of
    i         = argv.index("--get")
    key       = argv[i + 1] if i + 1 < len(argv) else None
    rest      = argv[:i] + argv[i + 2:]
    directory = "."
    for argument in rest:
        if argument.startswith("--directory="):
            directory = argument[len("--directory="):] or "."
        else:
            write("REFUSED: '--get' takes a key and '--directory' alone: "
                  "'%s'" % argument)
            write(USAGE)
            return E_ExitCode.REFUSED
    from hwut.auxiliary.requirement_spelling import (refusal_text,
                                                      successor_of)
    if key is not None and successor_of(key) is not None:
        #  AN OLD SPELLING, REFUSED NAMING THE NEW ONE (intend/64 T-2).
        write("REFUSED: '--get %s': %s" % (key, refusal_text(key)))
        write(USAGE)
        return E_ExitCode.REFUSED
    if key not in GET_KEY_TUPLE:
        write("REFUSED: '--get %s': the keys it answers are %s"
              % (key or "", ", ".join(GET_KEY_TUPLE)))
        write(USAGE)
        return E_ExitCode.REFUSED
    try:
        write(shown_path(source_of(directory)))
    except RootConfMissing as error:
        write("REFUSED: %s" % error)
        return E_ExitCode.REFUSED
    return E_ExitCode.OK


def main(argv=None, write=None):
    """
    RETURN: E_ExitCode, the exit status (E-1): OK where nothing was
            refused and no fault was met, FAULT where one was met,
            REFUSED where the command line itself cannot be read.

    'write' takes one line at a time; 'print' where none is given, so
    a test may capture the face without a process.
    """
    if write is None: write = print

    if argv is None: argv = sys.argv[1:]
    if "--help" in argv:
        from ..._core import man_page
        write(man_page("hwut.config.show", HELP, usage=USAGE))
        return E_ExitCode.OK
    if "--root-conf-template" in argv:
        from ..._boundary import root_conf_text, repository_above
        text = root_conf_text(repository_above(os.getcwd()))
        for line in text.rstrip("\n").split("\n"): write(line)
        return E_ExitCode.OK

    if "--get" in argv:
        return got(argv, write)

    directory  = "."
    variant    = ""
    option_set = set()
    name_list  = []
    for argument in argv:
        if argument.startswith("--directory="):
            directory = argument[len("--directory="):]
        elif argument.startswith("--variant="):
            variant = argument[len("--variant="):]
        elif argument.startswith("-"):
            option_set.add(argument)
        else:
            name_list.append(argument)

    known_set = {"--no-default", "--provenance", "--gnu", "-v", "--verbose",
                 "--show-ids"}
    unknown   = sorted(option_set - known_set)
    if unknown:
        write("REFUSED: unknown option(s): %s" % ", ".join(unknown))
        write(USAGE)
        return E_ExitCode.REFUSED
    #  A TEST NAMED BY PATH IS ENTERED ('services/_target.py', E-47).
    found = entered(name_list, directory, write, USAGE)
    if found is None: return E_ExitCode.REFUSED
    directory, name_list = found
    if len(name_list) > 1:
        write("REFUSED: %d source files named; 'hwut.config.show' reads one, "
              "or the directory" % len(name_list))
        write(USAGE)
        return E_ExitCode.REFUSED

    #  THE VARIANTS FIRST: every reading from here on is made for them
    #  (intend/68).
    try:
        variants_selected(variant, directory)
    except VariantRefused as refusal:
        write("REFUSED: %s" % refusal)
        write(USAGE)
        return E_ExitCode.REFUSED

    if "--show-ids" in option_set:
        return show_register(directory, write)

    no_default_f = "--no-default" in option_set
    provenance_f = "--provenance" in option_set
    gnu_f        = "--gnu"        in option_set
    verbose_f    = "-v" in option_set or "--verbose" in option_set

    if name_list:
        text, fault_list = text_of_file(directory, name_list[0],
                                        no_default_f, provenance_f,
                                        gnu_f, verbose_f, doc_f=True)
    else:
        text, fault_list = text_of_directory(directory,
                                             no_default_f, provenance_f,
                                             gnu_f, verbose_f, doc_f=True)
    for fault in fault_list:
        write(str(fault))
    if text:
        write(text)
    note = variants_idle_note()
    if note is not None: write(note)
    label_line_tuple, label_fault = labels_line_tuple(
        directory, name_list[0] if name_list else None)
    if label_fault is not None:
        write(label_fault)
    for line in label_line_tuple:
        write(line)
    if fault_list or label_fault is not None:
        return E_ExitCode.FAULT
    return E_ExitCode.OK


if __name__ == "__main__":
    #  A TERMINAL SIGNAL IS AN ENDING, NOT A CRASH (E-55).
    from ..._exit import guarded
    sys.exit(guarded("hwut.config.show", main, sys.argv[1:]))
