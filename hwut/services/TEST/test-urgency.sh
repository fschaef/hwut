#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:      "The urgency reaction: a face that cannot run says what this machine is."
#     choices {
#         module-absent  { requirements: ["services.face.urgency_module_absent"] }
#         no-python      { requirements: ["services.face.urgency_no_python"] }
#         too-old        { requirements: ["services.face.urgency_python_too_old"] }
#         crash          { requirements: ["services.face.urgency_crash"] }
#         endings        { requirements: ["services.face.launch_transparent"] }
#         early-term     { requirements: ["services.face.launch_transparent"] }
#     }
# }
#
# ---------------------------------------------------------------------------
#
# THE URGENCY REACTION (services E-224, ruled 2026-11-12: "A plus
# signals"). MEASURED BEFORE: a face without 'bidict' ended in a
# traceback through 'engine/compare/contract/analogy_db.py'; a machine
# without 'python3' in '/bin/sh: python3: not found', status 127; a crash
# in 'Segmentation fault' and nothing else.
#
# module-absent  a bare interpreter ('venv --without-pip') first on PATH:
#                'hwut.run' reports, status 1.
# no-python      PATH holds only what the shim and '_no_python.sh' call:
#                links to the real programs, no python among them (a link
#                to a venv's python would run the bare one, E-197): status
#                127.
# too-old        the age check, on the versions either side of the
#                requirement list's 'python3' minimum.
# crash          a 'bidict' on PYTHONPATH whose import segfaults: the
#                Python stack, the report, and the launcher DIES BY SEGV
#                (a parent reads it as such, not as status 139).
# endings        what the watcher must not change: 0, 2, 3 as the faces
#                say them; SIGTERM sent to the launcher ALONE ends the
#                face once ('ended forcefully', 143).
# early-term     E-242 (2026-12-07): SIGTERM while the face still IMPORTS
#                -- a 'bidict' on PYTHONPATH that sleeps -- ends it with
#                the same one line and 143.
#                MEASURED before (07afff0): no line; the face died by the
#                signal's default before its guard stood, and 'endings'
#                read that on a loaded machine, three census passes of
#                four.
#
# THE BLOCK'S VALUES ARE MACHINE FACTS (determinism law): 'masked' keeps
# each key and replaces its value by '...'; 'face' and 'problem' stand;
# 'missing' shows the 'python' rows of a bare interpreter, which lacks
# them all on every machine; the place in 'failed' is code, masked too.
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
BIN=$(cd "$HERE/../../bin" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)

WORK=$(mktemp -d "${TMPDIR:-/tmp}/tmp.XXXXXXXXXX")
trap 'rm -rf "$WORK"' EXIT
cd "$WORK"
mkdir -p HWUT_ROOT
printf 'hwut {\n}\n' | python3 -m hwut.support.test_writing.python.fixture_root HWUT_ROOT/setup.conf

