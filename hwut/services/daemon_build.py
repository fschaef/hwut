"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'hwut.daemon.build' -- make a remote host's packed daemon for the
         system this machine is (plan/50 PF-6c, ruled 2026-12-10).

    hwut.daemon.build                  into the cache:
                                       <cache>/<version>/<system>/hwut-daemon
    hwut.daemon.build --wheel <dir>    besides, the wheel of 'hwut-daemon'
                                       for this system into <dir> -- the
                                       release's step, once per system
    hwut.daemon.build --help           this text

THE DAEMON is one self-contained program, Python inside (U-32): a remote
host needs nothing installed. It is made by PyInstaller ('pip install
pyinstaller' where it is missing) from this installation, its version
this hwut's. No system can make another's: a Windows daemon is built on
Windows.

THE CACHE ($HWUT_DAEMON_CACHE, else ~/.cache/hwut/daemon) is where setup
of an ssh host looks first; what it lacks, setup fetches from PyPI
('hwut-daemon', one wheel per system). A machine without network is
given the cache: built here, or copied from a machine that built it.
______________________________________________________________________________
"""
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

import hwut.adm.version                     as version
from ..engine.platforms                     import daemon_cache
from ._exit                                 import E_ExitCode

NAME  = "hwut.daemon.build"
USAGE = "usage: %s [--wheel <dir>] | --help" % NAME
HELP  = __doc__.split("\n", 2)[2].rsplit("_" * 10, 1)[0].rstrip() \
        + "\n\n" + USAGE

#  THE PROGRAM'S ENTRY: the daemon's 'main', '--sha256' answered before
#  it -- setup asks a host's copy for its own hash (U-32).
ENTRY = """import sys
from hwut.services.lib.run import daemon
sys.exit(daemon.main())
"""

#  WHAT THE DAEMON DOES NOT NEED: left out, the program is the smaller.
EXCLUDE_TUPLE = ("tkinter", "PIL", "matplotlib", "numpy", "IPython",
                 "pytest")


def package_directory():
    """RETURN: str, the directory of the 'hwut' package this face runs
    from."""
    return os.path.dirname(os.path.dirname(os.path.realpath(__file__)))


def built(work):
    """
    RETURN: (str, None), the path of the daemon PyInstaller made in 'work'.
            (None, str), else: why not -- PyInstaller missing, or its last
            line.
    """
    try:
        import PyInstaller                                     # noqa: F401
    except ImportError:
        return None, ("PyInstaller is not installed; 'pip install "
                      "pyinstaller' and run '%s' again" % NAME)
    package = package_directory()
    entry   = os.path.join(work, "hwut_daemon_entry.py")
    with open(entry, "w", newline="\n") as fh: fh.write(ENTRY)
    name    = os.path.splitext(daemon_cache.program_name(
                  daemon_cache.this_system()))[0]
    #  THE IDENTITY READS engine/compare's SOURCES (identity.py): they
    #  travel as data, at the place the frozen module looks for them.
    compare = os.path.join(package, "engine", "compare")
    argv    = [sys.executable, "-m", "PyInstaller", "--onefile",
               "--log-level", "ERROR", "--noconfirm",
               "--distpath", os.path.join(work, "dist"),
               "--workpath", os.path.join(work, "build"),
               "--specpath", work, "--name", name,
               "--collect-submodules", "hwut.engine",
               "--collect-submodules", "hwut.services",
               "--hidden-import", "hwut.adm.version",
               #  its version is part of what hwut is ('installation.py')
               "--copy-metadata", "hwucon",
               "--add-data", "%s%shwut/engine/compare"
                             % (compare, os.pathsep)] \
              + [word for module in EXCLUDE_TUPLE
                 for word in ("--exclude-module", module)] \
              + [entry]
    environment = dict(os.environ,
                       PYTHONPATH=os.path.dirname(package)
                                  + os.pathsep
                                  + os.environ.get("PYTHONPATH", ""))
    done = subprocess.run(argv, cwd=work, env=environment,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True, errors="replace")
    path = os.path.join(work, "dist", daemon_cache.program_name(
               daemon_cache.this_system()))
    if done.returncode != 0 or not os.path.isfile(path):
        last = next((line for line in reversed(done.stdout.splitlines())
                     if line.strip()), "no output")
        return None, "PyInstaller failed: %s" % last.strip()
    return path, None


def wheel_of(program, out_directory, system):
    """
    RETURN: str, the path of the wheel 'hwut_daemon-<version>-py3-none-
            <tag>.whl' written into 'out_directory': 'program' as
            'hwut_daemon/hwut-daemon[.exe]', its metadata, its RECORD.
    """
    import base64
    import hashlib
    tag   = daemon_cache.TAG_DB.get(system, system.replace("-", "_"))
    stem  = "hwut_daemon-%s" % version.string
    path  = os.path.join(out_directory, "%s-py3-none-%s.whl" % (stem, tag))
    info  = "%s.dist-info" % stem
    member_list = [
        ("hwut_daemon/__init__.py", b'"""The packed daemon of hwut %s '
                                    b'for %s (plan/50 PF-6c)."""\n'
                                    % (version.string.encode(),
                                       system.encode())),
        ("%s/METADATA" % info,
         ("Metadata-Version: 2.1\nName: hwut-daemon\nVersion: %s\n"
          "Summary: the packed daemon a remote host of hwut runs (%s)\n"
          "License: MIT\n" % (version.string, system)).encode()),
        ("%s/WHEEL" % info,
         ("Wheel-Version: 1.0\nGenerator: hwut.daemon.build\n"
          "Root-Is-Purelib: false\nTag: py3-none-%s\n" % tag).encode()),
    ]
    with open(program, "rb") as fh:
        member_list.append(("hwut_daemon/%s"
                            % daemon_cache.program_name(system), fh.read()))
    os.makedirs(out_directory, exist_ok=True)
    record = []
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in member_list:
            info_z = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info_z.external_attr = (0o755 if name.endswith(
                daemon_cache.program_name(system)) else 0o644) << 16
            archive.writestr(info_z, data, zipfile.ZIP_DEFLATED)
            digest = base64.urlsafe_b64encode(
                         hashlib.sha256(data).digest()).rstrip(b"=")
            record.append("%s,sha256=%s,%i" % (name, digest.decode(),
                                               len(data)))
        record.append("%s/RECORD,," % info)
        archive.writestr("%s/RECORD" % info, "\n".join(record) + "\n")
    return path


