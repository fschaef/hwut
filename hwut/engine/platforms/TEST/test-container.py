#! /usr/bin/env python3
#
# @hwut {
#     title:      "Platforms: the helper, 'local' and 'container', its engine a fake"
#     choices {
#         available { requirements: ["engine.platforms.platform_availability"] }
#         build     { requirements: ["engine.platforms.platform_image_build"] }
#         argv      { requirements: ["engine.platforms.platform_container_call"] }
#         keys      { requirements: ["engine.platforms.platform_kind_keys"] }
#         imports   { requirements: ["engine.platforms.imports_no_face"] }
#         stages    { requirements: ["engine.platforms.platform_availability"] }
#         toolbox   { requirements: ["engine.platforms.platform_container_call"] }
#     }
#     tolerance { eq_pattern: ["SUCCESS.*"] }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE PLATFORM OBJECTS (spec/50 section 1; spec/42 section 4), the
         container engine replaced by A FAKE ON PATH: a script named
         'podman' or 'docker' that answers 'image inspect', 'build' and
         'run' by what a file beside it says, and notes every call. No
         container, no daemon: the page states what each step answers
         and the engine calls it makes.

CHOICES: available, build, argv, keys, imports, stages, toolbox;

toolbox    (plan/50 PF-C; U-60, ruled 2026-12-08: "a container only
           provides the toolbox in the background; the work is local")
           LAUNCH: the container started once, idle, the root mounted at
           its own path; one stand-in per program of its tools, in a
           directory of its own; 'env_overlay' leads PATH with it. A
           stand-in called in a directory of the root: the engine asked
           to 'exec' the program there, the words passed, its exit
           status the program's. SHUTDOWN: the container removed, the
           stand-ins gone. A container that does not start: NOT
           LAUNCHABLE, the engine's last word, nothing left behind.
           MEASURED before (07afff0 + bundle 21): launch did nothing; a
           whole far 'hwut.run' per bubble ('run'), its events
           translated ('stream', 'stop' -- retired with it).

stages     (plan/50 PF-1; U-5, U-75; 2026-12-08, platforms PL-6) THE
           STAGES OF A PLATFORM: check leaves the stage and may be
           asked anywhere; setup without a passed check, launch before
           setup, shutdown of what was not launched, teardown while
           active -- each refused by name; the walk UNPREPARED ->
           PREPARED -> ACTIVE -> PREPARED -> UNPREPARED; a setup that
           fails leaves UNPREPARED; check then setup asks the engine
           for the image ONCE.
           MEASURED before (07afff0 + bundle 18): a table of functions
           over '(name, spec)'; no stage, 'stop' callable at any time.
available  the CHECK: 'local' always; no engine on PATH; an engine asked for that
           is not there; the image stands; absent with a recipe;
           absent with no recipe; absent with a recipe that is no file.
build      check, then SETUP: the image stands, nothing built; absent, built (one
           BUILDING line); the build fails: 'image build failed', the
           console says nothing more, the build's eight lines in
           'TMP/platform-linux.log' below the root (spec/50 section 6,
           plan/50 PF-4; MEASURED before: the ERROR line and the last
           five lines on the console).
argv       the LAUNCH's engine call for podman and for docker: detached,
           named, removed when it stops, the user kept, the root mounted
           at its own path and the working directory, HOME=/tmp, idle;
           and the stand-in's text: 'exec -i -w "$PWD"', the program,
           its words.
keys       the kinds a conf may name; the keys of 'container'; an
           unknown kind; the reserved 'local'.
imports    every module of engine/platforms read with 'ast': no import
           of a face -- only the engine, the foundation ('auxiliary',
           'adm'; adm/LAYERING.txt) and the standard library. A planted
           'from hwut.services ...' is named (the check sees).
           MEASURED before (e441d02): 'auxiliary' counted as a face,
           against LAYERING; 'hwut.adm.version' let through by name.
______________________________________________________________________________
"""
import ast
import json
import os
import sys
import tempfile
import config                                                     # noqa F401
from   config import HwutRunner                                   # noqa E402
from hwut.auxiliary.remove_tree import remove_tree  # noqa E402
from hwut.engine import platforms                                 # noqa E402
from hwut.engine.platforms import container                       # noqa E402
from hwut.support.test_writing.python import stand_in            # noqa E402
from hwut.auxiliary.shown_path import root_masked                 # noqa E402

PLATFORMS_DIR = os.path.join(config.HWUT_DIRECTORY, "engine", "platforms")

_FAKE = """import json, os, sys
here = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(here, "calls.txt"), "a") as fh:
    fh.write(json.dumps([os.path.splitext(os.path.basename(sys.argv[0]))[0]]
                        + sys.argv[1:]) + "\\n")
