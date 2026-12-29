#! /bin/sh
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# PURPOSE: what the last census of a branch said on GitHub, by 'gh'.
#
#     sh hwut/adm/gh/census-result.sh <branch>       'census/try'
#
# Says the commit and its tree, the counts of all shares together, every red
# test, and the line that takes the branch ('take-branch.sh'). Whether the reds
# are the known ones, the reader decides.
#
# EXIT: 0 said; 1 no result to be had; 2 the command line cannot be read;
#       3 the census still runs.
die() { echo "STOP: $*" >&2; exit 1; }
[ $# = 1 ] || { echo "usage: sh hwut/adm/gh/census-result.sh <branch>" >&2; exit 2; }
BRANCH=$1
command -v gh > /dev/null 2>&1 || die "'gh' is not here: https://cli.github.com"

RUN=$(gh run list --workflow census.yml --branch "$BRANCH" --limit 1 \
         --json databaseId,headSha,status --jq '.[] | "\(.databaseId) \(.headSha) \(.status)"') \
                    || die "GitHub does not answer"
[ -n "$RUN" ]       || die "no census of '$BRANCH'"
set -- $RUN
[ "$3" = completed ] || { echo "$BRANCH: the census still runs ($3)"; exit 3; }

TREE=$(gh api "repos/{owner}/{repo}/git/commits/$2" --jq .tree.sha) || die "no commit $2"
JOB=$(gh run view "$1" --json jobs --jq '.jobs[] | select(.name | test("sum")) | .databaseId')
[ -n "$JOB" ]       || die "run $1 has no job that sums up"
LOG=$(gh run view --job "$JOB" --log | sed 's/^[^	]*	[^	]*	[^ ]* //')

echo "$BRANCH: commit $(echo "$2" | cut -c1-8), tree $TREE"
echo "$LOG" | awk '/ RESULTS: / { n++; for (i = 2; i <= NF; ++i) { w = $i; sub(/,$/, "", w)
                       if (w == "ok") ok += $(i-1); if (w == "fail") bad += $(i-1)
                       if (w == "untested") un += $(i-1) } }
    END { printf "%d share(s): %d ok, %d fail, %d untested\n", n, ok, bad, un }'
echo "$LOG" | grep '^\./' | sort | sed 's/^/   /'
echo "to take it:  sh hwut/adm/gh/take-branch.sh $BRANCH $(echo "$TREE" | cut -c1-12)"
