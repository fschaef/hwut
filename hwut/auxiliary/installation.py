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


#  WHAT JUDGES (ruled 2026-12-30, 21:03; the list of errors, D-120): the
#  three layers and the parser of every configuration. NOT 'bin/', 'adm/',
#  'support/': a wheel and the tree it was built from differ there by
#  construction, and they are one hwut.
#  WHEN 'hwucon' IS A PACKAGE OF ITS OWN, ITS VERSION TAKES THE PLACE OF ITS
#  FILES (the same ruling).
JUDGING_DIRECTORY_TUPLE = ("auxiliary", "engine", "services")
JUDGING_FILE_TUPLE      = (os.path.join("hwucon", "__init__.py"),
                           os.path.join("hwucon", "parser.py"))
#  WRITTEN BY A FORM OF DELIVERY, not by an author: the wheel's table of
#  launchers and the table of completions.
GENERATED_TUPLE         = (os.path.join("services", "_launch_db.py"),
                           os.path.join("services", "_complete_db.py"))


def _source_path_list(root):
    """RETURN: list of str, the files of the package below 'root' that
    judge: every '*.py' under JUDGING_DIRECTORY_TUPLE, TEST directories
    and the GENERATED_TUPLE left out, and the JUDGING_FILE_TUPLE; sorted
    by their path from 'root'."""
    path_list = [os.path.join(root, name) for name in JUDGING_FILE_TUPLE
                 if os.path.isfile(os.path.join(root, name))]
    generated_set = {os.path.join(root, name) for name in GENERATED_TUPLE}
    for top in JUDGING_DIRECTORY_TUPLE:
        for directory, name_list, file_list in os.walk(os.path.join(root,
                                                                    top)):
            name_list[:] = sorted(n for n in name_list
                                  if n not in ("TEST", "__pycache__")
                                  and not n.startswith("."))
            path_list.extend(
                path for path in (os.path.join(directory, f)
                                  for f in sorted(file_list)
                                  if f.endswith(".py"))
                if path not in generated_set)
    return sorted(path_list, key=lambda path: os.path.relpath(path, root))


def source_digest():
    """
    RETURN: tuple, [0] int, the number of source files; [1] str, 16 hex
            digits of the sha256 over each file's path from the package
            and its bytes, in sorted order, over the files that JUDGE
            ('_source_path_list'). Two installations with the same digest
            judge by the same source: a wheel and the tree it was built
            from have one digest.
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