say = json.load(open(os.path.join(here, "fake.json")))
word = sys.argv[1]
if word == "image":
    sys.exit(0 if say.get("image") else 1)
if word == "build":
    for line in say.get("build_lines", []): print(line)
    sys.exit(say.get("build", 0))
if word in ("exec", "rm"):
    sys.exit(say.get(word, 0))
for line in say.get("run_lines", []): print(line, flush=True)
if say.get("sleep"):
    import time
    with open(os.path.join(here, "running.txt"), "w") as fh:
        fh.write(str(os.getpid()))
    time.sleep(say["sleep"])
sys.exit(say.get("run", 0))
"""


def check(pair_list):
    """RETURN: True, every claim held; False, at least one did not --
    each printed as 'OK' or 'FAIL' with its claim."""
    ok = True
    for holds, claim in pair_list:
        print("  %s: %s" % ("OK  " if holds else "FAIL", claim))
        if not holds: ok = False
    return ok


def verdict(ok, sentence):
    """RETURN: None. The one closing line HWUT greps for."""
    print("%s: %s" % ("SUCCESS" if ok else "FAILURE", sentence))


class Fake:
    """A tree with a recipe, and a bin directory that alone is PATH:
    the engines placed there are fakes, the machine's own never seen."""

    def __init__(self):
        """RETURN: None. The fixture made: a root holding the recipe, a
        bin directory set as the whole of PATH."""
        self.root = tempfile.mkdtemp(prefix="hwut_platforms_")
        self.recipe = os.path.join(self.root, container.CONTAINERFILE)
        os.makedirs(os.path.dirname(self.recipe))
        with open(self.recipe, "w") as fh: fh.write("FROM scratch\n")
        self.bin = os.path.join(self.root, "bin")
        os.makedirs(self.bin)
        self.old_path = os.environ.get("PATH", "")
        os.environ["PATH"] = self.bin

    def engine(self, name, **say):
        """RETURN: None. A fake 'name' on PATH, answering as 'say'
        tells; the calls noted so far forgotten."""
        stand_in.python_program(self.bin, name, _FAKE)
        with open(os.path.join(self.bin, "fake.json"), "w") as fh:
            json.dump(say, fh)
        calls = os.path.join(self.bin, "calls.txt")
        if os.path.exists(calls): os.remove(calls)

    def forget(self):
        """RETURN: None. The calls noted so far forgotten."""
        calls = os.path.join(self.bin, "calls.txt")
        if os.path.exists(calls): os.remove(calls)

    def no_engine(self):
        """RETURN: None. PATH holds no engine at all."""
        for name in container.ENGINE_TUPLE:
            path = os.path.join(self.bin, name)
            if os.path.exists(path): os.remove(path)

    def call_list(self):
        """RETURN: list of list of str, the engine calls noted, in order,
        the root shown as '<root>'."""
        path = os.path.join(self.bin, "calls.txt")
        if not os.path.exists(path): return []
        with open(path) as fh:
            return [[self.shown(w) for w in json.loads(line)] for line in fh]

    def shown(self, text):
        """RETURN: str, 'text' with the fixture's root as '<root>'."""
        return root_masked(text, self.root)

    def close(self):
        """RETURN: None. PATH as it was, the fixture gone."""
        os.environ["PATH"] = self.old_path
        remove_tree(self.root)


