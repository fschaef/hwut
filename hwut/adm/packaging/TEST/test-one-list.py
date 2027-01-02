#! /usr/bin/env python3
#
# @hwut {
#     title:      "The packages are read off the tree: one version, one list, one set of faces"
#     requirements:   ["delivery.one_version"]
#     choices {
#         version      { requirements: ["delivery.one_version"] }
#         faces        { requirements: ["delivery.one_version"] }
#         requirements { requirements: ["delivery.one_requirement_list"] }
#         help-missing { requirements: ["delivery.help_names_missing"] }
#         notice-width { requirements: ["delivery.help_names_missing"] }
#         deb          { tools: ["dpkg"], requirements: ["delivery.one_version", "delivery.one_requirement_list"] }
#         digest       { requirements: ["delivery.one_digest"] }
#     }
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

WHAT EVERY FORM IS CUT FROM (adm/WORK/spec/24): the stage that
'adm/packaging/build.py stage' writes, judged against the tree it was
read off. Nothing is installed and nothing is fetched: this page runs in
the census.

    version       the stage's 'pyproject.toml' states the version of
                  'adm/version.py'
    faces         its entry points are the shims of 'bin/' but
                  'hwut.dev.*'; the stage holds no TEST directory but the
                  demonstration's, no WORK, no completion table. ON
                  WINDOWS pip cuts an extension that begins with '.py'
                  from an entry point's name and adds '.exe': 'hwut.pype'
                  would be written as 'hwut.exe' (MEASURED 2026-12-31 on
                  'windows-latest': no 'hwut.pype.exe'). A second entry
                  point 'hwut.pype.py', no face, gives it its file
                  (intend/59, ruled 2026-12-31); the launcher reads it
                  back, and no other name ending in '.py'
    requirements  the wheel's dependencies and the Debian 'Depends' are
                  the census rows of 'adm/requirement-list.txt', read here
                  by a reader of this page's own
    digest        THE WHEEL AND THE TREE IT WAS BUILT FROM ARE ONE hwut (the
                  list of errors, D-120; ruled 2026-12-30, 21:03: "the
                  digest covers engine/, services/, auxiliary/ and the
                  parser of hwucon/. Not support/"): 'source_digest' of
                  the stage and of the tree, each asked in a process of
                  its own -- the same; and a launcher of 'bin/' or a file
                  of 'adm/' or 'support/' changed in a copy of the stage
                  changes nothing, a file of 'engine/' does, and so does
                  another version of the package 'hwucon' (2026-12-31).
                  MEASURED before (main 62441451): tree 545 files, stage
                  436 files, two digests -- a desk on the tree and a
                  runner on the wheel could never be one hwut to the
                  gate.
    help-missing  'hwut.help' in an interpreter that has none of them:
                  each named with how to install it, status 1; then the
                  '<hwut-system>' block of the urgency report (services
                  E-224), its machine facts masked
    notice-width  the notice of EVERY user requirement, as though each
                  were absent, at 72 columns: one paragraph each, no line
                  wider, the note ending in one '.' (the book's D-10: the
                  'vterm' note ran on into the list's next line, was cut
                  there, and ended in "':.", 95 columns). libvterm is
                  optional since 2026-12-19 (N-13): no user requirement.
    deb           'build.py deb': its control file states the version,
                  'Architecture: all' and the 'Depends' of the list, and
                  'Recommends: libvterm0' (optional, intend/59 N-13); its
                  '/usr/bin' the same faces as the wheel; every face's bash
                  completion linked; postinst and prerm stand
______________________________________________________________________________
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

from   config import HwutRunner                                  # noqa F401,E402
from hwut.auxiliary.remove_tree import remove_tree  # noqa E402

HWUT  = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(
                         __file__)), "..", "..", ".."))
BUILD = os.path.join(HWUT, "adm", "packaging", "build.py")
LIST  = os.path.join(HWUT, "adm", "requirement-list.txt")


def banner(label):
    """RETURN: None. Section heading."""
    print()
    print("--- %s ---" % label)


def staged():
    """RETURN: str, a fresh stage written by 'build.py stage' in the run's
    temp directory."""
    target = os.path.join(tempfile.mkdtemp(), "stage")
    subprocess.run([sys.executable, BUILD, "stage", target], check=True,
                   stdout=subprocess.DEVNULL)
    return target


def pyproject(stage):
    """RETURN: str, the text of the stage's 'pyproject.toml'."""
    with open(os.path.join(stage, "pyproject.toml")) as fh: return fh.read()


