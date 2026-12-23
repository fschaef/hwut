"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: A COMMAND LINE hwut RUNS, WITHOUT A SHELL (intend/59 N-1 .. N-7).

hwut starts programs; it never starts a shell to do so. What a line means
is then the same on every operating system, and no system has to bring a
shell for hwut's own sake.

    "$( git rev-parse HEAD )"
          |
          |  1. split into words            quotes group; shell syntax
          |                                 is refused, by its sign
          |  2. '${NAME}' expanded          what hwut tells the call,
          |                                 'env { }', the environment
          |  3. first word resolved         'env.path', then PATH
          v
    [ "/usr/bin/git", "rev-parse", "HEAD" ]   started directly

    hwut {
        env { TOOLS:  "${HOME}/tools"
              PYTHON: "python3"
              path:   ["adm/tools", "${TOOLS}/bin"]
              @OS.WINDOWS { PYTHON: "python" } }
    }

    system_variant()   this system as a HWUCON variant: 'OS.WINDOWS', ...
    system_reading()   how hwut reads every configuration: for this
                       system's variant, with the systems declared
    project_env()      'env { }' of a root, read once per root and process
    call_line()        a string that is one '$( <command line> )' -> the line
    argv()             a command line -> the argv hwut starts
    resolve()          a program's name -> the file hwut starts
    run()              a command line run to its end, output captured

WHO NEEDS MORE than one program and its arguments writes
'<interpreter> <script>' and sees to it that both are there (N-3).

THE WORDS. Blanks separate; '"..."' and "'...'" group, the quotes fall.
A backslash is a character -- a Windows path is written as it is. A
'${NAME}' is expanded INSIDE its word, after the split: what a variable
holds never becomes a second word, and never syntax.

THE RESOLVING IS hwut'S OWN (N-4). MEASURED 2026-12-17 on windows-latest:
'subprocess.run(["bash", ...])' started 'System32/bash.exe', the WSL
placeholder, while PATH named Git's bash first -- that system searches
its own directories before PATH, and takes a relative program from the
PARENT's directory, not the one the command runs in.

A SERVICE BELOW EVERY LAYER, as 'revision.py' beside it.
______________________________________________________________________________
"""
import os
import re
import subprocess
import sys
from dataclasses import dataclass

from ..hwucon  import parser as hwucon
from .no_entry import (ROOT_CONF_NAME, TRANSIENT_DIRECTORY_NAME,
                       own_ground_f)

#  SHELL SYNTAX, each sign by the name a refusal gives it. A word of a
#  command line holds none of them outside '${NAME}'.
_SHELL_SIGN_DB = {
    "|": "a pipe", "&": "'&'", ";": "';'", "<": "a redirection",
    ">": "a redirection", "(": "'('", ")": "')'", "`": "a backquote",
    "$": "'$' outside '${NAME}'", "*": "a wildcard", "?": "a wildcard",
}
_VARIABLE_RE = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")
_COMMAND_OPEN = "$("
_REMEDY = "'<interpreter> <script>'"


class CommandRefused(Exception):
    """A command line that cannot be started as stated: its text is what
    is wrong and the remedy, ready to stand behind 'REFUSED: '."""


@dataclass(frozen=True, slots=True)
class CEnv:
    """'env { }' of a root: 'path_tuple' the directories searched before
    PATH, absolute; 'variable_db' the project's variables, expanded."""
    path_tuple:  tuple = ()
    variable_db: dict  = None

    def value(self, name, call_db=None):
        """RETURN: str, what '${name}' stands for: what hwut tells the
        call, else the project's variable, else the environment's; None,
        where no one states it."""
        if call_db and name in call_db:                   return call_db[name]
        if self.variable_db and name in self.variable_db: return self.variable_db[name]
        return os.environ.get(name)


NO_ENV  = CEnv((), {})
_ENV_DB = {}        # (root, system) -> CEnv: once per process
_AT_DB  = {}        # directory -> CEnv of the root above it