def spec_of(fake, **kw):
    """RETURN: dict, a 'container' entry as the conf's reader hands it:
    image 'hwut-dev', the fixture's recipe, 'kw' over them."""
    spec = {"name": "linux", "kind": "container", "image": "hwut-dev",
            "recipe": fake.recipe}
    spec.update(kw)
    return {k: v for k, v in spec.items() if v is not None}


def ask(fake, title, name, spec):
    """RETURN: (bool, str), what the platform's check answered -- whether
    it passed, and its remedy; it shown with the engine calls it made."""
    result = platforms.of(name, spec).check()
    answer = (result.good_f, result.remedy)
    print("%-36s -> (%s, %r)" % (title, answer[0], fake.shown(answer[1])))
    for argv in fake.call_list():
        print("    $ %s" % " ".join(argv))
    return answer


def test_available():
    """RETURN: None. The check asked for local and for every state
    of a container, each answer shown and checked."""
    fake = Fake()
    try:
        local    = ask(fake, "local", "local", {})
        fake.no_engine()
        none     = ask(fake, "no engine on PATH", "linux", spec_of(fake))
        fake.engine("podman", image=True)
        wanted   = ask(fake, "engine 'docker' asked, podman stands",
                       "linux", spec_of(fake, engine="docker"))
        fake.engine("podman", image=True)
        stands   = ask(fake, "image stands", "linux", spec_of(fake))
        fake.engine("podman", image=False)
        recipe   = ask(fake, "image absent, recipe", "linux", spec_of(fake))
        fake.engine("podman", image=False)
        bare     = ask(fake, "image absent, no recipe", "linux",
                       spec_of(fake, recipe=None))
        fake.engine("podman", image=False)
        lost     = ask(fake, "image absent, recipe no file", "linux",
                       spec_of(fake, recipe=fake.recipe + ".gone"))
    finally:
        fake.close()
    ok = check([
        (local == (True, ""), "'local' is always available"),
        (none == (False, "no podman or docker on PATH"),
         "no engine: named, both of them"),
        (wanted == (False, "no docker on PATH"),
         "an engine asked for and absent: named, the other not taken"),
        (stands == (True, ""), "the image stands: available"),
        (recipe == (True, ""), "the image absent, a recipe: available"),
        (bare == (False, "image 'hwut-dev' absent and no recipe"),
         "the image absent, no recipe: named"),
        (not lost[0] and "not found" in lost[1],
         "a recipe that is no file: named"),
    ])
    verdict(ok, "availability, measured and named.")


def begin(fake, title, spec):
    """RETURN: (bool, str), what check and then setup answered -- whether
    the platform stands PREPARED, and the failed step's remedy; its
    console lines, the answer and the engine calls shown."""
    line_list, log_list = [], []
    result = platforms.of("linux", spec, root=fake.root).provided(
                 line_list.append, log_list.append)
    answer = (result.good_f, result.remedy)
    print("%s" % title)
    for line in line_list:  print("    | %s" % fake.shown(line))
    print("    -> (%s, %r); %i line(s) to the log"
          % (answer[0], answer[1], len(log_list)))
    if result.log_path is not None:
        with open(os.path.join(fake.root, result.log_path)) as fh:
            kept = fh.read().splitlines()
        print("    log: %s, %i line(s)" % (result.log_path, len(kept)))
        log_list = kept
    for argv in fake.call_list():
        print("    $ %s" % " ".join(argv))
    return answer, line_list, log_list


