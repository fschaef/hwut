#! /bin/sh
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# PURPOSE: puts the commits of a branch on 'main', signed by who runs this.
#
#     sh hwut/adm/gh/take-branch.sh <branch> <tree> [--check]
#
#     <branch>   a branch of 'origin', cut on the 'main' of now: 'census/try'
#     <tree>     the tree hash that the census tested, 8 characters or more
#     --check    says what would be taken; touches nothing
#
# The tree is what was tested; a commit's own hash changes with its signature.
# So the tree is asked for, and what is pushed has it, or nothing is pushed.
#
# EXIT: 0 taken, or in 'main' already; 1 stopped -- 'main' here and at 'origin'
#       stand as they stood; 2 the command line cannot be read.
die()   { echo "STOP: $*" >&2; exit 1; }
usage() { echo "usage: sh hwut/adm/gh/take-branch.sh <branch> <tree> [--check]" >&2; exit 2; }

CHECK=0; BRANCH=; WANT=
for word in "$@"; do case "$word" in
    --check) CHECK=1 ;;
    -*)      usage ;;
    *)       if   [ -z "$BRANCH" ]; then BRANCH=$word
             elif [ -z "$WANT" ];   then WANT=$word
             else usage; fi ;;
esac; done
[ -n "$WANT" ] || usage
case "$WANT" in *[!0-9a-f]*) die "'$WANT' is no tree hash" ;; esac
[ ${#WANT} -ge 8 ] || die "'$WANT' is too short: 8 characters or more"

TOP=$(git rev-parse --show-toplevel 2>/dev/null) || die "no git repository here"
cd "$TOP" || die "cannot enter '$TOP'"

git fetch -q origin main           || die "cannot fetch 'main'"
BASE=$(git rev-parse FETCH_HEAD)
git fetch -q origin "$BRANCH"      || die "cannot fetch '$BRANCH'"
TIP=$(git rev-parse FETCH_HEAD)
TREE=$(git rev-parse "$TIP^{tree}")

#  WHAT IS ASKED FOR IS WHAT STANDS THERE, and it is cut on the 'main' of now.
case "$TREE" in "$WANT"*) ;; *) die "'$BRANCH' holds the tree $TREE, not $WANT" ;; esac
if [ "$TREE" = "$(git rev-parse "$BASE^{tree}")" ]; then
    echo "OK: 'main' holds this tree already"; exit 0
fi
git merge-base --is-ancestor "$BASE" "$TIP" \
    || die "'$BRANCH' is not cut on the 'main' of now ($(git rev-parse --short "$BASE"))"
[ -z "$(git rev-list --merges "$BASE..$TIP")" ] || die "'$BRANCH' holds a merge"

echo "== $BRANCH on $(git rev-parse --short "$BASE"), tree $(echo "$TREE" | cut -c1-8)"
git log --reverse --format='   %s' "$BASE..$TIP"
[ $CHECK = 0 ] || { echo "== --check: nothing touched"; exit 0; }

[ "$(git config --bool commit.gpgsign)" = true ] || die "signing is off: 'commit.gpgsign'"
git diff --quiet HEAD              || die "uncommitted changes here"
git switch -q main                 || die "cannot switch to 'main'"
[ "$(git rev-parse HEAD)" = "$BASE" ] || {
    git merge-base --is-ancestor HEAD "$BASE" || die "'main' here holds commits that 'origin' has not"
    git merge -q --ff-only "$BASE" || die "'main' here cannot follow 'origin'"; }

#  FROM HERE ON A STOP PUTS 'main' BACK.
undo() { git cherry-pick --abort 2>/dev/null; git reset -q --hard "$BASE"; die "$*; 'main' stands as before"; }
git cherry-pick "$BASE..$TIP" > /dev/null || undo "the commits cannot be taken"
[ "$(git rev-parse 'HEAD^{tree}')" = "$TREE" ] || undo "the tree is not the one tested"
for commit in $(git rev-list "$BASE..HEAD"); do
    git cat-file commit "$commit" | sed '/^$/q' | grep -q '^gpgsig' \
        || undo "$(git rev-parse --short "$commit") bears no signature"
done
git push -q origin main            || undo "'origin' does not take it"
echo "OK: 'main' is $(git rev-parse HEAD)"