def expand(text, env=NO_ENV, call_db=None):
    """
    RETURN: str, 'text' with every '${NAME}' replaced by what it stands
                 for ('CEnv.value')
            raises CommandRefused, where a name is stated nowhere.
    """
    def value(match):
        answer = env.value(match.group(1), call_db)
        if answer is None:
            raise CommandRefused("'${%s}' is stated nowhere -- not by hwut, "
                                 "not in 'env { }' of %s, not in the "
                                 "environment" % (match.group(1),
                                                  ROOT_CONF_NAME))
        return answer
    return _VARIABLE_RE.sub(value, text)


def word_list(line):
    """
    RETURN: list[str], the words of the command line 'line', quotes
                 fallen, '${NAME}' still standing
            raises CommandRefused, where the line holds shell syntax, a
                 quote left open, or no word at all.
    """
    answer, word, quote, i = [], None, None, 0
    while i < len(line):
        c = line[i]
        if quote is not None:
            if c == quote: quote = None
            else:          word += c
        elif c in "\"'":
            quote = c
            if word is None: word = ""
        elif c in " \t\n":
            if word is not None: answer.append(word)
            word = None
        else:
            match = _VARIABLE_RE.match(line, i) if c == "$" else None
            if match is not None:
                word = (word or "") + match.group(0)
                i    = match.end()
                continue
            if c in _SHELL_SIGN_DB:
                raise CommandRefused(
                    "$ %s\n         %s is shell syntax -- hwut starts the "
                    "program itself, no shell; for more: %s"
                    % (line.strip(), _SHELL_SIGN_DB[c], _REMEDY))
            word = (word or "") + c
        i += 1
    if quote is not None:
        raise CommandRefused("$ %s\n         a quote (%s) is left open"
                             % (line.strip(), quote))
    if word is not None: answer.append(word)
    if not answer:
        raise CommandRefused("'$( )' names no program")
    return answer


def _candidate_list(path):
    """RETURN: list[str], the files 'path' may name as a program: itself;
    on Windows itself where it ends in an extension of PATHEXT, else
    itself with each of them -- a file of another kind starts nothing
    there, whatever its permissions say."""
    if os.name != "nt": return [path]
    extension_list = [e for e in os.environ.get(
                          "PATHEXT", ".COM;.EXE;.BAT;.CMD").split(";") if e]
    if os.path.splitext(path)[1].upper() in [e.upper()
                                              for e in extension_list]:
        return [path]
    return [path + e for e in extension_list]


def _program_f(path):
    """RETURN: bool, True where 'path' is a file that can be started."""
    return os.path.isfile(path) and os.access(path, os.X_OK)


def resolve(name, cwd, env=None, path=None):
    """
    RETURN: str, the file hwut starts for the program 'name': a name
                 holding a path separator taken from 'cwd'; a bare name
                 searched in 'env.path_tuple' ('env { }' of the root
                 above 'cwd' where None), then in 'path' (the PATH of
                 this process where None), the first match
            None, where nothing that can be started bears the name.
    """
    if env is None: env = env_at(cwd)
    separator_f = os.sep in name or (os.altsep is not None
                                     and os.altsep in name)
    if separator_f or os.path.isabs(name):
        for candidate in _candidate_list(os.path.join(cwd, name)):
            if _program_f(candidate): return candidate
        return None
    if path is None: path = os.environ.get("PATH", os.defpath)
    for directory in list(env.path_tuple) + path.split(os.pathsep):
        if not directory: continue
        for candidate in _candidate_list(os.path.join(directory, name)):
            if _program_f(candidate): return candidate
    return None


def argv(line, cwd, env=None, call_db=None):
    """
    RETURN: list[str], what hwut starts for the command line 'line' run
                 in 'cwd': the program's file, resolved, and its
                 arguments, each '${NAME}' expanded
            raises CommandRefused, where the line holds shell syntax, a
                 '${NAME}' stated nowhere, or names no program found.
    """
    if env is None: env = env_at(cwd)
    expanded = [expand(word, env, call_db) for word in word_list(line)]
    program  = resolve(expanded[0], cwd, env)
    if program is None:
        raise CommandRefused(
            "$ %s\n         '%s' is no program found -- searched: "
            "'env.path' of %s, then PATH"
            % (line.strip(), expanded[0], ROOT_CONF_NAME))
    return [program] + expanded[1:]


