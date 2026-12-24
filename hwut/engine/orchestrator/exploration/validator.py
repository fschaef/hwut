"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: Turn the annotated tree into the plain tree, or refuse by name,
         with a position. The validator is the ONLY consumer of the
         annotated tree; on acceptance nothing downstream knows it existed.

Two vocabularies, one per carrier (README 6):

    HEADER      'title' (required), 'language', 'choices', and every test
                parameter -- at the root as defaults and inside choices.

    hwut.conf   directory keys at the root; 'language-setup' holding only
                language names; 'apps' holding only file names, each entry
                the header vocabulary entire and unchanged.

Every fault accumulates; validation completes.
______________________________________________________________________________
"""
import os
from hwut.auxiliary.path_anchor import anchored_f
from hwut.auxiliary.requirement_spelling import refusal_text, successor_of
import re

from .fault         import Fault, E_FaultKind
from .              import variables
from ....auxiliary.hwucon_facade import (CText,
                                         call_line, call_text,
                                         ScalarNode,
                                         ListNode,
                                         ObjectNode,
                                         key_place, path_written)
from ...bookkeeper.api import BOOK_FORBIDDEN_IN_NAME
from ...compare.api import constraint_fault_of
from ...              import platforms
from .configuration_tree import (NO_LIMIT, TestParameters, TestAppSpec, DirectorySpec,
                                 CGetData,
                            CHandler, LanguageSetup, Build, Deploy, Caps, Tolerance, DiffDisplayParameters, Target, E_Origin,
                            KEY_TO_FIELD, ROOT_ONLY_KEY_SET,
                            BUILD_FRAMEWORK_TUPLE)

_STRUCTURAL_KEY_SET = ("title", "doc", "language", "choices")

#  The caps that are a positive quantity, and the type each carries.
_CAP_POSITIVE_SET   = {"timeout_sec":         float,
                       "cpu_sec":             int,    # RLIMIT_CPU: whole seconds
                       "memory_mb":           int,
                       "file_size_mb":        int,
                       "child_process_max_n": int,
                       "disk_mb":             int,
                       "file_handle_max_n":   int}
#  THE WORDS 'execute' GAVE ITS CALL (R-82) ARE GONE (intend/66): each
#  with what is written instead.
_EXECUTE_GONE_DB    = {
    "file":     "write the file's name, or '%' for its stem",
    "filestem": "write '%'",
    "choice":   "state 'execute' in each choice, its word written out",
}
#  THE ROOT'S ACKNOWLEDGEMENT OF AN UNENFORCED CAP (R-80) IS STRUCK
#  (R-48, 2026-12-01): a refused key, naming its replacement.
PROCSITTER_STRUCK_TEXT = ("'procsitter' is struck (exploration R-48, "
                          "2026-12-01): a cap the supervisor cannot "
                          "enforce is tolerated per run => delete the "
                          "entry; 'hwut.run --ignore=<cap>'")
#  THE ROOT'S SIGNING IS STRUCK (intend/58, 2026-12-17): hwut signs no
#  record; a checksum ends its first line.
SIGN_STRUCK_TEXT = ("'sign' is struck (intend/58, 2026-12-17): hwut "
                    "signs no record, a checksum 'sign=' ends its first "
                    "line => delete the entry; sign the records outside "
                    "hwut where a signature is needed")
#  THE VARIANT GROUPS ARE STRUCK (intend/68, 2026-12-23): they were merged
#  over a configuration already read, when every relation in it was filled.
VARIANT_GROUP_STRUCK_TEXT = (
    "'variant_group' is struck (intend/68, 2026-12-23) => declare 'variants "
    "[ @OPT [ O0, O3 ] ]' in 'HWUT_ROOT/setup.conf', outside 'hwut { }'; "
    "state what differs in '@OPT.O3 { ... }', beside what it adapts; select "
    "by '--variant=OPT.O3'")
#  A WORD THAT MOVED (spec/63 section 7), refused by its successor.
_REQUIRES_GONE_TEXT = "'requires' is 'tools' now => tools: [ \"<tool>\" ]"
_CAPS_PLATFORM_GONE_TEXT = "'platform' in 'caps' is 'toolbox' now => " \
                           "caps { toolbox { <name> { ... } } }"
_CONF_KEY_SET       = ("on_entry", "on_exit", "on_before_test",
                       "on_after_test", "script_caps",
                       "ignore", "admit", "collision",
                       "dependency", "app_defaults", "language-setup",
                       "apps", "procsitter", "free_disk_min_mb",
                       "platform", "toolboxes", "requires", "tools", "requirements", "get_data",
                       "sign", "env")


#  THE BOOK'S NAME LAW (bookkeeper B-7, B-8), ASKED FOR AND NOT COPIED.
#  The book is a separated table that never quotes, so a name carrying
#  its separator would break it. WHERE it is refused is here -- at the
#  moment a specification is read, once, so the codec may assume what
#  this door enforced. WHAT is refused is 'BOOK_FORBIDDEN_IN_NAME', the
#  book's own word through its door: a separator that changes there
#  changes here, with nothing to sweep and no client for the bookkeeper
#  to remember. (An EMPTY name, not ':', says "as above" -- B-8.)


def _book_name_fault(name, what, file, position, fault_list):
    """
    RETURN: bool, True where 'name' may stand in the book; False where
            it carries ';' -- a fault is recorded, naming it.
    """
    for mark in BOOK_FORBIDDEN_IN_NAME:
        if mark in str(name):
            fault_list.append(Fault(
                E_FaultKind.TYPE, file, position,
                "%s '%s' carries '%s', which the book's table uses; "
                "choose another name" % (what, name, mark)))
            return False
    return True


#  A NAME THAT BECOMES PART OF A FILE NAME (B-13, ruled 2026-12-11,
#  exploration R-106): a choice ('GOOD/<test>--<choice>.txt'), an
#  'output' file ('<test>--<choice>--<name>', read in the test directory
#  and removed after the run). MEASURED before (07afff0 + bundle 46):
#  'a/b' recorded into a directory 'GOOD/test--a/' the run never finds;
#  'z/../../../escape' written beside the tree; 'output: ["../../x"]'
#  read a file two levels up -- and removed it.
FILE_NAME_FORBIDDEN = ("/", "\\", "\0")


def _file_name_fault(name, what, file, position, fault_list):
    """
    RETURN: bool, True where 'name' may become part of a file name in the
            test directory: no '/', '\\' or NUL, not starting with '.'.
            False, else -- a fault is recorded, naming the character.
    """
    name = str(name)
    found = next((mark for mark in FILE_NAME_FORBIDDEN if mark in name),
                 None)
    if found is None and not name.startswith("."): return True
    fault_list.append(Fault(
        E_FaultKind.TYPE, file, position,
        "%s '%s' %s: it becomes part of a file name in the test "
        "directory => no '/', '\\' or NUL, and not '.' first"
        % (what, name.replace("\0", "\\0"),
           "carries '%s'" % found.replace("\0", "NUL") if found
           else "starts with '.'")))
    return False


def validate_header(hwut_node, file, origin=E_Origin.HEADER,
                    source_file=None):
    """
    RETURN: [0] TestAppSpec | None, the specification; None if nothing
                usable stands here.
            [1] list[Fault], every fault found.

    'hwut_node' is the annotated object behind the 'hwut' key. 'file'
    names the CARRIER for faults; 'source_file' the test application --
    they differ for an 'apps' entry, whose carrier is 'hwut.conf'.
    """
    if source_file is None: source_file = file
    fault_list  = []
    #  The application's own name stands in the book's key column.
    _book_name_fault(source_file, "test", file, None, fault_list)
    #  NO BLANK IN A TEST'S NAME (B-44, ruled 2026-12-13): every face
    #  reads 'test choice' as two words; a name holding a blank could be
    #  listed and never played.
    if any(c.isspace() for c in str(source_file)):
        fault_list.append(Fault(
            E_FaultKind.TYPE, file, None,
            "test '%s' carries a blank; the faces read 'test choice' as "
            "two words -- choose a name without one" % source_file))
    parameters  = {}
    position_db = {}
    title       = None
    doc         = None
    language    = None
    executable_f = False
    choice_db   = {}
    choice_position_db = {}
    choices_f   = False

    for entry in hwut_node.entry_list:
        if entry.key == "title":
            title = _string(entry, file, fault_list)
        elif entry.key == "doc":
            #  WHAT THE TEST IS ABOUT, in as many lines as it takes
            #  (R-90): the application's alone -- no choice, no
            #  'app_defaults' states one.
            doc = _string(entry, file, fault_list)
        elif entry.key == "language":
            language = _string(entry, file, fault_list)
        elif entry.key == "executable":
            #  STARTED AS IT STANDS (R-110): an 'apps' entry says it of a
            #  file that may be a program of the system. A file carrying
            #  'hwut { }' is text; it is read by an interpreter.
            if origin is not E_Origin.CONF:
                fault_list.append(Fault(
                    E_FaultKind.VOCABULARY, file, entry.key_position,
                    "'executable' is said in 'hwut.conf' under 'apps': a "
                    "file carrying 'hwut { }' is text, read by its "
                    "language's interpreter -- state 'language', or name "
                    "the extension in 'language-setup'"))
            else:
                executable_f = bool(_bool(entry, file, fault_list))
        elif entry.key == "choices":
            choices_f = True
            choice_db = _choices(entry, file, fault_list,
                                 choice_position_db)
        elif entry.key in KEY_TO_FIELD:
            _parameter(entry, parameters, file, fault_list, position_db)
        else:
            fault_list.append(Fault(
                E_FaultKind.VOCABULARY, file, entry.key_position,
                _unknown_key_text(entry.key)))

    if title is None:
        #  A LACKING TITLE IS NOT A REFUSAL (ruled, X-TITLE). The file
        #  said it is a test application by carrying the trigger; a
        #  missing title is a thing to WRITE, not a reason to drop the
        #  application. The stand-in names the source and says plainly
        #  what is unspecified, so a report reads as a reminder.
        title = "%s <title unspecified>" % (source_file or file)

    root = TestParameters(**parameters)
    if not choices_f:
        choice_db = {None: TestParameters()}

    return TestAppSpec(source_file        = source_file,
                       title              = title,
                       language           = language,
                       root_parameters    = root,
                       choice_db          = choice_db,
                       origin             = origin,
                       position           = hwut_node.position,
                       position_db        = position_db,
                       choice_position_db = choice_position_db,
                       doc                = doc,
                       executable_f       = executable_f), fault_list


def validate_conf(hwut_node, file):
    """
    RETURN: [0] DirectorySpec, the directory's own keys.
            [1] dict, source file name -> TestAppSpec (origin CONF) --
                the 'apps' entries.
            [2] list[Fault], every fault found.
    """
    fault_list     = []
    field_db       = {}
    language_setup = {}
    app_db         = {}

    for entry in hwut_node.entry_list:
        if entry.key in ("on_entry", "on_exit", "on_before_test",
                         "on_after_test"):
            value, handler = _handler(entry, file, fault_list)
            if value is not None:
                field_db[entry.key] = value
                field_db.setdefault("handler_db", {})[entry.key] = handler
        elif entry.key == "test_directory":
            value = _string(entry, file, fault_list)
            if value is not None: field_db[entry.key] = value
        elif entry.key == "script_caps":
            #  THE SUPERVISION OF THE DIRECTORY'S SCRIPTS (B-17): the
            #  frame, the helpers around each test run, the targets of
            #  'hwut.execute' -- in the words of 'caps { }'.
            value = _caps(entry, file, fault_list)
            if value is not None: field_db["script_caps"] = value
        elif entry.key == "title":
            #  THE DIRECTORY'S OWN TITLE (X-INFO-DAT): what 'hwut.report'
            #  writes above its rows. It stood in the first line of an
            #  'hwut-info.dat', hwut 1.0's; here it is a key like any
            #  other.
            value = _string(entry, file, fault_list)
            if value is not None: field_db["title"] = value
        elif entry.key in ("ignore", "admit"):
            value = _string_list(entry, file, fault_list)
            if value is not None: field_db[entry.key] = value
        elif entry.key == "skip":
            #  WHAT IS NOT RUN ON THIS SYSTEM (intend/59 N-26): stated in
            #  '@OS.<SYSTEM> { }' alone -- 'reader.read_conf' refuses it
            #  outside -- and SAID by the run, never silent as 'ignore'.
            value = _skip(entry, file, fault_list)
            if value: field_db["skip_db"] = value
        elif entry.key == "collision":
            value = _target_list(entry, file, fault_list)
            if value is not None: field_db["collision"] = value
        elif entry.key == "dependency":
            value = _dependency(entry, file, fault_list)
            if value is not None: field_db["dependency"] = value
        elif entry.key == "target":
            value = _target_map(entry, file, fault_list)
            if value is not None: field_db["target_db"] = value
        elif entry.key == "app_defaults":
            parameters, position_db = _app_defaults(entry, file, fault_list)
            field_db["app_defaults"]            = parameters
            field_db["app_defaults_position_db"] = position_db
            #  WHICH FILE SAID IT: a value from 'HWUT_ROOT/setup.conf' is not
            #  a value from 'hwut.conf', and provenance must not say so.
            field_db["app_defaults_file_db"] = {key: file for key in position_db}
        elif entry.key == "language-setup":
            language_setup = _language_setup(entry, file, fault_list)
        elif entry.key == "procsitter":
            #  STRUCK 2026-12-01 (R-48 ruled again): a cap is tolerated
            #  by who runs, per run -- never once for the whole tree.
            fault_list.append(Fault(
                E_FaultKind.VOCABULARY, file, entry.key_position,
                PROCSITTER_STRUCK_TEXT))
        elif entry.key == "free_disk_min_mb":
            #  THE DISK'S FLOOR (D-24): free space no case may push a
            #  disk below -- a property of the disk, so the root's alone.
            value = _number(entry, file, fault_list)
            if value is not None and value <= 0:
                fault_list.append(Fault(
                    E_FaultKind.TYPE, file, entry.node.position,
                    "'free_disk_min_mb' must be greater than zero"))
            elif value is not None:
                field_db["free_disk_min_mb"] = int(value)
        elif entry.key in _TOOL_READER_DB:
            #  WHERE TOOLS ARE, AND WHICH A SUBTREE NEEDS.
            field, reader = _TOOL_READER_DB[entry.key]
            value = reader(entry, file, fault_list)
            if value is not None: field_db[field] = value
        elif entry.key == "requirements":
            #  THE FEATURE NAMES OF A SUBTREE (spec/46 4.2).
            value, source = _feature_names(entry, file, fault_list)
            if value is not None:  field_db["feature_name_db"] = value
            if source is not None: field_db["feature_source"]  = source
        elif entry.key == "get_data":
            #  HOW THE PROJECT'S CONFIGURATION MANAGEMENT IS ASKED (intend/53
            #  V-4): the root's alone.
            value = _get_data(entry, file, fault_list)
            if value is not None: field_db["get_data"] = value
        elif entry.key == "sign":
            #  STRUCK 2026-12-17 (intend/58): signing left hwut.
            fault_list.append(Fault(
                E_FaultKind.VOCABULARY, file, entry.key_position,
                SIGN_STRUCK_TEXT))
        elif entry.key == "env":
            #  WHAT A COMMAND LINE IS RESOLVED BY (intend/59 N-5): the
            #  root's alone.
            value = _env(entry, file, fault_list)
            if value is not None: field_db["env"] = value
        elif entry.key == "variant_group":
            #  STRUCK 2026-12-23 (intend/68): one mechanism, HWUCON's.
            fault_list.append(Fault(
                E_FaultKind.VOCABULARY, file, entry.key_position,
                VARIANT_GROUP_STRUCK_TEXT))
        elif entry.key == "apps":
            app_db = _apps(entry, file, fault_list)
        elif entry.key in KEY_TO_FIELD \
             or entry.key in _STRUCTURAL_KEY_SET:
            fault_list.append(Fault(
                E_FaultKind.VOCABULARY, file, entry.key_position,
                "'%s' at the root of %s: the root carries directory "
                "keys only; a test parameter belongs in 'app_defaults' "
                "(every application of the directory) or an 'apps' entry"
                % (entry.key, file)))
        else:
            fault_list.append(Fault(
                E_FaultKind.VOCABULARY, file, entry.key_position,
                _unknown_key_text(entry.key)))

    field_db.setdefault("dependency", {})
    spec = DirectorySpec(language_setup = language_setup,
                         position       = hwut_node.position,
                         **field_db)
    return spec, app_db, fault_list


_FEATURE_NAME_RE  = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\Z")
_FEATURE_VALUE_RE = re.compile(r"[A-Za-z0-9_]+(\.[A-Za-z0-9_]+)*\Z")


#  THE KEYS OF 'get_data { }' (intend/53 V-4) are the revision service's
#  ('auxiliary/revision.py'), asked, not copied.
from ....auxiliary.revision import GET_DATA_KEY_TUPLE          # noqa: E402


def _get_data(entry, file, fault_list):
    """
    RETURN: CGetData, what 'get_data { revision: ... local_changes_detect:
                ... local_changes_hint: ... }' states, if success;
            None, else -- a fault recorded: not a block, an unknown key, a
                value that is not a string, a key missing.
    """
    usage = ("'get_data { revision: \"$(git rev-parse HEAD)\"  "
             "local_changes_detect: \"$(git status --porcelain)\"  "
             "local_changes_hint: \"...\" }' => hwut.sanitize.propose")
    if not isinstance(entry.node, ObjectNode):
        fault_list.append(Fault(E_FaultKind.TYPE, file,
                                _position_of(entry.node, entry), usage))
        return None
    value_db, faulty_f = {}, False
    for item in entry.node.entry_list:
        if item.key not in GET_DATA_KEY_TUPLE:
            fault_list.append(Fault(E_FaultKind.VOCABULARY, file,
                                    item.key_position,
                                    "'get_data.%s': %s" % (item.key, usage)))
            faulty_f = True
            continue
        value = item.node.value if isinstance(item.node, ScalarNode) \
                else None
        if not isinstance(value, str):
            fault_list.append(Fault(E_FaultKind.TYPE, file,
                                    item.key_position,
                                    "'get_data.%s' is a string: %s"
                                    % (item.key, usage)))
            faulty_f = True
            continue
        scheme = CMD_SCHEME_DB.get("get_data.%s" % item.key)
        said   = None if scheme is None else \
                 call_fault("get_data.%s" % item.key, value, scheme)
        if said is not None:
            fault_list.append(Fault(E_FaultKind.TYPE, file,
                                    item.key_position, said))
            faulty_f = True
            value_db[item.key] = None                  # stated, refused
            continue
        value_db[item.key] = value
    missing_list = [key for key in GET_DATA_KEY_TUPLE if key not in value_db]
    if missing_list:
        fault_list.append(Fault(E_FaultKind.VOCABULARY, file,
                                _position_of(entry.node, entry),
                                "'get_data' lacks %s: %s"
                                % (", ".join("'%s'" % key
                                             for key in missing_list),
                                   usage)))
        return None
    if faulty_f: return None
    return CGetData(**value_db)


def _env(entry, file, fault_list):
    """
    RETURN: dict, what 'env { }' states for this system's variant:
                'path' -> the tuple of directories searched before PATH,
                every other key -> its string, a variable of the
                project, if success;
            None, else -- a fault recorded: not a block, a 'path' that
                is no list of strings, a variable that is no string, a
                block in it.
    WHAT THE VALUES STAND FOR -- their '${NAME}' expanded, 'path' made
    absolute -- is 'auxiliary/command.project_env''s, asked at the door.
    The section '@OS.WINDOWS { }' etc. is applied by the parser (C-5,
    C-6).
    """
    from ....auxiliary.command import system_table
    usage = "'env { TOOLS: \"${HOME}/tools\", path: [\"adm/tools\", " \
            "\"${TOOLS}/bin\"], @OS.WINDOWS { TOOLS: \"C:/tools\" } }'"
    if not isinstance(entry.node, ObjectNode):
        fault_list.append(Fault(E_FaultKind.TYPE, file,
                                _position_of(entry.node, entry), usage))
        return None

    def read(node):
        """RETURN: dict, the entries of 'env' -- the parser has applied
        this system's '@OS.<SYSTEM>' section already (auxiliary
        RATIONALE-command C-5); None, a fault recorded."""
        prefix = "env"
        value_db, faulty_f = {}, False
        for item in node.entry_list:
            if isinstance(item.node, ObjectNode):
                hint = ("what is special on one system is written "
                        "'@OS.%s { }'" % item.key.upper()) \
                       if "OS." + item.key.upper() in system_table().variants \
                       else "'env' holds 'path' and variables"
                fault_list.append(Fault(
                    E_FaultKind.TYPE, file, item.key_position,
                    "'env.%s' is a block; %s" % (item.key, hint)))
                faulty_f = True
                continue
            if item.key == "path":
                node_ = item.node
                value = [element.value for element in node_.item_list] \
                        if isinstance(node_, ListNode) \
                           and all(isinstance(element, ScalarNode)
                                   and isinstance(element.value, str)
                                   for element in node_.item_list) else None
                if value is None:
                    fault_list.append(Fault(
                        E_FaultKind.TYPE, file, item.key_position,
                        "'%s.path' is a list of directories: %s"
                        % (prefix, usage)))
                    faulty_f = True
                else:
                    value_db["path"] = tuple(value)
                continue
            value = item.node.value if isinstance(item.node, ScalarNode) \
                    else None
            if not isinstance(value, str):
                fault_list.append(Fault(E_FaultKind.TYPE, file,
                                        item.key_position,
                                        "'%s.%s' is a string: %s"
                                        % (prefix, item.key, usage)))
                faulty_f = True
                continue
            value_db[item.key] = value
        return None if faulty_f else value_db

    return read(entry.node)


def _feature_names(entry, file, fault_list):
    """
    RETURN: [0] dict, name -> implementation id, what 'requirements { names =
                { <name> = "<id>" ... } }' states (spec/46 4.2); empty
                where it names none or the entry is faulty
            [1] str, what 'requirements { source: "<file>" }' states (spec/47
                1.1), a path relative to 'HWUT_ROOT/'; None where it
                states none or a fault is recorded -- an absolute path
                is one: the file is checked in with the tree.
    """
    usage = ("'requirements { names { p: \"demo.rust\" }, source: "
             "\"requirement_db.csv\" }': names, then the ids they stand for; "
             "the file of requirement ids, beside 'HWUT_ROOT/setup.conf'")
    if not isinstance(entry.node, ObjectNode):
        fault_list.append(Fault(E_FaultKind.TYPE, file,
                                _position_of(entry.node, entry), usage))
        return None, None
    result, source = None, None
    for item in entry.node.entry_list:
        if item.key == "source":
            value = item.node.value if isinstance(item.node, ScalarNode) \
                    else None
            if not isinstance(value, str) or not value.strip():
                fault_list.append(Fault(E_FaultKind.TYPE, file,
                                        item.key_position,
                                        "'requirements.source': %s" % usage))
            elif anchored_f(value):
                fault_list.append(Fault(
                    E_FaultKind.VOCABULARY, file, item.key_position,
                    "'requirements.source' is '%s': an absolute path -- the "
                    "file is checked in with the tree => a path relative "
                    "to 'HWUT_ROOT/'" % value))
            else:
                source = value.strip()
            continue
        if item.key != "names" or not isinstance(item.node, ObjectNode):
            fault_list.append(Fault(E_FaultKind.VOCABULARY, file,
                                    item.key_position,
                                    "'requirements.%s': %s" % (item.key, usage)))
            continue
        if result is None: result = {}
        for name in item.node.entry_list:
            value = name.node.value if isinstance(name.node, ScalarNode) \
                    else None
            if not _FEATURE_NAME_RE.match(name.key) \
               or not isinstance(value, str) \
               or not _FEATURE_VALUE_RE.match(value):
                fault_list.append(Fault(
                    E_FaultKind.TYPE, file, name.key_position,
                    "'requirements.names.%s': %s" % (name.key, usage)))
                continue
            result[name.key] = value
    return result, source


def document_hwut_node(document, file, fault_list):
    """
    RETURN: ObjectNode, the object behind the document's 'hwut' key.
            None, no such key (fault recorded).
    """
    entry = document.get("hwut")
    if entry is None or not isinstance(entry.node, ObjectNode):
        fault_list.append(Fault(
            E_FaultKind.VOCABULARY, file, document.position,
            "no 'hwut { ... }' block"))
        return None
    for other in document.entry_list:
        if other.key != "hwut":
            fault_list.append(Fault(
                E_FaultKind.VOCABULARY, file, other.key_position,
                "'%s' outside the 'hwut' block" % other.key))
    return entry.node


def _choices(entry, file, fault_list, choice_position_db=None):
    """
    RETURN: dict, choice name -> TestParameters -- from the map form or
            the list form; empty on a fault.
    """
    if isinstance(entry.node, ListNode):
        #  AN EMPTY 'choices' STATES NOTHING RUNNABLE (X-EMPTY-CHOICES).
        #  MEASURED: it reached the run as an application with neither a
        #  root nor a choice, and the adapter took '[0]' of nothing --
        #  'ERROR IndexError: list index out of range' where a refusal
        #  belongs. An application states choices, or states none.
        if not entry.node.item_list:
            fault_list.append(Fault(
                E_FaultKind.VOCABULARY, file, entry.key_position,
                "'choices' is empty: state the choices, or leave "
                "'choices' out and the application has one run"))
            return {}
        result = {}
        for item in entry.node.item_list:
            if not isinstance(item, ScalarNode) \
               or not isinstance(item.value, str):
                fault_list.append(Fault(
                    E_FaultKind.TYPE, file, item.position,
                    "the list form of 'choices' carries names only"))
                continue
            if not _book_name_fault(item.value, "choice", file,
                                    item.position, fault_list) \
               or not _file_name_fault(item.value, "choice", file,
                                       item.position, fault_list):
                continue
            if item.value in result:
                fault_list.append(Fault(
                    E_FaultKind.TYPE, file, item.position,
                    "choice '%s' stands twice" % item.value))
                continue
            result[item.value] = TestParameters()
        return result

    if isinstance(entry.node, ObjectNode):
        result = {}
        for choice in entry.node.entry_list:
            if not isinstance(choice.node, ObjectNode):
                fault_list.append(Fault(
                    E_FaultKind.TYPE, file, choice.key_position,
                    "choice '%s' must carry an object" % choice.key))
                continue
            if not _book_name_fault(choice.key, "choice", file,
                                    choice.key_position, fault_list) \
               or not _file_name_fault(choice.key, "choice", file,
                                       choice.key_position, fault_list):
                continue
            parameters  = {}
            position_db = {}
            if choice_position_db is not None:
                choice_position_db[choice.key] = position_db
            for inner in choice.node.entry_list:
                if inner.key in ("build", "deploy"):
                    #  THEY BRING THE APPLICATION into the state where it
                    #  can operate; a choice is an action demanded of it
                    #  (ruled 2026-12-22, intend/66).
                    fault_list.append(Fault(
                        E_FaultKind.VOCABULARY, file, inner.key_position,
                        "'%s' cannot be a choice attribute: it prepares "
                        "the test application => state it beside 'title'"
                        % inner.key))
                elif inner.key in ROOT_ONLY_KEY_SET:
                    fault_list.append(Fault(
                        E_FaultKind.VOCABULARY, file, inner.key_position,
                        "'%s' cannot be a choice attribute"
                        % inner.key))
                elif inner.key == "requires":
                    fault_list.append(Fault(
                        E_FaultKind.VOCABULARY, file, inner.key_position,
                        _REQUIRES_GONE_TEXT))
                elif inner.key in KEY_TO_FIELD:
                    _parameter(inner, parameters, file, fault_list,
                               position_db)
                else:
                    fault_list.append(Fault(
                        E_FaultKind.VOCABULARY, file, inner.key_position,
                        "%s in choice '%s'"
                        % (refusal_text(inner.key)
                           if successor_of(inner.key) is not None
                           else "unknown key '%s'" % inner.key,
                           choice.key)))
            result[choice.key] = TestParameters(**parameters)
        return result

    fault_list.append(Fault(
        E_FaultKind.TYPE, file, entry.key_position,
        "'choices' is a map of choices or a list of names"))
    return {}


def _parameter(entry, parameter_db, file, fault_list, position_db=None):
    """RETURN: None. Converts one test parameter entry into
    'parameter_db', or records a fault. Where 'position_db' is given, the
    key's place is recorded in it -- a value's provenance names a line."""
    key = entry.key
    if position_db is not None:
        position_db[key] = key_place(entry)
        if isinstance(entry.node, ObjectNode) \
           and key in ("caps", "build", "deploy", "tolerance",
                       "diff_display_parameters"):
            for inner in entry.node.entry_list:
                position_db["%s.%s" % (key, inner.key)] = \
                                                    key_place(inner)
                #  EACH CAP OF EACH PLATFORM'S BLOCK has its own place
                #  (plan/50 PF-5): 'caps.toolbox.local.timeout_sec'.
                if key == "caps" and inner.key == "toolbox" \
                   and isinstance(inner.node, ObjectNode):
                    for block in inner.node.entry_list:
                        if not isinstance(block.node, ObjectNode): continue
                        for cap in block.node.entry_list:
                            position_db["caps.toolbox.%s.%s"
                                        % (block.key, cap.key)] = \
                                                    key_place(cap)
            #  WHERE THE LAWS STAND, for a refusal judged after the fold
            #  ('explorer._constraint_module_refused'): the list's place,
            #  as this door names it.
            for inner in entry.node.entry_list:
                if key == "tolerance" and inner.key == "constraints":
                    position_db[CONSTRAINTS_VALUE_KEY] = \
                                            _position_of(inner.node, inner)
    if key == "pype":
        value = _string(entry, file, fault_list)
        if value is not None: parameter_db["pype"] = value
    elif key == "execute":
        value = _execute(entry, file, fault_list)
        if value is not None: parameter_db["execute"] = CText(value)
    elif key == "tolerance":
        value = _tolerance(entry, file, fault_list)
        if value is not None: parameter_db["tolerance"] = value
    elif key == "diff_display_parameters":
        value = _diff_display_parameters(entry, file, fault_list)
        if value is not None: parameter_db["diff_display_parameters"] = value
    elif key == "output":
        value = _string_list(entry, file, fault_list)
        if value is not None:
            _output(entry, value, parameter_db, file, fault_list)
    elif key == "requirements":
        value = _string_list_or_empty(entry, file, fault_list)
        if value is not None:
            _features(entry, value, parameter_db, file, fault_list)
    elif key in ("same", "interactive"):
        value = _bool(entry, file, fault_list)
        if value is not None: parameter_db[KEY_TO_FIELD[key]] = value
    elif key == "exit":
        value = _exit(entry, file, fault_list)
        if value is not None: parameter_db["exit"] = value
    elif key == "build":
        value = _build(entry, file, fault_list)
        if value is not None: parameter_db["build"] = value
    elif key == "deploy":
        value = _deploy(entry, file, fault_list)
        if value is not None: parameter_db["deploy"] = value
    elif key == "tools":
        #  THE TOOLS ONE TEST APPLICATION NEEDS (intend/26 o-59), added to
        #  its directory's; one of its choices, added to both (H-25).
        value = _tool_names(entry, file, fault_list)
        if value is not None:
            parameter_db["requires"] = value
    elif key == "caps":
        value = _caps(entry, file, fault_list)
        if value is not None: parameter_db["caps"] = value
    elif key in MOVED_INTO_TOLERANCE_DB:
        #  MOVED, AND SAID SO (E-42). Accepting both places would be a
        #  grammar that grows; a refusal that names the new one costs
        #  the author a single edit and tells them exactly which.
        fault_list.append(Fault(
            E_FaultKind.VOCABULARY, file, entry.key_position,
            "'%s' moved into 'tolerance'; write "
            "tolerance { %s: ... }"
            % (key, MOVED_INTO_TOLERANCE_DB[key])))


def _tool_names(entry, file, fault_list):
    """
    RETURN: tuple of str, the names of the tools that the list 'entry'
                          states, each once;
            None, else -- a fault recorded.
    """
    value = _string_list_or_empty(entry, file, fault_list)
    if value is None: return None
    if any(not name.strip() for name in value):
        fault_list.append(Fault(
            E_FaultKind.VOCABULARY, file, _position_of(entry.node, entry),
            "'%s' names tools; a name is empty" % entry.key))
        return None
    return tuple(dict.fromkeys(value))


def _requires_gone(entry, file, fault_list):
    """RETURN: None. The word of before, a fault that names its successor."""
    fault_list.append(Fault(E_FaultKind.VOCABULARY, file, entry.key_position,
                            _REQUIRES_GONE_TEXT))


def _toolboxes(entry, file, fault_list):
    """
    RETURN: tuple of (str, tuple of str), the name of each toolbox of
                    'toolboxes { }' that reads, and the tools it names, in
                    their order. What does not read is a fault.
    """
    if not isinstance(entry.node, ObjectNode):
        fault_list.append(Fault(
            E_FaultKind.TYPE, file, _position_of(entry.node, entry),
            "'toolboxes' is an object: toolboxes { <name>: [ \"<tool>\" ] }"))
        return ()
    found = [(inner.key, _tool_names(inner, file, fault_list))
             for inner in entry.node.entry_list]
    return tuple((name, tool_tuple) for name, tool_tuple in found
                 if tool_tuple is not None)


_HANDLER_KEY_TUPLE = ("tools", "execute")


def _handler(entry, file, fault_list):
    """
    RETURN: [0] tuple of str, the chain of calls of the handler 'entry', as
                              '_calls' answers COMMANDS;
                None, else -- a fault recorded.
            [1] CHandler, the tools it states and its place.

    A handler states its tools as a test does (intend/63 H-41): it is its
    call, or '{ tools: [ ... ]  execute: "$( ... )" }'.
    """
    place = _position_of(entry.node, entry)
    if not isinstance(entry.node, ObjectNode):
        return _calls(entry, file, fault_list, COMMANDS), CHandler((), place)
    value, tool_tuple = None, ()
    for inner in entry.node.entry_list:
        if inner.key == "execute":
            place = _position_of(inner.node, inner)
            value = _calls(inner, file, fault_list, COMMANDS, key=entry.key)
        elif inner.key == "tools":
            tool_tuple = _tool_names(inner, file, fault_list) or ()
        else:
            fault_list.append(Fault(
                E_FaultKind.VOCABULARY, file, inner.key_position,
                "'%s' is no key of '%s' => %s"
                % (inner.key, entry.key, ", ".join(_HANDLER_KEY_TUPLE))))
    if not any(inner.key == "execute" for inner in entry.node.entry_list):
        fault_list.append(Fault(
            E_FaultKind.TYPE, file, entry.key_position,
            "'%s' calls nothing: state 'execute'" % entry.key))
    return value, CHandler(tool_tuple, place)


def _execute(entry, file, fault_list):
    """
    RETURN: str,  the command line inside the one '$( )' of 'execute', '%'
                  still standing;
            None, else -- a fault recorded: it is no call, or it holds
                  '$file', '$filestem' or '$choice', gone since intend/66.
    """
    node = entry.node
    text = node.value if isinstance(node, ScalarNode) else None
    gone = [name for name in _EXECUTE_GONE_DB
            if isinstance(text, str)
               and re.search(r"\$%s\b" % name, text)]
    if gone:
        for name in gone:
            fault_list.append(Fault(
                E_FaultKind.VOCABULARY, file, _position_of(node, entry),
                "'$%s' is no word of 'execute' any more: %s"
                % (name, _EXECUTE_GONE_DB[name])))
        return None
    return _calls(entry, file, fault_list, COMMAND)


def _output(entry, value, parameter_db, file, fault_list):
    """RETURN: None. The 'output' subject list into 'parameter_db', or a
    fault by name.

    '<stdout>' is the ONE special entry, marking the channel; every
    other entry is a FILE NAME, read after the run has ended.
    '<stderr>' is REFUSED: STDERR IS NEVER SUBJECT TO TESTING (E-5) --
    it is for error reporting; where the reporting is itself under
    test, the application flushes it to a file and names THAT file
    here. A duplicate entry is refused too: one subject, one record.
    """
    position = _position_of(entry.node, entry)
    if "<stderr>" in value:
        fault_list.append(Fault(
            E_FaultKind.TYPE, file, position,
            "'<stderr>' is not a subject: stderr is for error "
            "reporting and is never subject to testing; flush the "
            "reporting to a file and name that file in 'output'"))
        return
    for name in value:
        if name.startswith("<") and name != "<stdout>":
            fault_list.append(Fault(
                E_FaultKind.TYPE, file, position,
                "'output' knows one channel name, '<stdout>'; "
                "not '%s'" % name))
            return
        if not name:
            fault_list.append(Fault(
                E_FaultKind.TYPE, file, position,
                "'output' holds no empty entry"))
            return
        if name.startswith("-"):
            fault_list.append(Fault(
                E_FaultKind.TYPE, file, position,
                "an 'output' name does not start with '-': the key "
                "'test--choice--name' must stay parseable"))
            return
        if name != "<stdout>" \
           and not _file_name_fault(name, "the 'output' name", file,
                                    position, fault_list):
            return
    if len(set(value)) != len(value):
        fault_list.append(Fault(
            E_FaultKind.TYPE, file, position,
            "'output' names every subject once"))
        return
    parameter_db["output"] = value


def _features(entry, value, parameter_db, file, fault_list):
    """RETURN: None. The requirement names into 'parameter_db', or a fault
    by name: an empty name, or a name standing twice.

    AN EMPTY LIST IS AN ANSWER: a choice that states 'requirements: []'
    proves none of the requirements its application's root names.

    Whether the TEST directory DEFINES a name is not asked here: a test
    runs and is judged whether or not its links resolve.
    """
    position = _position_of(entry.node, entry)
    if any(not name.strip() for name in value):
        fault_list.append(Fault(
            E_FaultKind.TYPE, file, position,
            "'requirements' holds no empty name"))
        return
    if len(set(value)) != len(value):
        fault_list.append(Fault(
            E_FaultKind.TYPE, file, position,
            "'requirements' names every requirement once"))
        return
    parameter_db["features"] = value


def _framework_known_f(framework, file, position, fault_list):
    """
    RETURN: bool, True where 'framework' is one a run can drive -- or
                  carries '%', the source file's stem (R-74), whose
                  expansion only the run knows
            False, else (fault recorded, naming the known ones)
    """
    if "%" in framework or framework in BUILD_FRAMEWORK_TUPLE: return True
    fault_list.append(Fault(
        E_FaultKind.VOCABULARY, file, position,
        "unknown build framework '%s'; known: %s"
        % (framework, ", ".join(BUILD_FRAMEWORK_TUPLE))))
    return False


def _build(entry, file, fault_list):
    """
    RETURN: Build, from the scope. Whether a 'target' stands is judged
                   where root and defaults are folded
                   ('explorer._target_refused').
            None, the value is no scope (fault recorded).
    """
    node = entry.node
    if isinstance(node, ScalarNode) and isinstance(node.value, str):
        #  NO FRAMEWORK ALONE (intend/66): the target was 'app' then, a
        #  name nobody had written.
        fault_list.append(Fault(
            E_FaultKind.TYPE, file, _position_of(node, entry),
            "'build' states its target: build { framework: \"%s\", "
            "target: \"<file>\" }" % node.value))
        return None
    if not isinstance(node, ObjectNode):
        fault_list.append(Fault(
            E_FaultKind.TYPE, file, _position_of(node, entry),
            "'build' is a scope of 'framework', 'target' and 'caps'"))
        return None

    field_db = {}
    for inner in node.entry_list:
        if inner.key == "coverage_target":
            #  R-73: the coverage target is the LANGUAGE'S word now.
            fault_list.append(Fault(
                E_FaultKind.VOCABULARY, file, inner.key_position,
                "'coverage_target' is not a 'build' key: it stands in "
                "'language-setup.<language>' of 'HWUT_ROOT/setup.conf' "
                "(R-73), '%' the source file's stem"))
        elif inner.key == "executable":
            #  RENAMED (intend/26 o-48, 2026-11-07): build, deploy, execute
            #  -- and what the build makes is its 'target'.
            fault_list.append(Fault(
                E_FaultKind.VOCABULARY, file, inner.key_position,
                "'executable' is now 'target': build { framework: ..., "
                "target: ... } (o-48)"))
        elif inner.key in ("framework", "target"):
            value = _string(inner, file, fault_list)
            if value is None: continue
            if inner.key == "framework" \
               and not _framework_known_f(value, file,
                                          _position_of(inner.node, inner),
                                          fault_list):
                continue
            field_db[inner.key] = CText(value)
        elif inner.key == "caps":
            value = _caps(inner, file, fault_list)
            if value is not None: field_db["caps"] = value
        else:
            fault_list.append(Fault(
                E_FaultKind.VOCABULARY, file, inner.key_position,
                "unknown key '%s' in 'build'" % inner.key))
    return Build(**field_db)


def _deploy(entry, file, fault_list):
    """
    RETURN: Deploy, from the command named alone -- the short form of
            'deploy { flash: "$( <command> )" }' (intend/26 o-41) -- or from
            the scope of 'flash' and 'caps'.
            None, the value is neither (fault recorded).
    """
    node = entry.node
    if isinstance(node, ScalarNode) and isinstance(node.value, str):
        line = _calls(entry, file, fault_list, COMMAND, key="deploy")
        return None if line is None else Deploy(flash=line)
    if not isinstance(node, ObjectNode):
        fault_list.append(Fault(
            E_FaultKind.TYPE, file, _position_of(node, entry),
            "'deploy' is a command or a scope of 'flash' and 'caps'"))
        return None

    field_db = {}
    for inner in node.entry_list:
        if inner.key == "flash":
            value = _calls(inner, file, fault_list, COMMAND,
                           key="deploy.flash")
            if value is not None: field_db["flash"] = value
        elif inner.key == "caps":
            value = _caps(inner, file, fault_list)
            if value is not None: field_db["caps"] = value
        else:
            fault_list.append(Fault(
                E_FaultKind.VOCABULARY, file, inner.key_position,
                "unknown key '%s' in 'deploy'; known: flash, caps"
                % inner.key))
    return Deploy(**field_db)


#  THE SCOPE'S VOCABULARY, in one string, for both messages that name it.
PREFERENCE_KEY_SET = {"colors"}


def _unknown_key_text(key):
    """RETURN: str, the fault text for an unknown key -- naming where a
               PREFERENCE belongs, since a project never holds one
               (services E-78)."""
    if key in PREFERENCE_KEY_SET:
        return ("'%s' is a person's preference, not a project's: it "
                "belongs in '~/.hwut.conf'" % key)
    if key == "requires": return _REQUIRES_GONE_TEXT
    if successor_of(key) is not None:
        #  AN OLD SPELLING, REFUSED NAMING THE NEW ONE (intend/64 T-2).
        return refusal_text(key)
    return "unknown key '%s'" % key


def _pattern_fault(pattern_list):
    """
    RETURN: (str, str), the first pattern of 'pattern_list' that does
                        not compile, quoted, and the engine's reason;
            None, where every one compiles.
    """
    import json
    import regex
    for pattern in pattern_list:
        try:
            regex.compile(pattern)
        except regex.error as error:
            return json.dumps(pattern), str(error)
    return None


TOLERANCE_KEYS = ("numeric_ratio, whitespace, regions, "
                  "eq_pattern, nothing, analogy, constraints, "
                  "constraint_module, comment, stderr_ignored")


#  THE PLACE OF A 'constraints' LIST'S VALUE in a 'position_db' -- beside
#  its key's place, which provenance reads.
CONSTRAINTS_VALUE_KEY = "tolerance.constraints:value"


def _tolerance(entry, file, fault_list):
    """
    RETURN: Tolerance, how far the subject may differ and still pass,
            per lexical kind (R-77): 'numeric_ratio' in [0..1];
            'whitespace', 'regions' as booleans; 'eq_pattern'
            and 'nothing' as string lists; 'analogy' and 'comment' as
            marker PAIRS; 'constraints' as expressions.
            None, the value is no scope (fault recorded).

    Compare owns every default; this record holds only what was stated.
    EVERY TOLERANCE IS STATED HERE (E-42) -- there is no second place
    a lexical tolerance may be written.
    """
    node = entry.node
    if not isinstance(node, ObjectNode):
        fault_list.append(Fault(
            E_FaultKind.TYPE, file, _position_of(node, entry),
            "'tolerance' is a scope: %s" % TOLERANCE_KEYS))
        return None

    field_db = {}
    for inner in node.entry_list:
        if inner.key == "numeric_ratio":
            value = _number(inner, file, fault_list)
            if value is None: continue
            if not 0.0 <= value <= 1.0:
                fault_list.append(Fault(
                    E_FaultKind.TYPE, file, inner.node.position,
                    "'numeric_ratio' is a relative ratio in [0..1]"))
                continue
            field_db["numeric_ratio"] = float(value)
        elif inner.key == "slash":
            #  RETIRED (compare C-18): an equivalence is an 'eq_pattern'.
            #  Refused BY NAME, with the spelling that replaces it and the
            #  face that writes it.
            fault_list.append(Fault(
                E_FaultKind.VOCABULARY, file, inner.key_position,
                "'slash' is retired: '/' and '\\' are equivalent by "
                "eq_pattern: [\"[\\\\\\\\/]+\"]; 'hwut.renovate --apply' "
                "rewrites it"))
        elif inner.key == "stderr":
            #  E-110's first spelling, and the word the HINTS advised
            #  until E-136: named, with the leaf that replaced it.
            fault_list.append(Fault(
                E_FaultKind.VOCABULARY, file, inner.key_position,
                "'stderr' is not a tolerance: write "
                "'stderr_ignored: true'"))
        elif inner.key in ("whitespace", "regions", "stderr_ignored"):
            value = _bool(inner, file, fault_list)
            if value is not None: field_db[inner.key] = value
        elif inner.key in ("eq_pattern", "nothing"):
            value = _string_list(inner, file, fault_list)
            if value is None: continue
            #  A PATTERN THAT DOES NOT COMPILE IS REFUSED WHERE IT IS READ
            #  (B-30), with compare's own engine: never a traceback in
            #  'hwut.play', never 'compare [FAIL]' in the run.
            bad = _pattern_fault(value) if inner.key == "eq_pattern" \
                  else None
            if bad is not None:
                fault_list.append(Fault(
                    E_FaultKind.TYPE, file, inner.node.position,
                    "'eq_pattern' %s is no regular expression: %s"
                    % bad))
                continue
            field_db[inner.key] = value
        elif inner.key == "constraint_module":
            #  ONE PYTHON FILE (ruled 2026-11-18), read from the test
            #  directory; whether it loads is asked where the directory
            #  is known ('explorer._constraint_module_refused').
            value = _string(inner, file, fault_list)
            if value is None: continue
            if not value.endswith(".py"):
                fault_list.append(Fault(
                    E_FaultKind.TYPE, file, inner.node.position,
                    "'constraint_module' names a Python file, "
                    "'<name>.py': not '%s'" % value))
                continue
            field_db["constraint_module"] = value
        elif inner.key == "constraints":
            if _off_f(inner.node):
                field_db["constraints"] = ()
            else:
                value = _string_list(inner, file, fault_list)
                if value is not None:
                    #  WHAT IS ADMITTED HERE IS WHAT THE RUN CAN COMPILE
                    #  (G-3): compare's own door judges each expression,
                    #  and a refused one is a fault with its position.
                    #  A CALL TO A NAME THE FIXED NAMESPACE DOES NOT HOLD
                    #  is judged where the constraint module is known --
                    #  it may come from a 'hwut.conf' above
                    #  ('explorer._constraint_module_refused').
                    good_f = True
                    for expression in value:
                        reason = constraint_fault_of(expression,
                                                     open_call_f=True)
                        if reason is None: continue
                        good_f = False
                        fault_list.append(Fault(
                            E_FaultKind.REFUSED, file, _position_of(inner.node, inner),
                            "constraint %s" % reason))
                    if good_f: field_db["constraints"] = value
        elif inner.key in _MARKER_PAIR_DB:
            _marker_pair(inner, field_db, file, fault_list)
        else:
            fault_list.append(Fault(
                E_FaultKind.VOCABULARY, file, inner.key_position,
                "unknown tolerance '%s'; known: %s"
                % (inner.key, TOLERANCE_KEYS)))
    return Tolerance(**field_db)


DIFF_DISPLAY_KEYS = "search_budget, margin, lowest_n, context_k"

#  key -> (integer_f, lowest, highest): the range each number must lie in.
_DIFF_DISPLAY_RANGE_DB = {
    "search_budget": (True,  1,   None),
    "margin":        (False, 0.0, 1.0),
    "lowest_n":      (True,  1,   None),
    "context_k":     (True,  0,   None),
}


def _diff_display_parameters(entry, file, fault_list):
    """
    RETURN: DiffDisplayParameters, how differences are aligned for
            display (compare C-16): 'search_budget' and 'lowest_n' whole
            numbers >= 1,
            'context_k' a whole number >= 0, 'margin' in [0..1].
            None, the value is no scope (fault recorded).

    Compare owns every default; this record holds only what was stated.
    """
    node = entry.node
    if not isinstance(node, ObjectNode):
        fault_list.append(Fault(
            E_FaultKind.TYPE, file, _position_of(node, entry),
            "'diff_display_parameters' is a scope: %s" % DIFF_DISPLAY_KEYS))
        return None
    field_db = {}
    for inner in node.entry_list:
        spec = _DIFF_DISPLAY_RANGE_DB.get(inner.key)
        if spec is None:
            fault_list.append(Fault(
                E_FaultKind.VOCABULARY, file, inner.key_position,
                "unknown diff_display_parameters key '%s'; known: %s"
                % (inner.key, DIFF_DISPLAY_KEYS)))
            continue
        value = _number(inner, file, fault_list)
        if value is None: continue
        integer_f, lowest, highest = spec
        if (integer_f and not isinstance(value, int)) \
           or value < lowest or (highest is not None and value > highest):
            fault_list.append(Fault(
                E_FaultKind.TYPE, file, inner.node.position,
                "'%s' is %s %s%s" % (inner.key,
                    "a whole number" if integer_f else "a number",
                    ">= %s" % lowest if highest is None else "in [%s..%s]" % (lowest, highest),
                    "")))
            continue
        field_db[inner.key] = value if integer_f else float(value)
    return DiffDisplayParameters(**field_db)


def _caps(entry, file, fault_list, platform_f=False):
    """
    RETURN: Caps, what the author permits the process to spend and reach.
            None, the value is no scope (fault recorded).

    Every field procsitter caps stands here; procsitter owns the defaults,
    and this record holds only what was stated.
    """
    node = entry.node
    if not isinstance(node, ObjectNode):
        fault_list.append(Fault(
            E_FaultKind.TYPE, file, _position_of(node, entry),
            "'caps' is a scope of process caps"))
        return None

    field_db = {}
    for inner in node.entry_list:
        #  'none' -- NO LIMIT (plan/50 PF-5b): a value, not an absence.
        if inner.key in _CAP_POSITIVE_SET and _null_f(inner.node):
            field_db[inner.key] = NO_LIMIT
            continue
        if inner.key in _CAP_POSITIVE_SET:
            value = _number(inner, file, fault_list)
            if value is None: continue
            if value <= 0:
                fault_list.append(Fault(
                    E_FaultKind.TYPE, file, inner.node.position,
                    "'%s' must be greater than zero" % inner.key))
                continue
            field_db[inner.key] = _CAP_POSITIVE_SET[inner.key](value)
        elif inner.key == "network":
            value = _bool(inner, file, fault_list)
            if value is not None: field_db["network"] = value
        elif inner.key == "write_directory_list":
            value = _string_list(inner, file, fault_list)
            if value is not None:
                field_db["write_directory_list"] = value
        elif inner.key == "toolbox" and not platform_f:
            value = _caps_platform(inner, file, fault_list)
            if value is not None:
                field_db["platform_db"] = value
                field_db["platform_position_db"] = {
                    name.key: (file, name.key_position)
                    for name in inner.node.entry_list}
        else:
            fault_list.append(Fault(
                E_FaultKind.VOCABULARY, file, inner.key_position,
                _CAPS_PLATFORM_GONE_TEXT if inner.key == "platform" else
                "'toolbox' stands in 'caps' alone, not in a toolbox's "
                "block" if inner.key == "toolbox" else
                "unknown cap '%s'" % inner.key))
    #  THE GENERAL PART STANDS IN THE ROOT ALONE (plan/50 PF-5c, ruled
    #  2026-12-09): elsewhere a cap is said for a toolbox by name.
    if not platform_f and not _root_conf_f(file):
        for inner in node.entry_list:
            if inner.key in field_db and inner.key != "platform_db" \
               and inner.key != "toolbox":
                fault_list.append(Fault(
                    E_FaultKind.VOCABULARY, file, inner.key_position,
                    "'%s' for every toolbox stands in 'HWUT_ROOT/"
                    "setup.conf' alone => say it for a toolbox: 'caps { "
                    "toolbox { local { %s: ... } } }' ('hwut.renovate' "
                    "rewrites it)" % (inner.key, inner.key)))
                break
    return Caps(**field_db)


def _root_conf_f(file):
    """RETURN: bool, True where 'file' is a 'HWUT_ROOT/setup.conf'."""
    part_list = os.path.normpath(str(file)).split(os.sep)
    return part_list[-2:] == ["HWUT_ROOT", "setup.conf"]


def _caps_platform(entry, file, fault_list):
    """
    RETURN: dict, toolbox name -> Caps, the region of FREE NAMES in
            'caps { toolbox { <name> { ... } } }' (plan/50 PF-5);
            None, the value is no scope (fault recorded).
    """
    node = entry.node
    if not isinstance(node, ObjectNode):
        fault_list.append(Fault(
            E_FaultKind.TYPE, file, _position_of(node, entry),
            "'toolbox' in 'caps' is a scope: one block per toolbox "
            "name, 'toolbox { linux { timeout_sec: 900 } }'"))
        return None
    platform_db = {}
    for inner in node.entry_list:
        caps = _caps(inner, file, fault_list, platform_f=True)
        if caps is not None: platform_db[inner.key] = caps
    return platform_db


#  What each marker pair encloses, for the message that refuses a bad one.
_MARKER_PAIR_DB = {"analogy": "the analogy markers",
                   "comment": "the markers of an ignored line"}

#  THE FIVE THAT MOVED INTO 'tolerance' (E-42): old key -> its leaf.
#  'eq-pattern' loses its hyphen on the way in: one scope, one spelling.
MOVED_INTO_TOLERANCE_DB = {"eq-pattern":  "eq_pattern",
                           "nothing":     "nothing",
                           "analogy":     "analogy",
                           "constraints": "constraints",
                           "comment":     "comment"}


def _marker_pair(entry, parameter_db, file, fault_list):
    """RETURN: None. A marker pair -- 'analogy' and 'comment' alike: two
    elements, the opening and the closing. Absence takes the owner's own
    pair; the empty tuple is OFF, stated.

    Off may be written '[]', 'false', 'no', or an empty value. Absence is
    never off.
    """
    key   = entry.key
    node  = entry.node
    what  = _MARKER_PAIR_DB[key]
    field = key

    if isinstance(node, ScalarNode) and node.value is True:
        fault_list.append(Fault(
            E_FaultKind.TYPE, file, node.position,
            "'%s: true' says nothing: leave '%s' unstated for %s, or "
            "name the pair" % (key, key, what)))
        return

    if _off_f(node):
        parameter_db[field] = ()
        return

    if isinstance(node, ListNode):
        value = _string_list(entry, file, fault_list)
        if value is None: return
        if len(value) != 2:
            fault_list.append(Fault(
                E_FaultKind.TYPE, file, node.position,
                "'%s' names two markers, the opening and the closing; "
                "%d given" % (key, len(value))))
            return
        parameter_db[field] = value
        return

    fault_list.append(Fault(
        E_FaultKind.TYPE, file, _position_of(node, entry),
        "'%s' is a pair of markers, or '[]' for off" % key))


def _target(text, position, file, fault_list, what):
    """
    RETURN: Target, from 'file' or 'file choice' -- the call itself.
            None, the text names no target (fault recorded).
    """
    word_list = text.split()
    if len(word_list) == 1:  return Target(word_list[0])
    if len(word_list) == 2:  return Target(word_list[0], word_list[1])
    fault_list.append(Fault(
        E_FaultKind.TYPE, file, position,
        "'%s' takes a target: a file name, or a file name and a choice "
        "name; '%s' names %d words" % (what, text, len(word_list))))
    return None


def _target_list(entry, file, fault_list):
    """
    RETURN: tuple[Target] | None, the targets of a list-valued key.

    The empty list is a statement: nothing collides.
    """
    text_list = _string_list(entry, file, fault_list)
    if text_list is None: return None
    result = []
    for text in text_list:
        target = _target(text, _position_of(entry.node, entry), file,
                         fault_list, entry.key)
        if target is not None: result.append(target)
    return tuple(result)


def _dependency(entry, file, fault_list):
    """
    RETURN: dict, Target -> tuple[Target] -- what must have RUN before
            each target; 'None' where the value is no object.

    The relation is an ordering and not a success relation; a verdict
    never enters it.
    """
    if not isinstance(entry.node, ObjectNode):
        fault_list.append(Fault(
            E_FaultKind.TYPE, file, entry.key_position,
            "'dependency' is an object of target -> list of targets"))
        return None

    result = {}
    for inner in entry.node.entry_list:
        target = _target(inner.key, inner.key_position, file, fault_list,
                         "dependency")
        if target is None: continue
        needed = _target_list(inner, file, fault_list)
        if needed is None: continue
        result[target] = needed
    return result


def _app_defaults(entry, file, fault_list):
    """
    RETURN: [0] TestParameters, what every application of the directory
                receives. It does not overwrite: what an application
                states itself stands.
            [1] dict, key -> Position -- so a value taken from here can
                name the line it stands on.
    """
    if not isinstance(entry.node, ObjectNode):
        fault_list.append(Fault(
            E_FaultKind.TYPE, file, entry.key_position,
            "'app_defaults' is a scope of test parameters"))
        return None, {}

    parameters  = {}
    position_db = {}
    for inner in entry.node.entry_list:
        if inner.key in KEY_TO_FIELD:
            _parameter(inner, parameters, file, fault_list, position_db)
        else:
            fault_list.append(Fault(
                E_FaultKind.VOCABULARY, file, inner.key_position,
                _REQUIRES_GONE_TEXT if inner.key == "requires" else
                "unknown key '%s' in 'app_defaults'" % inner.key))
    return TestParameters(**parameters), position_db


#  The STANDARD targets: fixed semantics, their own top-level keys. The
#  'target { }' dictionary exists so the open-ended namespace can never
#  collide with them; a standard name inside it is refused by name (E-7).
_STANDARD_TARGET_SET = ("on_entry", "on_exit", "on_before_test",
                        "on_after_test")

def _target_map(entry, file, fault_list):
    """RETURN: dict, target name -> tuple[str], its chain of calls as
    written ('$( ... )' each, intend/65) -- the user-defined targets of
    'hwut.execute' (E-7)."""
    if not isinstance(entry.node, ObjectNode):
        fault_list.append(Fault(
            E_FaultKind.TYPE, file, entry.key_position,
            "'target' is an object of target names"))
        return {}
    result = {}
    for target in entry.node.entry_list:
        if target.key in _STANDARD_TARGET_SET:
            fault_list.append(Fault(
                E_FaultKind.VOCABULARY, file, target.key_position,
                "'%s' is a standard target with its own key; it cannot "
                "stand inside 'target { }'" % target.key))
            continue
        value = _calls(target, file, fault_list, COMMANDS,
                       key="target.%s" % target.key)
        if value is not None: result[target.key] = value
    return result


#  THE CAPS A TEST MAY STATE: the vocabulary of 'caps { }'.
_CAP_NAME_SET = tuple(sorted(tuple(_CAP_POSITIVE_SET)
                             + ("network", "write_directory_list")))


def _platform(entry, file, fault_list):
    """
    RETURN: tuple of (str, dict), the platforms of 'platform: [ ... ]'
            in their order -- (name, spec) per entry, 'spec' the entry's
            keys as written ('{}' for the bare "local"), its 'tools' a
            tuple of str -- if the list reads (spec/42 section 1).
            None, else: every fault recorded by name, nothing run.

    hwut reads 'name', 'kind' and 'tools' (intend/26 o-50); every other
    key is the kind's, and the kind checks it ('platforms.entry_faults', ruling
    14). 'local' takes 'tools' and the step scripts (run O-57; o-56 before:
    'tools' alone).
    """
    if not isinstance(entry.node, ListNode):
        fault_list.append(Fault(
            E_FaultKind.TYPE, file, _position_of(entry.node, entry),
            "'platform' is a list: [ { name: ..., kind: ..., tools: [...] } ]"))
        return None
    if not entry.node.item_list:
        fault_list.append(Fault(
            E_FaultKind.VOCABULARY, file, _position_of(entry.node, entry),
            "'platform' names no platform -- leave it out"))
        return None
    result, ok_f = [], True
    for item in entry.node.item_list:
        pair = _platform_entry(item, file, fault_list)
        if pair is None:
            ok_f = False
        elif pair[0] in (name for name, _ in result):
            fault_list.append(Fault(
                E_FaultKind.VOCABULARY, file, item.position,
                "platform '%s' named twice" % pair[0]))
            ok_f = False
        else:
            result.append(pair)
    return tuple(result) if ok_f else None


def _toolbox_gone_text(name, tools):
    """RETURN: str, the refusal of a 'platform' entry that is a toolbox now
    (spec/63 section 7): 'name' its name, 'tools' what its toolbox names."""
    more = "" if name == platforms.LOCAL else \
           "; the container is a tool that holds others, defined in " \
           "HWUT_ROOT/tools.conf"
    return "platform '%s' is a toolbox now => toolboxes { %s: [ %s ] }%s" \
           % (name, name, tools, more)


def _platform_entry(item, file, fault_list):
    """
    RETURN: (str, dict), one platform of the list -- the bare "local"
            as ('local', {}), an object as (its name, its keys) -- if it
            reads.
            None, else: its faults recorded.
    """
    if isinstance(item, ScalarNode) and isinstance(item.value, str):
        if item.value == platforms.LOCAL:
            fault_list.append(Fault(
                E_FaultKind.VOCABULARY, file, item.position,
                _toolbox_gone_text(platforms.LOCAL, "\"<tool>\"")))
            return None
        fault_list.append(Fault(
            E_FaultKind.VOCABULARY, file, item.position,
            "platform '%s': a bare name is \"local\" alone -- any other "
            "platform is { name: ..., kind: ... }" % item.value))
        return None
    if not isinstance(item, ObjectNode):
        fault_list.append(Fault(
            E_FaultKind.TYPE, file, item.position,
            "a 'platform' entry is { name: ..., kind: ... }"))
        return None
    spec, position_db, ok_f = {}, {}, True
    for inner in item.entry_list:
        position_db[inner.key] = inner.key_position
        if inner.key == "tools":
            tool_tuple = _string_list_or_empty(inner, file, fault_list)
            if tool_tuple is None or any(not t.strip() for t in tool_tuple):
                if tool_tuple is not None:
                    fault_list.append(Fault(
                        E_FaultKind.VOCABULARY, file, inner.key_position,
                        "'tools' names tools; a name is empty"))
                ok_f = False
            else:
                spec["tools"] = tuple(dict.fromkeys(tool_tuple))
            continue
        if isinstance(inner.node, ScalarNode) and inner.node.value is not None:
            spec[inner.key] = inner.node.value
            continue
        #  A BLOCK OR A LIST WHERE ONE VALUE STANDS (B-41): said as what
        #  it is -- "wants a value" read as if none had been written.
        if inner.key == "caps":
            text = "'caps' is no key of a 'platform' entry: a platform's " \
                   "caps stand where the test's do, 'caps { toolbox { " \
                   "<name> { ... } } }' (run O-45)"
        else:
            text = "a 'platform' entry's key '%s' takes one value, a " \
                   "string or a number -- not a block or a list" % inner.key
        fault_list.append(Fault(E_FaultKind.TYPE, file, inner.key_position,
                                text))
        ok_f = False
    name = spec.get("name")
    if not isinstance(name, str) or not name:
        fault_list.append(Fault(
            E_FaultKind.VOCABULARY, file, item.position,
            "a 'platform' entry without 'name'"))
        return None
    if name == platforms.LOCAL or (spec.get("kind") == "container"
                                   and spec.get("role") != "host"):
        fault_list.append(Fault(
            E_FaultKind.VOCABULARY, file, item.position,
            _toolbox_gone_text(name, ", ".join(
                '"%s"' % tool for tool in spec.get("tools", ()))
                if name == platforms.LOCAL else "\"<the container>\"")))
        return None
    kind = spec.get("kind")
    if kind is None:
        fault_list.append(Fault(
            E_FaultKind.VOCABULARY, file, item.position,
            "platform '%s': 'kind' missing -- known: %s"
            % (name, ", ".join(platforms.kind_tuple()))))
        return None
    if kind not in platforms.kind_tuple():
        fault_list.append(Fault(
            E_FaultKind.VOCABULARY, file, position_db["kind"],
            "platform '%s': kind '%s' is not known -- known: %s"
            % (name, kind, ", ".join(platforms.kind_tuple()))))
        return None
    for key, text in platforms.entry_faults(
            name, {k: v for k, v in spec.items() if k != "tools"}):
        fault_list.append(Fault(E_FaultKind.VOCABULARY, file,
                                position_db.get(key, item.position), text))
        ok_f = False
    return (name, spec) if ok_f else None


def _extensions(entry, language, claimed_db, file, fault_list):
    """
    RETURN: list of str, the extensions that 'entry' gives to 'language',
                         each noted in 'claimed_db' (extension -> language);
            None, where it is no list of texts.

    One without its '.', and one that is claimed already, is a fault.
    """
    value = _string_list(entry, file, fault_list)
    if value is None: return None
    for extension in value:
        if not extension.startswith("."):
            said = "extension '%s' of language '%s' must start with '.'" \
                   % (extension, language)
        elif extension in claimed_db:
            said = "extension '%s' is claimed by '%s' and by '%s': one " \
                   "extension selects one language" \
                   % (extension, claimed_db[extension], language)
        else:
            claimed_db[extension] = language
            continue
        fault_list.append(Fault(E_FaultKind.TYPE, file, entry.key_position,
                                said))
    return value


def _language_setup(entry, file, fault_list):
    """
    RETURN: dict, language name -> LanguageSetup (R-73).

    An extension two entries claim draws a fault naming both: the
    binding must be a function, or a file's language would depend on
    the order the table was written in.
    """
    if not isinstance(entry.node, ObjectNode):
        fault_list.append(Fault(
            E_FaultKind.TYPE, file, entry.key_position,
            "'language-setup' is an object of language names"))
        return {}
    result       = {}
    claimed_db   = {}                         # extension -> language
    for language in entry.node.entry_list:
        if not isinstance(language.node, ObjectNode):
            fault_list.append(Fault(
                E_FaultKind.TYPE, file, language.key_position,
                "language '%s' must carry an object" % language.key))
            continue
        field_db = {}
        for inner in language.node.entry_list:
            #  'profiler' is OUT of the vocabulary (R-73 amended 2026-12-01):
            #  a key validated but consumed by nothing misleads its author.
            if inner.key == "interpreter":
                value = _calls(inner, file, fault_list, PREFIX)
                if value is not None: field_db["interpreter"] = value
            elif inner.key == "tools":
                value = _tool_names(inner, file, fault_list)
                if value is not None: field_db["tools"] = value
            elif inner.key == "coverage_target":
                value = _string(inner, file, fault_list)
                if value is not None: field_db[inner.key] = CText(value)
            elif inner.key == "coverage":
                if isinstance(inner.node, ListNode):
                    fault_list.append(Fault(
                        E_FaultKind.TYPE, file, inner.key_position,
                        "'coverage' of language '%s' names ONE tool, "
                        "not a list (coverage D-46)" % language.key))
                    continue
                value = _string(inner, file, fault_list)
                if value is not None: field_db["coverage"] = value
            elif inner.key == "format":
                value = _string(inner, file, fault_list)
                if value is not None: field_db["coverage_format"] = value
            elif inner.key == "extensions":
                value = _extensions(inner, language.key, claimed_db, file,
                                    fault_list)
                if value is not None: field_db["extensions"] = value
            else:
                fault_list.append(Fault(
                    E_FaultKind.VOCABULARY, file, inner.key_position,
                    "unknown key '%s' in language '%s'"
                    % (inner.key, language.key)))
        _coverage_faults(language, field_db, file, fault_list)
        result[language.key] = LanguageSetup(**field_db)
    return result


def _coverage_faults(language, field_db, file, fault_list):
    """
    RETURN: None. Appends a fault where the language's 'coverage' names
            a tool hwut does not drive, or its 'format' one that tool
            does not offer, or a 'format' stands without a tool
            (coverage D-46, D-49). Whether the machine HAS the tool is
            the run's question, not the conf's.
    """
    from ...coverage.api import CoverageRefused, framework_of, callable_tuple
    tool        = field_db.get("coverage")
    format_name = field_db.get("coverage_format")
    position    = language.key_position
    if tool is None:
        if format_name is not None:
            fault_list.append(Fault(
                E_FaultKind.VOCABULARY, file, position,
                "language '%s' names a coverage 'format' and no "
                "'coverage' tool" % language.key))
        return
    try:
        framework = framework_of(tool)
    except CoverageRefused:
        framework = None
    if framework is None or not framework.offered_format_tuple:
        fault_list.append(Fault(
            E_FaultKind.VOCABULARY, file, position,
            "coverage tool '%s' of language '%s' is %s; tools hwut "
            "drives: %s"
            % (tool, language.key,
               "unknown" if framework is None else "read only",
               ", ".join("'%s'" % name for name in callable_tuple()))))
        return
    if format_name is not None \
       and format_name not in framework.offered_format_tuple:
        fault_list.append(Fault(
            E_FaultKind.VOCABULARY, file, position,
            "coverage tool '%s' offers no format '%s'; it offers %s"
            % (tool, format_name,
               ", ".join("'%s'" % name
                         for name in framework.offered_format_tuple))))


def _string_list_or_empty(entry, file, fault_list):
    """
    RETURN: tuple[str] | None -- as '_string_list', but an EMPTY list is
            an answer (coverage D-2) and comes back as '()'.
    """
    node = entry.node
    if isinstance(node, ListNode) and not node.item_list: return ()
    return _string_list(entry, file, fault_list)


def _apps(entry, file, fault_list):
    """RETURN: dict, source file name -> TestAppSpec (origin CONF)."""
    if not isinstance(entry.node, ObjectNode):
        fault_list.append(Fault(
            E_FaultKind.TYPE, file, entry.key_position,
            "'apps' is an object of source file names"))
        return {}
    result = {}
    for app in entry.node.entry_list:
        if not isinstance(app.node, ObjectNode):
            fault_list.append(Fault(
                E_FaultKind.TYPE, file, app.key_position,
                "'apps' entry '%s' must carry an object" % app.key))
            continue
        written = path_written(app)
        if written is not None:
            #  A FILE NAME WRITTEN BARE: its dot parted a path (intend/61
            #  o-10, ruled 2026-12-19). Said as what it is, with the
            #  remedy, instead of 'unknown key' and 'does not exist'.
            fault_list.append(Fault(
                E_FaultKind.SYNTAX, file, app.key_position,
                "'%s' is read as a path: its dot parts two keys. A file "
                "name as a key carries quotes: \"%s\"" % (written, written)))
            continue
        spec, app_fault_list = validate_header(app.node, file,
                                               origin=E_Origin.CONF,
                                               source_file=app.key)
        fault_list.extend(app_fault_list)
        if spec is not None:
            result[app.key] = spec
    return result


def _off_f(node):
    """
    RETURN: bool, the node says OFF -- '[]', 'false', 'no', 'null',
            'nil', 'none', 'nihil', or a value left empty.

    Absence is NOT off: a key that is not written at all never reaches
    here, and takes its owner's default.
    """
    if isinstance(node, ListNode):   return not node.item_list
    if isinstance(node, ScalarNode): return node.value is False \
                                         or node.value is None
    return False


def _null_f(node):
    """RETURN: bool, the node is bound to nothing."""
    return isinstance(node, ScalarNode) and node.value is None


def _nothing_stated(entry, file, fault_list):
    """RETURN: None. Records the fault of a key bound to nothing where
    something is required."""
    fault_list.append(Fault(
        E_FaultKind.TYPE, file, _position_of(entry.node, entry),
        "'%s' is bound to nothing; leave it unstated for the default, or "
        "name a value" % entry.key))


#  CmdScheme (intend/65): '$( )' CALLS, NOTHING ELSE DOES. Per key that
#  calls, the form its value must have; checked here, where the tree is
#  read, before anything runs. An ELEMENT is one string that is one call
#  as a whole ('hwucon_facade.call_line'), its inside split by C-1.
#
#      COMMANDS   an ELEMENT, or a list of them: a chain, run in order
#      COMMAND    exactly one ELEMENT
#      PREFIX     exactly one ELEMENT; hwut appends the file
#      CAPTURE    text, or exactly one ELEMENT whose output is the value
COMMANDS, COMMAND, PREFIX, CAPTURE = "COMMANDS", "COMMAND", "PREFIX", \
                                     "CAPTURE"
CMD_SCHEME_DB = {
    "on_entry":       COMMANDS,  "on_exit":        COMMANDS,
    "on_before_test": COMMANDS,  "on_after_test":  COMMANDS,
    "target.*":       COMMANDS,
    "execute":        COMMAND,   "deploy.flash":   COMMAND,
    "interpreter":    PREFIX,
    "get_data.revision":             CAPTURE,
    "get_data.local_changes_detect": CAPTURE,
}


def call_fault(key, text, scheme):
    """
    RETURN: str,  why 'text', the value (or one element) of 'key', is off
                  its 'scheme' -- the remedy in it;
            None, where it fits.
    """
    from ....auxiliary import command as command_line
    try:
        line = call_line(text, chain_f=(scheme == COMMANDS))
        if line is not None:
            command_line.word_list(line)
    except command_line.CommandRefused as refusal:
        return "'%s': %s" % (key, " ".join(part.strip() for part
                                           in str(refusal).splitlines()))
    if line is None and scheme != CAPTURE:
        return ("'%s' is a call: write \"%s\" (intend/65)"
                % (key, call_text(text.strip()
                                  or "<program> <argument>...")))
    return variables.unknown_text(key, CText(text)) \
           if key in variables.NAME_DB else None


def _calls(entry, file, fault_list, scheme, key=None):
    """
    RETURN: tuple[str], the elements of a COMMANDS value as written --
                 one for a string, each of a list -- if every one is one
                 call;
            str, the command line inside the one call of a COMMAND or
                 PREFIX value; the value as written for CAPTURE;
            None, else -- a fault recorded per element off the scheme.
    """
    key  = key or entry.key
    node = entry.node
    if scheme == COMMANDS and isinstance(node, ListNode):
        element_list = _string_list(entry, file, fault_list)
        if element_list is None: return None
        if not element_list:
            fault_list.append(Fault(
                E_FaultKind.TYPE, file, _position_of(node, entry),
                "'%s' is an empty chain: state one '$( )' or none" % key))
            return None
    elif isinstance(node, ListNode):
        fault_list.append(Fault(
            E_FaultKind.TYPE, file, _position_of(node, entry),
            "'%s' is one call, not a list: \"$( <program> <argument>... )\""
            % key))
        return None
    else:
        value = _string(entry, file, fault_list)
        if value is None: return None
        element_list = (value,)
    faulty_f = False
    for element in element_list:
        said = call_fault(key, element, scheme)
        if said is None: continue
        fault_list.append(Fault(E_FaultKind.TYPE, file,
                                _position_of(node, entry), said))
        faulty_f = True
    if faulty_f: return None
    if scheme == COMMANDS: return tuple(element_list)
    if scheme == CAPTURE:  return element_list[0]
    return call_line(element_list[0])


def _string(entry, file, fault_list):
    """RETURN: str | None; a fault when the value is not a string."""
    node = entry.node
    if _null_f(node):
        _nothing_stated(entry, file, fault_list)
        return None
    if isinstance(node, ScalarNode) and isinstance(node.value, str):
        return node.value
    fault_list.append(Fault(
        E_FaultKind.TYPE, file, _position_of(node, entry),
        "'%s' must be a string" % entry.key))
    return None


def _number(entry, file, fault_list):
    """RETURN: int | float | None; a fault when not a number."""
    node = entry.node
    if _null_f(node):
        _nothing_stated(entry, file, fault_list)
        return None
    if isinstance(node, ScalarNode) \
       and isinstance(node.value, (int, float)) \
       and not isinstance(node.value, bool):
        return node.value
    fault_list.append(Fault(
        E_FaultKind.TYPE, file, _position_of(node, entry),
        "'%s' must be a number" % entry.key))
    return None


def _exit(entry, file, fault_list):
    """RETURN: int | str | None, the exit status a test means: 0..255,
    or 'any'; None and a fault where it is neither (F-11). No status is
    reserved (intend/56)."""
    node = entry.node
    if _null_f(node):
        _nothing_stated(entry, file, fault_list)
        return None
    value = node.value if isinstance(node, ScalarNode) else None
    if value == "any": return "any"
    if isinstance(value, int) and not isinstance(value, bool) \
       and 0 <= value <= 255:
        return value
    fault_list.append(Fault(
        E_FaultKind.TYPE, file, _position_of(node, entry),
        "'exit' is a status 0..255, or \"any\""))
    return None


def _bool(entry, file, fault_list):
    """RETURN: bool | None; a fault when not a boolean."""
    node = entry.node
    if _null_f(node):
        _nothing_stated(entry, file, fault_list)
        return None
    if isinstance(node, ScalarNode) and isinstance(node.value, bool):
        return node.value
    fault_list.append(Fault(
        E_FaultKind.TYPE, file, _position_of(node, entry),
        "'%s' must be a boolean" % entry.key))
    return None


def _skip(entry, file, fault_list):
    """
    RETURN: dict, file name (a glob of the directory's own files) ->
                  None, the whole file is not run on this system, or a
                  tuple of str, the choices that are not -- from the list
                  'skip: ["test-exit.sh signal", "test-board.py"]', each
                  entry a case as 'hwut.run' names one: '<file>' or
                  '<file> <choice>';
            empty, where the list is empty or reads not: every fault
                  recorded by name.

    A LIST, so that a variant replaces it whole: the base states
    'skip: []', '@OS.<SYSTEM> { skip: [...] }' adapts it (HWUCON H-73: a
    variant adapts what stands; ruled 2026-12-21 (a)).
    """
    value = _string_list_or_empty(entry, file, fault_list)
    if value is None: return {}
    result = {}
    for text in value:
        word_list = text.split()
        if len(word_list) not in (1, 2):
            fault_list.append(Fault(
                E_FaultKind.VOCABULARY, file, _position_of(entry.node, entry),
                "'skip' entry '%s': a case as 'hwut.run' names it -- "
                "'<file>' or '<file> <choice>'" % text))
            continue
        name = word_list[0]
        if len(word_list) == 1 or result.get(name, ()) is None:
            result[name] = None
        else:
            result[name] = tuple(dict.fromkeys(result.get(name, ())
                                               + (word_list[1],)))
    return result


def _string_list(entry, file, fault_list):
    """
    RETURN: tuple[str] | None -- from a list of strings, or from a single
            string (normalised); a fault otherwise.
    """
    node = entry.node
    if _null_f(node):
        _nothing_stated(entry, file, fault_list)
        return None
    if isinstance(node, ScalarNode) and isinstance(node.value, str):
        return (node.value,)
    if isinstance(node, ListNode):
        result = []
        for item in node.item_list:
            if isinstance(item, ScalarNode) \
               and isinstance(item.value, str):
                result.append(item.value)
            else:
                fault_list.append(Fault(
                    E_FaultKind.TYPE, file, item.position,
                    "'%s' carries strings only" % entry.key))
        return tuple(result)
    fault_list.append(Fault(
        E_FaultKind.TYPE, file, _position_of(node, entry),
        "'%s' must be a string or a list of strings" % entry.key))
    return None


def _position_of(node, entry):
    """RETURN: Position, the node's own if it has one, the key's else."""
    return getattr(node, "position", None) or entry.key_position


#  WHAT A 'hwut.conf' OR THE ROOT SAYS ABOUT TOOLS: key -> (field of the
#  DirectorySpec, its reader). 'platform' (intend/26 o-51, o-53) and
#  'toolboxes' (intend/63 H-24, H-32) are the root's alone -- 'plan/bubble.py'
#  refuses them below it; 'tools' holds for the subtree (o-54, o-57).
_TOOL_READER_DB = {
    "platform":  ("platform_tuple", _platform),
    "toolboxes": ("toolbox_tuple",  _toolboxes),
    "tools":     ("requires_tuple", _tool_names),
    "requires":  ("requires_tuple", _requires_gone),
}
