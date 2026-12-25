#! /usr/bin/env python3
#
# @hwut {
#     title:      "hwut.dev.podman.build / pull / enter / clean: the development container"
#     requirements:   ["services.dev.container_build"]
#     choices {
#         build   { }
#         pull    { requirements: ["services.dev.container_pull", "services.dev.container_recipe"] }
#         enter   { requirements: ["services.dev.container_enter"] }
#         clean   { requirements: ["services.dev.container_clean"] }
#         help    { requirements: ["services.face.help_page"] }
#         refused { requirements: ["services.face.refusal_by_name"] }
#     }
#     tolerance { eq_pattern: ["SUCCESS.*"] }
#     interactive: true
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE FACES OF THE DEVELOPMENT CONTAINER (adm/DEVELOPMENT.txt,
         services E-134): what they hand the engine, stated verbatim.
         No engine runs here: a stand-in takes the call and answers the
         status the choice decides, so the page is the CALL -- the root
         mounted at its own path, the working directory kept, the user
         kept, the command or the shell -- and not a machine's podman.
         THAT A PULL OR A BUILD WORKS, THIS PAGE DOES NOT PROVE: only what
         is asked of the engine, and what is said where it answers no.

CHOICES: build, pull, enter, clean, refused, help;

build     the image of this recipe stands: nothing is built; it does not, or
          '--rebuild': 'podman build -t <its name> -f ... .' at the root;
          '--push' hands it to the registry; a build or a push that fails is
          a FAULT.
pull      the image stands: no network; it does not: that one version is
          fetched; that fails: a FAULT with its remedies. '--as' names it
          for a run, and clears what runs that live no more left: their
          names of it, their containers.
enter     no command: 'bash', at the working directory, the root mounted
          read-write at its own path, '--userns=keep-id'; a command, with
          and without '--'; a terminal or none; the image missing names
          the faces that bring it; docker's user mapping.
clean     the images of older recipes go, this tree's stays, no other name is
          touched; '--dry-run' only names them; one in use is a FAULT.
refused   an option neither face takes; no root above the directory.
help      the texts.
______________________________________________________________________________
"""
import os
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
import config                                                    # noqa F401
from   config import HwutRunner                                  # noqa F401,E402

from hwut.auxiliary.remove_tree import remove_tree  # noqa E402
from hwut.services.lib.dev.podman import _common as common  # noqa E402
from hwut.services.lib.dev.podman import build as build_module  # noqa E402
from hwut.services.lib.dev.podman import clean as clean_module  # noqa E402
from hwut.services.lib.dev.podman import enter as enter_module  # noqa E402
from hwut.services.lib.dev.podman import pull as pull_module  # noqa E402


def check(pair_list):
    """RETURN: True, every claim held; False, at least one did not."""
    ok = True
    for holds, claim in pair_list:
        print("  %s: %s" % ("OK  " if holds else "FAIL", claim))
        if not holds: ok = False
    return ok


def verdict(ok, sentence):
    """RETURN: None. The one closing line HWUT greps for."""
    print("%s: %s" % ("SUCCESS" if ok else "FAILURE", sentence))


class Engine:
    """The stand-in: records every call, answers as told."""

    def __init__(self, image_f=True, build_status=0, run_status=0,
                 pull_status=0, push_status=0, rmi_status=0):
        self.image_f    = image_f
        self.more       = ""           # names of images, one a line
        self.run_status = run_status
        self.status_db  = {"build": build_status, "pull": pull_status,
                           "push": push_status, "tag": 0, "rm": 0,
                           "rmi": rmi_status}
        self.call_list = []

    def __call__(self, argv):
        """RETURN: int, the status of 'argv' as this stand-in decides."""
        self.call_list.append(argv)
        if argv[1:3] == ["image", "inspect"]: return 0 if self.image_f else 1
        return self.status_db.get(argv[1], self.run_status)

    def ask(self, argv):
        """RETURN: str, the names that stand on the machine, of images or of
        containers: of runs that live, 12, and that do not, 7; and names that
        are no run's."""
        if argv[1] == "ps":
            return ("hwut-dev-7-0123abcd\nhwut-dev-12-89abcdef\n"
                    "hwut-dev-mine\nother-7-0123abcd\n")
        return ("localhost/hwut-dev:7-0123abcd\n"
                "localhost/hwut-dev:12-89abcdef\n"
                "localhost/hwut-dev:latest\n"
                "localhost/other:7-0123abcd\n"
                "ghcr.io/fschaef/hwut-dev:7-0123abcd\n" + self.more)


def fixture():
    """RETURN: (root, a directory below it) -- a tree with the
    Containerfile where the faces look for it."""
    root = tempfile.mkdtemp(prefix="hwut_dev_")
    os.makedirs(os.path.join(root, "hwut", "adm", "container"))
    with open(os.path.join(root, "hwut", "adm", "container", "Containerfile"),
              "w") as fh:
        fh.write("FROM scratch\n")
    below = os.path.join(root, "hwut", "services", "TEST")
    os.makedirs(below)
    return root, below