def _piece_list(text):
    """
    RETURN: list[(bool, str)], the string value 'text' cut at its
                 '$( <command line> )': (True, <command line>) for each,
                 in order, (False, <text>) for what stands between
            raises CommandRefused, where a '$(' is never closed.
    A ')' inside quotes belongs to the command line, not to the '$( )'.
    """
    answer, i = [], 0
    while True:
        begin = text.find(_COMMAND_OPEN, i)
        if begin == -1:
            if text[i:]: answer.append((False, text[i:]))
            return answer
        #  THE ')' THAT CLOSES stands outside quotes: a quoted one is
        #  the command's own ("... -c 'f(x)'").
        end, quote = -1, None
        for k in range(begin + len(_COMMAND_OPEN), len(text)):
            c = text[k]
            if quote is not None:
                if c == quote: quote = None
            elif c in "\"'": quote = c
            elif c == ")":
                end = k
                break
        if end == -1:
            raise CommandRefused("'%s': a '$(' is never closed" % text)
        if text[i:begin]: answer.append((False, text[i:begin]))
        answer.append((True, text[begin + len(_COMMAND_OPEN):end].strip()))
        i = end + 1


def call_line(text, chain_f=True):
    """
    RETURN: str,  the command line of 'text' where 'text' is ONE call as a
                  whole -- '$( <command line> )', blanks around allowed
                  (intend/65 CmdScheme, ELEMENT);
            None, where 'text' states no '$(' -- a string, nothing runs;
            raises CommandRefused, where it holds a '$(' but is not one
                  call as a whole: several in one string, text around
                  one, one never closed, or one with nothing inside.
    '$( )' CALLS; NOTHING ELSE DOES (intend/65). A chain is a list of
    such strings, one call each -- never several in one. 'chain_f' says
    whether the key takes a chain: the remedy names the list, or not.
    """
    if _COMMAND_OPEN not in text: return None
    piece_list = _piece_list(text)
    call_list  = [piece for call_f, piece in piece_list if call_f]
    text_list  = [piece for call_f, piece in piece_list
                  if not call_f and piece.strip()]
    if len(call_list) > 1 and not chain_f:
        raise CommandRefused(
            "'%s': %i calls in one string -- it takes one call, the "
            "whole string" % (text, len(call_list)))
    if len(call_list) > 1:
        raise CommandRefused(
            "'%s': %i calls in one string -- a chain is a list, one "
            "'$( )' per element: [%s]"
            % (text, len(call_list),
               ", ".join('"$( %s )"' % line for line in call_list)))
    if text_list:
        raise CommandRefused(
            "'%s': text around its '$( )' -- a call is the whole string"
            % text)
    if not call_list[0]:
        raise CommandRefused("'%s': a '$( )' with nothing inside" % text)
    return call_list[0]


def run(line, cwd, env=None, call_db=None, timeout=None, input=None):
    """
    RETURN: CompletedProcess, the command line 'line' run to its end in
                 'cwd', no shell between: 'returncode', 'stdout',
                 'stderr' (str)
            raises CommandRefused, as 'argv';
                   subprocess.TimeoutExpired, past 'timeout' seconds;
                   OSError, where the system refuses the start.
    """
    return subprocess.run(argv(line, cwd, env, call_db), cwd=cwd,
                          capture_output=True, text=True, input=input,
                          timeout=timeout)


def _env_fault(position, text):
    """RETURN: CommandRefused, a fault of 'env { }' at 'position'."""
    return CommandRefused("%s:%s: %s" % (ROOT_CONF_NAME, position, text))


