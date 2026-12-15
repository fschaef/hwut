#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title    = "Signed records: the root signs, hwut.verify checks"
#     choices {
#         signed    { features = ["services.verify.signed", "auxiliary.signature_root_command"] }
#         tampered  { features = ["services.verify.signed"] }
#         copied    { features = ["services.verify.context"] }
#         moved     { features = ["services.verify.context"] }
#         unsigned  { features = ["services.verify.unsigned"] }
#         failing   { features = ["auxiliary.signature_failure_noted"] }
#         nokey     { features = ["auxiliary.signature_not_here"] }
#         revision  { features = ["services.verify.revision"] }
#         refused   { features = ["auxiliary.signature_root_command"] }
#         wishlist  { features = ["services.verify.signed"] }
#     }
# }
#
# ---------------------------------------------------------------------------
# A RECORD OF VERDICTS SIGNED BY THE ROOT'S OWN COMMAND (intend/53 V-23 ..
# V-26, RATIONALE B-36, E-247). MEASURED before (bundle fs4): a record
# carried '# hwut=<version>' alone; a row edited by hand, or a record
# copied under another revision's name, read like any other.
#
# The fixture's 'sign' is a stand-in, deterministic and keyless: the
# signature is the sha256 of the signed bytes. The real tool is the
# root's business (ssh-keygen -Y sign, gpg ...); hwut only runs it.
#
# signed    a run signs 'BOOK/r1.csv'; its first line binds tool,
#           installation, revision, directory; hwut.verify: signed ok
# tampered  one row's verdict edited: signature broken, exit 1
# copied    the record copied as 'BOOK/r0.csv': context differs (revision)
# moved     the record copied into another TEST directory: context
#           differs (dir)
# unsigned  a root without 'sign': the record unsigned, said why
# failing   'sign.record' fails: the run writes the record unsigned and
#           says so after RESULTS
# refused   'sign' with a fixed value, and one key missing: every face
#           refuses at the door, exit 2
# wishlist  the directories of a wishlist's targets are verified
# revision  ONE REVISION'S RECORDS (2026-12-15): beside an unsigned record of
#           another revision, '--revision=r1' judges r1's alone: exit 0 --
#           a release's evidence among a desk's records. MEASURED before:
#           the release check judged every record of the tree and exited 1
#           on a desk's unsigned ones.
# nokey     NOT SIGNING HERE, BY INTENT (V-27, 2026-12-15): 'sign.record'
#           exits 0 and prints nothing where no key is given -- the record
#           is unsigned and no NOTE says otherwise; given the key, the
#           same root signs. MEASURED before: every run on a machine
#           without the key closed on 'NOTE: record unsigned'.
# ssh         the real road, ssh-keygen: test-verify-ssh.sh
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)
export PYTHONPATH="$ROOT"
RUN="$ROOT/hwut/bin/hwut.run --jobs=1 --deterministic --no-colour --plain"
VERIFY="$ROOT/hwut/bin/hwut.verify"
ACCEPT="$ROOT/hwut/bin/hwut.accept"
PLAY="$ROOT/hwut/bin/hwut.play"
unset NO_COLOR CI COLUMNS

WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
cd "$WORK"

SIGN_BLOCK='    sign {
        record: "$(sha256sum | cut -c1-64)"
        verify: "$(test $(sha256sum | cut -c1-64) = $(cat $HWUT_SIGNATURE))"
    }'

conf() {                # <sign block> -- the fixture root
    mkdir -p HWUT_ROOT
    {
        echo 'hwut {'
        echo '    get_data {'
        echo '        revision:             "$(echo r1)"'
        echo '        local_changes_detect: ""'
        echo '        local_changes_hint:   "commit it"'
        echo '    }'
        [ -n "$1" ] && echo "$1"
        echo '    language-setup { bash { extensions = [".sh"] interpreter = "bash" } }'
        echo '}'
    } > HWUT_ROOT/setup.conf
}

tree() {                # <directory> -- a TEST directory, two cases, accepted
    mkdir -p "$1"
    cat > "$1/test-a.sh" <<'EOF'
#! /bin/bash
# @hwut { title = "a" choices = ["x", "y"] }
echo "case $1"
echo "<hwut-end>"
EOF
    (cd "$1" && for c in x y; do
                   $PLAY test-a.sh $c > /dev/null && $ACCEPT test-a.sh $c > /dev/null
               done)
}