def call(face, argument_list, engine, root, **kw):
    """RETURN: int, the status; the face's lines shown, the root as
    '<root>', the engine's calls as the face printed them."""
    main = {"build": build_module.main, "pull": pull_module.main,
            "enter": enter_module.main, "clean": clean_module.main}[face]
    print("$ hwut.dev.podman.%s %s"
          % (face, " ".join(a.replace(root, "<root>") if root else a
                            for a in argument_list)))
    line_list = []
    if face == "pull": kw.update(ask=engine.ask, lives_f=lambda pid: pid == 12)
    if face == "clean": kw.update(ask=engine.ask)
    status = main(argument_list, line_list.append, run=engine, **kw)
    for line in line_list:
        line = re.sub(r"--user=\d+:\d+", "--user=<uid>:<gid>", line)
        line = line.replace(root, "<root>") if root else line
        #  A MOUNT THAT IS NOT THE FIXTURE'S IS THE MACHINE'S OWN TREE --
        #  where 'TMPDIR' lies below one, the face finds it. Marked as
        #  '<path>', and only where it is the same path twice.
        line = re.sub(r"-v (/[^\s:]+):\1(?=\s)", r"-v ((<path>)):((<path>))",
                      line)
        #  THE CHECKSUM of a fixture or of the machine's own tree.
        line = re.sub(r"\b[0-9a-f]{16}\b", "<sum>", line)
        print("    %s" % line)
    print("    [status %d]" % status)
    return status


def _with_engine(name):
    """RETURN: None. The faces' 'engine()' answers 'name' for this test
    -- the machine's own podman or docker is never asked."""
    common.engine = lambda: name
    enter_module.engine = lambda: name


def test_build():
    """The build face."""
    root, below = fixture()
    _with_engine("podman")
    here = os.getcwd()
    os.chdir(below)
    try:
        standing = Engine(image_f=True)
        s1 = call("build", [], standing, root)
        asked_n = len(standing.call_list)
        s2 = call("build", ["--rebuild"], standing, root)
        absent = Engine(image_f=False)
        s3 = call("build", [], absent, root)
        failing = Engine(image_f=False, build_status=1)
        s4 = call("build", [], failing, root)
        pushed = Engine()
        s5 = call("build", ["--push"], pushed, root)
        s6 = call("build", ["--push"], Engine(push_status=1), root)
        image = common.image_of(root)
    finally:
        os.chdir(here)
    remove_tree(root)
    ok = check([
        (s1 == 0 and asked_n == 1,
         "an image that stands is not rebuilt unasked"),
        (s2 == 0 and standing.call_list[-1][:4]
         == ["podman", "build", "-t", image],
         "'--rebuild' builds it anew, at the root"),
        (s3 == 0 and absent.call_list[-1][1] == "build",
         "an image that does not stand is built"),
        (s4 != 0 and s6 != 0, "a build, a push that fails is a FAULT"),
        (s5 == 0 and [argv[1:] for argv in pushed.call_list[1:]]
         == [["push", image]], "'--push' hands over the one that stands"),
    ])
    verdict(ok, "the image, built where none stands.")


def test_pull():
    """The pull face."""
    root, below = fixture()
    _with_engine("podman")
    here = os.getcwd()
    os.chdir(below)
    limit_list = []

    def slow(argv, timeout=None):
        """RETURN: never; the engine's own start, that takes too long."""
        limit_list.append(timeout)
        raise subprocess.TimeoutExpired(argv, timeout)
    image = common.image_of(root)
    try:
        standing = Engine()
        s1 = call("pull", ["--as=hwut-dev:12-0123abcd", "--limit=25"],
                  standing, root)
        absent = Engine(image_f=False)
        s2 = call("pull", [], absent, root)
        failing = Engine(image_f=False, pull_status=125)
        s3 = call("pull", ["--as=hwut-dev:12-0123abcd"], failing, root)
        path = os.path.join(root, "hwut", "adm", "container", "Containerfile")
        with open(path, "wb") as fh: fh.write(b"FROM scratch\r\n")
        crlf = common.image_of(root)
        with open(path, "wb") as fh: fh.write(b"FROM scratch\n#\n")
        edited = common.image_of(root)
        kept, common.subprocess.run = subprocess.run, slow
        late = common.ran(["podman", "pull"], 25)
        common.subprocess.run = kept
    finally:
        os.chdir(here)
    remove_tree(root)
    def word_list(engine): return [argv[1] for argv in engine.call_list]
    ok = check([
        (s1 == 0 and "pull" not in word_list(standing),
         "the image stands: no network is asked"),
        (s2 == 0 and absent.call_list[-1] == ["podman", "pull", image],
         "it does not: this one version is fetched"),
        (s3 != 0 and "tag" not in word_list(failing),
         "it cannot be fetched: a FAULT"),
        (not any("build" in word_list(e) for e in (standing, absent, failing)),
         "nothing is ever built"),
        ([argv for argv in standing.call_list if argv[1] == "rmi"]
         == [["podman", "rmi", "localhost/hwut-dev:7-0123abcd"]],
         "of the names that stand, the one of a run that lives no more goes"),
        ([argv for argv in standing.call_list if argv[1] == "rm"]
         == [["podman", "rm", "-f", "hwut-dev-7-0123abcd"]],
         "so does its container"),
        (crlf == image and edited != image,
         "another recipe is another name; a CRLF is none"),
        (late is None and limit_list == [1500],
         "a pull that takes longer than 25 minutes is ended"),
    ])
    verdict(ok, "had without a build, or not at all.")