def test_build():
    """RETURN: None. Check and setup over an image that stands, one built, one
    whose build fails -- console, log and engine calls checked."""
    fake = Fake()
    eight = ["step %i" % i for i in range(1, 8)] + ["Error: no such file"]
    try:
        fake.engine("podman", image=True)
        stands, stands_lines, _ = begin(fake, "image stands", spec_of(fake))
        fake.engine("podman", image=False, build=0,
                    build_lines=["STEP 1/2: FROM scratch", "COMMIT hwut-dev"])
        built, built_lines, built_log = begin(fake, "image absent, built",
                                              spec_of(fake))
        built_calls = fake.call_list()
        fake.engine("podman", image=False, build=1, build_lines=eight)
        failed, failed_lines, failed_log = begin(fake, "the build fails",
                                                 spec_of(fake))
    finally:
        fake.close()
    ok = check([
        (stands == (True, "") and not stands_lines,
         "an image that stands is not built, nothing said"),
        (built == (True, "")
         and built_lines == ["BUILDING: image 'hwut-dev' from "
                             "adm/container/Containerfile"],
         "an absent image is built, said once, the recipe as the tree "
         "names it"),
        (built_calls[-1][:4] == ["podman", "build", "-t", "hwut-dev"]
         and built_calls[-1][-1] == ".",
         "the build: tagged with the image, the root its context"),
        (built_log == ["STEP 1/2: FROM scratch", "COMMIT hwut-dev"],
         "the build's output goes to the log, not the console"),
        (failed == (False, "image build failed")
         and len(failed_lines) == 1,
         "a failed build: 'image build failed', nothing more on the "
         "console (spec/50 section 6)"),
        (failed_log == eight,
         "the failed build's whole output in 'TMP/platform-linux.log'"),
    ])
    verdict(ok, "an absent image built; a failed build said.")


def test_argv():
    """RETURN: None. The launch's engine call for podman and docker, and
    a stand-in's text, shown and checked word by word."""
    root = "/home/u/work"
    podman = container.launch_argv("podman", "hwut-dev", "hwut-linux-7-1",
                                   root, 1000, 1000)
    docker = container.launch_argv("docker", "hwut-dev", "hwut-linux-7-1",
                                   root, 1000, 1000)
    text   = container.stand_in_text("podman", "hwut-linux-7-1", "ghdl")
    for argv in (podman, docker):
        print("$ %s" % " ".join(argv))
    print("stand-in 'ghdl':")
    for line in text.splitlines(): print("    %s" % line)
    ok = check([
        (podman[:6] == ["podman", "run", "-d", "--rm", "--name",
                        "hwut-linux-7-1"],
         "detached, removed when it stops, named"),
        ("--userns=keep-id" in podman, "podman keeps the user by "
                                       "'--userns=keep-id'"),
        ("--user=1000:1000" in docker and "--userns=keep-id" not in docker,
         "docker keeps the user by '--user'"),
        (podman.count("-v") == 1
         and podman[podman.index("-v") + 1] == "%s:%s" % (root, root),
         "the root, one mount, at its own path"),
        (podman[podman.index("-w") + 1] == root,
         "the root is the working directory"),
        (podman[podman.index("-e") + 1] == "HOME=/tmp", "HOME=/tmp"),
        (podman[podman.index("hwut-dev") + 1:] == ["sleep", "infinity"],
         "idle: it waits for the stand-ins"),
        (text.splitlines()[-1]
         == 'exec podman exec -i -w "$PWD" hwut-linux-7-1 ghdl "$@"',
         "the stand-in: the caller's directory, stdin, the words"),
    ])
    verdict(ok, "the launch, one engine call; a stand-in, one line.")


def active(fake):
    """RETURN: Platform, the fixture's container walked to ACTIVE: its
    check and setup passed, its one instance launched."""
    platform = platforms.of("linux", spec_of(fake))
    assert platform.provided().good_f and platform.launch().good_f
    return platform


def refused(title, step):
    """RETURN: bool, True where 'step' raised AssertionError -- its text
    shown; False, else."""
    try:
        step()
    except AssertionError as error:
        print("    REFUSED  %-34s %s" % (title, error))
        return True
    print("    TAKEN    %s" % title)
    return False


