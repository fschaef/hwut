"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE
       PROVISION -- how the subjects of a test come to exist.

DESCRIPTION
       ONE PROVISION, TWO STAGES, ONE FILE PER STAGE. A Provision
       holds its stages as MEMBERS; a member that is None is a stage
       this provision does not have. Absence is DATA -- inspectable,
       reported in the book -- never a null object pretending
       something ran:

           stage_execute       application -> raw streams, fanned out
           stage_canonicalise  raw         -> THE SUBJECT

       WHAT LEFT WITH THE SURGERY (test_run -> operations): building
       is the PLAN's (BUILD nodes, plan P-5); one build action is
       'operations/build_action.py', driven by the dispatcher.
       Acquisition follows the same road the day it returns.
       Loading is a BOOKKEEPER read: 'consume/loaded.py' answers the
       same 'Subjects' shape from the store -- a run either EXECUTES
       here or the consumer LOADS there; the two never meet in one
       wiring.

       Each stage lives in its own module, 'stage_<name>.py', named
       exactly like the member that holds it. THIS module holds what is
       not a stage: the answer shape ('Supply'), the delivery
       ('Subjects'), the orchestrator ('Provision'), and the planners
       ('Run', 'provision_of').

       A LOADED SUBJECT IS ALREADY CANONICAL: 'stage_canonicalise'
       (pype) is part of EXECUTION, and what falls out IS the subject
       -- which is why a canonicaliser change demands a re-run, and
       why the consumer never canonicalises. The invariants are
       checked at construction, where the wiring is written.

       EVERY STAGE IS A SUPPLIER, AND EVERY SUPPLIER ANSWERS IN ONE
       SHAPE: 'Supply(product, report, record_list)'. The product is
       the stage's own kind of thing; product None means provision
       cannot continue; the report is one token of the brief
       vocabulary; the records are the attribution. NO STAGE RAISES.
       Provision failure is TEST failure and the suite runs on -- that
       robustness is not built on top of this contract, it is a
       consequence of it (README 2.6). One shape also means a stage is
       free to become a REQUEST to a scheduling component later --
       'supply()' is already a future; only its inside would change.

       SHARING IS INSTANCE IDENTITY. A stage that must not repeat its
       work REMEMBERS it ('StageBuild', 'StageAcquire'): wire the SAME
       instance into every Provision concerned, and the tool builds --
       the world is asked -- once. Sharing is the planner's deliberate
       act, never the stage's.

       EVERY SLOT HAS ITS OWN INTERFACE (provider.py): what fills it is
       anything derived from that role's ABC -- the local stage, or a
       proxy a TestDirectoryOrchestrator plugs. The role is the TYPE,
       and a provider in the wrong slot is REFUSED AT THE DOOR, by
       name, at construction.

       THE PLANNERS ARE FUNCTIONS, NOT CLASSES. 'Run(...)' wires
       execution, 'provision_of(...)' reads the recording appetite
       from the configuration's store keys -- the STANDALONE wiring,
       used when no orchestrator plugs. After wiring there is ONE kind
       of Provision:
       nothing downstream can tell a subject's provenance by type
       (README 2.4). The 'kind' attribute exists for OBSERVATION only,
       and is DECLARED by the planner -- a proxy in the execute slot
       reading a filled sink is mechanically a load, so inference from
       the filled slot would report the wrong thing.

       A SUBJECT IS A NOMINAL-KIND OBJECT. Subject and nominal are the
       same kind of thing (README 2.3); a comparison merely aligns two
       readers. So provision hands back 'subject name -> Nominal', and
       nothing downstream can tell a subject from a nominal by its type.

       CANONICALISATION IS PROVISION, not comparison: a pype stage is HOW
       a raw stream becomes the comparable stream. It happens here, per
       subject, and what is stored and compared is its result. A subject
       with no canonicaliser declared is comparable raw -- raw IS
       canonical for it.

       PROVISION JUDGES NOTHING. It reports what happened as one token of
       the brief vocabulary and hands over readers. Whether the test
       passes is decided above.
