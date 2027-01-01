"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE
       THE EXECUTE STAGE -- raw behavior comes to exist.

DESCRIPTION
       One stage of provision (see provision/core.py): launch the test
       application supervised, collect the channels, the output files,
       and the cadence when asked for.
______________________________________________________________________________
"""
import os
import asyncio
from pathlib import Path
from   dataclasses import replace

from   ..result                   import E_TestRunResult
from   ...procsitter.api   import Procsitter, E_Containment
from   ...procsitter.api import Link, chain
from   .core                      import (Supply, scratch_dir_of,
                                          support_env,
                                          STDOUT, STDERR,
                                          application_argv,
                                          read_all,
                                          read_all_timed)
from   .provider                  import I_ExecuteProvider
from   ..configuration            import caps_of, E_SourceKind
from   .containment               import token_of, detail_of
from   ....auxiliary.call_mark    import marked_env


class StageExecute(I_ExecuteProvider):
    """RAW BEHAVIOR comes to exist: launch, contain, collect -- the
    channels, the output files, and the cadence when asked for.

    Reads the source, place and caps keys of the configuration.
    """

    def __init__(self, configuration, choice_name=None, keep_timing=False,
                 on_raw_line=None):
        self.configuration = configuration
        self.choice_name   = choice_name
        self.keep_timing   = keep_timing
        self.on_raw_line   = on_raw_line   # the live tap (E-83), or None

    async def supply(self, stop_event=None):
        """
        RETURN: Supply, product = (raw_db, timing_db): the raw texts by
                subject name, and the cadence (empty unless asked for).
                Product None when the launch failed -- there is nothing
                to canonicalise and nothing to deliver. A STALLED or
                CONTAINED run DELIVERS: its partial streams are real
                behavior, and the token speaks beside them.
        """
        configuration = self.configuration
        #  THE TERMINAL TOKEN (R-70, t-6): where a pype owns this
        #  choice's stdout, the APPLICATION must not emit '<hwut-end>'
        #  -- the framework says so through the environment, and the
        #  reference runner listens.
        from ..consume.terminal import pype_owned_f as _pype_owned_f
        pype_owned_f = _pype_owned_f(configuration, self.choice_name)
        #  THE CASE'S CAPS, not the application's (O-20): a choice may
        #  state its own, and this stage knows which choice it is.
        caps = caps_of(configuration, self.choice_name)
        if pype_owned_f:
            caps = replace(caps, env={**(caps.env or {}),
                                      "HWUT_NO_TERMINAL": "1"})
        caps = replace(caps, scratch_dir=scratch_dir_of(configuration,
                                                         self.choice_name))
        caps = replace(caps, env=marked_env(
                   support_env(caps.env), configuration.test_directory,
                   os.path.basename(str(configuration.source_file)),
                   self.choice_name))
        #  THE ERROR WITNESS IS CLEARED BEFORE THE RUN, never after:
        #  what stands in 'OUT/' when this returns is THIS run's.
        self._clear_error_witness()
        procsitter = Procsitter(caps,
                                work_dir=str(configuration.test_directory))
        error_link = Link()
        argv = application_argv(configuration, self.choice_name)
        #  THE RESOLUTION IS TAKEN NOW, with the call (todo-21): what
        #  PATH answered when the call was made is what a diagnosis
        #  must show, not what it answers at the time of reading.
        from ..diagnosis import resolution_chain
        self.resolution = tuple(resolution_chain(argv[0]))
        c = chain([(procsitter, argv,
                    {"stderr_handler": error_link.feed})])
        #  The cadence is measured AT ARRIVAL, or not at all: a dict
        #  where this provider measured, None where it did not --
        #  absence is data, never an empty measurement.
        timing_db = {} if self.keep_timing else None
        try:
            if self.keep_timing:
                stdout_text, delta_tuple = await read_all_timed(
                    c.tail.reader, self.on_raw_line,
                    errors="surrogateescape")
                timing_db[STDOUT] = delta_tuple
            else:
                stdout_text = await read_all(c.tail.reader, self.on_raw_line,
                                             errors="surrogateescape")
            record = (await asyncio.gather(*c.task_tuple))[0]
        finally:
            error_link.close()                 # not an edge: ours to close
        stderr_text = await read_all(error_link.reader)
        record_list = (record,)

        if record.containment is E_Containment.FAIL_LAUNCH:
            #  THE CAUSE BESIDE THE WORD (D-43): a file without its 'x'
            #  bit and no language to call it is named so in HINTS --
            #  the TEST's own fault. Anything else that cannot be called
            #  -- an interpreter, a program, a shebang's target the
            #  platform does not hold -- is the PLATFORM's: a provision
            #  error, never booked (ruled 2026-12-08; run O-43).
            from ..diagnosis import launch_detail_of
            self.detail = launch_detail_of(argv[0])
            #  THE PLATFORM'S: a bare name PATH does not hold, or a file
            #  that stands, callable, and still cannot start (its '#!'
            #  interpreter absent). A file that does not stand was never
            #  made -- the test's.
            #  AN INTERPRETER THE CONFIGURATION NAMES (exploration R-110)
            #  and the platform lacks is the platform's, by name or path.
            #  Not an 'execute' command: its first word is the test's.
            interpreter   = getattr(self.configuration, "interpreter", None)
            interpreted_f = getattr(self.configuration, "source_kind",
                                    None) is E_SourceKind.INTERPRETED \
                            and bool(interpreter) \
                            and str(argv[0]) == str(interpreter[0])
            if self.detail is None and (interpreted_f
                                        or os.sep not in str(argv[0])
                                        or os.path.isfile(argv[0])):
                self.detail = "'%s' cannot be called here" \
                              % _wanted_program(argv[0])
                return Supply(product     = None,
                              report      = E_TestRunResult
                                            .INTERPRETER_NOT_FOUND,
                              record_list = record_list,
                              detail      = self.detail)
            return Supply(product     = None,
                          report      = E_TestRunResult
                                        .TEST_APP_LAUNCH_FAILED,
                          record_list = record_list,
                          detail      = self.detail)

        raw_db = {STDOUT: stdout_text, STDERR: stderr_text}
        self._witness_error(stderr_text)

        #  STDOUT IS UTF-8 BY RULE (B-12, ruled 2026-12-08): a byte that
        #  is not is never recorded, never compared -- the case fails,
        #  the bytes named. Containment speaks first.
        from .core import utf8_fault_of
        utf8_fault = utf8_fault_of(stdout_text)
        if utf8_fault is not None \
           and record.containment in (E_Containment.OK_COMPLETED,
                                      E_Containment.FAIL_COMPLETED):
            self.detail = "stdout is not UTF-8 -- %s; print bytes as " \
                          "hex, or write them to a file named in " \
                          "'output'" % utf8_fault
            #  THE PRODUCT CARRIES THE BYTES MARKED ('␛xff'), to be
            #  shown; a NOT_UTF8 report is never recorded or compared.
            raw_db[STDOUT] = stdout_text.encode(
                "utf-8", "surrogateescape").decode("utf-8", "hwut-mark")
            return Supply(product     = (raw_db, timing_db),
                          report      = E_TestRunResult.NOT_UTF8,
                          record_list = record_list,
                          detail      = self.detail)

        missing_report = self._output_files(raw_db)
        #  A '.txt' FILE IS TEXT, AND TEXT IS UTF-8 (ruled 2026-12-13, run
        #  O-65): refused as stdout is -- never recorded, never compared.
        txt_fault = txt_utf8_detail_of(raw_db)
        if txt_fault is not None \
           and record.containment in (E_Containment.OK_COMPLETED,
                                      E_Containment.FAIL_COMPLETED):
            self.detail = txt_fault
            return Supply(product     = (raw_db, timing_db),
                          report      = E_TestRunResult.NOT_UTF8,
                          record_list = record_list,
                          detail      = self.detail)

        report    = E_TestRunResult.OK
        if record.containment is E_Containment.FAIL_STALLED:
            report = E_TestRunResult.TEST_APP_STALLED
        elif record.containment is not E_Containment.OK_COMPLETED \
             and record.containment is not E_Containment.FAIL_COMPLETED:
            #  A KILL NAMES ITS CAP (O-19): the token says which, the
            #  detail says the cap and the peak.
            report      = token_of(record.containment)
            self.detail = detail_of(record, caps)
        elif missing_report is not None:
            #  Containment speaks first: a contained run explains a
            #  missing file better than the file's absence does.
            report = missing_report
        elif pype_owned_f or _terminated_f(stdout_text):
            #  A STATUS THE TEST DOES NOT MEAN FAILS (F-11, ruled
            #  2026-12-13): the stream is whole -- '<hwut-end>' said --
            #  and may be right; a stream cut short says so first.
            from ..configuration import exit_detail_of
            exit_detail = exit_detail_of(
                configuration.choice_db.get(self.choice_name),
                record.exit_code)
            if exit_detail is not None:
                report, self.detail = E_TestRunResult.EXIT_STATUS, \
                                      exit_detail

        return Supply(product     = (raw_db, timing_db),
                      report      = report,
                      record_list = record_list,
                      detail      = getattr(self, "detail", None))

    def _error_witness_path(self):
        """
        RETURN: Path, 'OUT/<key>--<choice>.err' -- where the last run's
                stderr stands, if it stood at all.
        """
        from ...bookkeeper.api import error_witness_name
        configuration = self.configuration
        return configuration.output_directory \
               / error_witness_name(configuration.key_name, self.choice_name)

    def _clear_error_witness(self):
        """
        RETURN: None. Removes the standing '.err' BEFORE the run, so
                that what is found afterwards is THIS run's and never
                the one before it.

        Cleared on every execution and written only on occurrence, so
        the presence of the file IS the statement that this run wrote
        to stderr. 'OUT/' witnesses the LAST RUN; a '.err' left from an
        earlier one would witness the wrong one.
        """
        try:    self._error_witness_path().unlink()
        except OSError: pass

    def _witness_error(self, stderr_text):
        """
        RETURN: None. Writes 'OUT/<key>.err' where the run wrote to
                stderr, and nothing where it did not.

        NEVER A SUBJECT (E-5): not compared, not a nominal, not
        pype-d, and not named in 'output'. It is what a reader of a
        failed run asks for first, kept where the rest of the run's
        product is kept -- as the program wrote it, its line ends its
        own (intend/59 N-21: in text mode Windows wrote a LF as CR LF).
        """
        if not stderr_text: return
        path = self._error_witness_path()
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(stderr_text, encoding="utf-8", newline="")
        except OSError:
            pass                        # a witness that cannot be kept
                                        # is not a verdict about the run

    def _output_files(self, raw_db):
        """
        RETURN: E_TestRunResult.OUTPUT_FILE_NOT_FOUND where a declared
                file subject is absent; None else. The single-run
                road's door to 'read_declared_files'.
        """
        missing_list = []
        report = read_declared_files(self.configuration, self.choice_name,
                                     raw_db, missing_list)
        if missing_list:
            #  THE FILE IS NAMED (B-35): the run completed; what is
            #  missing is the file.
            self.detail = missing_detail_of(missing_list)
        return report


def _terminated_f(text):
    """RETURN: True, the stream 'text' ends in '<hwut-end>' -- its last
    non-empty line; False, else."""
    import io
    from ..consume.terminal import ends_in_terminal
    return ends_in_terminal(io.StringIO(text or ""))


def txt_utf8_detail_of(raw_db):
    """
    RETURN: str, the first '.txt' file subject of 'raw_db' that is not
                 UTF-8, named with its bytes -- "'log.txt' is not UTF-8
                 -- 1 byte(s), first at line 2, column 3 (0xff); a '.txt'
                 file is text; name it otherwise to compare its bytes"
                 (run O-65); its text in 'raw_db' is marked ('␛xff')
                 to be shown, never recorded;
            None, where every '.txt' file is UTF-8.
    """
    from .core import utf8_fault_of
    for name in sorted(raw_db):
        if name in (STDOUT, "stderr") or not text_name_f(name): continue
        text = raw_db[name]
        if not isinstance(text, str): continue
        fault = utf8_fault_of(text)
        if fault is None: continue
        raw_db[name] = text.encode("utf-8", "surrogateescape") \
                           .decode("utf-8", "hwut-mark")
        return "'%s' is not UTF-8 -- %s; a '.txt' file is text; name it " \
               "otherwise to compare its bytes" % (name, fault)
    return None


def missing_detail_of(missing_list):
    """
    RETURN: str, the sentence naming the files of 'output' the run did
            not write: "'missing.log', named in 'output', was not
            written" (B-35).
    """
    names = ", ".join("'%s'" % name for name in missing_list)
    return "%s, named in 'output', %s not written" \
           % (names, "was" if len(missing_list) == 1 else "were")


def read_declared_files(configuration, choice_name, raw_db,
                        missing_list=None):
    """
    RETURN: E_TestRunResult.OUTPUT_FILE_NOT_FOUND where a DECLARED
            file subject is absent after the run; None where every
            declared file was read into 'raw_db'.

    ONE implementation, every road: the single run reads after the
    process ended; the SESSION reads after the CHOICE'S token/'done'
    (todo-1-judgement-timing) -- the process does not end between
    choices, and a file develops with REVISIONS, so only its state
    at the token is the subject.

    SUBJECTS ARE DECLARED, NEVER DISCOVERED ('output', R-71): the
    choice's 'output' names them; a name that is not 'stdout' is a
    FILE in the test directory. A declared file the run did not leave
    is a verdict, not a silence: discovery could never tell
    'produced' from 'forgot'.

    READ AND REMOVED -- the transport leaves no residue (the sink law
    of multi_execute._read_sinks), PER CHOICE on the session road:
    choice B must never read choice A's leftover; a lingering file
    would be explored as a candidate test application by the next
    walk; and a STALE file from run N would green run N+1 even where
    the application stopped producing it.
    """
    choice = configuration.choice_db.get(choice_name)
    output = getattr(choice, "output", None) if choice else None
    if output is None: return None
    directory = Path(configuration.test_directory)
    missing_f = False
    for name in output:
        if name == STDOUT: continue
        path = directory / name
        try:
            raw_db[name] = file_subject_of(path.read_bytes(), name)
        except OSError:
            missing_f = True
            if missing_list is not None: missing_list.append(name)
            continue
        try:
            path.unlink()
        except OSError:
            pass
    if missing_f: return E_TestRunResult.OUTPUT_FILE_NOT_FOUND
    return None


def file_subject_of(data, name="x.txt"):
    """
    RETURN: str, the file subject 'data' named 'name' as hwut holds it
            (run O-61, O-62):
            a '.txt' file in UTF-8: text, its line ends as every text's
            ('\r\n' and '\r' read '\n');
            else, the BYTES -- each that is not UTF-8 as an escaped
            surrogate, the line ends untouched -- so that storing it
            writes the very bytes and comparing it compares them.
    """
    if not text_name_f(name):
        return data.decode("utf-8", "surrogateescape")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("utf-8", "surrogateescape")
    return text.replace("\r\n", "\n").replace("\r", "\n")


def text_name_f(name):
    """
    RETURN: True,  a file subject named 'name' is TEXT: its name ends in
                   '.txt' (run O-62, ruled 2026-12-13);
            False, it is BYTES, whatever they hold.
    """
    return name.lower().endswith(".txt")


def bytes_subject_f(name, *text_list):
    """
    RETURN: True,  the subject 'name' is compared byte for byte, never
                   with a tolerance: a file subject whose extension the
                   bank of formats does not know (run O-62, O-64), or a
                   '.txt' or a stream whose text holds bytes that are not
                   UTF-8 (run O-61);
            False, else -- the streams, a '.txt' file in UTF-8, and a
                   file the bank compares in its format.
    """
    if name not in ("stdout", "stderr") and not text_name_f(name):
        from ...compare.formats import comparator_of
        return comparator_of(name) == "bytes"
    return any(raw_f(text) for text in text_list)


def raw_f(text):
    """
    RETURN: True,  'text' holds bytes that are not UTF-8 (escaped
                   surrogates, 'file_subject_of'): it is compared byte
                   for byte, never with a tolerance (run O-61).
            False, else.
    """
    return any("\udc80" <= c <= "\udcff" for c in text)


def _wanted_program(command):
    """
    RETURN: str, the program the platform lacks for 'command': the
                 interpreter its '#!' line names, where 'command' is a
                 file that has one;
            'command' itself, else (a bare name, or a file without one).
    """
    try:
        with open(command, "rb") as fh:
            head = fh.readline(256)
    except OSError:
        return command
    if not head.startswith(b"#!"): return command
    word_list = head[2:].decode("utf-8", "replace").split()
    return word_list[0] if word_list else command