def system_name(platform=None):
    """
    RETURN: str, the operating system, lower case: 'windows', 'linux',
            'macos', 'bsd' (every BSD), 'qnx' -- 'system_variant' writes
            it as a variant;
            else 'sys.platform' ('platform' where given) without its
            version digits.
    """
    name = (sys.platform if platform is None else platform) \
           .rstrip("0123456789")
    if name in ("win", "cygwin", "msys"):    return "windows"
    if name == "darwin":                     return "macos"
    if name.endswith("bsd") or name == "dragonfly": return "bsd"
    return name


#  THE SYSTEMS AS VARIANTS (C-6, ruled 2026-12-20): hwut declares them
#  ONCE and hands the declaration to every reading, so that no
#  configuration declares them itself.
SYSTEM_DECLARATION = "variants [ @OS [ WINDOWS, LINUX, MACOS, BSD, QNX ] ]"
_SYSTEM_TABLE      = []


def system_table():
    """RETURN: hwucon.ObjectNode, the symbol table that declares the
    systems ('SYSTEM_DECLARATION') and holds no key -- handed to every
    parse of a configuration ('system_reading')."""
    if not _SYSTEM_TABLE:
        document, _ = hwucon.parse(
            hwucon.source_lines(SYSTEM_DECLARATION), "<hwut>")
        _SYSTEM_TABLE.append(hwucon.givens(document))
    return _SYSTEM_TABLE[0]


def system_variant(platform=None):
    """
    RETURN: str, the HWUCON variant of this operating system ('platform'
                 where given) -- 'OS.WINDOWS', 'OS.LINUX', 'OS.MACOS',
                 'OS.BSD', 'OS.QNX' -- for which hwut reads every
                 configuration;
            None, where the system is none of them: then no '@OS.<SYSTEM>'
                 section applies.

    WHAT IS SPECIAL ON ONE SYSTEM stands in '@OS.<SYSTEM> { }' in any
    object of a configuration; the parser applies it (RATIONALE-command
    C-5, C-6; hwucon README section 16).
    """
    name = "OS." + system_name(platform).upper()
    return name if name in system_table().variants else None


def system_reading(platform=None):
    """
    RETURN: dict, the keyword arguments of 'hwucon.parse' with which
            hwut reads a configuration: 'variant_set', this system's
            variant (none where 'system_variant' gives None), 'given',
            the table that declares the systems.

        document, fault_list = hwucon.parse(line_list, file,
                                                **system_reading())
    """
    variant = system_variant(platform)
    return {"variant_set": {variant} if variant else set(),
            "given":       [system_table()]}


#  THE PROJECT'S OWN VARIANTS (intend/68): declared once, 'variants [ @OPT
#  [ O0, O3 ] ]' at the outermost level of 'HWUT_ROOT/setup.conf', beside
#  'hwut { }'; selected once for the whole process, by '--variant'.
_SELECTION     = []       # the names '--variant' selected
_TRIGGERED     = set()    # every variant whose section applied somewhere
_TABLE_DB      = {}       # root -> (stamp of 'setup.conf', its declaration)


class VariantRefused(ValueError):
    """A '--variant' selection that cannot be honoured: a name that is no
    '<NAMESPACE>.<NAME>', that nobody declares, or two of one namespace."""


def variants_selected(text, directory):
    """
    RETURN: None. The variants 'text' names -- '--variant's value, comma
            separated; '' for none -- are those every configuration of this
            process is read for from now on, beside the system's own.

    Raises VariantRefused where they cannot be: judged against what the
    root above 'directory' declares, before anything runs. A name taken
    in silence would be a run that measured something other than asked.
    """
    name_list = [word.strip() for word in text.split(",") if word.strip()]
    del _SELECTION[:]
    _TRIGGERED.clear()
    #  'env { }' was perhaps read for another selection.
    _ENV_DB.clear(); _AT_DB.clear()
    if not name_list: return
    root    = _root_above(directory)
    own     = tuple(_declaration_of(root).variants or ()) if root else ()
    reading = project_reading(directory)
    for name in name_list:
        if "." not in name:
            raise VariantRefused(
                "'--variant=%s': a variant is named with its namespace, "
                "'<NAMESPACE>.<NAME>'" % name)
        if name not in own and name not in system_table().variants:
            known = [path for path in own if "." in path]
            raise VariantRefused(
                "no variant '%s' is declared; '%s' declares %s"
                % (name, ROOT_CONF_NAME,
                   ", ".join(known) if known else "none"))
    try:
        hwucon.parse([], "--variant",
                     reading["variant_set"] | set(name_list),
                     given=reading["given"])
    except ValueError as error:                      # two of one namespace
        raise VariantRefused(str(error))
    _SELECTION.extend(name_list)