def test_enter():
    """The enter face."""
    root, below = fixture()
    _with_engine("podman")
    here = os.getcwd()
    os.chdir(below)
    try:
        e = Engine()
        call("enter", [], e, root, tty_f=True)
        call("enter", ["bin/hwut.run", "--plain"], e, root, tty_f=False)
        call("enter", ["--", "sh", "-c", "cd hwut && ls"], e, root, tty_f=False)
        call("enter", ["--directory=%s" % root], e, root, tty_f=True)
        missing = Engine(image_f=False)
        call("enter", [], missing, root, tty_f=True)
        _with_engine("docker")
        d = Engine()
        call("enter", [], d, root, tty_f=False)
    finally:
        os.chdir(here)
    remove_tree(root)
    shell, census, dashed, at_root = e.call_list[1], e.call_list[3], \
                                     e.call_list[5], e.call_list[7]
    ok = check([
        (shell[-1] == "bash" and "-it" in shell and "--userns=keep-id" in shell
         and "%s:%s" % (root, root) in shell and below in shell,
         "no command: an interactive shell, the root at its own path, "
         "the working directory kept, the user kept"),
        (census[-2:] == ["bin/hwut.run", "--plain"] and "-it" not in census,
         "a command runs as given; no terminal, no '-it'"),
        (dashed[-3:] == ["sh", "-c", "cd hwut && ls"],
         "'--' passes a command with options of its own"),
        (at_root[at_root.index("-w") + 1] == root,
         "'--directory' is the working directory inside"),
        (len(missing.call_list) == 1,
         "an image that does not stand is named, not built"),
        (any(w.startswith("--user=") for w in d.call_list[1])
         and "--userns=keep-id" not in d.call_list[1],
         "docker keeps the user by '--user'"),
    ])
    verdict(ok, "the host's tree, inside.")


def test_clean():
    """The clean face."""
    root, below = fixture()
    _with_engine("podman")
    here = os.getcwd()
    os.chdir(below)
    image = common.image_of(root)
    older = common.REGISTRY + ":" + "0" * 16
    try:
        first, dry, stuck = Engine(), Engine(), Engine(rmi_status=2)
        for engine in (first, dry, stuck):
            engine.more = "%s\n%s\n" % (image, older)
        s1 = call("clean", [], first, root)
        s2 = call("clean", ["--dry-run"], dry, root)
        s3 = call("clean", [], stuck, root)
        none = Engine()
        none.ask = lambda argv: image + "\n"
        s4 = call("clean", [], none, root)
    finally:
        os.chdir(here)
    remove_tree(root)
    gone_list = [argv[2] for argv in first.call_list]
    ok = check([
        (s1 == 0 and older in gone_list and image not in gone_list,
         "the image of an older recipe goes, this tree's stays"),
        (gone_list == [older], "no other name is touched"),
        (s2 == 0 and not dry.call_list, "'--dry-run' removes nothing"),
        (s3 != 0, "one that cannot be removed is a FAULT"),
        (s4 == 0 and not none.call_list, "none stands: said, OK"),
    ])
    verdict(ok, "older recipes, gone.")


def test_refused():
    """Refusals by name."""
    root, below = fixture()
    _with_engine("podman")
    here = os.getcwd()
    os.chdir(below)
    try:
        call("build", ["--sideways"], Engine(), root)
        call("pull", ["--limit=x"], Engine(), root)
        call("enter", ["--sideways"], Engine(), root, tty_f=False)
        _with_engine(None)
        call("build", [], Engine(), root)
        call("enter", [], Engine(), root, tty_f=False)
    finally:
        os.chdir(here)
    elsewhere = tempfile.mkdtemp(prefix="hwut_dev_nowhere_")
    _with_engine("podman")
    os.chdir(elsewhere)
    try:
        call("build", [], Engine(), elsewhere)
        call("pull", [], Engine(), elsewhere)
        call("enter", [], Engine(), elsewhere, tty_f=False)
    finally:
        os.chdir(here)
    remove_tree(root); remove_tree(elsewhere)
    verdict(True, "refused by name: the word, the engine, the root.")


def test_help():
    """The texts."""
    for face in ("build", "pull", "enter", "clean"):
        call(face, ["--help"], Engine(), "")
    verdict(True, "help on request.")


if __name__ == "__main__":
    HwutRunner(
        argv       = sys.argv,
        title      = "hwut.dev.podman.build / enter",
        choice_map = {
            "build":   test_build,
            "pull":    test_pull,
            "enter":   test_enter,
            "clean":   test_clean,
            "refused": test_refused,
            "help":    test_help,
        },
        happy      = "SUCCESS.*",
    ).run()
