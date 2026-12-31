#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:      "The words '--toolbox', '--host' and their opposites: who takes them"
#     choices {
#         takes   { requirements: ["services.platform.words_taken"] }
#         refused { requirements: ["services.platform.words_refused"] }
#     }
# }
#
# ---------------------------------------------------------------------------
#
# FOUR WORDS OF THE WISH (intend/85 laws 34, 35): '--toolbox <path>' and
# '--exclude-toolbox <path>' ask what a test REQUIRES; '--host <name>' and
# '--exclude-host <name>' WHOSE it is -- where tests run, what the cut gives to
# the host now; elsewhere, where the last verdict was made. 'test-a.sh' requires
# nothing, 'test-b.sh' calls 'box.shell'. After one run of both, the verdict of
# 'test-b.sh' is moved to the host 'r1' in the verdict file, as a run over a
# hosts file books it.
#
# takes     EVERY FACE THAT TAKES A WISH: each asked for what requires 'box',
#           for the rest, for 'r1' and for all but 'r1'. MEASURED before S-14:
#           the words were for the faces that run, and named what a run took.
# refused   a path that 'toolbox.conf' has not, and what stands there; 'local',
#           which is a host; a host in a face that runs, without a hosts file;
#           '--exclude-host' of such a one is a NOTE, for nothing is lost by
#           it; of 'local', nothing is left to run; the words of before; a face
#           that takes only some wish words ('hwut.execute') knows none.
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)
export PYTHONPATH="$ROOT"
unset NO_COLOR CI COLUMNS

WORK=$(mktemp -d "${TMPDIR:-/tmp}/tmp.XXXXXXXXXX")
trap 'rm -rf "$WORK"' EXIT
cd "$WORK"

mkdir -p HWUT_ROOT TEST/GOOD
printf 'hwut {\n}\n' | python3 -m hwut.support.test_writing.python.fixture_root HWUT_ROOT/setup.conf
cat > HWUT_ROOT/toolbox.conf <<'END'
toolbox { box { doc: "a place"
                toolbox { shell { probe: "$( true )", call: "env" } } } }
END
printf '#! /bin/sh\n# @hwut { title: "A" }\necho hello\necho "<hwut-end>"\n' \
       > TEST/test-a.sh
printf '#! /bin/sh\n# @hwut { title: "B", execute: "%%( box.shell ./%%.sh )" }\necho hello\necho "<hwut-end>"\n' \
       > TEST/test-b.sh
chmod +x TEST/test-?.sh
for name in a b; do printf 'hello\n<hwut-end>\n' > TEST/GOOD/test-$name.sh.txt; done

face() {                # <module> <args...> -- status, the lines that matter
    module=$1; shift
    echo "\$ $module $*"
    python3 -m "hwut.services.$module" "$@" > out.txt 2>&1
    echo "    STATUS: $?"
    #  THE MACHINE'S WORDS LEAVE THE PAGE: the seconds of RESULTS.
    grep -E "^(NOTE  '?--|REFUSED|RESULTS|RECORDED|NOT RECORDED|nothing played|EMPTY)|test-[ab]\.sh( |$)" out.txt \
        | grep -vE "^NOTE  REGISTERED|START|RECORDING:|execute:| env |^=| [{]$" \
        | sed -e 's/, [0-9.]* \[sec\].*//' -e 's/(digest: [^)]*)/(digest)/' \
              -e 's/ *||[0-9]*$//' \
        | sed 's/^/    /'
}

on_r1() {               # -- the verdict of 'test-b.sh', as the host 'r1' gave it
    python3 - <<'END'
import dataclasses
from hwut.engine.bookkeeper import revision_record as record
path = "TEST/BOOK/hwut-verdicts.csv"
line_list = []
for line in record.read(path, "TEST").line_list:
    if line.test == "test-b.sh":
        cell_list = dataclasses.replace(line, env="box,r1").cell_list()
        line = record.CLine(*cell_list, record.check_of("TEST", cell_list))
    line_list.append(line)
record.write(path, record.line_db_of(line_list))
END
}

four() {                # <module> <args...> -- the face under each word
    module=$1; shift
    face "$module" --toolbox box "$@"
    face "$module" --exclude-toolbox box.shell "$@"
    face "$module" --host r1 "$@"
    face "$module" --exclude-host r1 "$@"
}

python3 -m hwut.services.run --plain > /dev/null 2>&1
on_r1

case "$1" in
    takes)
        face run --toolbox box --plain --deterministic --jobs=1 --no-store
        face run --exclude-toolbox box.shell --plain --deterministic --jobs=1 --no-store
        face run --host local --plain --deterministic --jobs=1 --no-store
        on_r1
        face plan --toolbox box
        face plan --exclude-toolbox box
        four report --plain
        four lib.report.list
        for word in "--toolbox box" "--exclude-toolbox box" "--host r1" \
                    "--exclude-host r1"; do
            rm -f HWUT_ROOT/labels.txt
            face lib.labels.create $word named
        done
        four accept
        four lib.sanitize.propose -o proposal.txt
        (cd TEST && face lib.run.play --toolbox box test-a.sh
                    face lib.run.play --toolbox box test-b.sh)
        echo "SUCCESS: every face that takes a wish takes them."
        ;;
    refused)
        for word in "--toolbox shell" "--exclude-toolbox bx" "--toolbox local" \
                    "--exclude-toolbox local"; do
            face run $word --plain --deterministic --jobs=1
            face lib.report.list $word
        done
        face run --host r1 --plain --deterministic --jobs=1
        face run --exclude-host r1 --plain --deterministic --jobs=1
        face run --exclude-host local --plain --deterministic --jobs=1
        for word in "-p box" "--exclude-platform box" --exclude-local \
                    --requires=box --tools=box; do
            face lib.report.list $word
        done
        face execute --toolbox box build
        echo "SUCCESS: refused by name, the way said."
        ;;
esac
echo "<hwut-end>"