mask() {                # what is the machine's or the installation's
    sed -E -e 's/sources=[0-9a-f]{16}/sources=<digest>/' \
           -e 's/sig=[A-Za-z0-9+\/=]+/sig=<signature>/' \
           -e 's/# hwut=[^ ]*/# hwut=<version>/' \
           -e 's/;[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9:]{8}Z$/;<time>/' \
           -e 's/[0-9]+\.[0-9]+ \[sec\]/<s> [sec]/g' \
           -e 's/[0-9]{2}:[0-9]{2}:[0-9]{2}/hh:mm:ss/g' \
           -e 's/\|\|[0-9]+//'
}

face() {                # <command> <args...> -- status and stdout
    local command="$1"; shift
    $command "$@" > "$WORK/out.txt" 2> "$WORK/err.txt"
    echo "STATUS: $?"
    sed 's/^/    /' < "$WORK/out.txt" | mask
    [ -s "$WORK/err.txt" ] && sed 's/^/    stderr: /' < "$WORK/err.txt"
    return 0
}

show() {                # <file>
    echo "## $1"
    if [ -f "$1" ]; then sed 's/^/    | /' < "$1" | mask
    else echo "    (none)"; fi
}

case "$1" in
--hwut-info)
    echo "Signed records;"
    echo "CHOICES: signed, tampered, copied, moved, unsigned, failing, refused, wishlist, nokey, revision;"
    ;;
signed)
    conf "$SIGN_BLOCK"; tree TEST
    (cd TEST && $RUN > /dev/null 2>&1)
    show TEST/BOOK/r1.csv
    face $VERIFY
    ;;
tampered)
    conf "$SIGN_BLOCK"; tree TEST
    (cd TEST && $RUN > /dev/null 2>&1)
    sed -i 's/^0\.1;true;ok;/0.1;false;ok;/' TEST/BOOK/r1.csv
    face $VERIFY TEST
    ;;
copied)
    conf "$SIGN_BLOCK"; tree TEST
    (cd TEST && $RUN > /dev/null 2>&1)
    cp TEST/BOOK/r1.csv TEST/BOOK/r0.csv
    face $VERIFY
    ;;
moved)
    conf "$SIGN_BLOCK"; tree TEST; tree other/TEST
    (cd TEST && $RUN > /dev/null 2>&1)
    cp TEST/BOOK/r1.csv other/TEST/BOOK/r1.csv
    face $VERIFY
    ;;
unsigned)
    conf ""; tree TEST
    (cd TEST && $RUN > /dev/null 2>&1)
    show TEST/BOOK/r1.csv
    face $VERIFY
    ;;
failing)
    conf '    sign {
        record: "$(echo no key here >&2; exit 3)"
        verify: "$(true)"
    }'
    tree TEST
    cd TEST
    face $RUN
    show BOOK/r1.csv
    face $VERIFY
    ;;
refused)
    echo "## a fixed value"
    conf '    sign { record: "my-key"  verify: "$(true)" }'
    mkdir -p TEST
    (cd TEST && face $RUN)
    face $VERIFY
    echo "## a key missing"
    conf '    sign { record: "$(true)" }'
    (cd TEST && face $RUN)
    ;;
wishlist)
    conf "$SIGN_BLOCK"; tree a/TEST; tree b/TEST
    (cd a/TEST && $RUN > /dev/null 2>&1)
    (cd b/TEST && $RUN > /dev/null 2>&1)
    sed -i 's/^0\.0;true;ok;/0.0;false;ok;/' b/TEST/BOOK/r1.csv
    printf '# the release\n./a/TEST/test-a.sh x\n' > release.txt
    echo "## --wishlist release.txt: only a/"
    face $VERIFY --wishlist release.txt
    echo "## a/ b/"
    face $VERIFY a b
    ;;
nokey)
    printf 'stand-in key\n' > "$WORK/key"
    conf '    sign {
        record: "$(test -n \"$KEY\" || exit 0; sha256sum | cut -c1-64)"
        verify: "$(test $(sha256sum | cut -c1-64) = $(cat $HWUT_SIGNATURE))"
    }'
    tree TEST
    cd TEST
    echo "## no key on this machine"
    face $RUN
    face $VERIFY
    echo "## the key given"
    KEY="$WORK/key" face $RUN
    face $VERIFY
    ;;
revision)
    conf "$SIGN_BLOCK"; tree TEST
    (cd TEST && $RUN > /dev/null 2>&1)
    printf '# hwut=2.0.0a1 sources=0000000000000000 revision=r0 dir=TEST\nrun;verdict;report;time\n' \
           > TEST/BOOK/r0.csv
    echo "## every record"
    face $VERIFY
    echo "## --revision=r1"
    face $VERIFY --revision=r1
    echo "## --revision=r9"
    face $VERIFY --revision=r9
    ;;
esac
echo "<hwut-end>"