def test_stages():
    """RETURN: None. The stages of a platform: the steps refused from the
    wrong stage, the walk, a failing setup, one engine call for the
    image."""
    def said(title, platform, result=None):
        """RETURN: None. One line: the step, what it answered, the stage
        after it."""
        answer = "" if result is None else \
                 ("passed" if result.good_f
                  else "%s: %s" % (result.failure.value, result.remedy))
        print("    %-12s %-44s -> %s" % (title, answer, platform.stage.name))

    fake = Fake()
    try:
        print("the wrong stage, 'local' (each step asserts where it starts)")
        local = platforms.of("local", {})
        said("(new)", local)
        wrong = [
            refused("setup without a passed check", local.setup),
            refused("launch before setup", local.launch),
            refused("shutdown before launch", local.shutdown),
            refused("teardown before setup", local.teardown),
        ]
        local.check(); local.setup(); local.launch()
        wrong += [
            refused("setup while active", local.setup),
            refused("teardown while active", local.teardown),
            refused("instance 1 launched twice", local.launch),
            refused("shutdown of instance 2, not launched",
                    lambda: local.shutdown(2)),
        ]

        print("the walk, a container whose image is built")
        fake.engine("podman", image=False, build=0)
        walk = platforms.of("linux", spec_of(fake))
        said("(new)", walk)
        stage_list = [walk.stage]
        for title, step in (("check", walk.check), ("check", walk.check),
                            ("setup", walk.setup), ("check", walk.check),
                            ("launch 1", lambda: walk.launch(1)),
                            ("launch 2", lambda: walk.launch(2)),
                            ("shutdown 1", lambda: walk.shutdown(1)),
                            ("shutdown 2", lambda: walk.shutdown(2)),
                            ("teardown", walk.teardown)):
            said(title, walk, step())
            stage_list.append(walk.stage)
        again = refused("setup again without a new check", walk.setup)

        print("a setup that fails")
        fake.engine("podman", image=False, build=1,
                    build_lines=["Error: no such file"])
        broken = platforms.of("linux", spec_of(fake))
        said("check", broken, broken.check())
        failed = broken.setup()
        said("setup", broken, failed)

        print("check, then setup, of an image that stands: the engine calls")
        fake.engine("podman", image=True)
        fake.call_list()
        stands = platforms.of("linux", spec_of(fake))
        stands.check(); stands.setup()
        call_list = fake.call_list()
        for argv in call_list: print("    $ %s" % " ".join(argv))
    finally:
        fake.close()
    stage = platforms.E_PlatformStage
    ok = check([
        (all(wrong) and again, "every step from the wrong stage: refused"),
        (stage_list == [stage.UNPREPARED, stage.UNPREPARED, stage.UNPREPARED,
                        stage.PREPARED, stage.PREPARED, stage.ACTIVE,
                        stage.ACTIVE, stage.ACTIVE, stage.PREPARED,
                        stage.UNPREPARED],
         "check changes no stage; ACTIVE until the last instance ended"),
        (not failed.good_f
         and failed.failure is platforms.E_PlatformFailure.NOT_PROVIDED
         and broken.stage is stage.UNPREPARED,
         "a failed setup: NOT PROVIDED, the stage stays UNPREPARED"),
        (len(call_list) == 1, "the image asked for once"),
    ])
    verdict(ok, "the stages of a platform.")


