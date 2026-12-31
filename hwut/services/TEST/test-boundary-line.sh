#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title: "A tree without a boundary: the refusal names the one line to type"
#     choices {
#         test-directory { requirements: ["services.boundary_line_to_type"] }
#         above          { requirements: ["services.boundary_line_to_type"] }
#         nested         { requirements: ["services.boundary_line_to_type"] }
#         repository     { requirements: ["services.boundary_line_to_type"] }
#         typed          { requirements: ["services.boundary_line_to_type"] }
#     }
# }
#
# ---------------------------------------------------------------------------
#
# THE FIRST TEST OF ONE'S OWN begins with a refusal: no 'HWUT_ROOT/setup.conf'
# stands above it. RULED 2026-12-31 (intend/59, the boundary, (a)): the refusal
# names the ONE LINE TO TYPE, with the directory, as it is typed from where
# hwut was called: the root of the repository the directory stands in
# (services E-25: under version control, the root is where a boundary
# belongs); without a repository, the directory above the outermost 'TEST'
# on the way up.
# MEASURED before: 'HINT: use 'hwut.sanitize.root [dir]' to place one.', which
# leaves the directory to the newcomer.
#
# test-directory  hwut called in 'project/TEST': the directory is '..'.
# above           called in 'project': it is '.'.
# nested          called in 'project/driver/uart/TEST': '..', the directory
#                 above the 'TEST' -- without a repository hwut does not
#                 guess how far up the project reaches; whoever knows types
#                 that directory. In 'project/TEST/sub/TEST': '../../..',
#                 above the OUTERMOST.
# repository      'project' holds a '.git': called in
#                 'project/driver/uart/TEST' the directory is '../../..',
#                 called in 'project' it is '.'.
# typed           the line is typed as it stands; the run after it is not
#                 refused for a boundary.
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
export PYTHONPATH=$(cd "$HERE/../../.." && pwd)
unset NO_COLOR CI COLUMNS

WORK=$(mktemp -d "${TMPDIR:-/tmp}/tmp.XXXXXXXXXX")
trap 'rm -rf "$WORK"' EXIT

#  THE SCRATCH DIRECTORY IS SHOWN AS '<work>' whatever its spelling: a bash
#  on Windows names it '/d/a/...' where hwut says 'D:/a/...' (MEASURED
#  2027-01-01: five red cases there by that alone).
said() {                # <directory> -- hwut called there: what it says
    mkdir -p "$WORK/$1"; cd "$WORK/$1" || exit
    echo "in '$1':"
    python3 -m hwut.services.run --plain 2>&1 \
        | grep -E "^(REFUSED|HINT| +=> )" \
        | sed -E -e "s#'[^']*/project#'<work>/project#g" -e 's/^/    /'
}

case "$1" in
    test-directory) said project/TEST ;;
    above)          said project ;;
    nested)         said project/driver/uart/TEST
                    said project/TEST/sub/TEST ;;
    repository)     mkdir -p "$WORK/project/.git"
                    said project/driver/uart/TEST
                    said project ;;
    typed)          said project/TEST
                    line=$(python3 -m hwut.services.run --plain 2>&1 \
                           | sed -n 's/^ *=> \(hwut\.sanitize\.root .*\)$/\1/p')
                    echo "typed: $line"
                    set -- $line
                    python3 -m hwut.services.lib.sanitize.root "$2" > /dev/null 2>&1
                    echo "    exit $?; 'HWUT_ROOT/setup.conf' in 'project': $(test -f "$WORK/project/HWUT_ROOT/setup.conf" && echo yes || echo no)"
                    python3 -m hwut.services.run --plain 2>&1 \
                        | grep -c "has no boundary" | sed 's/^/    refusals for a boundary after it: /' ;;
esac
echo "<hwut-end>"
