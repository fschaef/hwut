#! /bin/sh
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# PURPOSE: sleeps until the workflows of a branch or a tag have ended, by 'gh'.
#
#     sh hwut/adm/gh/wait.sh <branch or tag> [<workflow>] [--every=<seconds>]
#
#     <branch or tag>   of 'origin': 'census/next', 'hwut-2.0.0.a4'
#     <workflow>        this one alone: 'census'; else all of the commit
#     --every           asks again after so many seconds; 15
#
# What counts is the commit that stands there NOW: the runs of an older one say
# nothing. Right after a push there may be no run yet: looked for 2 minutes.
#
#     sh hwut/adm/gh/wait.sh census/next && sh hwut/adm/gh/take-branch.sh ...
#
# EXIT: 0 all ended well; 1 one did not, or nothing to wait for; 2 the command
#       line cannot be read.
die()   { echo "STOP: $*" >&2; exit 1; }
usage() { echo "usage: sh hwut/adm/gh/wait.sh <branch or tag> [<workflow>] [--every=<seconds>]" >&2; exit 2; }

REF=; FLOW=; EVERY=15
for word in "$@"; do case "$word" in
    --every=*) EVERY=${word#--every=}; case "$EVERY" in ''|*[!0-9]*) usage ;; esac ;;
    -*)        usage ;;
    *)         if   [ -z "$REF" ];  then REF=$word
               elif [ -z "$FLOW" ]; then FLOW=$word
               else usage; fi ;;
esac; done
[ -n "$REF" ] || usage
command -v gh > /dev/null 2>&1 || die "'gh' is not here: https://cli.github.com"

FOUND=$(git ls-remote origin "refs/heads/$REF" "refs/tags/$REF" "refs/tags/$REF^{}") \
                    || die "'origin' does not answer"
#  A tag that is an object of its own names its commit in the line '^{}', the last.
COMMIT=$(echo "$FOUND" | tail -1 | cut -f1)
[ -n "$COMMIT" ]    || die "'origin' has no branch and no tag '$REF'"
echo "$REF: commit $(echo "$COMMIT" | cut -c1-8)"

BEFORE=; MISSED=0; SILENT=0
while :; do
    if RUNS=$(gh run list --branch "$REF" --limit 50 --json name,headSha,status,conclusion,databaseId \
              --jq ".[] | select(.headSha == \"$COMMIT\") | \"\(.name)|\(.status)|\(.conclusion)|\(.databaseId)\""); then
        SILENT=0
    else
        SILENT=$((SILENT + 1)); [ $SILENT -lt 20 ] || die "GitHub does not answer"
        sleep "$EVERY"; continue
    fi
    #  The newest run of a workflow stands first; an older one was started before it.
    NOW=$(echo "$RUNS" | awk -F'|' -v flow="$FLOW" \
          'NF && (flow == "" || $1 == flow) && !seen[$1]++ { print }' | sort)
    if [ -z "$NOW" ]; then
        MISSED=$((MISSED + 1))
        [ $((MISSED * EVERY)) -lt 120 ] && [ $MISSED -lt 120 ] \
                    || die "no run${FLOW:+ of '$FLOW'} for this commit"
        sleep "$EVERY"; continue
    fi
    if [ "$NOW" != "$BEFORE" ]; then
        echo "$NOW" | awk -F'|' '{ printf "   %-20s %s\n", $1, ($2 == "completed" ? $3 : $2) }'
        echo "   --"
        BEFORE=$NOW
    fi
    echo "$NOW" | grep -qv '^[^|]*|completed|' || break
    sleep "$EVERY"
done

[ -t 1 ] && printf '\a'
BAD=$(echo "$NOW" | grep -Ev '^[^|]*\|completed\|(success|skipped|neutral)\|')
[ -z "$BAD" ] && { echo "all ended well"; exit 0; }
echo "$BAD" | awk -F'|' '{ printf "RED: %s  => gh run view %s --log-failed\n", $1, $4 }'
exit 1
