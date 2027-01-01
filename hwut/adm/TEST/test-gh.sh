#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:      "adm/gh: a tested branch goes to 'main', signed, or nothing does"
#     choices {
#         taken   { requirements: ["adm.gh_take_branch"] }
#         refused { requirements: ["adm.gh_take_branch"] }
#         undone  { requirements: ["adm.gh_take_branch"] }
#         result  { requirements: ["adm.gh_census_result"] }
#     }
# }
#
# ---------------------------------------------------------------------------
#
# 'origin' is a bare repository beside the clone; what signs and 'gh' are
# stand-ins: no network, nobody's key.
#
# taken    '--check' touches nothing; the call takes both commits, each signed,
#          with the tree that was named; a second call finds it there. A 'main'
#          that lags behind 'origin' follows first.
# refused  before anything is touched: another tree, a tree too short, a branch
#          cut on an older 'main', a merge in it, signing off, uncommitted
#          changes, commits in 'main' that 'origin' has not.
# undone   'origin' refuses the push: 'main' here stands as before.
# result   the counts of two shares together, the reds, the line to go on with;
#          a census that still runs; a branch without one.
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
GH="$HERE/../gh"
WORK=$(mktemp -d "${TMPDIR:-/tmp}/tmp.XXXXXXXXXX")
trap 'rm -rf "$WORK"' EXIT
cd "$WORK"
export GIT_CEILING_DIRECTORIES="$WORK" GIT_CONFIG_GLOBAL="$WORK/gitconfig" GIT_CONFIG_NOSYSTEM=1
#  ONE CLOCK: a commit's hash is nobody's business here, its date neither.
export GIT_AUTHOR_DATE="2026-01-01T00:00:00Z" GIT_COMMITTER_DATE="2026-01-01T00:00:00Z"

said() {                # <command>... -- hashes by the letter of their order
    "$@" > out.txt 2>&1
    local status=$?
    sed -E "s|$WORK|<work>|g; s/(^|[^0-9a-f])[0-9a-f]{7,40}([^0-9a-f]|$)/\1<hash>\2/g" out.txt | sed 's/^/    /'
    echo "    exit $status"
}
take()  { ( cd clone && said sh "$GH/take-branch.sh" "$@"; rm -f out.txt ); }
tree()  { git -C origin.git rev-parse "$1^{tree}"; }
state() {
    echo "    origin: $(git -C origin.git log --format=%s main | tr '\n' '|')"
    echo "    here:   $(git -C clone log --format=%s main | tr '\n' '|')"
}
commit() {              # <file> <text> <subject>
    echo "$2" > "$1"; git add "$1"; git -c commit.gpgsign=false commit -qm "$3"
}

fixture() {
    printf '#! /bin/sh\ncat > /dev/null\necho "[GNUPG:] SIG_CREATED D" >&2\necho "-----BEGIN PGP SIGNATURE-----"\necho "-----END PGP SIGNATURE-----"\n' > sign
    chmod +x sign
    git config --global init.defaultBranch main
    git config --global user.name  tester
    git config --global user.email tester@example.org
    git config --global gpg.program "$WORK/sign"
    git config --global user.signingkey tester
    git config --global commit.gpgsign true
    git init -q --bare origin.git
    git clone -q origin.git agent 2> /dev/null
    ( cd agent
      commit a one  "base";        git push -q origin HEAD:main
      git switch -qc work
      commit a two  "first step";  commit b new "second step"
      git push -q origin HEAD:census/85 )
    git clone -q origin.git clone
}

case "$1" in
taken)
    fixture
    T=$(tree census/85)
    echo "--- --check"
    take census/85 "$T" --check;                state
    echo "--- taken, the tree named by 12 characters"
    take census/85 "${T:0:12}";                 state
    echo "    same tree: $([ "$(tree main)" = "$T" ] && echo yes || echo no)"
    echo "    signed:    $(for c in $(git -C origin.git rev-list -2 main); do git -C origin.git cat-file commit $c; done | grep -c '^gpgsig') of 2"
    echo "--- once more"
    take census/85 "$T"
    echo "--- 'main' here lags behind"
    git -C clone reset -q --hard HEAD~2
    ( cd agent; git fetch -q; git switch -qC next origin/main
      commit c more "third step"; git push -q origin HEAD:census/63 )
    take census/63 "$(tree census/63)";         state ;;

refused)
    fixture
    T=$(tree census/85)
    echo "--- another tree";        take census/85 0123456789abcdef
    echo "--- too short";           take census/85 "${T:0:6}"
    echo "--- no tree hash";        take census/85 main
    echo "--- no such branch";      take census/none "$T" | grep -v "fatal"
    echo "--- the command line";    take census/85
    echo "--- signing is off"
    git config --global commit.gpgsign false;   take census/85 "$T"
    git config --global commit.gpgsign true
    echo "--- uncommitted changes"
    echo edited > clone/a;                      take census/85 "$T"
    git -C clone checkout -q a
    echo "--- a commit of one's own in 'main'"
    ( cd clone; commit own x "my own" );        take census/85 "$T"
    git -C clone reset -q --hard HEAD~1
    echo "--- a merge in the branch"
    ( cd agent; git switch -qC side HEAD~2; commit s x "aside"
      git switch -q work; git -c commit.gpgsign=false merge -q -m "merged" side
      git push -q origin HEAD:census/merge )
    take census/merge "$(tree census/merge)"
    echo "--- cut on an older 'main'"
    ( cd agent; git switch -qC newer origin/main; commit d x "main went on"
      git push -q origin HEAD:main );           take census/85 "$T"
    state ;;

undone)
    fixture
    printf '#! /bin/sh\necho "protected branch" >&2\nexit 1\n' > origin.git/hooks/pre-receive
    chmod +x origin.git/hooks/pre-receive
    take census/85 "$(tree census/85)" | grep "STOP\|exit"
    state
    echo "    changes left: $(git -C clone status --porcelain | wc -l)" ;;

result)
    mkdir bin
    cat > bin/gh <<'STANDIN'
#! /bin/sh
case "$*" in
    *"--branch census/none "*) ;;
    *"--branch census/busy "*) echo "7 1111111111111111111111111111111111111111 in_progress" ;;
    "run list "*)              echo "9 2222222222222222222222222222222222222222 completed" ;;
    "api "*)                   echo "abcdef0123456789abcdef0123456789abcdef01" ;;
    *"--json jobs"*)           echo 42 ;;
    *"--log"*)
        printf 'sum\tsum\t2026-01-01T00:00:00Z %s\n' \
            "share-00  RESULTS: 129 ok, 0 fail, 60.6 [sec], 61.2 [sec] total  (exit=0)" \
            "share-01  RESULTS: 20 ok, 2 fail, 10 untested, 9.4 [sec], 9.5 [sec] total  (exit=4)" \
            "./b/TEST/test-b.sh one" "./a/TEST/test-a.py" ;;
esac
STANDIN
    chmod +x bin/gh
    PATH="$WORK/bin:$PATH"
    for branch in census/85 census/busy census/none; do
        echo "--- $branch"
        sh "$GH/census-result.sh" $branch 2>&1 | sed 's/^/    /'
        echo "    exit ${PIPESTATUS[0]}"
    done ;;

*)  echo "no such choice: $1"; exit 1 ;;
esac
echo "<hwut-end>"
