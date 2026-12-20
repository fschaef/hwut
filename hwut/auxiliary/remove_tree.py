"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: A DIRECTORY TREE REMOVED ON EVERY SYSTEM (intend/59).

hwut leaves its registers write-protected: 'TEST/BOOK/book.csv', the
test_id_db register, the group table. Linux and macOS delete a
write-protected file where the DIRECTORY is writable. Windows does not: a
read-only file refuses deletion, and 'shutil.rmtree' stops with
'PermissionError: [WinError 5] Access is denied'.

    remove_tree(scratch)      the tree is gone, its registers included,
                              on Linux, macOS and Windows alike

A file that refuses is made writable and asked once more; a file that
refuses then is the refusal 'shutil.rmtree' would have raised.

MEASURED before (0eb27e78, windows-latest, label windows): about 20 cases
of hwut's own tree failed in nothing but a page's clean-up of a fixture
that held a book -- test-test_id_db stopped before its 'SUCCESS' line.
______________________________________________________________________________
"""
import os
import shutil
import stat
import sys


def remove_tree(path, ignore_errors=False):
    """
    RETURN: None. The tree at 'path' is removed, write-protected files
            included; with 'ignore_errors', whatever still refuses is
            left and nothing is raised.

    Same face as 'shutil.rmtree(path, ignore_errors)'.
    """
    def retry(function, failed_path, exception):
        #  A write-protected file (Windows): writable, then once more.
        if ignore_errors:
            try:              _retried(function, failed_path)
            except OSError:   pass
            return
        if not isinstance(exception, PermissionError): raise exception
        _retried(function, failed_path)

    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=retry)
    else:
        shutil.rmtree(path, onerror=lambda f, p, info: retry(f, p, info[1]))


def _retried(function, failed_path):
    """
    RETURN: None. 'function' (os.unlink, os.rmdir, ...) applied once more
            to 'failed_path' after its write protection is lifted.
    """
    os.chmod(failed_path, stat.S_IWRITE | stat.S_IREAD)
    function(failed_path)