______________________________________________________________________________
"""
import codecs
import os
import re
from   dataclasses import dataclass
from   pathlib     import Path

from   ..result        import E_TestRunResult
from   ..configuration import E_SourceKind
from   ..report        import Provision as ProvisionRecord
from   .provider       import (I_ExecuteProvider,
                               I_CanonicaliseProvider)



#  THE CALL'S SCRATCH GROUND, under the transient root 'TMP/' (E-24):
#  one per application (interactive session) or per choice, exported
#  to the call as its temp directory by the procsitter, and listed by
#  it after exit -- what a test made and did not remove lands here,
#  attributable, and not in the machine's '/tmp'.
SCRATCH_DIRECTORY_NAME = "TMP/scratch"


def support_env(env=None):
    """
    RETURN: dict, 'env' with 'PYTHONPATH' led by a directory that holds
            ONE entry, 'hwut' -> the package of the running hwut; so a
            test program run by ANY python imports 'hwut.support...' of
            the very hwut that runs it -- also where hwut stands
            isolated (pipx, a foreign venv). The package alone is
            offered, never its site-packages: hwut's dependencies do not
            shadow the test program's own. The directory is made once
            per user and package, under the system's temp directory.
    """
    import os, tempfile, hashlib
    package = os.path.dirname(os.path.dirname(os.path.dirname(
                  os.path.dirname(os.path.abspath(__file__)))))
    digest  = hashlib.sha1(package.encode()).hexdigest()[:12]
    lead    = os.path.join(tempfile.gettempdir(),
                           "hwut-%s-%s" % (getattr(os, "getuid", lambda: 0)(),
                                            digest))
    link    = os.path.join(lead, "hwut")
    if os.path.realpath(link) != os.path.realpath(package):
        try:
            os.makedirs(lead, exist_ok=True)
            tmp = "%s.%d" % (link, os.getpid())
            os.symlink(package, tmp)
            os.replace(tmp, link)
        except OSError:
            return dict(env or {})
    db       = dict(env or {})
    inherited = db.get("PYTHONPATH", os.environ.get("PYTHONPATH", ""))
    db["PYTHONPATH"] = lead + (os.pathsep + inherited if inherited else "")
    return db


def scratch_dir_of(configuration, choice_name=None):
    """
    RETURN: str, the absolute scratch ground of that call:
            '<test dir>/TMP/scratch/<file>' for an application's
            session, '<file>--<choice>' for one choice.
    """
    import os
    stem = os.path.basename(str(configuration.source_file))
    if choice_name is not None: stem = "%s--%s" % (stem, choice_name)
    return os.path.join(str(configuration.test_directory),
                        SCRATCH_DIRECTORY_NAME, stem)


STDOUT = "stdout"
STDERR = "stderr"


_EXECUTE_VARIABLE = re.compile(r"\$(file|choice|filestem)\b")


def _execute_argv(configuration, choice_name):
    """
    RETURN: list[str], the STATED call ('execute', R-68) with its
            framework variables expanded word by word:

                $file      the source file, as the configuration names it
                $filestem  its base name without the extension
                $choice    the choice; EMPTY for the choice-less call

            A word that expands to nothing is no argument. WHERE THE
            CALL NAMES '$choice' THE AUTHOR HAS PLACED IT, and it is
            not appended a second time; where it does not, the choice
            is the last argument, as for every other call.

    MEASURED (audit r10, G-4): the validator admitted the three words
    and the call was handed over as written -- 'bash $file' ran a
    literal '$file'.
    """
    import os
    value_db = {
        "file":     str(configuration.source_file),
        "filestem": os.path.splitext(
                        os.path.basename(str(configuration.source_file)))[0],
        "choice":   "" if choice_name is None else str(choice_name),
    }
    placed_f = False
    argv     = []
    for word in (str(x) for x in configuration.execute):
        placed_f = placed_f or any(m.group(1) == "choice" for m in
                                   _EXECUTE_VARIABLE.finditer(word))
        expanded = _EXECUTE_VARIABLE.sub(lambda m: value_db[m.group(1)],
                                         word)
        if expanded or not _EXECUTE_VARIABLE.search(word):
            argv.append(expanded)
    if choice_name is not None and not placed_f:
        argv.append(str(choice_name))
    return argv


def application_argv(configuration, choice_name):
    """
    RETURN: list[str], the command line of ONE call of the test
            application: the source kind decides the prefix, and the
            CHOICE NAME is appended as the argument that selects it.

    A test without choices is keyed by 'None' and gets no such argument.

    A STATED CALL WINS (R-68): where the configuration carries
    'execute', that argv IS the call and the source kind decides
    nothing -- the author has said how the application is invoked.
    """
    if configuration.execute is not None:
        return _execute_argv(configuration, choice_name)

    kind = configuration.source_kind
    if   kind is E_SourceKind.INTERPRETED:
        argv = [str(x) for x in configuration.interpreter]
        argv.append(str(configuration.source_file))
    elif kind is E_SourceKind.COMPILED:
        target_list = list(configuration.build.target_list)
        artifact    = target_list[0] if target_list \
                                     else configuration.stem
        argv = [str(configuration.build_directory / artifact)]
    else:
        path = str(Path(configuration.test_directory)
                   / configuration.source_file)
        argv = shebang_argv(path) if os.name == "nt" else [path]
    if choice_name is not None:
        argv.append(str(choice_name))
    return argv


def shebang_argv(path):
    """
    RETURN: list[str], the call of the file 'path' by the interpreter
                 its '#!' line names -- the program's NAME, to be
                 resolved by hwut ('auxiliary/command.resolve'), its
                 arguments, then 'path':

                     #! /bin/bash             -> ["bash", path]
                     #! /usr/bin/env python3  -> ["python3", path]
                     #! /usr/bin/perl -w      -> ["perl", "-w", path]

            [path], where the file has no '#!' line or cannot be read.

    WINDOWS STARTS NO SCRIPT BY ITS FIRST LINE; POSIX's kernel does.
    hwut does here what the kernel does there, so that one tree means
    the same on every system (intend/59 N-9, operations O-40).
    """
    try:
        with open(path, "rb") as fh: first = fh.readline(256)
    except OSError:
        return [path]
    if not first.startswith(b"#!"): return [path]
    word_list = first[2:].decode("utf-8", "replace").split()
    if not word_list: return [path]
    program = os.path.basename(word_list[0].replace("\\", "/"))
    if program == "env" and len(word_list) > 1:
        rest = word_list[1:]
        if rest[0] == "-S": rest = rest[1:]
        return rest + [path] if rest else [path]
    return [program] + word_list[1:] + [path]


#  A CHARACTER SHOWN (intend/62, ruled 2026-12-18; run O-72): '␛' (U+241B,
#  SYMBOL FOR ESCAPE) and a code of fixed width -- '␛xNN' a raw byte that
#  is no UTF-8, '␛uNNNN' a character of the Basic Multilingual Plane,
#  '␛UNNNNNNNN' one beyond it. Never the comparison's '((..))'.
SHOWN_SIGN = "\u241b"


def shown_byte(byte):
    """
    RETURN: str, the raw byte 'byte' (an int, no UTF-8) as hwut shows
            it: '␛x' and two lowercase hex digits, '␛xff'.
    """
    return "%sx%02x" % (SHOWN_SIGN, byte)


def shown_character(code):
    """
    RETURN: str, the character of code point 'code' as hwut shows it:
            '␛u' and four lowercase hex digits within the Basic
            Multilingual Plane ('␛u001b'), '␛U' and eight beyond it.
    """
    if code <= 0xffff: return "%su%04x" % (SHOWN_SIGN, code)
    return "%sU%08x" % (SHOWN_SIGN, code)


#  A BYTE THAT IS NOT UTF-8, SHOWN (B-12): '␛xff'; never stored.
def _marked(error):
    """RETURN: (str, int), the bytes 'error' could not decode, each as
    '␛x<hex>', and where decoding resumes."""
    return ("".join(shown_byte(b)
                    for b in error.object[error.start:error.end]),
            error.end)


codecs.register_error("hwut-mark", _marked)


def marked_line(raw):
    """RETURN: str, the bytes 'raw' decoded as UTF-8, every byte that is
    not UTF-8 shown as '␛x<hex>'."""
    return raw.decode("utf-8", errors="hwut-mark")


#  A CONTROL CHARACTER, SHOWN (B-53): what a terminal would OBEY -- an
#  escape sequence that retitles the window or clears the screen, a
#  bell -- is shown, '␛u001b' (intend/62). DISPLAY ONLY: the recording and
#  every GOOD keep the character itself. The tab and the line end are
#  text and stay. A character is 'u' whatever its value, a C1 control
#  too; 'x' is a raw byte alone.
_SHOWN_TABLE = {code: shown_character(code)
                for code in list(range(0x00, 0x20)) + list(range(0x7f, 0xa0))
                if code not in (0x09, 0x0a)}
#  A byte held by 'surrogateescape' (run O-61) shows as the byte it was.
_SHOWN_TABLE.update({0xdc00 + b: shown_byte(b) for b in range(0x80, 0x100)})


#  AN INVISIBLE FORMAT CHARACTER, SHOWN (intend/62 o-1, ruled 2026-12-19:
#  "A"; run O-73): Unicode's format characters (category Cf: U+200B zero
#  width space, U+202E right-to-left override, U+FEFF, ...) and the line
#  and paragraph separators (Zl, Zp). A U+202E turns the rest of a line
#  of a diff backwards and nothing shows it ("Trojan Source").
_INVISIBLE_CATEGORY_SET = frozenset(("Cf", "Zl", "Zp"))


def _invisible_shown(character):
    """
    RETURN: str, 'character' as hwut shows it ('␛u202e', '␛U000e0001'),
            where it is an invisible format character;
            'character' itself, else.
    """
    import unicodedata
    if unicodedata.category(character) not in _INVISIBLE_CATEGORY_SET:
        return character
    return shown_character(ord(character))


def shown(text):
    """RETURN: str, 'text' fit for a terminal: every control character
    but tab and line end, and every invisible format character, written
    '␛u<4 hex>' ('␛U<8 hex>' beyond the Basic Multilingual Plane); every
    byte held by 'surrogateescape' written '␛x<2 hex>' (intend/62)."""
    text = text.translate(_SHOWN_TABLE)
    if text.isascii(): return text
    return "".join(c if c < "\u00ad" else _invisible_shown(c) for c in text)


def utf8_fault_of(text):
    """
    RETURN: str, what is not UTF-8 in 'text' -- decoded with
            'surrogateescape' -- "<n> byte(s), first at line <l>, column
            <c> (0x<hex>)".
            None, where every byte was UTF-8.
    """
    found = [(i, ch) for i, ch in enumerate(text)
             if "\udc80" <= ch <= "\udcff"]
    if not found: return None
    at, ch = found[0]
    line = text.count("\n", 0, at) + 1
    column = at - (text.rfind("\n", 0, at) + 1) + 1
    return "%i byte(s), first at line %i, column %i (0x%02x)" \
           % (len(found), line, column, ord(ch) - 0xdc00)


async def read_all(reader, on_line=None, errors="replace"):
    """RETURN: str, everything the reader yields, to EOF.

    'on_line' is a TAP (services E-83): where given, every RAW line is
    handed to it AS IT ARRIVES, decoded, newline kept -- the live pane
    of 'hwut.play'. Without it the reader is drained in blocks, as it
    always was; the product is byte-identical either way. 'errors' is
    the decoding's: 'surrogateescape' for stdout keeps every byte that is
    not UTF-8 distinct (B-12); the tap shows it marked.
    """
    if on_line is None:
        chunk_list = []
        while not reader.at_eof():
            data = await reader.read(4096)
            if data: chunk_list.append(data)
        return b"".join(chunk_list).decode("utf-8", errors=errors)
    line_list = []
    while not reader.at_eof():
        raw = await reader.readline()
        if not raw: break
        line_list.append(raw)
        on_line(shown(marked_line(raw)))          # display only (B-53)
    return b"".join(line_list).decode("utf-8", errors=errors)


async def read_all_timed(reader, on_line=None, errors="replace"):
    """
    RETURN: (str, tuple), everything the reader yields, and the DELTA
            time before each line, in seconds.

    The cadence is a property of the RAW stream, measured as the lines
    ARRIVE -- which is why it is taken here and not reconstructed later.
    The first delta is measured from the first read, so it is the gap
    before the first line, not the process's start-up.
    """
    import time
    line_list, delta_list = [], []
    mark = time.monotonic()
    while not reader.at_eof():
        raw = await reader.readline()
        if not raw: break
        now = time.monotonic()
        delta_list.append(round(now - mark, 6))
        mark = now
        line_list.append(raw)
        if on_line is not None: on_line(shown(marked_line(raw)))
    return (b"".join(line_list).decode("utf-8", errors=errors),
            tuple(delta_list))


@dataclass(frozen=True)
class Supply:
    """THE ONE ANSWER SHAPE of every stage.

    'product' is the stage's own kind of thing -- an outcome, raw
    streams, readers -- and None when the stage could not deliver, which
    ENDS provision. 'report' is one token of the brief vocabulary; it
    may be a failure token WHILE a product exists (a stalled run still
    delivers its partial streams -- they are canonicalised, compared,
    and the token speaks). 'record_list' is the attribution: one record
    per supervised call the stage made, kept even in failure.
    """
    product:     object
    report:      E_TestRunResult = E_TestRunResult.OK
    record_list: tuple           = ()
    detail:      object          = None   # the report's numbers (O-19):
                                          # 'cap 512 MB, peak 1069 MB'


@dataclass(frozen=True)
class Subjects:
    """What provision delivered: readers by subject name, and the record
    of how they came to be.

    'raw_db' and 'timing_db' are the material for RECORDING (README 4).
    They are kept only when asked for, since the raw content of a noisy
    run can be large where its cadence never is.
    """
    reader_db: dict
    provision: ProvisionRecord
    raw_db:    dict = None
    timing_db: dict = None

    def __contains__(self, subject_name):
        """RETURN: True, that subject was provided."""
        return subject_name in self.reader_db

    def __getitem__(self, subject_name):
        """RETURN: Nominal, the reader of that subject."""
        return self.reader_db[subject_name]

    def names(self):
        """RETURN: list[str], the provided subject names, sorted."""
        return sorted(self.reader_db)


class Provision:
    """ONE PROVISION -- its stages as members, None for a stage it does
    not have. Constructed by the planners below ('Run',
    'provision_of'); the invariants live HERE, at construction, where
    the wiring is written.
    """

    def __init__(self, stage_execute=None, stage_canonicalise=None,
                 keep_raw=False, observer=None, kind=None):
        assert stage_execute is not None, \
               "a provision executes: without 'stage_execute' there " \
               "is nothing to provide"
        assert stage_canonicalise is not None, \
               "canonicalisation is part of execution (pype): what " \
               "falls out IS the subject"
        #  THE ROLE IS THE TYPE: a provider in the wrong slot is refused
        #  HERE, by name -- never discovered as a wrong product shape
        #  three stages later.
        for slot_name, provider, interface in (
                ("stage_execute",      stage_execute,      I_ExecuteProvider),
                ("stage_canonicalise", stage_canonicalise,
                                                    I_CanonicaliseProvider)):
            assert isinstance(provider, interface), \
                   "%s requires an %s; received a %s" \
                   % (slot_name, interface.__name__, type(provider).__name__)
        self.stage_execute      = stage_execute
        self.stage_canonicalise = stage_canonicalise
        self.keep_raw           = keep_raw
        self.observer           = observer
        #  OBSERVATION only, DECLARED by the planner.
        self.kind               = kind if kind is not None else "Run"
        self.last_provided      = None   # what 'provide()' last produced,
                                         # so a caller may RECORD it
                                         # without provisioning twice

    async def provide(self, stop_event=None):
        """
        RETURN: Subjects, the readers and the record of provision.

        REMEMBERS the product, so a caller that must both compare and
        record does not provision twice -- which for an executing
        provision would mean running the application a second time and
        recording a DIFFERENT execution than the one that was judged.
        """
        self.last_provided = await self._provide(stop_event=stop_event)
        return self.last_provided

    async def _provide(self, stop_event=None):
        """
        RETURN: Subjects, the readers and the record of provision.

        The stages, in their one lawful order: execute, then
        canonicalise. Every stage answers in the ONE shape, so there is
        ONE rule: a stage whose product is None ENDS provision with its
        token, and the stages beyond it never run.
        """
        record_list = []

        def failed(supply):
            """RETURN: Subjects, the empty delivery that ends provision
            with 'supply's token and everything attributed so far."""
            return Subjects({}, ProvisionRecord(
                report     = supply.report,
                records    = tuple(record_list),
                detail     = supply.detail,
                resolution = getattr(self.stage_execute, "resolution",
                                     ())))

        executed = await self.stage_execute.supply(stop_event=stop_event)
        record_list += executed.record_list
        if executed.product is None: return failed(executed)
        raw_db, timing_db = executed.product

        canonicalised = await self.stage_canonicalise.supply(
            raw_db, stop_event=stop_event)
        record_list += canonicalised.record_list
        #  THE ONE RULE, APPLIED TO THIS STAGE TOO: a stage whose
        #  product is None ends provision with its token. Without this
        #  the empty delivery was built from 'None' and every reader
        #  asked for came back as 'TypeError: not subscriptable' -- an
        #  exception where a REPORT was owed.
        if canonicalised.product is None: return failed(canonicalised)

        #  THE MERGE OF THE REPORTS is the orchestrator's: the earlier
        #  stage's token speaks over the later one's.
        report = executed.report \
                 if executed.report is not E_TestRunResult.OK \
                 else canonicalised.report

        detail = executed.detail \
                 if executed.report is not E_TestRunResult.OK \
                 else canonicalised.detail
        return Subjects(canonicalised.product,
                        ProvisionRecord(report     = report,
                                        records    = tuple(record_list),
                                        detail     = detail,
                                        resolution = getattr(
                                            self.stage_execute,
                                            "resolution", ())),
                        raw_db    = dict(raw_db) if self.keep_raw else None,
                        #  the cadence rides IN the delivery: a dict where
                        #  the provider measured, None where it could not
                        #  -- never asked of the provider's person.
                        timing_db = timing_db)


def Run(configuration, choice_name=None, observer=None,
        keep_raw=False, keep_timing=False, on_raw_line=None):
    """
    RETURN: Provision, wired for EXECUTION: execute, then canonicalise.
            Reads the source, place, caps, canonicaliser and store keys
            of the configuration -- and none of the stored-data keys.

    A PLANNER, not a class: it wires stages and hands over the ONE
    Provision kind. THE APPLICATION IS ALREADY PROVIDED: building is
    the plan's (BUILD nodes) and one action is 'build_action.py',
    driven ABOVE -- a COMPILED source whose application does not stand
    is 'stage_execute's launch failure, named there, not built here.
    """
    #  Imported lazily: the stage modules import THIS module for the
    #  answer shape, and a planner is the one place that names them --
    #  the same law as 'driver_for' and its drivers (feed.py).
    from .stage_execute                                   import StageExecute
    from .stage_canonicalise import \
                                                          StageCanonicalise
    return Provision(
        stage_execute      = StageExecute(configuration, choice_name,
                                          keep_timing=keep_timing,
                                          on_raw_line=on_raw_line),
        stage_canonicalise = StageCanonicalise(configuration, choice_name),
        keep_raw           = keep_raw,
        observer           = observer,
        kind               = Run.kind)


Run.kind = "Run"


def provision_of(configuration, choice_name=None, observer=None,
                 on_raw_line=None):
    """
    RETURN: Provision, wired for execution, with the recording appetite
            (raw, cadence) read from the configuration's store keys.

    CALLED BY THE CHANNEL ONLY ('subject_provision.provider_of'): the
    channel decides whether to execute or to read the recording back
    (disc-2), and this planner is its EXECUTE branch. The recorded-
    stream branch is 'subject_provision.Loaded' over 'consume/
    loaded.py'; both answer 'provide()' with the one 'Subjects' shape.
    """
    store_config = configuration.store
    return Run(configuration, choice_name, observer=observer,
               keep_raw    = bool(store_config and store_config.record_raw),
               keep_timing = bool(store_config
                                  and store_config.record_timing),
               on_raw_line = on_raw_line)
