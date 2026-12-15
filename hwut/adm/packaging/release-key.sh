#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
# ______________________________________________________________________________
#
# PURPOSE: MAKE THE KEY THAT SIGNS hwut'S RELEASE EVIDENCE (intend/53 V-27,
#          intend/54 P-3) -- once, or again to rotate it. See README.txt.
#
#     adm/packaging/release-key.sh              the first key
#     adm/packaging/release-key.sh --rotate     a new key beside the old one
#     ... [--no-secret]                         leave the private key in a
#                                               file instead of handing it
#                                               to GitHub
#
# WHAT IT DOES, in this order:
#   1. makes an ed25519 key pair in a private temporary directory;
#   2. adds the PUBLIC half to 'hwut/HWUT_ROOT/allowed_signers' as
#      'hwut-release' -- the name the root's 'sign.verify' asks for;
#   3. hands the PRIVATE half to GitHub as the repository secret
#      'HWUT_SIGN_KEY' ('gh secret set'), then deletes it: it exists
#      nowhere else;
#   4. writes the key's fingerprint into README.md, under the line that
#      names 'allowed_signers';
#   5. says what to commit.
#
# NO NETWORK but step 3, and that is 'gh' talking to GitHub.
#
# ROTATING keeps the old line UNBOUNDED: a 'valid-before' in the past
# makes ssh-keygen refuse every old signature today (measured, OpenSSH 9.6),
# and the old releases' evidence would read 'signature broken'. The old
# private half is gone with the secret's replacement. Only where the OLD
# key LEAKED, delete its line by hand: its records then read broken, which
# is the truth about them.
# ______________________________________________________________________________
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/../../.." && pwd)
SIGNERS="$REPO/hwut/HWUT_ROOT/allowed_signers"
README="$REPO/README.md"
SECRET_NAME="HWUT_SIGN_KEY"
PRINCIPAL="hwut-release"
MARK="hwut/HWUT_ROOT/allowed_signers"

rotate=0; secret=1
for word in "$@"; do
    case "$word" in
    --rotate)    rotate=1 ;;
    --no-secret) secret=0 ;;
    --help|-h)   sed -n '4,31p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *)           echo "REFUSED: '$word' -- usage: adm/packaging/release-key.sh [--rotate] [--no-secret]"; exit 2 ;;
    esac
done

command -v ssh-keygen > /dev/null \
    || { echo "REFUSED: no 'ssh-keygen' -- install OpenSSH (openssh-client)"; exit 2; }
[ $secret = 0 ] || command -v gh > /dev/null \
    || { echo "REFUSED: no 'gh' -- install the GitHub CLI, or '--no-secret'"; exit 2; }
if [ -s "$SIGNERS" ] && [ $rotate = 0 ]; then
    echo "REFUSED: '$MARK' holds a key already -- '--rotate' adds a new one"
    exit 2
fi
grep -q "$MARK" "$README" \
    || { echo "REFUSED: README.md names no '$MARK': where would the fingerprint go?"; exit 2; }

#  1. THE PAIR, where no one else reads.
umask 077
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
stamp=$(date -u +%Y-%m-%d)
ssh-keygen -q -t ed25519 -N "" -C "$PRINCIPAL-$stamp" -f "$work/key"
fingerprint=$(ssh-keygen -lf "$work/key.pub")

#  2. THE PUBLIC HALF, beside any earlier one.
printf '%s %s\n' "$PRINCIPAL" "$(cat "$work/key.pub")" >> "$SIGNERS"
echo "public key    added to $MARK"

#  3. THE PRIVATE HALF, to GitHub alone -- or to a file the caller moves.
if [ $secret = 1 ]; then
    (cd "$REPO" && gh secret set "$SECRET_NAME" < "$work/key")
    echo "private key   set as the repository secret $SECRET_NAME, and deleted here"
else
    kept="$REPO/../$PRINCIPAL-$stamp.key"
    cp "$work/key" "$kept"
    echo "private key   left in $(cd "$(dirname "$kept")" && pwd)/$(basename "$kept")"
    echo "              set it as the secret $SECRET_NAME, then delete it:"
    echo "              gh secret set $SECRET_NAME < $kept && shred -u $kept"
fi

#  4. THE FINGERPRINT, published apart from the key file.
python3 - "$README" "$fingerprint" <<'EOF'
import sys
path, fingerprint = sys.argv[1], sys.argv[2]
text = open(path).read()
placeholder = "    (published here when the release key is made)\n"
line = "    %s\n" % fingerprint
if placeholder in text:
    text = text.replace(placeholder, line, 1)
else:
    #  a rotation: the new key's line after the last one standing
    head, mark, tail = text.partition("ssh-keygen -lf hwut/HWUT_ROOT/allowed_signers`:\n\n")
    if not mark: sys.exit("REFUSED: README.md: the fingerprint block was not found")
    block_end = 0
    for row in tail.splitlines(keepends=True):
        if not (row.startswith("    ") and "SHA256:" in row): break
        block_end += len(row)
    text = head + mark + tail[:block_end] + line + tail[block_end:]
open(path, "w").write(text)
EOF
echo "fingerprint   $fingerprint"
echo "              written into README.md"

#  5. WHAT TO COMMIT.
echo
echo "Commit both:  git add hwut/HWUT_ROOT/allowed_signers README.md"
echo "Then the next release's census signs its records (publish.yml)."
