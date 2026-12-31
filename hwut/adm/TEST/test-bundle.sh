#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:      "adm/bundle.sh --self: a bundle that lands in a standing tree"
#     choices {
#         self    { requirements: ["adm.bundle_self_applying", "adm.bundle_classifies"] }
#         refused { requirements: ["adm.bundle_manifest_proved", "adm.bundle_wrong_root_refused", "adm.bundle_self_limits"] }
#         base    { requirements: ["adm.bundle_names_its_cut"] }
#         branch  { requirements: ["adm.bundle_refuses_another_branch"] }
#     }
# }
#
# ---------------------------------------------------------------------------
#
# 'adm/bundle.sh --self' writes a SHELL SCRIPT: the applier, then the
# bundle unchanged -- 'git apply' still reads it. Run at the receiving
# root, the applier rebuilds every member from its '+' lines, proves
# each against the '# sha256' manifest BEFORE the tree is touched, and
# classifies: NEW created, IDENTICAL skipped, CHANGED refused unless
# '--force', '# delete' lines removed, '# mode' lines restored.
#
# self        a sender's tree bundled into a receiver's that already
#             holds one identical file, one edited file and one file
#             the sender deleted: '--check' reports, the plain run
#             refuses the edited file, '--force' lands everything, the
#             rerun says 'already applied', and 'git apply' reads the
#             same file into an empty directory. An empty member and a
#             member without a final newline travel intact.
# refused     a directory where nothing listed stands and no root marker
#             is -- refused with or without '--force', taken with
#             '--here'; a bundle whose content was tampered with after
#             signing; '--self' beside '--binary' and '--max-bytes'.
# base        THE CUT (2026-12-15): a bundle cut in a git tree records
#             '# base <commit>' -- HEAD, or '--base REF'. The applier
#             names it first, beside the receiving tree's commit: on it,
#             descending from it, not descending, unknown there, no git.
#             MEASURED before: a bundle said nothing of its base, and
#             '--check' compared files only. It checks out nothing and
#             refuses nothing on the base: '--force' applies as ever.
# branch      THE BRANCH (ruled 2026-12-17, "b"): a bundle records
#             '# branch <name>' -- the sender's, or '--branch NAME'. A
#             receiving tree on another branch, or on none, is REFUSED,
#             '--force' or not, nothing touched; '--any-branch' applies
#             there; a tree without git is told so and taken. A bundle
#             cut on a detached HEAD names no branch and asks none.
#             MEASURED before (2026-12-17): three branches stood on one
#             commit, two sessions cut bundles from it, and the applier
#             said 'on it' on each of the three.
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
TOOL="$ROOT/adm/bundle.sh"
unset NO_COLOR CI COLUMNS

WORK=$(mktemp -d "${TMPDIR:-/tmp}/tmp.XXXXXXXXXX")
trap 'rm -rf "$WORK"' EXIT
cd "$WORK"
#  THE SCRATCH MAY STAND INSIDE A REPOSITORY (TMPDIR in the tree): git
#  does not look above it, or every bundle would record that one's HEAD.
export GIT_CEILING_DIRECTORIES="$WORK"

apply() {               # <bundle> [args...] -- status and stdout
    local b="$1"; shift
    sh "$b" "$@" > out.txt 2> err.txt
    echo "STATUS: $?"
    echo "STDOUT {"; sed "s|$WORK|<work>|g; s/^/    /" < out.txt; echo "}"
    if [ -s err.txt ]; then
        echo "STDERR {"; sed "s|$WORK|<work>|g; s/^/    /" < err.txt; echo "}"
    fi
}

fixture() {
    mkdir -p send/a/b recv/a/b
    mkdir -p send/HWUT_ROOT recv/HWUT_ROOT
    touch send/HWUT_ROOT/setup.conf recv/HWUT_ROOT/setup.conf
    printf 'one\ntwo\n'         > send/a/b/same.txt
    printf 'sender line\n'      > send/a/b/edited.txt
    printf 'no final newline'   > send/a/b/short.txt
    : > send/a/empty.txt
    printf '#!/bin/sh\necho hi\n' > send/a/run.sh; chmod +x send/a/run.sh
    printf 'one\ntwo\n'         > recv/a/b/same.txt
    printf 'receiver line\n'    > recv/a/b/edited.txt
    printf 'to go\n'            > recv/a/gone.txt
    ( cd send && bash "$TOOL" --self --use-find -d a --delete a/gone.txt \
                     -o "$WORK/b.sh" > /dev/null 2>&1 )
}

