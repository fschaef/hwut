"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE COMMAND LINE of 'hwucon.to.<name>' and 'hwucon.from.<name>',
         <name> one of json, toml, xml, hocon, csv (README section 15).

    hwucon.to.<name>   [options] [<file>] [-o <file>]   HWUCON -> <name>
    hwucon.from.<name> [options] [<file>] [-o <file>]   <name> -> HWUCON

The text is read from <file>, or from the standard input; the result is
written to the standard output, or to the file '-o' names.

    exit 0   converted
    exit 1   NOT converted, and NOTHING written: every reason stands on
             the standard error, 'error: <where>: <what>', and below it
             '=> <the option that helps>' where one does
    exit 2   the command line is not understood
    exit 3   'hwucon.from.<name>' wrote a text that does not read back to
             the tree it was given: a defect of the converter, said so

'to' WRITES THE COOKED VALUES: templates filled, expressions computed,
'given' gone. 'from' writes values, and under 'hwucon.from.hocon
--substitution=relation' templates and expressions; what it writes reads
back, through the parser, to the same tree -- checked on every run.
Elements of one kind it writes as a folded table (README section 18).
______________________________________________________________________________
"""
import argparse
import sys

from .       import plain
from .       import parser as hwucon
from .to     import WRITER_DB
from .from_  import READER_DB
from .hocon  import hocon_tree

NAME_TUPLE = ("json", "toml", "xml", "hocon", "csv")

#  THE OPTIONS, each where the construct it answers can occur:
#  (direction | None for both, names) -> (flag, choices | None, help)
_OPTION_LIST = [
    ("to",   ("json", "toml", "xml", "hocon", "csv"),
     "--variant", None,
     "<NAMESPACE>.<NAME>: a variant the text is read for, one per namespace, given once per variant -- its '@<NAMESPACE>.<NAME> { }' sections apply, every other disappears; 'none': every section disappears"),
    ("to",   ("json",),
     "--big-integer", ("number", "string"),
     "an integer beyond +-2**53: written as the number it is, or as a string"),
    ("to",   ("toml",),
     "--null", ("omit", "string"),
     "a null: its entry left out, or written \"null\""),
    ("to",   ("csv",),
     "--null", ("empty", "string"),
     "a null: its cell left empty, or written \"null\""),
    ("to",   ("csv",),
     "--root", None,
     "the key whose table is written, where the text states several"),
    ("to",   ("csv",),
     "--row-name", None,
     "elements that have names: the column the names are written into"),
    (None,   ("csv",),
     "--delimiter", ("comma", "semicolon", "tab"),
     "what parts the cells of a line (default: comma)"),
    ("from", ("csv",),
     "--integer", None,
     "<column>[,<column>]...: its cells are integers; the cells of a column no option names are strings"),
    ("from", ("csv",),
     "--float", None,
     "<column>[,<column>]...: its cells are floats"),
    ("from", ("csv",),
     "--boolean", None,
     "<column>[,<column>]...: its cells are 'true' or 'false'"),
    ("from", ("csv",),
     "--empty", ("null",),
     "an empty cell of a column with a type: written null"),
    ("to",   ("xml",),
     "--unwritable", ("drop", "mark"),
     "a character XML 1.0 does not admit: left out, or written U+FFFD"),
    ("from", ("json", "hocon", "csv"),
     "--big-integer", ("float", "string"),
     "an integer beyond 64 bits: written as a float, or as a string"),
    ("from", ("json", "toml", "xml", "hocon", "csv"),
     "--non-finite", ("null", "string"),
     "inf, -inf, nan: written null, or as a string"),
    ("from", ("json", "hocon"),
     "--duplicate", None,
     "a key stated twice: which statement holds"),
    ("from", ("json", "hocon", "csv"),
     "--root", None,
     "a document that is no object: the key it is written under"),
    ("from", ("toml",),
     "--date", ("string",),
     "a date or time: written as a string in ISO 8601"),
    ("from", ("hocon",),
     "--include", ("key", "comment"),
     "'include <file>': written as 'include_<n>: \"<file>\"', or kept as a comment"),
    ("from", ("hocon",),
     "--substitution", ("relation", "value"),
     "'${path}': written as a template or expression naming the key, or as the value it has"),
    ("from", ("hocon",),
     "--unresolved", ("string", "omit"),
     "'${path}' of no key in the text: written as the string \"${path}\", or ('${?path}' only) left out"),
    ("from", ("hocon",),
     "--append", ("value",),
     "'key += item': the list written as it ends up"),
    ("from", ("json", "toml", "xml", "hocon", "csv"),
     "--control", ("drop", "keep"),
     "a control character in a string: left out, or written as it is"),
    ("from", ("json", "toml", "xml", "hocon", "csv"),
     "--key", None,
     "<old>=<new>: the empty key, which HWUCON cannot state, written under another name; may be given more than once"),
]


def parser_of(direction, name):
    """RETURN: argparse.ArgumentParser of 'hwucon.<direction>.<name>',
    with the options of that format alone."""
    other  = "HWUCON text -> %s" if direction == "to" else "%s -> HWUCON text"
    parser = argparse.ArgumentParser(
        prog="hwucon.%s.%s" % (direction, name),
        description=other % name.upper() + ". Reads <file> or the standard "
        "input, writes the standard output or '-o <file>'. Exit 1 and no "
        "output where the text does not convert: each reason names the "
        "option that helps.")
    parser.add_argument("file", nargs="?", help="the text to read (default: the standard input)")
    parser.add_argument("-o", "--output", metavar="<file>", help="where the result is written (default: the standard output)")
    for d, name_tuple, flag, choice_tuple, help_text in _OPTION_LIST:
        if d not in (direction, None) or name not in name_tuple: continue
        if flag == "--key":
            parser.add_argument(flag, action="append", default=[], metavar="<old>=<new>", help=help_text)
        elif flag in ("--integer", "--float", "--boolean"):
            parser.add_argument(flag, action="append", metavar="<column>,...", help=help_text)
        elif flag == "--row-name":
            parser.add_argument(flag, metavar="<column>", help=help_text)
        elif flag == "--variant":
            parser.add_argument(flag, action="append", default=None, metavar="<NAMESPACE>.<NAME>|none", help=help_text)
        elif flag == "--duplicate":
            parser.add_argument(flag, help=help_text, choices=("last",) if name == "hocon" else ("first", "last"))
        elif choice_tuple is None:
            parser.add_argument(flag, metavar="<key>", help=help_text)
        else:
            parser.add_argument(flag, choices=choice_tuple, help=help_text)
    return parser


def option_of(direction, name, argument_list):
    """RETURN: argparse.Namespace, the command line read: every option of
    '_OPTION_LIST' an attribute (None where not given or not this
    format's), 'key_db' the renamings of '--key'.
    RAISES: SystemExit(2), the command line is not understood."""
    parser = parser_of(direction, name)
    option = parser.parse_args(argument_list)
    for _, _, flag, _, _ in _OPTION_LIST:
        attribute = flag[2:].replace("-", "_")
        if not hasattr(option, attribute): setattr(option, attribute, None)
    option.key_db = {}
    for pair in option.key or []:
        old, sign, new = pair.partition("=")
        if not sign or new in plain.UNWRITABLE_KEY_SET:
            parser.error("'--key %s': <old>=<new>, <new> a key HWUCON can state" % pair)
        option.key_db[old] = new
    return option


def reported(refused_list, write):
    """RETURN: int, 1. Every refusal written: 'error: <what>', and below it
    '=> <the option that helps>' where it names one."""
    for refused in refused_list:
        write("error: %s\n" % refused.message)
        if refused.hint: write("       => %s\n" % refused.hint)
    return 1


def to_text(name, text, file, option):
    """RETURN: [0] str, the HWUCON 'text' cooked and written as <name>;
    None where it was refused. [1] list[Refused]."""
    given_list = getattr(option, "variant", None)
    name_set   = set() if given_list is None else \
                 {v for v in given_list if v != "none"}
    if given_list is not None and "none" in given_list and name_set:
        return None, [plain.Refused(
            "'--variant=none' and '--variant=%s' together" % sorted(name_set)[0],
            "'none' reads the text for no variant: given alone")]
    seen, triggered = set(), set()
    tree, fault_list = plain.cooked(text, file, name_set, seen, triggered)
    if len(fault_list) == 1 and ": READING: " in fault_list[0]:
        return None, [plain.Refused(fault_list[0].replace(": READING: ", ": "),
                                    "'--variant=<NAMESPACE>.<NAME>', one per "
                                    "namespace, as the text declares")]
    if fault_list:
        return None, [plain.Refused(fault) for fault in fault_list]
    if seen and given_list is None:
        #  A SECTION IS NEVER WRITTEN AS DATA (README H-74): what the
        #  other format gets is the text read for its variants, or none.
        name_list = sorted(seen)
        return None, [plain.Refused(
            "%s: the text holds variant sections (%s)"
            % (file, ", ".join("@" + v for v in name_list)),
            "'--variant=%s' reads it for that variant, '--variant=none' "
            "for none" % name_list[0])]
    #  A VARIANT NO SECTION ANSWERED (ruled 2026-12-20): the parse says
    #  which applied; saying so is this face's business, not the parser's.
    option.warning_list = ["%s: variant '%s': no section of this text "
                           "applies" % (file, v)
                           for v in sorted(name_set - triggered)]
    try:
        return WRITER_DB[name](tree, option), []
    except plain.Refused as refused:
        return None, [plain.Refused("%s: %s" % (file, refused.message), refused.hint)]


def from_text(name, text, file, option):
    """
    RETURN: [0] str, the <name> document 'text' written as HWUCON; None
                where it was refused.
            [1] list[Refused].
    RAISES: AssertionError, the HWUCON written does not read back to the
            tree it states -- a defect of this converter.
    """
    reader = hocon_tree if name == "hocon" else READER_DB[name]
    tree, refused_list = reader(text, file, option)
    if refused_list: return None, refused_list
    try:
        tree = plain.checked(tree, option)
    except plain.Refused as refused:
        return None, [plain.Refused("%s: %s" % (file, refused.message), refused.hint)]
    result = plain.written(tree)
    back, fault_list = plain.cooked(result, "<the HWUCON written>")
    if fault_list: raise AssertionError(fault_list[0])
    if not plain.same(back, plain.value_of(tree)):
        raise AssertionError("it reads back to another tree")
    return result, []


def main(argv=None, stdin=None, stdout=None, stderr=None):
    """RETURN: int, the exit status the module's head lists. 'argv' is
    [<direction>, <name>, options...], as the launchers call it."""
    argv   = sys.argv[1:] if argv is None else argv
    stdin, stdout, stderr = stdin or sys.stdin, stdout or sys.stdout, stderr or sys.stderr
    if len(argv) < 2 or argv[0] not in ("to", "from") or argv[1] not in NAME_TUPLE:
        stderr.write("usage: python3 -m hwut.hwucon.cli to|from %s [options] [<file>] [-o <file>]\n"
                     % "|".join(NAME_TUPLE))
        return 2
    direction, name = argv[0], argv[1]
    option = option_of(direction, name, argv[2:])
    try:
        if option.file is None: text = stdin.read()
        else:
            #  UTF-8 OR UTF-16, as the byte order mark says; the mark is no
            #  part of the text (ruled 2026-12-20).
            text = hwucon._read_text(option.file)
    except (OSError, UnicodeDecodeError) as error:
        stderr.write("error: %s: %s\n" % (option.file, "no UTF-8 or UTF-16 text" if isinstance(
            error, UnicodeDecodeError) else "the file cannot be read"))
        return 1
    file = option.file or "<stdin>"
    try:
        result, refused_list = (to_text if direction == "to" else from_text)(name, text, file, option)
    except AssertionError as error:
        stderr.write("error: %s: the HWUCON written does not read back to the "
                     "tree it states (%s) -- a defect of hwucon.from.%s, not "
                     "of the text; nothing is written\n" % (file, error, name))
        return 3
    if refused_list: return reported(refused_list, stderr.write)
    for warning in getattr(option, "warning_list", ()):
        stderr.write("warning: %s\n" % warning)
    if option.output is None: stdout.write(result)
    else:
        with open(option.output, "w", encoding="utf-8", newline="") as fh: fh.write(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
