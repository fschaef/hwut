#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title    = "adm/requirements.lock: the reference environment, in one place"
#     choices {
#         agree { features = ["adm.requirements_locked"] }
#     }
# }
#
# ---------------------------------------------------------------------------
# THE LOCK (intend/54 P-2, 2026-12-15). MEASURED before: the image
# installed its packages unpinned but one ('ruff==0.16.8'), the wheel
# '>=' alone: two images of one commit could compare with different
# libraries.
#
# agree   every distribution the list names is pinned; the Containerfile
#         carries exactly the lock's pins between its marks, as
#         'adm/lock.py' writes them. Tree facts only: what this machine
#         has installed is 'hwut.about''s to say, not this page's.
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)
export PYTHONPATH="$ROOT"

case "$1" in
--hwut-info)
    echo "The lock;"
    echo "CHOICES: agree;"
    ;;
agree)
    python3 - "$HERE/.." <<'EOF'
import sys
sys.path.insert(0, sys.argv[1])
import lock
from hwut.services.lib import requirements
pinned_db = requirements.lock_db()
print("named by the list:     %i" % len(requirements.locked_names()))
print("pinned by the lock:    %i" % len(pinned_db))
missing = [n for n in requirements.locked_names() if n.lower() not in pinned_db]
print("named, not pinned:     %s" % (", ".join(missing) or "none"))
part = lock.containerfile_parts()
print("Containerfile marks:   %s" % ("stand" if part else "MISSING"))
print("Containerfile pins:    %s"
      % ("the lock's" if part and part[1] == lock.pin_block(pinned_db)
         else "DIFFER -- 'python3 adm/lock.py' writes them"))
EOF
    ;;
esac
echo "<hwut-end>"
