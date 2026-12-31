#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:    "adm/requirement-check.sh: ok, MISSING, OLD; exit 1 for the census and the test writing support"
#     requirements: ["adm.requirement_check"]
#     choices {
#         census  { requirements: ["adm.requirement_check"] }
#         road    { requirements: ["adm.requirement_check"] }
#         support { requirements: ["adm.requirement_check"] }
#         system  { requirements: ["adm.requirement_per_system"] }
#     }
# }
#
# ---------------------------------------------------------------------------
#
# THE CHECK OVER A LIST OF ITS OWN: the script is copied beside a list
# whose rows every machine answers alike -- 'sh' stands, a program
# 'no-such-program-x' does not; 'json' stands (no '>='), 'pip' stands
# above 0.1 and below 999, a module 'no_such_module_x' does not.
#
#   census   a python row whose version is below '>=' reads OLD, an
#            absent one MISSING; both count, exit 1. MEASURED 2026-10-16:
#            every python row read MISSING -- the probe ran
#            'import bidict>=0.22.1', a syntax error.
#   road     the same rows needed by a road only: said, exit 0.
#   support  rows of the test writing support ('support:<language>,...',
#            E-217), with the kinds 'perl' (a module: 'strict' stands) and
#            'header' ('stdio.h' stands): the missing ones name the
#            languages that go red, exit 1.
#   system   rows naming systems ('census@<systems>', ruled 2026-12-18,
#            intend/59 N-12): one naming this system and another holds
#            here; one naming another system alone is not looked for --
#            its absent program counts nowhere, exit 0. 'libvterm' is
#            such a row: no requirement on Windows.
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)

WORK=$(mktemp -d "${TMPDIR:-/tmp}/tmp.XXXXXXXXXX")
trap 'rm -rf "$WORK"' EXIT
cp "$HERE/../requirement-check.sh" "$WORK/"

#  A MODULE WITH METADATA AND A KNOWN VERSION: 'pip' stands wherever
#  the suite runs (the census installs through it); its version is far
#  below 999 and far above 0.1.
need=$1
if [ "$need" = system ]; then
#  THIS SYSTEM and ANOTHER, as the script names them.
case "$(uname -s)" in
    Linux) this=linux ;; Darwin) this=macos ;; *BSD|DragonFly) this=bsd ;;
    QNX) this=qnx ;; MINGW*|MSYS*|CYGWIN*) this=windows ;; *) this=unknown ;;
esac
other=qnx; [ "$this" = qnx ] && other=bsd
cat > "$WORK/requirement-list.txt" <<EOF
program  sh                    census@$other,$this  -   stands, a requirement here
program  no-such-program-x     census@$other        -   absent, a requirement elsewhere only
program  no-such-program-y     road@$other          -   the same, of a road
EOF
elif [ "$need" = support ]; then
cat > "$WORK/requirement-list.txt" <<EOF
program  sh                    support:all            -   a program that stands
program  no-such-program-x     support:erlang,prolog  -   a program that does not
perl     strict                support:perl           -   a Perl module that stands
perl     No::Such::Module      support:perl           -   one that does not
header   stdio.h               support:c              -   a C header that stands
header   no_such_header_x.h    support:c,fortran      -   one that does not
EOF
else
cat > "$WORK/requirement-list.txt" <<EOF
prose line: neither of the list's own vocabulary, read past
program  sh                    $need  -   a program that stands
program  no-such-program-x     $need  -   a program that does not
python   json                  $need  -   a module without '>=' that stands
python   pip>=0.1              $need  -   new enough
python   pip>=999              $need  -   below the oldest measured
python   no_such_module_x>=1.0 $need  -   absent
EOF
fi

bash "$WORK/requirement-check.sh" | sed 's/  *$//'
echo "exit: ${PIPESTATUS[0]}"
echo "<hwut-end>"