def test_toolbox():
    """RETURN: None. The container as a toolbox: launch, a stand-in
    called, shutdown; a launch that fails."""
    import subprocess

    def shown(text, platform):
        """RETURN: str, 'text' with the root, the temp directory and the
        process number cut."""
        text = fake.shown(text).replace(tempfile.gettempdir(), "<tmp>")
        return text.replace("-%i-" % os.getpid(), "-<pid>-")

    fake = Fake()
    try:
        fake.engine("podman", image=True, exec=3)
        box = platforms.of("linux", spec_of(fake), ("ghdl", "vvp"),
                           fake.root)
        box.provided()
        fake.forget()
        print("launch")
        launched = box.launch()
        print("    -> %s, stage %s"
              % ("passed" if launched.good_f
                 else shown(launched.remedy, box), box.stage.name))
        for argv in fake.call_list():
            print("    $ %s" % shown(" ".join(argv), box))
        fake.forget()
        directory = box.stand_in_directory()
        print("    stand-ins in %s: %s"
              % (shown(directory, box), sorted(os.listdir(directory))))
        lead = box.env_overlay()["PATH"].split(os.pathsep)[0]
        print("    PATH led by: %s" % shown(lead, box))
        print("a stand-in called in <root>/sub, words '-a top.vhd'")
        os.makedirs(os.path.join(fake.root, "sub"))
        done = subprocess.run([os.path.join(directory, "ghdl"), "-a",
                               "top.vhd"], cwd=os.path.join(fake.root, "sub"),
                              stdin=subprocess.DEVNULL)
        call = fake.call_list()
        for argv in call: print("    $ %s" % shown(" ".join(argv), box))
        fake.forget()
        print("    exit %i (the program's)" % done.returncode)
        print("shutdown")
        ended = box.shutdown()
        print("    -> %s, stage %s" % ("passed" if ended.good_f
                                       else ended.remedy, box.stage.name))
        for argv in fake.call_list():
            print("    $ %s" % shown(" ".join(argv), box))
        gone_f = not os.path.exists(directory)
        print("    stand-ins gone: %s" % gone_f)
        print("a container that does not start")
        fake.engine("podman", image=True, run=125,
                    run_lines=["Error: short-name resolution failed"])
        broken = platforms.of("linux", spec_of(fake), ("ghdl",), fake.root)
        broken.provided()
        failed = broken.launch()
        print("    -> %s: %s, stage %s"
              % (failed.failure.value, shown(failed.remedy, broken),
                 broken.stage.name))
        left_f = os.path.exists(broken.stand_in_directory())
    finally:
        fake.close()
    stage = platforms.E_PlatformStage
    ok = check([
        (launched.good_f and box.stage is stage.PREPARED,
         "launched, then shut down: PREPARED again"),
        (lead == directory, "PATH led by the stand-ins"),
        (call and call[0][1:4] == ["exec", "-i", "-w"]
         and call[0][-3:] == ["ghdl", "-a", "top.vhd"]
         and call[0][4].endswith("/sub"),
         "exec in the caller's directory, the program, its words"),
        (done.returncode == 3, "the program's exit status"),
        (ended.good_f and gone_f, "the container removed, the stand-ins "
                                  "gone"),
        (not failed.good_f and failed.failure
         is platforms.E_PlatformFailure.NOT_LAUNCHABLE
         and broken.stage is stage.PREPARED and not left_f,
         "a container that does not start: NOT LAUNCHABLE, nothing left"),
    ])
    verdict(ok, "the container provides the tools; the work is here.")


def test_keys():
    """RETURN: None. The kinds a conf may name and the keys of each,
    shown and checked."""
    print("kind_tuple()       = %r" % (platforms.kind_tuple(),))
    print("keys('container')  = %r" % (platforms.keys("container"),))
    print("keys('host')       = %r" % (platforms.keys("host"),))
    print("keys('local')      = %r" % (platforms.keys("local"),))
    ok = check([
        (platforms.kind_tuple() == ("board", "container", "ssh"),
         "the kinds are 'board' (PF-7), 'container' and 'ssh' (PF-6c)"),
        (platforms.keys("container") == ("image", "recipe", "engine", "role",
                                         "check", "setup", "launch",
                                         "shutdown", "teardown"),
         "'container' knows image, recipe, engine, role (spec/50 section 9) "
         "and the step scripts every kind takes (D-2, 2026-12-10)"),
        (platforms.keys("host") is None, "an unknown kind has no keys"),
        (platforms.keys("local") is None,
         "'local' is a reserved name, no kind"),
    ])
    verdict(ok, "kinds and their keys.")