def shim_face_set():
    """RETURN: set[str], the faces of 'bin/' -- every 'hwut' and 'hwut.*'
               shim but those of an OLD NAME, which refuse naming the new
               one and run no Python (intend/64 T-2: no installation
               carries them) -- read here without the builder's reader."""
    def renamed_f(name):
        with open(os.path.join(HWUT, "bin", name), encoding="utf-8") as fh:
            return "_renamed_face.sh" in fh.read()
    return set(n for n in os.listdir(os.path.join(HWUT, "bin"))
               if (n == "hwut" or n.startswith("hwut."))
               and not renamed_f(n))


def census_python_rows():
    """RETURN: list[(str, str)], (pip spec, Debian spec) of every census
               'python' row of the list, read here without the tree's
               reader."""
    result = []
    with open(LIST) as fh:
        for line in fh:
            m = re.match(r"^python\s+(\S+)\s+census\s+(\S+)", line)
            if m is None: continue
            #  WHAT ONLY pip HAS is a package of our own, in the version the
            #  row pins, as Debian orders it: '0.1.0~a3'.
            pip_word, debian_word = m.groups()
            if debian_word.startswith("pip:"):
                debian_word = "python3-%s=%s" % (
                    debian_word[len("pip:"):],
                    pip_word.split("==")[1].replace("a", "~a"))
            result.append((pip_word, debian_word))
    return result


def digest_of(package_parent):
    """RETURN: str, what 'source_digest' of the 'hwut' package below
    'package_parent' answers, asked in an interpreter of its own:
    '<n> files, <digest>'."""
    done = subprocess.run(
        [sys.executable, "-c",
         "from hwut.auxiliary.installation import source_digest;"
         "print('%i files, %s' % source_digest())"],
        cwd=package_parent, capture_output=True, text=True,
        env=dict(os.environ, PYTHONPATH=package_parent))
    return (done.stdout.strip() or done.stderr.strip().splitlines()[-1])


def test_digest():
    stage = staged()
    try:
        tree_text, stage_text = digest_of(os.path.dirname(HWUT)), \
                                digest_of(stage)
        banner("the wheel's stage and the tree it was read off")
        print("    the same digest:    %s" % (tree_text == stage_text))
        if tree_text != stage_text:
            print("    tree   %s\n    stage  %s" % (tree_text, stage_text))
        banner("what changes it, in the stage")
        package = os.path.join(stage, "hwut")
        for name in ("adm/version.py", "services/_launch_db.py",
                     "engine/bookkeeper/api.py", "auxiliary/installation.py",
                     "services/run.py"):
            path = os.path.join(package, *name.split("/"))
            with open(path) as fh: text = fh.read()
            with open(path, "a") as fh: fh.write("\n# touched\n")
            print("    %-28s %s" % (name, "another hwut"
                                    if digest_of(stage) != stage_text
                                    else "the same hwut"))
            with open(path, "w") as fh: fh.write(text)
        #  'hwucon' BY ITS VERSION: a package of another number, found first.
        other = os.path.join(stage, "hwucon-0.0.0.dist-info")
        os.makedirs(other)
        with open(os.path.join(other, "METADATA"), "w") as fh:
            fh.write("Metadata-Version: 2.1\nName: hwucon\nVersion: 0.0.0\n")
        print("    %-28s %s" % ("another version of hwucon", "another hwut"
                                if digest_of(stage) != stage_text
                                else "the same hwut"))
    finally:
        remove_tree(os.path.dirname(stage))


def test_version():
    stage = staged()
    try:
        with open(os.path.join(HWUT, "adm", "version.py")) as fh:
            stated = re.search(r'"([^"]+)"', fh.read()).group(1)
        built = re.search(r'^version\s*=\s*"([^"]+)"', pyproject(stage),
                          re.M).group(1)
        banner("the version")
        print("    adm/version.py      %s" % stated)
        print("    pyproject.toml      %s" % built)
        print("    the same:           %s" % (stated == built))
    finally:
        remove_tree(os.path.dirname(stage))


def windows_file(entry_point):
    """RETURN: str, the file that pip writes on Windows for the entry point
    'entry_point', by the rule of its distlib ('scripts.py',
    '_write_script'): an extension that begins with '.py' is cut, '.exe'
    is added."""
    stem, extension = os.path.splitext(entry_point)
    return (stem if extension.startswith(".py") else entry_point) + ".exe"


