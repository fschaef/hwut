"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: WHICH HWUT THIS IS -- the reference of the installation's source,
         below every layer: 'hwut.about' prints it, and every record of a
         verdict names it ('sources=', intend/53 V-24, r-15).
______________________________________________________________________________
"""
import hashlib
import os

#  ONCE PER PROCESS: the sources do not change under a running hwut.
_DIGEST = [None]


def package_directory():
    """
    RETURN: str, the absolute directory of the 'hwut' package this module
                 was loaded from, symbolic links resolved.
    """
    return os.path.dirname(os.path.dirname(os.path.realpath(__file__)))


def _source_path_list(root):
    """RETURN: list of str, every '*.py' of the package below 'root' and
    every launcher in a 'bin/', TEST directories left out, sorted."""
    path_list = []
    for directory, name_list, file_list in os.walk(root):
        name_list[:] = sorted(n for n in name_list
                              if n not in ("TEST", "__pycache__")
                              and not n.startswith("."))
        launcher_f = os.path.basename(directory) == "bin"
        path_list.extend(os.path.join(directory, f) for f in sorted(file_list)
                         if f.endswith(".py")
                         or (launcher_f and f.startswith("hwut")))
    return path_list


def source_digest():
    """
    RETURN: tuple, [0] int, the number of source files; [1] str, 16 hex
            digits of the sha256 over each file's path from the package
            and its bytes, in sorted order. Two installations with the
            same digest run the same source.
    """
    if _DIGEST[0] is None:
        root      = package_directory()
        path_list = _source_path_list(root)
        digest    = hashlib.sha256()
        for path in path_list:
            digest.update(os.path.relpath(path, root).encode("utf-8") + b"\0")
            with open(path, "rb") as handle: digest.update(handle.read())
            digest.update(b"\0")
        _DIGEST[0] = (len(path_list), digest.hexdigest()[:16])
    return _DIGEST[0]
