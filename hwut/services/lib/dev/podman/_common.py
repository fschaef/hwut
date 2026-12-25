"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: WHAT 'hwut.dev.podman.build', '.pull', '.enter', '.clean' SHARE -- the
         engine, the image's name, the tree's root, and the one way a face
         hands over to the engine.

    THE ENGINE is 'podman'; 'docker' where podman does not stand (the
    words below are the same for both, but for the user mapping).
    THE ROOT is the directory that holds 'hwut/', found by ascending from
    the working directory: the tree is mounted THERE, at its own
    absolute path, so a path printed inside the container is the same
    path outside.
    THE IMAGE is 'ghcr.io/fschaef/hwut-dev:<sum>', '<sum>' the checksum of
    its recipe, 'hwut/adm/container/Containerfile': a tree asks for exactly
    the image of its own recipe, on this machine and in the registry
    (ruled 2026-12-25).
______________________________________________________________________________
"""
import hashlib
import os
import shutil
import subprocess

from hwut.auxiliary.shown_path import shown_path

from ...._exit import E_ExitCode

REGISTRY      = "ghcr.io/fschaef/hwut-dev"
CONTAINERFILE = os.path.join("hwut", "adm", "container", "Containerfile")
ENGINE_TUPLE  = ("podman", "docker")


def engine():
    """
    RETURN: str, the engine's name: the first of 'podman', 'docker' that
            stands on PATH.
            None, where none of them does.
    """
    for name in ENGINE_TUPLE:
        if shutil.which(name): return name
    return None


def root_of(directory=None):
    """
    RETURN: str, the absolute path of the directory holding 'hwut/',
            found by ascending from 'directory' (the working directory
            where none is given).
            None, where no ancestor holds one.
    """
    here = os.path.abspath(directory or os.getcwd())
    while True:
        if os.path.isdir(os.path.join(here, "hwut")) \
           and os.path.isfile(os.path.join(here, CONTAINERFILE)):
            return here
        parent = os.path.dirname(here)
        if parent == here: return None
        here = parent


def recipe_sum(root):
    """RETURN: str, the checksum of the Containerfile of the tree at 'root':
    16 hex digits of its sha256, a CRLF read as LF."""
    with open(os.path.join(root, CONTAINERFILE), "rb") as fh:
        text = fh.read().replace(b"\r\n", b"\n")
    return hashlib.sha256(text).hexdigest()[:16]


def image_of(root):
    """RETURN: str, the name of the image that belongs to the recipe of the
    tree at 'root': 'ghcr.io/fschaef/hwut-dev:<checksum of the recipe>'."""
    return "%s:%s" % (REGISTRY, recipe_sum(root))


def image_stands(tool, image, run=None):
    """RETURN: True, 'image' stands in the engine's store on this machine; no
    network is asked. 'run' replaces the engine for a test."""
    argv = [tool, "image", "inspect", image]
    if run is not None: return run(argv) == 0
    return subprocess.run(argv, stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL).returncode == 0


def place_of_tree(directory, write):
    """
    RETURN: [0] str, the engine's program; None, where neither stands or no
                root was found: 'write' was told a FAULT.
            [1] str, the tree's root; None, as [0].
    """
    tool = engine()
    if tool is None:
        write("FAULT: neither 'podman' nor 'docker' stands on this machine")
        return None, None
    root = root_of(directory)
    if root is None:
        write("FAULT: no directory holding '%s' above '%s'"
              % (CONTAINERFILE, os.path.abspath(directory or os.getcwd())))
        return None, None
    return tool, root


def ran(argv, limit=None):
    """RETURN: int, the engine's status, its output passing through; None,
    where it took longer than 'limit' minutes and was ended."""
    try:
        return subprocess.run(argv, timeout=None if limit is None
                                            else 60 * limit).returncode
    except subprocess.TimeoutExpired:
        return None


def why_of(status, limit):
    """RETURN: str, how a call of the engine failed: 'exit 125'; 'longer than
    25 min', where 'status' is None."""
    return "longer than %i min" % limit if status is None \
           else "exit %i" % status


def answer(argv):
    """RETURN: str, what the engine writes on stdout for 'argv'."""
    return subprocess.run(argv, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, text=True).stdout


def options_of(argv, option_db, name, usage, write):
    """
    RETURN: E_ExitCode, REFUSED where a word of 'argv' is none of 'option_db',
            'write' told so; None, where all were taken into 'option_db':
            a bool is a flag, an int or None under '--limit' minutes, any
            other a '<key>=<value>'.
    """
    for word in argv:
        key, given_f, value = word.partition("=")
        flag_f = isinstance(option_db.get(key), bool)
        if key in option_db and flag_f != bool(given_f) \
           and (key != "--limit" or value.isdigit()):
            option_db[key] = True if flag_f \
                             else int(value) if key == "--limit" else value
            continue
        write("REFUSED: %s does not take: %s" % (name, word))
        write(usage)
        return E_ExitCode.REFUSED
    return None


def said(line):
    """RETURN: None. 'line' on stdout, before what the engine writes there."""
    print(line, flush=True)


def hand_over(argv, write, run=None):
    """
    RETURN: int, the engine's exit status. The call is printed first,
            as a person would type it, so what the face did is never a
            guess. 'run' replaces the engine for a test (takes argv,
            answers the status); where none is given the engine REPLACES
            this process ('execvp'), so a shell entered is the shell
            itself, not a child of python.
    """
    write("$ " + " ".join(_quoted(shown_path(word)) for word in argv))
    if run is not None: return run(argv)
    os.execvp(argv[0], argv)


def _quoted(word):
    """RETURN: str, 'word' as a shell shows it: quoted where it holds a
    blank or a shell character."""
    if word and all(ch.isalnum() or ch in "-_./=:,+@" for ch in word):
        return word
    return "'" + word.replace("'", "'\\''") + "'"