# ---------------------------------------------------------------------------
case "$1" in

self)
    fixture
    echo "--- the header carries the mode, the deletion and the anchor"
    grep -E '^# (mode|delete|anchor) ' b.sh | sed 's/^/    /'
    cd recv
    echo "--- --check: reported, nothing touched"
    apply ../b.sh --check
    echo "--- the plain run refuses the edited file"
    apply ../b.sh
    echo "--- --force lands everything"
    apply ../b.sh --force
    echo "--- what stands now"
    ( find a -type f | sort; [ -x a/run.sh ] && echo "a/run.sh is executable";
      cat a/b/edited.txt; printf '[%s]\n' "$(cat a/b/short.txt)" ) | sed 's/^/    /'
    echo "--- rerun"
    apply ../b.sh
    echo "--- 'git apply' reads the same file into an empty directory"
    #  A scratch directory may lie INSIDE a git repository (hwut sets
    #  TMPDIR under the suite): git is told the prefix, or it drops
    #  every path outside the cwd without a word.
    mkdir ../plain && cd ../plain \
      && git apply --directory="$(git rev-parse --show-prefix 2>/dev/null)" ../b.sh \
      && find . -type f | sort | sed 's/^/    /'
    ;;

refused)
    fixture
    echo "--- a directory where nothing listed stands, no root marker"
    mkdir elsewhere && cd elsewhere
    apply ../b.sh
    echo "--- and '--force' does not make it the right directory"
    apply ../b.sh --force
    echo "--- '--here' does: the one word that says 'yes, this empty place'"
    apply ../b.sh --here
    find . -type f | sort | sed 's/^/    /'
    cd ..
    echo "--- a directory where ONE listed file stands, but not the anchor"
    mkdir -p nearly/a/b && cp recv/a/b/same.txt nearly/a/b/ && cd nearly
    apply ../b.sh --force
    cd ..
    echo "--- tampered after signing: a member no longer rebuilds to its sha256"
    sed 's/^+sender line$/+tampered line/' b.sh > tampered.sh
    ( cd recv && apply ../tampered.sh --force )
    echo "--- --self beside --binary, --max-bytes"
    ( cd send && bash "$TOOL" --self --use-find -d a --binary -o x.sh 2>&1 | sed 's/^/    /' )
    ( cd send && bash "$TOOL" --self --use-find -d a --max-bytes 100 -o x.sh 2>&1 | sed 's/^/    /' )
    ;;

base)
    #  FIXED IDENTITY AND DATES: the commits' hashes depend on the tree
    #  alone; shown as names, '<cut>' and '<later>', never as digits.
    export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@t GIT_COMMITTER_NAME=t \
           GIT_COMMITTER_EMAIL=t@t GIT_AUTHOR_DATE='2026-01-01T00:00:00Z' \
           GIT_COMMITTER_DATE='2026-01-01T00:00:00Z'
    gitq() { git -c init.defaultBranch=main "$@" > /dev/null 2>&1; }
    mkdir -p send/HWUT_ROOT send/a && touch send/HWUT_ROOT/setup.conf
    printf 'one\n' > send/a/x.txt
    ( cd send && gitq init && gitq add -A && gitq commit -m cut )
    CUT=$(cd send && git rev-parse HEAD)
    printf 'two\n' > send/a/x.txt
    echo a/x.txt > "$WORK/list.txt"
    ( cd send && bash "$TOOL" --self --from-list "$WORK/list.txt" -o "$WORK/b.sh" 2>&1 \
                 | grep '^Cut on' | sed "s/$CUT/<cut>/" )
    names() { sed "s/$CUT/<cut>/g; s/${LATER:-^$}/<later>/g"; }
    echo "--- the header"
    grep '^# base' b.sh | names | sed 's/^/    /'
    echo "--- a receiver on the cut"
    git clone -q send on 2> /dev/null
    ( cd on && apply ../b.sh --check ) | names
    echo "--- a receiver one commit later"
    git clone -q send later 2> /dev/null
    ( cd later && printf 'late\n' > a/late.txt && gitq add -A && gitq commit -m later )
    LATER=$(cd later && git rev-parse HEAD)
    ( cd later && apply ../b.sh --force ) | names
    echo "--- a receiver that knows the cut and stands beside it"
    git clone -q send beside 2> /dev/null
    ( cd beside && gitq checkout --orphan aside && gitq commit -m aside )
    ASIDE=$(cd beside && git rev-parse HEAD)
    ( cd beside && apply ../b.sh --check --any-branch ) | names | sed "s/$ASIDE/<aside>/g"
    echo "--- a receiver that does not know the cut"
    mkdir -p other/HWUT_ROOT other/a && touch other/HWUT_ROOT/setup.conf
    ( cd other && gitq init && printf 'x\n' > a/y.txt && gitq add -A && gitq commit -m other )
    OTHER=$(cd other && git rev-parse HEAD)
    ( cd other && apply ../b.sh --check ) | names | sed "s/$OTHER/<other>/g"
    echo "--- a receiver that is no git working tree: nothing refused"
    mkdir -p plain/HWUT_ROOT plain/a && touch plain/HWUT_ROOT/setup.conf
    ( cd plain && apply ../b.sh --force ) | names
    echo "--- '--base' names another commit; one it does not know is refused"
    ( cd send && bash "$TOOL" --self --from-list "$WORK/list.txt" --base HEAD -o "$WORK/c.sh" 2>&1 \
                 | grep '^Cut on' | sed "s/$CUT/<cut>/" )
    ( cd send && bash "$TOOL" --self --from-list "$WORK/list.txt" --base nowhere -o "$WORK/d.sh" 2>&1 \
                 | grep -i 'error\|names no' | sed 's/^/    /' )
    ;;
