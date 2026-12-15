#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title    = "Signed records, the real road: a public key by ssh-keygen"
#     requires = ["ssh-keygen"]
#     choices {
#         ssh { features = ["services.verify.signed", "auxiliary.signature_root_command"] }
#     }
# }
#
# ---------------------------------------------------------------------------
# THE REAL ROAD (intend/53 V-23, V-27; 2026-12-15). MEASURED before: the
# ssh-keygen road was tried by hand only (test-verify.sh's signer is a
# keyless stand-in).
#
# ssh   a private key made in the scratch signs ('ssh-keygen -Y sign');
#       'allowed_signers' holds only its PUBLIC half, and verifies
#       ('-Y verify'): signed ok; one row changed: broken; the public half
#       alone, no agent, cannot sign. The key is new on every run: 'sig='
#       is masked, the verdicts are not.
#
# Requires the tool 'ssh-keygen' (HWUT_ROOT/tools.rst): where a platform
# lacks it the page is skipped, named, and the run exits 4.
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
    echo "Signed records, ssh-keygen;"
    echo "CHOICES: ssh;"
    ;;
ssh)
    mkdir -p HWUT_ROOT
    ssh-keygen -q -t ed25519 -N "" -C hwut-test -f "$WORK/key"
    printf 'hwut-test %s\n' "$(cat "$WORK/key.pub")" > HWUT_ROOT/allowed_signers
    conf "    sign {
        record: \"\$(ssh-keygen -Y sign -q -f $WORK/key -n hwut-record)\"
        verify: \"\$(ssh-keygen -Y verify -f HWUT_ROOT/allowed_signers -I hwut-test -n hwut-record -s \\\"\$HWUT_SIGNATURE\\\")\"
    }"
    tree TEST
    (cd TEST && $RUN > /dev/null 2>&1)
    show TEST/BOOK/r1.csv
    echo "## signed by the private key, verified by the public one"
    face $VERIFY
    echo "## one row changed"
    sed -i 's/^0\.1;true;ok;/0.1;false;ok;/' TEST/BOOK/r1.csv
    face $VERIFY
    echo "## the public half alone cannot sign (no agent, no private key beside it)"
    mkdir -p "$WORK/public" && cp "$WORK/key.pub" "$WORK/public/"
    printf 'x\n' | SSH_AUTH_SOCK= ssh-keygen -Y sign -q -f "$WORK/public/key.pub" \
                         -n hwut-record > /dev/null 2>&1
    echo "    exit $?"
    ;;
esac
echo "<hwut-end>"
