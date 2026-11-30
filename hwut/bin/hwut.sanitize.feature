#! /bin/sh
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
# The launcher of 'hwut.sanitize.feature': 'services/lib/sanitize/propose.py'
# run as a module, from wherever 'hwut.sanitize.feature' is called, by
# PATH or by path.
HERE=$(dirname "$(readlink -f "$0")")
command -v python3 > /dev/null 2>&1 \
    || exec "$HERE/../services/_no_python.sh" "$(basename "$0")"
PYTHONPATH="$HERE/../..${PYTHONPATH:+:$PYTHONPATH}" \
    exec python3 -m hwut.services._launch hwut.services.lib.sanitize.feature "$@"
