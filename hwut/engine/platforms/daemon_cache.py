"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: WHERE A REMOTE HOST'S PACKED DAEMON COMES FROM (plan/50 PF-6c,
         ruled 2026-12-10). The daemon is ONE SELF-CONTAINED PROGRAM per
         system, Python inside (U-32). hwut keeps one per version and
         system in a CACHE on this machine; setup sends it to the host.

    <cache>/<version>/<system>/hwut-daemon[.exe]

    <cache>   $HWUT_DAEMON_CACHE, else ~/.cache/hwut/daemon
    <system>  '<os>-<machine>': linux-x86_64, linux-aarch64,
              windows-amd64, darwin-arm64, darwin-x86_64

THE CACHE IS FILLED two ways:
    hwut.daemon.build   builds the daemon for the system it runs on
                        (services/daemon_build.py)
    PyPI                the distribution 'hwut-daemon', one wheel per
                        system, its version hwut's:
                          pip download hwut-daemon==<version>
                                       --platform <tag> --no-deps
                        a Linux machine fetches the Windows wheel as well.
The version is part of the path: a daemon of another version is never
chosen.
______________________________________________________________________________
"""
import hashlib
import os
import platform as platform_module
import shutil
import subprocess
import sys
import tempfile
import zipfile

DISTRIBUTION = "hwut-daemon"

#  <system> -> the wheel's platform tag.
TAG_DB = {
    "linux-x86_64":  "manylinux_2_17_x86_64",
    "linux-aarch64": "manylinux_2_17_aarch64",
    "windows-amd64": "win_amd64",
    "darwin-arm64":  "macosx_11_0_arm64",
    "darwin-x86_64": "macosx_10_15_x86_64",
}

#  'uname -m' and Windows' PROCESSOR_ARCHITECTURE as they are spelt, in
#  the spelling of 'TAG_DB'.
_MACHINE_DB = {"amd64": "x86_64", "x64": "x86_64", "arm64": "aarch64"}


def system_of(os_name, machine):
    """
    RETURN: str, the '<os>-<machine>' of 'TAG_DB' for an operating system
            ('Linux', 'Windows_NT', 'Darwin', as 'uname -s' or Windows say
            it) and a machine ('x86_64', 'AMD64', 'arm64'); the spelling
            put together where it is not in 'TAG_DB'.
    """
    os_name = os_name.strip().lower()
    os_name = "windows" if os_name.startswith("windows") else os_name
    machine = machine.strip().lower()
    if os_name == "windows":
        machine = {"x86_64": "amd64"}.get(machine, machine)
        return "windows-%s" % ("amd64" if machine in ("amd64", "x64")
                               else machine)
    if os_name == "darwin":
        return "darwin-%s" % ("arm64" if machine in ("arm64", "aarch64")
                              else _MACHINE_DB.get(machine, machine))
    return "%s-%s" % (os_name, _MACHINE_DB.get(machine, machine))


def this_system():
    """RETURN: str, the '<os>-<machine>' of this machine."""
    return system_of(platform_module.system(), platform_module.machine())


def program_name(system):
    """RETURN: str, the daemon's file name on 'system'."""
    return "hwut-daemon.exe" if system.startswith("windows") \
           else "hwut-daemon"


def cache_root():
    """RETURN: str, the cache's directory: $HWUT_DAEMON_CACHE, else
    ~/.cache/hwut/daemon."""
    return os.environ.get("HWUT_DAEMON_CACHE") \
           or os.path.join(os.path.expanduser("~"), ".cache", "hwut",
                           "daemon")


def cached_path(version, system):
    """RETURN: str, where the daemon of 'version' for 'system' stands in
    the cache -- whether it stands there or not."""
    return os.path.join(cache_root(), version, system, program_name(system))


def sha256_of(path):
    """RETURN: str, the sha256 of the file 'path', hex."""
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def daemon_of(version, system, fetch_f=True):
    """
    RETURN: (str, None), the path of the daemon of 'version' for 'system'
            in the cache -- fetched from PyPI into it where it was not
            there and 'fetch_f'.
            (None, str), else: what failed and how to fill the cache.
    """
    path = cached_path(version, system)
    if os.path.isfile(path): return path, None
    remedy = ("'hwut.daemon.build' on a %s machine fills %s, or a copy of "
              "it from one" % (system, os.path.dirname(path)))
    if system not in TAG_DB:
        return None, "no wheel of '%s' is made for the system '%s'; %s" \
                     % (DISTRIBUTION, system, remedy)
    if not fetch_f:
        return None, "no daemon of %s for %s in the cache; %s" \
                     % (version, system, remedy)
    fault = fetched(version, system)
    if fault is None: return path, None
    return None, "%s; %s" % (fault, remedy)


def fetched(version, system):
    """
    RETURN: None, where the wheel of 'hwut-daemon' 'version' for 'system'
            was downloaded and its daemon now stands in the cache.
            str, else: what failed.
    """
    work = tempfile.mkdtemp(prefix="hwut_daemon_fetch_")
    try:
        done = subprocess.run([sys.executable, "-m", "pip", "download",
                               "--quiet", "--no-deps",
                               "--only-binary=:all:",
                               "--platform", TAG_DB[system],
                               "--dest", work,
                               "%s==%s" % (DISTRIBUTION, version)],
                              stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True,
                              errors="replace")
        wheel_list = [name for name in os.listdir(work)
                      if name.endswith(".whl")]
        if done.returncode != 0 or not wheel_list:
            last = next((line for line in reversed(done.stdout.splitlines())
                         if line.strip()), "no output")
            return "'pip download %s==%s --platform %s' failed: %s" \
                   % (DISTRIBUTION, version, TAG_DB[system], last.strip())
        return unpacked(os.path.join(work, wheel_list[0]), version, system)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def unpacked(wheel, version, system):
    """
    RETURN: None, where the daemon inside 'wheel' now stands in the cache
            as 'cached_path(version, system)', executable.
            str, else: what the wheel lacks.
    """
    member = "hwut_daemon/%s" % program_name(system)
    with zipfile.ZipFile(wheel) as archive:
        if member not in archive.namelist():
            return "'%s' holds no '%s'" % (os.path.basename(wheel), member)
        path = cached_path(version, system)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with archive.open(member) as source, open(path + ".part", "wb") as fh:
            shutil.copyfileobj(source, fh)
    os.chmod(path + ".part", 0o755)
    os.replace(path + ".part", path)
    return None
