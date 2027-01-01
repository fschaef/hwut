"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE MARK OF A CALL: what hwut started for one case can be found
         again, wherever it runs.

hwut ends a program that runs past its limit by ending what it started. Where
that is the caller of a tool -- 'podman exec' -- the program behind it runs
on: podman passes no signal on (the list of errors D-145; measured
2026-12-31 and 2027-01-01: TERM, INT, HUP, KILL). So every program that hwut
starts for a case carries a word in its environment, 'HWUT_CALL', and what
it starts inherits it. A launched tool says by its key 'end_call' how
everything that carries the word is ended inside it; there the word stands
as '%{call}'.

The word is made of the process that runs the case and of the case, so the
side that starts a case and the side that ends it say the same word without
handing it to one another.
______________________________________________________________________________
"""
import hashlib
import os

#  THE VARIABLE OF THE ENVIRONMENT THAT CARRIES THE WORD.
ENV_NAME = "HWUT_CALL"


def call_word(test_directory, file_name, choice=None):
    """
    RETURN: str, the word of the call that runs the case 'file_name'
            ['choice'] of 'test_directory' in this process: '4711-3fa9c2d1e0',
            the process and ten hex digits of the case. The same for the
            same case in the same process, another for every other.
    """
    whole = os.path.realpath(os.path.join(str(test_directory), file_name))
    text  = "%s\0%s" % (whole, "" if choice is None else choice)
    return "%i-%s" % (os.getpid(),
                      hashlib.sha1(text.encode("utf-8")).hexdigest()[:10])


def marked_env(env, test_directory, file_name, choice=None):
    """RETURN: dict, 'env' (None: empty) with the word of the call in
    'HWUT_CALL' ('call_word')."""
    return dict(env or {},
                **{ENV_NAME: call_word(test_directory, file_name, choice)})
