#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
# ______________________________________________________________________________
#
# PURPOSE: CHECK A RELEASE'S EVIDENCE (intend/54 P-3, intend/58,
#          intend/75) -- its verdict files, line by line against their
#          checks. See README.txt.
#
#     adm/packaging/release-verify.sh <tag>
#     adm/packaging/release-verify.sh <tag> --evidence <file.tar>
#
# WHAT IT DOES:
#   1. takes 'evidence-<version>.tar' from the release <tag> ('gh release
#      download'), or the file '--evidence' names -- offline;
#   2. checks the tag's tree out into a temporary worktree: the verdicts
#      speak of that commit. The hwut that verifies is THIS checkout's;
#   3. lays the verdict files ('records.tar') over it and runs
#      'hwut.verify --revision=<commit>': each file 'ok' or which is not;
#   4. prints the census's RESULTS lines and removes the worktree.
#
# EVIDENCE OF THE FORM BEFORE intend/75 -- records 'BOOK/<commit>.csv' --
# is refused, and said: this hwut reads no such record. It is checked
# with the script of its own tag.
#
# WHAT 'ok' PROVES: the lines are what the census wrote, unchanged and in
# place -- against accident. Not against intent: the check is public
# (intend/58 K-1).
#
# Exit status: 'hwut.verify''s -- 0 every file ok; 1 any not; 2 refused
# (no tag, no evidence, evidence without a verdict file).
# ______________________________________________________________________________
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/../../.." && pwd)

tag=""; evidence=""
while [ $# -gt 0 ]; do
    case "$1" in
    --evidence) evidence="${2:?'--evidence' names no file}"; shift 2 ;;
    --help|-h)  sed -n '4,30p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    -*)         echo "REFUSED: '$1' -- usage: adm/packaging/release-verify.sh <tag> [--evidence <file.tar>]"; exit 2 ;;
    *)          tag="$1"; shift ;;
    esac
done
[ -n "$tag" ] || { echo "REFUSED: no tag -- usage: adm/packaging/release-verify.sh <tag> [--evidence <file.tar>]"; exit 2; }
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

#  WHAT THE EVIDENCE HOLDS, before any tree is made.
[ -f "$work/evidence/records.tar" ] \
    || { echo "REFUSED: the evidence holds no 'records.tar'"; exit 2; }
if ! tar -tf "$work/evidence/records.tar" | grep -q '/BOOK/hwut-verdicts\.csv$'; then
    if tar -tf "$work/evidence/records.tar" | grep -q '/TMP/hwut-verdicts\.csv$'; then
        echo "REFUSED: evidence of the form before intend/76 ('TMP/hwut-verdicts.csv')"
        echo "         => this hwut reads the verdict file in 'BOOK/': check it with the"
        echo "            script of its own tag, 'git show $tag:hwut/adm/packaging/release-verify.sh'"
    elif tar -tf "$work/evidence/records.tar" | grep -q '/BOOK/[^/]*\.csv$'; then
        echo "REFUSED: evidence of the form before intend/75 ('BOOK/<commit>.csv')"
        echo "         => this hwut reads no such record: check it with the"
        echo "            script of its own tag, 'git show $tag:hwut/adm/packaging/release-verify.sh'"
    else
        echo "REFUSED: 'records.tar' holds no verdict file -- the census proved nothing"
    fi
    exit 2
fi

#  2. THE TREE THE VERDICTS SPEAK OF.
git -C "$REPO" worktree add -q --detach "$tree" "$commit"

#  3. THE VERDICT FILES, OVER IT; THE CHECK.
tar -xf "$work/evidence/records.tar" -C "$tree/hwut"
echo "== $tag  ($commit)"
status=0
#  THE CHECKER'S hwut verifies -- this checkout's, so an old release is
#  checked as well as a new one; the root is the tag's.
(cd "$tree/hwut" && PYTHONPATH="$REPO" "$REPO/hwut/bin/hwut.verify" \
                    --revision="$commit") || status=$?

#  4. WHAT THE CENSUS SAID.
echo
#     every case ('census.txt'), then those that a release alone asks for
#     ('release.txt', the label 'x/release'). An older evidence holds the
#     first as 'census-normal.txt' and no second.
for pass in census release; do
    line=$(cat "$work/evidence/$pass.txt" "$work/evidence/$pass-normal.txt" 2> /dev/null | grep '^RESULTS' || true)
    printf '%-9s %s\n' "$pass:" "${line:-(no RESULTS line)}"
done
exit $status