def test_faces():
    stage = staged()
    try:
        text = pyproject(stage)
        script_set = set(re.findall(r'^"(hwut[^"]*)" = "hwut\.services\._launch:main"',
                                    text, re.M))
        shim_set = shim_face_set()
        dev_set  = set(f for f in shim_set if f.startswith("hwut.dev."))
        #  THE SECOND NAMES are no faces: '<face>.py', by which Windows
        #  gets '<face>.exe' where pip cuts the face's own name.
        second_set  = set(s for s in script_set
                          if s not in shim_set and s[:-3] in shim_set)
        script_set -= second_set
        banner("the faces")
        print("    the same as bin/ but hwut.dev.*:  %s"
              % (script_set == shim_set - dev_set))
        print("    left out:  %s" % " ".join(sorted(dev_set)))
        print("    launched by one entry point:  %s"
              % ("hwut" in script_set and "hwut.run" in script_set))
        banner("on Windows, where pip cuts an extension '.py...' and adds '.exe'")
        print("    a second entry point, no face:  %s"
              % " ".join(sorted(second_set)))
        exe_set = set(windows_file(s) for s in script_set | second_set)
        print("    every face has its '<face>.exe':  %s; lacking: %s"
              % (exe_set == set(f + ".exe" for f in script_set),
                 " ".join(sorted(set(f + ".exe" for f in script_set)
                                 - exe_set)) or "none"))
        from hwut.services._launch import face_of_entry
        for name in ("hwut.pype", "hwut.pype.py", "hwut.run.py", "hwut.py"):
            print("    started as '%s':  %s" % (name, face_of_entry(name)))
        banner("what the stage holds")
        package = os.path.join(stage, "hwut")
        test_list, work_n, table_n = [], 0, 0
        for directory, sub_list, name_list in os.walk(package):
            relative = os.path.relpath(directory, package)
            if os.path.basename(directory) == "TEST": test_list.append(relative)
            if os.path.basename(directory) == "WORK": work_n += 1
            table_n += name_list.count("_complete_db.py")
        print("    TEST directories:  %s" % " ".join(sorted(test_list)))
        print("    WORK directories:  %i" % work_n)
        print("    completion table:  %i" % table_n)
        for relative in ("adm/version.py", "adm/requirement-list.txt",
                         "bin/.hwut.conf", "services/_launch_db.py",
                         "services/shell/hwut.bash", "doc/HOWTO-COMPLETION.txt"):
            print("    %-26s %s" % (relative, os.path.isfile(
                                         os.path.join(package, relative))))
        print("    hwucon/, a package of its own:  %s" % (
              "in it" if os.path.exists(os.path.join(package, "hwucon")) else "not in it"))
        print("    bin/ holds a shim:  %s" % any(
            n.startswith("hwut") for n in os.listdir(os.path.join(package, "bin"))))
    finally:
        remove_tree(os.path.dirname(stage))


def test_requirements():
    stage = staged()
    try:
        text = pyproject(stage)
        block = re.search(r"^dependencies\s*=\s*\[(.*?)\]", text,
                          re.M | re.S).group(1)
        dependency_list = re.findall(r'"([^"]+)"', block)
        row_list = census_python_rows()
        banner("the wheel's dependencies are the list's census modules")
        for d in dependency_list: print("    " + d)
        print("    the same:  %s" % (dependency_list == [p for p, _ in row_list]))
        print("    requires-python:  %s"
              % re.search(r'^requires-python\s*=\s*"([^"]+)"', text, re.M).group(1))
        banner("the Debian 'Depends', in Debian's numbering")
        sys.path.insert(0, os.path.dirname(HWUT))
        from hwut.services.lib import requirements
        depends = requirements.debian_depends()
        for each in depends.split(", "): print("    " + each)
        stated = [re.sub(r"(>?=)(.*)", r" (\1 \2)", d) for _, d in row_list]
        print("    every census module there:  %s"
              % all(s in depends.split(", ") for s in stated))
    finally:
        remove_tree(os.path.dirname(stage))


def masked(text):
    """
    RETURN: str, 'text' with every value of its '<hwut-system>' block --
            machine facts (E-224) -- written '...'; 'face' and 'problem'
            stand, and of 'missing' the 'python' rows, which a bare
            interpreter lacks on every machine.
    """
    import re
    result, inside, key = [], False, None
    for line in text.splitlines(keepends=True):
        if line.startswith("<hwut-system>"):    inside = True
        elif line.startswith("</hwut-system>"): inside = False
        elif inside:
            if not line.startswith(" "):
                key = line.split(":", 1)[0]
            row_f = re.search(r"python [A-Za-z_]+ \(", line) is not None
            if key in ("face", "problem") or (key == "missing" and row_f):
                pass
            elif line.startswith(" "):
                continue
            else:
                line = "%s: ...\n" % key
        result.append(line)
    return "".join(result)


def test_help_missing():
    root = tempfile.mkdtemp()
    try:
        venv = os.path.join(root, "bare")
        subprocess.run([sys.executable, "-m", "venv", "--without-pip", venv],
                       check=True)
        python = os.path.join(venv, "bin", "python3")
        env = dict(os.environ, PYTHONPATH=os.path.dirname(HWUT),
                   COLUMNS="78")         # the notice wraps to it
        done = subprocess.run([python, "-m", "hwut.services.help"], cwd=root,
                              env=env, capture_output=True, text=True)
        banner("an interpreter without the modules: 'hwut.help'")
        print(masked(done.stdout), end="")
        print("    status %i, stderr %r" % (done.returncode, done.stderr))
    finally:
        remove_tree(root)


