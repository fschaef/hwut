#! /bin/sh
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
# The launcher of 'hwut.sanitize.move': 'services/lib/sanitize/propose.py'
# run as a module, from wherever 'hwut.sanitize.move' is called, by
# PATH or by path.
HERE=$(dirname "$(readlink -f "$0")")
#  Git's 'readlink' on Windows answers 'D:/a/...': its ':' would split
#  PYTHONPATH -- the POSIX form, which the system's Python is handed as
#  its own (intend/59 N-28).
case "$HERE" in ?:*) HERE=$(cygpath -u "$HERE") ;; esac
command -v python3 > /dev/null 2>&1 \
    || exec "$HERE/../services/_no_python.sh" "$(basename "$0")"
PYTHONPATH="$HERE/../..${PYTHONPATH:+:$PYTHONPATH}" \
    exec python3 -m hwut.services._launch hwut.services.lib.sanitize.move "$@"
