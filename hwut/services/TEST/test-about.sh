#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:   "hwut.about: the version, and where this installation stands."
#     requirements: ["services.about.page"]
#     choices {
#         page    { }
#         refused { requirements: ["services.face.refusal_by_name"] }
#         version { requirements: ["services.about.version"] }
#     }
# }
#
# ---------------------------------------------------------------------------
#
# THE 'hwut.about' FACE (services E-138), called by its launcher from a
# directory that is in NO tree: it is asked before a tree exists.
#
# page      the page. THE VERSION IS MASKED '<version>' and the four
#           machine words -- the package's place, the Python, its
#           interpreter, the platform -- by their names: a release moves
#           no nominal, and no machine's word enters one.
# version   '--version' is ONE bare line, and it is the string of
#           'adm/version.py' -- the one place the version stands.
# refused   a word the face does not take: named, the usage, exit 2;
#           '--version' beside another word is such a word.
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
VUT=$(cd "$HERE/../.." && pwd)
FACE="$VUT/bin/hwut.about"
unset PYTHONPATH

STATED=$(sed -n 's/^string *= *"\(.*\)"$/\1/p' "$VUT/adm/version.py")
WORK=$(mktemp -d "${TMPDIR:-/tmp}/tmp.XXXXXXXXXX")
trap 'rm -rf "$WORK"' EXIT
cd "$WORK"

masked() {
    PYTHONPATH="$VUT/.." python3 -m hwut.auxiliary.shown_path '<package>' "$VUT" \
      | sed -e "s|$VUT|<package>|" \
        -e "s|^\(    python     \).*|\1<python>|" \
        -e "s|^\(    run by     \).*|\1<interpreter>|" \
        -e "s|^\(    platform   \).*|\1<platform>|" \
        -e "s|^\(    sources    \).*|\1<files and checksum>|" \
        -e "s|$STATED|<version>|g" \
        -e 's/^\(    lock           \).*/\1<equal, or each difference>/' \
        -e '/^DEPENDENCIES$/,$ s/^\(    [a-z_]* *\) [0-9a].*/\1 <the version loaded>/'
}

case "$1" in
    page)
        "$FACE" 2>&1 | masked
        echo "STATUS: ${PIPESTATUS[0]}" ;;
    version)
        "$FACE" --version > out.txt 2>&1
        echo "STATUS: $?"
        echo "lines: $(wc -l < out.txt)"
        [ "$(cat out.txt)" = "$STATED" ] \
            && echo "the line is the string of adm/version.py" \
            || echo "DIFFERS from adm/version.py: '$(cat out.txt)'" ;;
    refused)
        for words in "--verson" "--version --all" "now"; do
            echo "== hwut.about $words"
            "$FACE" $words 2>&1 | masked
            echo "STATUS: ${PIPESTATUS[0]}"
        done ;;
    *)
        echo "no such choice: $1"
        exit 1 ;;
esac
echo "<hwut-end>"