masked() {
    awk '
        /^<hwut-system>$/  { inside = 1; print; next }
        /^<\/hwut-system>$/ { inside = 0; print; next }
        !inside            { print; next }
        /^(face|problem):/ { print; next }
        /^failed:/         { key = 0; sub(/ \([^()]*\)$/, " (...)"); print; next }
        /^missing:/        { key = 1; show($0); next }
        /^ /               { if (key) show($0); next }
        { key = 0; sub(/:.*/, ": ..."); print }
        function show(line) {
            if (line ~ /python [A-Za-z_]+ \(/) { print line }
            else if (line ~ /^missing:/) { sub(/:.*/, ": ...", line); print line }
        }'
}

if [ "$1" == "module-absent" ]; then
    python3 -m venv --without-pip "$WORK/bare"
    PATH="$WORK/bare/bin:$PATH" "$BIN/hwut.run" --plain > out.txt 2> err.txt
    echo "status $?, stdout $(wc -c < out.txt) bytes"
    masked < err.txt
fi

if [ "$1" == "no-python" ]; then
    mkdir tools
    for tool in dirname readlink basename sed uname; do
        ln -s "$(command -v $tool)" tools/$tool
    done
    PATH="$WORK/tools" /bin/sh "$BIN/hwut.run" --plain > out.txt 2> err.txt
    echo "status $?, stdout $(wc -c < out.txt) bytes"
    masked < err.txt
fi

if [ "$1" == "too-old" ]; then
    PYTHONPATH="$ROOT" python3 - <<'EOF'
from hwut.services._launch import too_old_problem, least_python
least = least_python()
print("least  %s" % least)
for version in ((3, 8, 10), (3, 9, 18), (3, 10, 0), (3, 11, 0), (3, 13, 1)):
    print("%-10s %s" % (".".join(map(str, version)),
                        too_old_problem(version, least)))
EOF
fi

if [ "$1" == "crash" ]; then
    mkdir -p fake/bidict
    printf 'import ctypes\nctypes.string_at(0)\n' > fake/bidict/__init__.py
    #  THE FACE STARTED BY ITS INTERPRETER, no shim (intend/59 o-8).
    PYTHONPATH="$WORK/fake:$ROOT" python3 - hwut.run err.txt <<'EOF'
import signal, subprocess, sys
from hwut.services._launch import face_argv, face_env
done = subprocess.run(face_argv(sys.argv[1]) + ["--plain"], env=face_env(),
                      capture_output=True, text=True)
print("launcher: %s" % ("killed by %s" % signal.Signals(-done.returncode).name
                        if done.returncode < 0 else
                        "status %i" % done.returncode))
print("stdout %i bytes" % len(done.stdout))
with open(sys.argv[2], "w") as fh: fh.write(done.stderr)
EOF
    sed -n '/^Fatal Python error/p; /^hwut\.run was killed/,$p' err.txt | masked
fi

watcher_stands() {      # <pid>: wait until the launcher WATCHES a face
    #  THE SHIM IS BASH FIRST: it runs 'dirname', 'readlink' -- children
    #  too -- and only then becomes python, which forks the face. A probe
    #  that asked for "a child" alone signalled the SHIM on a loaded
    #  machine, which dies by the signal and says nothing (measured
    #  2026-12-07: the line missing in a census pass, present alone).
    #  So: the process is python AND has a child.
    #  'ps -o comm=' IS THE BARE NAME ON LINUX AND THE WHOLE PATH ON macOS
    #  ('/Users/.../bin/python3.13', or 'Python'): any spelling of it.
    for i in $(seq 300); do
        case "$(ps -o comm= -p $1 2> /dev/null)" in
            *[Pp]ython*) [ "$(pgrep -P $1 | wc -l)" -ge 1 ] && return ;;
        esac
        sleep 0.1
    done
}

if [ "$1" == "early-term" ]; then
    mkdir -p fake/bidict
    printf 'import time\ntime.sleep(30)\n' > fake/bidict/__init__.py
    PYTHONPATH="$WORK/fake" "$BIN/hwut.run" --plain > out.txt 2> err.txt &
    face=$!
    watcher_stands $face
    kill -TERM $face
    wait $face
    echo "hwut.run, TERM to the launcher while the face imports: status $?"
    echo "stdout $(wc -c < out.txt) bytes"
    sed 's/^/    stderr: /' err.txt
fi

if [ "$1" == "endings" ]; then
    "$BIN/hwut.about" > /dev/null 2>&1;            echo "hwut.about            status $?"
    "$BIN/hwut.run" --no-such-option > /dev/null 2>&1; echo "hwut.run --no-such   status $?"
    "$BIN/hwut.run" --plain > /dev/null 2>&1;      echo "hwut.run (no tests)   status $?"
    printf 'on: "x" => flush;\non: <else> => ignore;\non: <eof> => ignore;\n' > f.pype
    mkfifo in
    sleep 60 > in &
    writer=$!
    "$BIN/hwut.pype" f.pype < in > out.txt 2> err.txt &
    face=$!
    watcher_stands $face
    kill -TERM $face
    wait $face
    echo "hwut.pype, TERM to the launcher alone: status $?"
    kill $writer 2> /dev/null
    sed 's/^/    stderr: /' err.txt
fi
echo "<hwut-end>"
