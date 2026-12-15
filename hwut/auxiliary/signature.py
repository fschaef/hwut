"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: A RECORD OF VERDICTS SIGNED BY THE ROOT'S OWN COMMAND (intend/53
         V-23 .. V-26) -- never by a key hwut holds:

    hwut {
        sign {
            record: "$(ssh-keygen -Y sign -q -f <key> -n hwut-record)"
            verify: "$(ssh-keygen -Y verify -f HWUT_ROOT/allowed_signers -I <identity> -n hwut-record -s \"$HWUT_SIGNATURE\")"
        }
    }

A key hwut held would sit on every machine that runs it: a forger would
have it. The key lives where the user puts it -- CI alone, an HSM, gpg.

'record' gets the signed bytes on stdin and prints the signature; hwut
keeps it base64-encoded, one word. EXIT 0 AND NO OUTPUT is 'not signing
here', by intent (V-27): the record is written unsigned, without a NOTE
-- a machine that holds no key, while CI does:

    record: "$(test -n \"$HWUT_SIGN_KEY\" || exit 0; ssh-keygen -Y sign -q -f \"$HWUT_SIGN_KEY\" -n hwut-record)"
 'verify' gets the same bytes on stdin
and the decoded signature in the file '$HWUT_SIGNATURE'; exit 0 is a
good signature. Both run by 'bash -c' in the directory holding
'HWUT_ROOT/', as 'get_data''s commands (E-204).

'sign' is OPTIONAL: a root stating none writes unsigned records. Where
it stands, both keys stand, each a '$( ... )' -- a fixed value signs
nothing.
______________________________________________________________________________
"""
import base64
import os
import subprocess
import tempfile
from dataclasses import dataclass

from .          import hwut_hocon
from .no_entry  import ROOT_CONF_NAME
from .revision  import root_block_entry, command_of, RevisionRefused

#  THE KEYS OF 'sign { }', in the order a refusal names them.
SIGN_KEY_TUPLE      = ("record", "verify")
#  A signing is a query of a tool; one that takes longer is broken.
COMMAND_TIMEOUT_SEC = 120
#  WHERE 'verify' FINDS THE SIGNATURE.
SIGNATURE_VARIABLE  = "HWUT_SIGNATURE"
#  THE FIRST FAILURE TO SIGN in this process, for the NOTE (V-25).
_FAILED             = [None]

_USAGE = ("'sign { record: \"$(ssh-keygen -Y sign -q -f <key> -n "
          "hwut-record)\"  verify: \"$(ssh-keygen -Y verify -f <signers> "
          "-I <identity> -n hwut-record -s \\\"$HWUT_SIGNATURE\\\")\" }'")


@dataclass(frozen=True, slots=True)
class CSign:
    """The root's 'sign { }': the command lines that sign and verify."""
    record: str
    verify: str


class SignRefused(RevisionRefused):
    """'sign' stands and cannot be read: its text is the refusal's line
    and the remedy, ready to print. A RevisionRefused: every face that
    refuses an unreadable 'get_data' refuses an unreadable 'sign'."""


def stated(root):
    """
    RETURN: CSign, the commands of 'sign { }' in the 'hwut { }' block of
                 '<root>/HWUT_ROOT/setup.conf'; None, where it states none
            raises SignRefused, where the file cannot be read, or 'sign'
                 is no block, a key is missing or unknown, or a value is
                 no '$( ... )' string.
    """
    entry = root_block_entry(root, "sign", SignRefused)
    if entry is None: return None
    node = entry.node
    if not isinstance(node, hwut_hocon.ObjectNode):
        raise SignRefused("REFUSED: %s:%s: TYPE: 'sign' is no block: %s"
                          % (ROOT_CONF_NAME, entry.key_position, _USAGE))
    command_db = {}
    for item in node.entry_list:
        where = "%s:%s" % (ROOT_CONF_NAME, item.key_position)
        if item.key not in SIGN_KEY_TUPLE:
            raise SignRefused("REFUSED: %s: VOCABULARY: 'sign.%s': %s"
                              % (where, item.key, _USAGE))
        value   = item.node.value \
                  if isinstance(item.node, hwut_hocon.ScalarNode) else None
        command = command_of(value) if isinstance(value, str) else None
        if not command:
            raise SignRefused("REFUSED: %s: TYPE: 'sign.%s' is a '$( ... )' "
                              "string -- a fixed value signs nothing: %s"
                              % (where, item.key, _USAGE))
        command_db[item.key] = command
    missing_list = [key for key in SIGN_KEY_TUPLE if key not in command_db]
    if missing_list:
        raise SignRefused("REFUSED: %s:%s: VOCABULARY: 'sign' lacks %s: %s"
                          % (ROOT_CONF_NAME, node.position,
                             ", ".join("'%s'" % key for key in missing_list),
                             _USAGE))
    return CSign(command_db["record"], command_db["verify"])