branch)
    #  FIXED IDENTITY AND DATES, the hash shown as '<cut>': as in 'base'.
    export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@t GIT_COMMITTER_NAME=t \
           GIT_COMMITTER_EMAIL=t@t GIT_AUTHOR_DATE='2026-01-01T00:00:00Z' \
           GIT_COMMITTER_DATE='2026-01-01T00:00:00Z'
    gitq() { git -c init.defaultBranch=main "$@" > /dev/null 2>&1; }
    shown() { sed -E 's/[0-9a-f]{40}/<cut>/g'; }
    mkdir -p send/HWUT_ROOT send/a && touch send/HWUT_ROOT/setup.conf
    printf 'one\n' > send/a/x.txt
    ( cd send && gitq init && gitq add -A && gitq commit -m cut \
              && gitq checkout -b session-a )
    printf 'two\n' > send/a/x.txt
    echo a/x.txt > "$WORK/list.txt"
    ( cd send && bash "$TOOL" --self --from-list "$WORK/list.txt" -o "$WORK/b.sh" 2>&1 \
                 | grep '^For' )
    echo "--- the header"
    grep '^# branch' b.sh | sed 's/^/    /'
    echo "--- a receiver on the branch"
    git clone -q -b session-a send on 2> /dev/null
    ( cd on && apply ../b.sh --force ) | shown
    echo "--- a receiver on ANOTHER branch of the same commit: refused"
    git clone -q -b session-a send other 2> /dev/null
    ( cd other && gitq checkout -b session-b )
    ( cd other && apply ../b.sh --check ) | shown
    echo "--- and '--force' does not make it the right branch"
    ( cd other && apply ../b.sh --force ) | shown
    echo "    a/x.txt: $(cat other/a/x.txt)"
    echo "--- '--any-branch' does"
    ( cd other && apply ../b.sh --force --any-branch ) | shown
    echo "    a/x.txt: $(cat other/a/x.txt)"
    echo "--- a receiver on a detached HEAD: refused"
    git clone -q -b session-a send detached 2> /dev/null
    ( cd detached && gitq checkout --detach )
    ( cd detached && apply ../b.sh --force ) | shown
    echo "--- a receiver that is no git working tree: said, taken"
    mkdir -p plain/HWUT_ROOT plain/a && touch plain/HWUT_ROOT/setup.conf
    ( cd plain && apply ../b.sh --force ) | shown
    echo "--- '--branch' names another one; a detached sender names none"
    ( cd send && bash "$TOOL" --self --from-list "$WORK/list.txt" --branch release -o "$WORK/c.sh" 2>&1 \
                 | grep '^For' )
    ( cd send && gitq checkout --detach \
              && bash "$TOOL" --self --from-list "$WORK/list.txt" -o "$WORK/d.sh" > /dev/null 2>&1 )
    echo "    '# branch' lines in a detached sender's bundle: $(grep -c '^# branch' d.sh)"
    ;;

*)
    echo "no such choice: $1"
    exit 1 ;;
esac
echo "<hwut-end>"
