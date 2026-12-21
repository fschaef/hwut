"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'container' -- A TOOLBOX (U-60; plan/50 PF-C, ruled 2026-12-08):
         a podman or docker image whose tools the test applications use.
         The applications run HERE; a tool they call runs in the
         container, in the same directory, the project's root mounted
         at its own path.

    platform = [ { name   = "linux"
                   kind   = "container"
                   image  = "hwut-dev"                       required
                   recipe = "../adm/container/Containerfile" optional
                   engine = "podman"                         optional
                   tools  = ["ghdl", ...] } ]                hwut's

    image    the image the tools live in.
    recipe   the Containerfile that builds it where it does not stand;
             the build's context is the directory holding 'hwut/'. The
             conf's reader hands it here as a path that opens from
             anywhere (resolved against the conf's directory).
    engine   'podman' or 'docker'; absent: the first of them on PATH.
    check, setup, launch, shutdown, teardown
             the scripts every kind takes ('platform.py'), run here, in
             the project's root -- the container is reached by them as
             by anyone ('podman exec ...').

    check     the engine on PATH and the image standing, or a recipe
    setup     the image built from the recipe where the check saw none
    launch    the container started, idle, the root mounted at its own
              path, the user kept, HOME at /tmp; one STAND-IN per program
              of its tools, in a directory of its own:
                  exec <engine> exec -i -w "$PWD" <container> <program> "$@"
    shutdown  the container removed, the stand-ins with it

'env_overlay()' leads PATH with the stand-ins' directory: an application
whose platform this is (spec/50 section 3) finds its tools there, every
other one never sees them.

WHAT A STAND-IN CANNOT DO -- said, not hidden: a path outside the mounted
root does not exist in the container; the environment of the calling
process does not reach the tool (only the working directory does); stdin
is passed, a terminal is not.

'hwut.dev.podman.build' and 'hwut.dev.podman.enter' take 'engine',
'root_of' and 'CONTAINERFILE' from here: the faces import the engine,
never the other way round.
______________________________________________________________________________
"""
import os
import shutil
import subprocess
import tempfile

from .platform import (CStepResult, E_PlatformFailure, Platform, program_path,
                       STEP_KEY_TUPLE)

KEY_TUPLE     = ("image", "recipe", "engine", "role") + STEP_KEY_TUPLE
#  THE TWO USES OF A CONTAINER (U-60), two schemes, nothing shared:
#  'toolbox' lends its tools, the work is local (section 7); 'host' runs
#  a daemon that does all the work (spec/50 section 9; 'host.py').
ROLE_TUPLE    = ("toolbox", "host")
ENGINE_TUPLE  = ("podman", "docker")
CONTAINERFILE = os.path.join("hwut", "adm", "container", "Containerfile")

_LAUNCH_SEC   = 120         # what starting or removing a container may take


def engine(wanted=None):
    """
    RETURN: str, the engine's name -- 'wanted' where given and on PATH,
            else the first of 'podman', 'docker' that stands on PATH.
            None, where none of them does.
    """
    for name in ((wanted,) if wanted else ENGINE_TUPLE):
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


def launch_argv(tool, image, name, root, uid, gid):
    """
    RETURN: list of str, the engine's call that starts the container
            'name' from 'image', detached and idle: 'root' mounted at its
            own path and the working directory, the user kept, HOME at
            '/tmp', removed when it stops.
    """
    argv = [tool, "run", "-d", "--rm", "--name", name]
    if tool == "podman": argv.append("--userns=keep-id")
    else:                argv.append("--user=%i:%i" % (uid, gid))
    return argv + ["-v", "%s:%s" % (root, root), "-w", root,
                   "-e", "HOME=/tmp", image, "sleep", "infinity"]


def stand_in_text(tool, container, program):
    """
    RETURN: str, the script that runs 'program' in the container
            'container' through 'tool', in the caller's working
            directory, its words and stdin passed, its exit status its
            own.
    """
    return "#!/bin/sh\n" \
           "# hwut: '%s' in container '%s' (plan/50 PF-C)\n" \
           "exec %s exec -i -w \"$PWD\" %s %s \"$@\"\n" \
           % (program, container, tool, container, program)


def image_stands(tool, image):
    """RETURN: True, 'image' stands in the engine's store; False, else."""
    return subprocess.run([program_path(tool), "image", "inspect", image],
                          stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL).returncode == 0


def _build(tool, image, recipe, root, log):
    """
    RETURN: (int, list of str), the build's exit status and its output
            lines, stdout and stderr merged; each line also given to
            'log' where one is.
    """
    process = subprocess.Popen([program_path(tool), "build", "-t", image, "-f",
                                os.path.abspath(recipe), "."], cwd=root,
                               stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True)
    line_list = []
    for line in process.stdout:
        line = line.rstrip("\n")
        line_list.append(line)
        if log is not None: log(line)
    return process.wait(), line_list


def _shown(recipe, root):
    """
    RETURN: str, 'recipe' as the tree names it: relative to the tree's
            top, '<root>/hwut' -- 'adm/container/Containerfile' -- with
            '/' on every system (intend/59 N-11; the platforms import
            nothing beyond the engine, so not 'shown_path' itself).
    """
    return os.path.relpath(os.path.abspath(recipe),
                           os.path.join(root, "hwut")).replace(os.sep, "/")


def _engine_text(spec):
    """
    RETURN: str, the engine the spec asks for, or 'podman or docker'
            where it asks for none.
    """
    return spec.get("engine") or " or ".join(ENGINE_TUPLE)


class Container(Platform):
    """A podman or docker image as a TOOLBOX (U-60; plan/50 P-D3, PF-C):
    the steps as the module's head says."""
    KIND      = "container"
    KEY_TUPLE = KEY_TUPLE

    def __init__(self, name, spec, program_tuple=(), root=None):
        super().__init__(name, spec, program_tuple, root)
        self._image_f = False           # the last check saw the image
        self._tool    = None            # the engine the container runs on
        #  THE PROBES OF ITS TOOLS (U-43; plan/50 P-5): tool -> tuple of
        #  alternatives (the 'linux' names of its 'probe:' line), set by
        #  whoever made it; and what launch found missing in the image:
        #  tool -> tuple of str ('iverilog', 'pwsh or powershell').
        self.probe_item_db = {}
        self.lacking_db    = {}

    @classmethod
    def entry_faults(cls, name, spec):
        """
        RETURN: tuple of (str, str), one (key, text) per fault of a
                'container' entry's own keys: a key not in 'KEY_TUPLE', a
                value that is no string, 'image' missing, an 'engine' that
                is neither podman nor docker. Empty, where the entry reads.
        """

        fault_list = []
        for key, value in spec.items():
            if key in ("name", "kind"): continue
            if key not in KEY_TUPLE:
                fault_list.append((key, "platform '%s': key '%s' is not a "
                                        "'container' key -- %s"
                                        % (name, key, ", ".join(KEY_TUPLE))))
            elif key in STEP_KEY_TUPLE: continue
            elif not isinstance(value, str):
                fault_list.append((key, "platform '%s': key '%s' wants a "
                                        "string" % (name, key)))
            elif key == "role" and value not in ROLE_TUPLE:
                fault_list.append((key, "platform '%s': role '%s' is not "
                                        "known -- %s"
                                        % (name, value, ", ".join(ROLE_TUPLE))))
            elif key == "engine" and value not in ENGINE_TUPLE:
                fault_list.append((key, "platform '%s': engine '%s' is not "
                                        "known -- %s"
                                        % (name, value, ", ".join(ENGINE_TUPLE))))
        if "image" not in spec:
            fault_list.append(("kind", "platform '%s': key 'image' missing -- "
                                       "a 'container' runs in an image" % name))
        return tuple(fault_list + cls.script_faults(name, spec))

    def _check(self):
        """
        RETURN: CStepResult, passed where the engine stands on PATH and
                the image stands, or a 'recipe' file stands to build it
                from.
                failed NOT_AVAILABLE, else -- 'remedy' names what is
                missing.

        Remembers whether the image stood: 'setup' does not ask the
        engine a second time.
        """
        spec = self.spec
        self._image_f = False
        tool = engine(spec.get("engine"))
        if tool is None: return _absent("no %s on PATH" % _engine_text(spec))
        image = spec["image"]
        if image_stands(tool, image):
            self._image_f = True
            return CStepResult.passed()
        recipe = spec.get("recipe")
        if not recipe:
            return _absent("image '%s' absent and no recipe" % image)
        if not os.path.isfile(recipe):
            return _absent("image '%s' absent and recipe '%s' not found"
                           % (image, recipe.replace(os.sep, "/")))
        return CStepResult.passed()

    def is_ready(self):
        """
        RETURN: (True, ""), the engine stands on PATH and the image stands:
                a run starts with nothing to make first.
                (False, why), else -- 'why' names what is missing, or the
                recipe the next run builds the image from.

        Leaves with plan/50 PF-3 (the CHECK task).
        """
        result = self.check()
        if not result.good_f: return (False, result.remedy)
        if self._image_f:     return (True, "")
        return (False, "image '%s' not built -- the next run builds it from "
                       "'%s'" % (self.spec["image"], self.spec.get("recipe")))

    def _setup(self, write, log):
        """
        RETURN: CStepResult, passed where the image stands -- the check
                saw it, or it was built now from the recipe (ruling 17).
                failed NOT_PROVIDED, else -- 'remedy' "image build
                failed", 'log_path' the file holding the build's whole
                output: 'TMP/platform-<name>.log' below the project's
                root, written only then (spec/50 section 6).

        The build is said once on 'write' ('BUILDING: ...'); its output
        never reaches the console.
        """
        if self._image_f: return CStepResult.passed()
        spec   = self.spec
        image  = spec["image"]
        recipe = spec.get("recipe")
        if not recipe or not os.path.isfile(recipe):
            return _unprovided(self._check().remedy)
        root = root_of(os.path.dirname(os.path.abspath(recipe)))
        if root is None:
            return _unprovided("no directory holding '%s' above the recipe "
                               "'%s'" % (CONTAINERFILE, recipe))
        shown = _shown(recipe, root)
        write("BUILDING: image '%s' from %s" % (image, shown))
        status, line_list = _build(engine(spec.get("engine")), image, recipe,
                                   root, log)
        if status == 0: return CStepResult.passed()
        return CStepResult.failed(E_PlatformFailure.NOT_PROVIDED,
                                  "image build failed",
                                  self._logged(line_list))

    def _logged(self, line_list):
        """
        RETURN: str, the path, relative to the project's root, of
                'TMP/platform-<name>.log' now holding 'line_list';
                None, where it could not be written.
        """
        root = os.path.abspath(self.root or os.getcwd())
        relative = os.path.join("TMP", "platform-%s.log" % self.name)
        try:
            os.makedirs(os.path.join(root, "TMP"), exist_ok=True)
            with open(os.path.join(root, relative), "w",
                      encoding="utf-8") as fh:
                for line in line_list: fh.write(line + "\n")
        except OSError:
            return None
        return relative

    def container_name(self, instance=1):
        """RETURN: str, the name of the container of instance 'instance':
        'hwut-<platform>-<pid>-<instance>' -- one per hwut process."""
        return "hwut-%s-%i-%i" % (self.name, os.getpid(), instance)

    def stand_in_directory(self, instance=1):
        """RETURN: str, the directory holding the stand-ins of instance
        'instance', under the system's temp directory."""
        return os.path.join(tempfile.gettempdir(), self.container_name(instance))

    def env_overlay(self, instance=1):
        """
        RETURN: dict, {'PATH': the stand-ins' directory of instance
                'instance', then this process's PATH} -- what an
                application of this platform runs under.
        """
        return {"PATH": self.stand_in_directory(instance) + os.pathsep
                        + os.environ.get("PATH", "")}

    def _launch(self, instance):
        """
        RETURN: CStepResult, passed where the container of 'instance'
                runs and a stand-in for each program of its tools stands.
                failed NOT_LAUNCHABLE, else -- 'remedy' the engine's last
                word; nothing is left behind.
        """
        tool = engine(self.spec.get("engine"))
        if tool is None:
            return _unlaunched("no %s on PATH" % _engine_text(self.spec))
        root = os.path.abspath(self.root or os.getcwd())
        name = self.container_name(instance)
        argv = launch_argv(tool, self.spec["image"], name, root,
                           getattr(os, "getuid", lambda: 0)(),
                           getattr(os, "getgid", lambda: 0)())
        done = _called(argv)
        if done.returncode != 0:
            return _unlaunched("container '%s' did not start: %s"
                               % (name, _last_word(done)))
        self._tool = tool
        directory = self.stand_in_directory(instance)
        try:
            os.makedirs(directory, exist_ok=True)
            for program in self.program_tuple:
                path = os.path.join(directory, program)
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(stand_in_text(tool, name, program))
                os.chmod(path, 0o755)
        except OSError as error:
            _called([tool, "rm", "-f", name])
            shutil.rmtree(directory, ignore_errors=True)
            return _unlaunched("stand-ins not written in '%s': %s"
                               % (directory, error.strerror))
        if self.probe_f(): self.lacking_db = self.probed(tool, name)
        return CStepResult.passed()

    def probe_f(self):
        """RETURN: bool, True: a toolbox's tools are probed in its image at
        launch (U-43). A host probes its own, by its daemon."""
        return True

    def probed(self, tool, name):
        """
        RETURN: dict, tool -> tuple of str, every program of a tool's probe
                ('probe_item_db') that the container 'name' cannot call --
                none of its alternatives answers 'command -v' there --,
                alternatives said 'a or b'. Empty where all are there, and
                where the image has no shell to ask ('sh -c "exit 0"'
                fails): then nothing is known missing, and the tool is
                taken as declared (o-50).

        THE SHELL IS ASKED FIRST: a missing name is exit 1 in bash and
        127 in dash -- the same 127 an engine gives for 'sh' itself
        absent; the code alone cannot tell them apart (measured
        2026-12-10).
        """
        if not self.probe_item_db: return {}
        if _called([tool, "exec", name, "sh", "-c", "exit 0"]).returncode:
            return {}
        lacking_db = {}
        for tool_name, item_tuple in self.probe_item_db.items():
            lacking = []
            for item in item_tuple:
                test = " || ".join("command -v '%s' >/dev/null 2>&1" % p
                                   for p in item)
                done = _called([tool, "exec", name, "sh", "-c", test])
                if done.returncode != 0: lacking.append(" or ".join(item))
            if lacking: lacking_db[tool_name] = tuple(lacking)
        return lacking_db

    def functional(self, instance=1):
        """
        RETURN: CStepResult, passed where the container of 'instance'
                still stands ('<engine> container inspect' answers 0);
                failed NOT_FUNCTIONAL, else -- "container '<name>' is
                gone".
        """
        name = self.container_name(instance)
        done = _called([self._tool or engine(self.spec.get("engine"))
                        or ENGINE_TUPLE[0], "container", "inspect", name])
        if done.returncode == 0: return CStepResult.passed()
        return CStepResult.failed(E_PlatformFailure.NOT_FUNCTIONAL,
                                  "container '%s' is gone" % name)

    def _shutdown(self, instance):
        """
        RETURN: CStepResult, passed where the container of 'instance' is
                removed; failed NOT_TERMINABLE, else -- 'remedy' the
                engine's last word. The stand-ins go either way.
        """
        name = self.container_name(instance)
        shutil.rmtree(self.stand_in_directory(instance), ignore_errors=True)
        done = _called([self._tool or engine(self.spec.get("engine"))
                        or ENGINE_TUPLE[0], "rm", "-f", name])
        if done.returncode == 0: return CStepResult.passed()
        return CStepResult.failed(E_PlatformFailure.NOT_TERMINABLE,
                                  "container '%s' not removed: %s"
                                  % (name, _last_word(done)))


def _called(argv):
    """
    RETURN: subprocess.CompletedProcess, 'argv' run to its end, its
            output taken; one with status 127 and the reason as its
            stderr where it could not be run or ran out of time.
    """
    try:
        return subprocess.run([program_path(argv[0])] + list(argv[1:]),
                              stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True,
                              timeout=_LAUNCH_SEC)
    except (OSError, subprocess.TimeoutExpired) as error:
        return subprocess.CompletedProcess(argv, 127, "", str(error))


def _last_word(done):
    """RETURN: str, the last non-empty line the call said on stderr (or
    stdout); 'status <n>' where it said nothing."""
    for text in (done.stderr, done.stdout):
        line_list = [line for line in (text or "").splitlines()
                     if line.strip()]
        if line_list: return line_list[-1].strip()
    return "status %i" % done.returncode


def _unlaunched(remedy):
    """RETURN: CStepResult, a launch failed NOT_LAUNCHABLE for 'remedy'."""
    return CStepResult.failed(E_PlatformFailure.NOT_LAUNCHABLE, remedy)


def _absent(remedy):
    """RETURN: CStepResult, a check failed NOT_AVAILABLE for 'remedy'."""
    return CStepResult.failed(E_PlatformFailure.NOT_AVAILABLE, remedy)


def _unprovided(remedy):
    """RETURN: CStepResult, a setup failed NOT_PROVIDED for 'remedy'."""
    return CStepResult.failed(E_PlatformFailure.NOT_PROVIDED, remedy)