def main(argv=None, write=None):
    """
    RETURN: E_ExitCode (E-1): OK with the daemon in the cache (and the
            wheel written where '--wheel' asks)
            FAULT, where it could not be built -- why, and the remedy
            REFUSED, where a word stands that the face does not take
    """
    if write is None: write = print
    if argv is None:  argv = sys.argv[1:]
    if "--help" in argv or "-h" in argv:
        from ._core import man_page
        write(man_page(NAME, HELP))
        return E_ExitCode.OK
    wheel_dir = None
    if argv[:1] == ["--wheel"] and len(argv) == 2:
        wheel_dir = os.path.abspath(argv[1])
    elif argv:
        write("REFUSED: '%s' does not take: %s" % (NAME, " ".join(argv)))
        write(USAGE)
        return E_ExitCode.REFUSED
    system = daemon_cache.this_system()
    work   = tempfile.mkdtemp(prefix="hwut_daemon_build_")
    try:
        write("BUILDING: the daemon of hwut %s for %s ..."
              % (version.string, system))
        program, fault = built(work)
        if program is None:
            write("FAULT: %s" % fault)
            return E_ExitCode.FAULT
        target = daemon_cache.cached_path(version.string, system)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copyfile(program, target + ".part")
        os.chmod(target + ".part", 0o755)
        os.replace(target + ".part", target)
        write("BUILT: %s (%i MB, sha256 %s)"
              % (target, os.path.getsize(target) >> 20,
                 daemon_cache.sha256_of(target)[:16]))
        if wheel_dir is not None:
            write("WHEEL: %s" % wheel_of(target, wheel_dir, system))
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return E_ExitCode.OK


if __name__ == "__main__":
    #  A TERMINAL SIGNAL IS AN ENDING, NOT A CRASH (E-55).
    from ._exit import guarded
    sys.exit(guarded(NAME, main, sys.argv[1:]))