def test_notice_width():
    sys.path.insert(0, os.path.dirname(HWUT))
    from hwut.services.lib import requirements
    row_list = requirements.user_rows()
    text = requirements.missing_text([(row, "absent") for row in row_list
                                      if row.kind != "program"], width=72)
    banner("every user requirement absent, 72 columns")
    print(text, end="")
    line_list = text.splitlines()
    print("    widest line: %s" % ("<= 72" if max(map(len, line_list)) <= 72
                                    else max(map(len, line_list))))
    print("    a note ending in \"':.\": %s"
          % any(line.endswith("':.") for line in line_list))


def test_deb():
    if shutil.which("dpkg-deb") is None:
        print("    MISSING PRECONDITION: 'dpkg-deb' is not on PATH")
        return
    root = tempfile.mkdtemp()
    try:
        subprocess.run([sys.executable, BUILD, "deb", root], check=True,
                       stdout=subprocess.DEVNULL)
        deb = [n for n in os.listdir(root) if n.endswith(".deb")][0]
        path = os.path.join(root, deb)
        control = subprocess.run(["dpkg-deb", "-f", path], check=True,
                                 capture_output=True, text=True).stdout
        field_db = dict(re.findall(r"^([A-Za-z-]+): (.*)$", control, re.M))
        member_list = subprocess.run(["dpkg-deb", "-c", path], check=True,
                                     capture_output=True, text=True).stdout
        member_list = [line.split()[5] for line in member_list.splitlines()]
        with open(os.path.join(HWUT, "adm", "version.py")) as fh:
            stated = re.search(r'"([^"]+)"', fh.read()).group(1)
        face_set = set(m[len("./usr/bin/"):] for m in member_list
                       if m.startswith("./usr/bin/hwut"))
        link_set = set(m.rsplit("/", 1)[1] for m in member_list
                       if m.startswith("./usr/share/bash-completion/completions/")
                       and not m.endswith("/"))
        shim_set = shim_face_set()
        dev_set  = set(f for f in shim_set if f.startswith("hwut.dev."))
        with open(LIST) as fh:
            python_least = re.search(r"^program\s+python3\s+census\s+python3>=(\S+)",
                                     fh.read(), re.M).group(1)
        stated_depends = ["python3 (>= %s)" % python_least] + \
                         [re.sub(r"(>?=)(.*)", r" (\1 \2)", d)
                          for _, d in census_python_rows()]
        info = subprocess.run(["dpkg-deb", "-I", path], check=True,
                              capture_output=True, text=True).stdout
        banner("the control file")
        print("    file:          %s" % deb.replace(field_db["Version"], "<version>"))
        print("    Version:       the same as adm/version.py, but for '~': %s"
              % (field_db["Version"].replace("~", "") == stated))
        #  '2.0.0a5' stands AFTER '2.0.0' for Debian, '2.0.0~a5' before it.
        final = re.match(r"[\d.]*\d", stated).group()
        print("    a pre-release stands before its final version: %s"
              % (final == stated or subprocess.run(
                     ["dpkg", "--compare-versions", field_db["Version"], "lt",
                      final]).returncode == 0))
        print("    Architecture:  %s" % field_db.get("Architecture"))
        print("    Depends:       the list's census rows: %s"
              % (field_db.get("Depends", "").split(", ") == stated_depends))
        #  WHAT IS OPTIONAL IS RECOMMENDED, never depended on (intend/59
        #  N-13, 2026-12-19): libvterm.
        print("    Recommends:    %s" % field_db.get("Recommends"))
        banner("what it lands")
        print("    /usr/bin:      the faces of bin/ but hwut.dev.*: %s"
              % (face_set == shim_set - dev_set))
        print("    completions:   one link per face: %s" % (link_set == face_set))
        print("    package:       %s" % any(m.startswith(
              "./usr/lib/python3/dist-packages/hwut/services/_launch.py")
              for m in member_list))
        print("    TEST directories: %s" % " ".join(sorted(
              m[len("./usr/lib/python3/dist-packages/hwut/"):].rstrip("/")
              for m in member_list if m.endswith("/TEST/"))))
        print("    postinst, prerm: %s" % ("postinst" in info and "prerm" in info))
    finally:
        remove_tree(root)


if __name__ == "__main__":
    HwutRunner(
        argv       = sys.argv,
        title      = "The packages are read off the tree: one version, one list, one set of faces",
        choice_map = {
            "version":      test_version,
            "faces":        test_faces,
            "requirements": test_requirements,
            "help-missing": test_help_missing,
            "notice-width": test_notice_width,
            "deb":          test_deb,
            "digest":       test_digest,
        }).run()
