#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
# ______________________________________________________________________________
#
# PURPOSE: CHECK A RELEASE'S EVIDENCE (intend/54 P-3) -- what anyone can do
#          with the public key alone. See README.txt.
#
#     adm/packaging/release-verify.sh <tag>
#     adm/packaging/release-verify.sh <tag> --evidence <file.tar>
#
# WHAT IT DOES:
#   1. takes 'evidence-<version>.tar' from the release <tag> ('gh release
#      download'), or the file '--evidence' names -- offline;
#   2. checks the tag's tree out into a temporary worktree: the records
#      speak of that commit, and its 'allowed_signers' is the key. The
#      hwut that verifies is THIS checkout's: an old release is checked
#      as well as a new one;
#   3. lays the records over it and runs 'hwut.verify --revision=<commit>':
#      the release's records alone -- a desk's records of older commits,
#      unsigned by intent, are not judged -- each 'signed ok', or which
#      is not;
#   4. prints the census's RESULTS lines, the key's fingerprint -- compare
#      it with the one published in README.md and the book --, and
#      removes the worktree.
#
# Exit status: 'hwut.verify''s -- 0 every record signed ok; 1 any not; 2
# refused (no tag, no evidence, no ssh-keygen).
# ______________________________________________________________________________
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/../../.." && pwd)

tag=""; evidence=""
while [ $# -gt 0 ]; do
    case "$1" in
    --evidence) evidence="${2:?'--evidence' names no file}"; shift 2 ;;
    --help|-h)  sed -n '4,24p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    -*)         echo "REFUSED: '$1' -- usage: adm/packaging/release-verify.sh <tag> [--evidence <file.tar>]"; exit 2 ;;
    *)          tag="$1"; shift ;;
    esac
done
[ -n "$tag" ] || { echo "REFUSED: no tag -- usage: adm/packaging/release-verify.sh <tag> [--evidence <file.tar>]"; exit 2; }
command -v ssh-keygen > /dev/null \
    || { echo "REFUSED: no 'ssh-keygen' -- install OpenSSH (openssh-client)"; exit 2; }
commit=$(git -C "$REPO" rev-list -n 1 "$tag" 2> /dev/null) \
    || { echo "REFUSED: '$tag' names no commit here -- 'git fetch --tags'"; exit 2; }

work=$(mktemp -d)
tree="$work/tree"
cleanup() {
    git -C "$REPO" worktree remove --force "$tree" > /dev/null 2>&1 || true
    rm -rf "$work"
}
trap cleanup EXIT

#  1. THE EVIDENCE.
if [ -z "$evidence" ]; then
    command -v gh > /dev/null \
        || { echo "REFUSED: no 'gh' to download it -- '--evidence <file.tar>'"; exit 2; }
    (cd "$REPO" && gh release download "$tag" -p 'evidence-*.tar' -D "$work" > /dev/null)
    evidence=$(ls "$work"/evidence-*.tar)
fi
[ -f "$evidence" ] || { echo "REFUSED: no evidence '$evidence'"; exit 2; }
mkdir "$work/evidence"
tar -xf "$evidence" -C "$work/evidence"

#  2. THE TREE THE RECORDS SPEAK OF.
git -C "$REPO" worktree add -q --detach "$tree" "$commit"

#  3. THE RECORDS, OVER IT; THE CHECK.
tar -xf "$work/evidence/records.tar" -C "$tree/hwut"
echo "== $tag  ($commit)"
status=0
#  THE CHECKER'S hwut verifies -- this checkout's, so an old release is
#  checked as well as a new one; the KEY and the root are the tag's.
(cd "$tree/hwut" && PYTHONPATH="$REPO" "$REPO/hwut/bin/hwut.verify" \
                    --revision="$commit") || status=$?

#  4. WHAT THE CENSUS SAID; THE KEY TO COMPARE.
echo
for pass in normal meta; do
    line=$(grep '^RESULTS' "$work/evidence/census-$pass.txt" 2> /dev/null || true)
    echo "census $pass:  ${line:-(no RESULTS line)}"
done
echo
echo "the key of $tag -- compare with the fingerprint published in README.md:"
ssh-keygen -lf "$tree/hwut/HWUT_ROOT/allowed_signers" | sed 's/^/    /'
exit $status