def foreign_import_list(path, package):
    """
    RETURN: list of str, every import in the module at 'path' that is
            neither the standard library nor below 'hwut.engine',
            'hwut.auxiliary' or 'hwut.adm' --
            relative imports resolved against 'package'. Empty, where
            the module keeps the law.
    """
    with open(path) as fh: tree = ast.parse(fh.read(), path)
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            name_list = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = package.split(".")[:len(package.split("."))
                                            - node.level + 1]
                name_list = [".".join(base + ([node.module]
                                              if node.module else []))]
            else:
                name_list = [node.module]
        else:
            continue
        for name in name_list:
            top = name.split(".")[0]
            if name == "hwut.engine" or name.startswith("hwut.engine."):
                continue
            #  THE FOUNDATION IS NO FACE (adm/LAYERING.txt: 'engine/* ->
            #  adm', 'engine/* -> auxiliary'; spec/42 section 4, amended
            #  2026-12-22).
            if name.split(".")[:2] in (["hwut", "auxiliary"], ["hwut", "adm"]):
                continue
            if top != "hwut" and top in sys.stdlib_module_names:
                continue
            found.append("%s:%i: %s" % (os.path.basename(path),
                                         node.lineno, name))
    return found


def test_imports():
    """RETURN: None. Every module of engine/platforms read for imports
    of a face -- beyond the engine, the foundation ('auxiliary', 'adm')
    and the standard library; a planted one named."""
    module_list = sorted(f for f in os.listdir(PLATFORMS_DIR)
                         if f.endswith(".py"))
    found = []
    for name in module_list:
        found += foreign_import_list(os.path.join(PLATFORMS_DIR, name),
                                     "hwut.engine.platforms")
        print("  read: engine/platforms/%s" % name)
    for line in found: print("  FOREIGN: %s" % line)
    planted_dir = tempfile.mkdtemp(prefix="hwut_platforms_planted_")
    planted = os.path.join(planted_dir, "planted.py")
    with open(planted, "w") as fh:
        fh.write("import os\nfrom ...services.lib import x\n"
                 "from hwut.services import run\nfrom . import local\n")
    seen = foreign_import_list(planted, "hwut.engine.platforms")
    remove_tree(planted_dir)
    for line in seen: print("  planted, named: %s" % line)
    ok = check([
        (len(module_list) >= 3, "the helper's modules were read"),
        (not found, "no module imports a face -- only the engine, the "
                    "foundation and the standard library"),
        (seen == ["planted.py:2: hwut.services.lib",
                  "planted.py:3: hwut.services"],
         "a planted face import is named, relative and absolute alike"),
    ])
    verdict(ok, "the engine imports nothing of the faces.")


_FAR_LINE_LIST = [
    '0.00:tree-begun:{"when": "2026-11-03T10:00:00+00:00", '
    '"directory_list": ["TEST"], "task_n": 1}',
    "0.00:dir-begun:TEST,1",
    "0.01:run-begun:TEST,test-a.sh,TEST",
    "0.20:run-ended:TEST,test-a.sh,TEST,false,test-failed,,,",
    "0.21:report:TEST: a note of the far run",
    "the far run said something that is no event",
    '0.22:dir-done:{"directory": "TEST", "good": false, "fail_db": '
    '{"test-a.sh": "ENDED_BAD"}}',
    "0.22:tree-done:false,1,,",
]


if __name__ == "__main__":
    HwutRunner(
        argv       = sys.argv,
        title      = "Platforms: the helper, 'local' and 'container'",
        choice_map = {
            "available": test_available,
            "build":     test_build,
            "argv":      test_argv,
            "keys":      test_keys,
            "imports":   test_imports,
            "stages":    test_stages,
            "toolbox":   test_toolbox,
        },
        happy      = "SUCCESS.*",
    ).run()