def _said(result):
    """RETURN: str, the first line a command said (stderr before stdout);
    empty where it said nothing."""
    line_list = ((result.stderr or b"") + (result.stdout or b"")) \
                .decode("utf-8", "replace").strip().splitlines()
    return line_list[0].strip() if line_list else ""


def _run(command, root, content, environment=None):
    """
    RETURN: [0] CompletedProcess, 'command' run by 'bash -c' in 'root',
                'content' (bytes) on stdin; None where it could not run
            [1] str, why it could not run; None where it ran.
    """
    try:
        return subprocess.run(["bash", "-c", command], cwd=root,
                              input=content, capture_output=True,
                              timeout=COMMAND_TIMEOUT_SEC,
                              env=environment), None
    except subprocess.TimeoutExpired:
        return None, "ran past %i [sec]" % COMMAND_TIMEOUT_SEC
    except OSError as error:
        return None, "cannot run -- %s" % error


def sign(root, sign_spec, content):
    """
    RETURN: str, the signature of 'content' (bytes) by 'sign_spec.record',
                 base64-encoded, one word
            None, where the command exited 0 and printed nothing: NOT
                 SIGNING HERE, by intent (V-27) -- a machine without the
                 key; no NOTE
            None, where the command could not run, exited non-zero, or
                 printed only blanks -- the first such failure of the
                 process is kept for 'note_line_list' (V-25).
    """
    result, why = _run(sign_spec.record, root, content)
    if why is None and result.returncode == 0 and not result.stdout:
        return None                     # not signing here, by intent
    if why is None and result.returncode != 0:
        why = "exited %i" % result.returncode
        said = _said(result)
        if said: why += " -- %s" % said
    elif why is None and not result.stdout.strip():
        why = "printed no signature"
    if why is not None:
        if _FAILED[0] is None: _FAILED[0] = why
        return None
    return base64.b64encode(result.stdout).decode("ascii")


def verify(root, sign_spec, content, signature):
    """
    RETURN: [0] bool, True where 'sign_spec.verify' accepts 'signature'
                (base64, as in 'sig=') for 'content' (bytes)
            [1] str, why not -- the first line the command said, or why
                it could not run; None where accepted.
    """
    try:
        decoded = base64.b64decode(signature.encode("ascii"), validate=True)
    except (ValueError, UnicodeEncodeError):
        return False, "'sig=' is no base64"
    handle, path = tempfile.mkstemp(prefix="hwut-signature-")
    try:
        with os.fdopen(handle, "wb") as file: file.write(decoded)
        environment = dict(os.environ)
        environment[SIGNATURE_VARIABLE] = path
        result, why = _run(sign_spec.verify, root, content, environment)
    finally:
        os.remove(path)
    if why is not None: return False, why
    if result.returncode != 0:
        return False, _said(result) or ("exited %i" % result.returncode)
    return True, None


def note_line_list():
    """RETURN: list of str, the NOTE that a record went unsigned in this
    process because 'sign.record' failed (V-25); empty where none did."""
    if _FAILED[0] is None: return []
    return ["NOTE: record unsigned: 'sign.record' %s" % _FAILED[0],
            "      => HWUT_ROOT/setup.conf, then 'hwut.verify'"]
