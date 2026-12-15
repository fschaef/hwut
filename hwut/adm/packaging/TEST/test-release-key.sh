#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title    = "release-key.sh: the key that signs a release's evidence"
#     requires = ["ssh-keygen"]
#     choices {
#         first   { features = ["adm.release_key"] }
#         rotate  { features = ["adm.release_key"] }
#         refused { features = ["adm.release_key"] }
#     }
# }
#
# ---------------------------------------------------------------------------
# THE RELEASE KEY (intend/54 P-5, 2026-12-15). MEASURED before: the key was
# to be made by hand, five commands, the fingerprint copied by hand.
#
# A fixture repository holds a copy of the script, an empty root and a
# README.md with the placeholder; a stand-in 'gh' keeps the secret it is
# handed. The key is new on every run: fingerprints are shown as their
# count and form, never their digits.
#
# first    the public half in 'allowed_signers' as 'hwut-release', the
#          private half handed to 'gh secret set HWUT_SIGN_KEY' and nowhere
#          left, the placeholder replaced by the fingerprint
# rotate   a second key beside the first, unbounded; two fingerprints; a
#          signature by the FIRST key still verifies against the file
# refused  a second first key; an unknown word; no fingerprint line in
#          README.md
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
SCRIPT="$HERE/../release-key.sh"
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
export GIT_CEILING_DIRECTORIES="$WORK"

repo() {                # the fixture repository and the stand-in gh
    mkdir -p "$WORK/repo/hwut/adm/packaging" "$WORK/repo/hwut/HWUT_ROOT" "$WORK/bin"
    cp "$SCRIPT" "$WORK/repo/hwut/adm/packaging/"
    printf '%s\n' "fingerprint, to compare with \`ssh-keygen -lf hwut/HWUT_ROOT/allowed_signers\`:" \
           "" "    (published here when the release key is made)" "" "## next" \
           > "$WORK/repo/README.md"
    cat > "$WORK/bin/gh" <<EOF
#!/bin/bash
[ "\$1 \$2" = "secret set" ] && cat > "$WORK/secret-\$3" && exit 0
exit 1
EOF
    chmod +x "$WORK/bin/gh"
    export PATH="$WORK/bin:$PATH"
}

key() { "$WORK/repo/hwut/adm/packaging/release-key.sh" "$@" 2>&1 \
        | sed -E 's/SHA256:[A-Za-z0-9+\/]{43}/SHA256:<fingerprint>/; s/[0-9]{4}-[0-9]{2}-[0-9]{2}/<date>/'
        echo "    exit ${PIPESTATUS[0]}"; }

state() {
    echo "-- allowed_signers: $(grep -c '^hwut-release ssh-ed25519 ' "$WORK/repo/hwut/HWUT_ROOT/allowed_signers") line(s) 'hwut-release ssh-ed25519 ...'"
    echo "-- README.md:"
    sed -E 's/SHA256:[A-Za-z0-9+\/]{43}/SHA256:<fingerprint>/; s/[0-9]{4}-[0-9]{2}-[0-9]{2}/<date>/; s/^/   | /' "$WORK/repo/README.md"
    echo "-- the secret handed over: $(head -1 "$WORK/secret-HWUT_SIGN_KEY" 2>/dev/null || echo none)"
    echo "-- private keys left in the repository: $(grep -rl 'PRIVATE KEY' "$WORK/repo" | wc -l)"
}

case "$1" in
--hwut-info)
    echo "The release key;"
    echo "CHOICES: first, rotate, refused;"
    ;;
first)
    repo; key; state
    ;;
rotate)
    repo; key > /dev/null
    cp "$WORK/secret-HWUT_SIGN_KEY" "$WORK/first.key"; chmod 600 "$WORK/first.key"
    printf 'old evidence\n' | ssh-keygen -Y sign -q -f "$WORK/first.key" -n hwut-record > "$WORK/old.sig"
    key --rotate; state
    echo "-- a signature by the first key, against the file:"
    printf 'old evidence\n' | ssh-keygen -Y verify -f "$WORK/repo/hwut/HWUT_ROOT/allowed_signers" \
        -I hwut-release -n hwut-record -s "$WORK/old.sig" > /dev/null 2>&1
    echo "   exit $?"
    ;;
refused)
    repo; key > /dev/null
    echo "## a first key again"; key
    echo "## a word not taken";  key --soon
    echo "## no fingerprint line in README.md"
    rm "$WORK/repo/hwut/HWUT_ROOT/allowed_signers"; echo "# none" > "$WORK/repo/README.md"
    key
    ;;
esac
echo "<hwut-end>"