def variants_idle_note():
    """
    RETURN: str,  the NOTE naming the selected variants for which no
                  section applied in anything read since the selection:
                  the run was the one without them;
            None, where every one applied somewhere, or none is selected.
    """
    idle = [name for name in _SELECTION if name not in _TRIGGERED]
    if not idle: return None
    return "NOTE: no section applied for variant(s) %s" % ", ".join(idle)


def project_reading(directory, setup_f=False, platform=None):
    """
    RETURN: dict, the keyword arguments of 'hwucon.parse' with which hwut
            reads a configuration standing in 'directory' ('platform' as in
            'system_reading'): the variant of this system and those
            '--variant' selected; the tables that declare the systems, and
            the variants of the root above 'directory'.

    'setup_f' says that the text IS that root's 'setup.conf': it declares
    its variants itself. A bubble that does not declare a selected variant
    is read without it.
    """
    reading = dict(system_reading(platform), triggered=_TRIGGERED)
    root    = _root_above(directory)
    if root is None: return reading
    table = _declaration_of(root)
    known = set(table.variants or ())
    reading["variant_set"] = reading["variant_set"] \
                             | (known & set(_SELECTION))
    if known and not setup_f: reading["given"].append(table)
    return reading


def _root_above(directory):
    """
    RETURN: str, the nearest directory at or above 'directory' that holds
                 'HWUT_ROOT/setup.conf';
            None, where none does, or a transient ground ends the climb.
    """
    at = os.path.abspath(str(directory))
    while True:
        if os.path.isfile(os.path.join(at, ROOT_CONF_NAME)): return at
        above = os.path.dirname(at)
        if above == at \
           or own_ground_f(at, (TRANSIENT_DIRECTORY_NAME,)): return None
        at = above


def _declaration_of(root):
    """
    RETURN: hwucon.ObjectNode, a symbol table without a key that declares
            what '<root>/HWUT_ROOT/setup.conf' declares; it declares
            nothing where the file does not read -- its faults are said by
            who reads it for its content.
    """
    path = os.path.join(root, ROOT_CONF_NAME)
    try:
        stat  = os.stat(path)
        stamp = (stat.st_mtime_ns, stat.st_size)
        if root in _TABLE_DB and _TABLE_DB[root][0] == stamp:
            return _TABLE_DB[root][1]
        document, _ = hwucon.parse(
            hwucon.source_lines(hwucon.read_text(path)), path,
            given=[system_table()])
        #  The parser counts what it was handed among the declared.
        own   = tuple(path for path in document.variants or ()
                      if path not in system_table().variants)
        table = hwucon.ObjectNode(document.position, variants=own or None)
    except (OSError, UnicodeDecodeError):
        return hwucon.ObjectNode(hwucon.Position(1, 1))
    _TABLE_DB[root] = (stamp, table)
    return table


