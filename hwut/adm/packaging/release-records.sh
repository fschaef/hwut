#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
# ______________________________________________________________________________
#
# PURPOSE: COLLECT THE VERDICT FILES OF A CENSUS INTO ONE ARCHIVE
#          (intend/54 P-3, intend/75) -- the release's records.
#
#     adm/packaging/release-records.sh <records.tar> [<directory>]
#
# WHAT IT TAKES: 'BOOK/hwut-verdicts.csv' of every TEST directory at or
# below <directory> ('.' where none is named), by its path from there.
# A 'TMP' is hwut's scratch: what a test built INSIDE one -- a tree of its
# own, with verdict files of its own -- is not the census's and is left.
#
# AN ARCHIVE THAT HOLDS NOTHING IS A FAILURE. A census that wrote no
# verdict file proved nothing, whatever its exit; a release must not go
# out with such evidence. (MEASURED 2026-12-25: the collection before
# this script asked for 'BOOK/<commit>.csv', found none after intend/75,
# and ended 0 with an empty archive.)
#
# Exit status: 0 collected, the count on stdout; 1 nothing to collect;
# 2 refused (no archive named, no such directory).
# ______________________________________________________________________________
set -euo pipefail

VERDICT_FILE_NAME="hwut-verdicts.csv"

archive="${1:-}"
directory="${2:-.}"
[ -n "$archive" ] || { echo "REFUSED: no archive named -- usage: adm/packaging/release-records.sh <records.tar> [<directory>]"; exit 2; }
[ -d "$directory" ] || { echo "REFUSED: no directory '$directory'"; exit 2; }
case "$archive" in /*) ;; *) archive="$PWD/$archive" ;; esac

list=$(mktemp)
trap 'rm -f "$list"' EXIT
#  '-prune' AT EVERY 'TMP': the search never enters one, so a tree a test
#  built inside is not seen. The file stands in 'BOOK/' (intend/76 FS-1).
(cd "$directory" \
 && find . -name TMP -prune -o -type f -path "*/BOOK/$VERDICT_FILE_NAME" -print \
    | LC_ALL=C sort) > "$list"
count=$(wc -l < "$list")
(cd "$directory" && tar -cf "$archive" -T "$list")
if [ "$count" -eq 0 ]; then
    echo "EMPTY: no '$VERDICT_FILE_NAME' below '$directory' -- nothing was measured"
    exit 1
fi
echo "records: $count verdict file(s)"
