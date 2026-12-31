#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:    "The records of a release: the verdict files of the census, collected"
#     choices {
#         collected { requirements: ["adm.release_records"] }
#         scratch   { requirements: ["adm.release_records"] }
#         empty     { requirements: ["adm.release_records"] }
#         refused   { requirements: ["adm.release_records"] }
#     }
# }
#
# ---------------------------------------------------------------------------
# 'adm/packaging/release-records.sh' -- what 'publish.yml' calls to fill
# 'records.tar' (intend/54 P-3, intend/75; spec/75 C-1c).
#
# collected  the verdict file of every TEST directory, by its path; the
#            register and a record of the form before intend/75 are not
#            taken
# scratch    a tree a test built inside a 'TMP' is not the census's: its
#            verdict files are left
# empty      NOTHING TO COLLECT IS A FAILURE: exit 1, and said. Before,
#            the collection ended 0 with an empty archive, and a release
#            would have gone out without its records
# refused    no archive named; no such directory
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
SCRIPT="$HERE/../packaging/release-records.sh"
WORK=$(mktemp -d "${TMPDIR:-/tmp}/tmp.XXXXXXXXXX")
trap 'rm -rf "$WORK"' EXIT
cd "$WORK"

verdicts() {    # <TEST directory>: a verdict file there
    mkdir -p "$1/TMP" "$1/BOOK"
    echo "test;choice;variant;verdict;revision;hwut;env;report;time;check" > "$1/BOOK/hwut-verdicts.csv"
    echo "test;choice;stain;test_id;choice_id" > "$1/BOOK/book.csv"
}
face() {        # the call, its output and its exit
    local status=0
    "$@" 2>&1 | sed "s|$WORK|<work>|g" || status=$?
    echo "STATUS: ${PIPESTATUS[0]}"
}

case "$1" in
collected)
    mkdir tree
    verdicts tree/a/TEST; verdicts tree/b/c/TEST
    mkdir -p tree/d/TEST/TMP                      # ran nothing since: the
    echo "run;variant" > tree/d/TEST/TMP/hwut-verdicts.csv   # place before intend/76
    echo "old" > tree/a/TEST/BOOK/0123abcd.csv    # the form before
    face "$SCRIPT" records.tar tree
    tar -tf records.tar
    ;;
scratch)
    mkdir tree
    verdicts tree/a/TEST
    verdicts tree/a/TEST/TMP/scratch/fixture/TEST
    face "$SCRIPT" records.tar tree
    tar -tf records.tar
    ;;
empty)
    mkdir -p tree/a/TEST/TMP tree/a/TEST/BOOK
    echo "old" > tree/a/TEST/BOOK/0123abcd.csv
    face "$SCRIPT" records.tar tree
    echo "in the archive: $(tar -tf records.tar | wc -l)"
    ;;
refused)
    face "$SCRIPT"
    face "$SCRIPT" records.tar no-such-directory
    ;;
esac
echo "<hwut-end>"
