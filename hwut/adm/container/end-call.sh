#! /bin/sh
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# end-call.sh <word> -- INSIDE A CONTAINER: every process that carries
# 'HWUT_CALL=<word>' in its environment is ended; no other.
#
# hwut ends a case that runs past its limit by ending what it started: the
# caller, 'podman exec'. podman passes no signal on, and the program in the
# container runs on (the list of errors D-145). The word of the call stands
# in the environment of everything the case started ('podman exec -e
# HWUT_CALL'); the entry of the container in 'HWUT_ROOT/toolbox.conf' calls
# this by its 'end_call', with '%{call}'.
#
# MEASURED with podman 4.9.3, 2027-01-01: 0.14 s; 0.47 s beside 200 other
# processes; a program that made a session of its own is ended too.
#
# EXIT: 0, also where nothing carries the word (it has ended by itself);
#       2, where no word is given.
[ -n "$1" ] || { echo "end-call.sh: the word of the call is missing" >&2; exit 2; }
for process in /proc/[0-9]*; do
    tr '\0' '\n' < "$process/environ" 2> /dev/null \
        | grep -qx "HWUT_CALL=$1" && kill -9 "${process#/proc/}" 2> /dev/null
done
exit 0