def project_env(root, system=None):
    """
    RETURN: CEnv, what 'hwut { env { } }' in '<root>/HWUT_ROOT/setup.conf'
                 states for the system 'system' (a 'system_name':
                 'windows', ...; this system's where None) -- 'path' as
                 absolute directories (a relative entry counts from
                 'root'), every other key a variable -- read ONCE per
                 root, system and process; the empty one where the root
                 states no 'env'
            raises CommandRefused, where the file cannot be read, 'env'
                 is no block, 'path' no list of strings, a variable no
                 string, a block stands in it, or a '${NAME}' in it is
                 stated nowhere.

        env { PYTHON: "python3"
              path:   ["adm/tools"]
              @OS.WINDOWS { PYTHON: "python" } }

    WHAT IS GENERAL STANDS IN 'env { }' ITSELF; what is special on one
    system in its section '@OS.WINDOWS', '@OS.LINUX', '@OS.MACOS',
    '@OS.BSD', '@OS.QNX', which the PARSER applies, key by key (C-5,
    C-6). A variable may name the
    ones stated above it, and the environment's.
    """
    root = os.path.realpath(root)
    reading = project_reading(root, setup_f=True, platform=system)
    variant = tuple(sorted(reading["variant_set"]))
    if (root, variant) in _ENV_DB: return _ENV_DB[(root, variant)]
    from .revision import root_block_entry
    entry = root_block_entry(root, "env", CommandRefused, reading)
    if entry is None:
        answer = NO_ENV
    elif not isinstance(entry.node, hwucon.ObjectNode):
        raise _env_fault(entry.key_position, "TYPE: 'env' is a block: "
                         "'env { path: [\"<directory>\"] }'")
    else:
        variable_db, path_entry = {}, None
        for item in entry.node.entry_list:
            if isinstance(item.node, hwucon.ObjectNode):
                lower = "OS." + item.key.upper() in system_table().variants
                raise _env_fault(item.key_position,
                                 "TYPE: 'env.%s' is a block; %s" % (item.key,
                                 ("what is special on one system is "
                                  "written '@OS.%s { }'" % item.key.upper())
                                 if lower else "'env' holds 'path' and "
                                 "variables"))
            if item.key == "path":
                path_entry = item
                continue
            value = item.node.value \
                    if isinstance(item.node, hwucon.ScalarNode) else None
            if not isinstance(value, str):
                raise _env_fault(item.key_position,
                                 "TYPE: 'env.%s' is a string" % item.key)
            try:
                variable_db[item.key] = expand(value, CEnv((), variable_db))
            except CommandRefused as refusal:
                raise _env_fault(item.key_position, "'env.%s': %s"
                                 % (item.key, refusal))
        path_list = []
        if path_entry is not None:
            node  = path_entry.node
            value = [element.value for element in node.item_list
                     if isinstance(element, hwucon.ScalarNode)] \
                    if isinstance(node, hwucon.ListNode) else None
            if value is None or len(value) != len(node.item_list) \
               or any(not isinstance(v, str) for v in value):
                raise _env_fault(path_entry.key_position,
                                 "TYPE: 'env.path' is a list of "
                                 "directories: 'path: [\"adm/tools\"]'")
            for directory in value:
                try:
                    directory = expand(directory, CEnv((), variable_db))
                except CommandRefused as refusal:
                    raise _env_fault(path_entry.key_position,
                                     "'env.path': %s" % refusal)
                path_list.append(os.path.normpath(
                                     os.path.join(root, directory)))
        answer = CEnv(tuple(path_list), variable_db)
    _ENV_DB[(root, variant)] = answer
    return answer


def env_at(directory):
    """
    RETURN: CEnv, 'env { }' of the root 'directory' stands under -- the
                 nearest directory at or above it holding
                 'HWUT_ROOT/setup.conf'; the empty one where none does,
                 or where its 'env' cannot be read: that refusal is the
                 face's, made at its door ('revision.obtain').
    """
    directory = os.path.realpath(str(directory))
    if directory in _AT_DB: return _AT_DB[directory]
    answer, at = NO_ENV, directory
    while True:
        if os.path.isfile(os.path.join(at, ROOT_CONF_NAME)):
            try:                   answer = project_env(at)
            except CommandRefused: answer = NO_ENV
            break
        above = os.path.dirname(at)
        if above == at: break
        at = above
    _AT_DB[directory] = answer
    return answer
