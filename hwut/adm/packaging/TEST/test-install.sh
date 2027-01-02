#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:    "Installing hwut: each form from nothing to a green demonstration"
#     requirements: ["delivery.wheel_installs"]
#     choices {
#         wheel { requirements: ["delivery.wheel_installs", "delivery.demo_green", "delivery.one_version"] }
#         pipx  { requirements: ["delivery.pipx_installs", "delivery.demo_green", "delivery.one_version"] }
#         deb-debian { requirements: ["delivery.deb_installs", "delivery.deb_removes", "delivery.demo_green", "delivery.one_version"] }
#         deb-ubuntu { requirements: ["delivery.deb_installs", "delivery.deb_removes", "delivery.demo_green", "delivery.one_version"] }
#         image      { requirements: ["delivery.image_runs", "delivery.image_owner", "delivery.demo_green", "delivery.one_version"] }
#     }
#     tolerance { eq_pattern: ["[0-9]+\\.[0-9]+ \\[sec\\]"] }
#     #  the image of a distribution is written in one piece, some 50 to 150 MB
#     caps { timeout_sec: 900, file_size_mb: 1024, disk_mb: 4096 }
# }
#
# ---------------------------------------------------------------------------
#
# EACH FORM, FROM NOTHING (adm/WORK/spec/24, section 4): built from this
# tree by 'adm/packaging/build.py', installed where nothing of hwut stands,
# and asked what the book shows -- the version, the faces on PATH,
# 'hwut.help', and the demonstration's RESULTS line.
#
#     wheel   a fresh virtual environment, 'pip install <wheel>'
#     pipx    'pipx install <wheel>', PATH holding pipx's directory and
#             the system's alone
#     deb-debian, deb-ubuntu
#             a fresh container of Debian stable ('debian:13') or Ubuntu
#             LTS ('ubuntu:24.04'): 'apt-get install ./hwut_<v>_all.deb
#             ./python3-hwucon.deb', the latter from the release of
#             hwucon, the other requirements from the distribution; asked; then 'apt-get
#             remove hwut', and every file named '*hwut*' left counted.
#             Podman, or docker; the distribution's mirrors reached.
#     image   'build.py image': the runtime image, then everything from
#             outside -- nothing of hwut on the host: 'hwut.help', the
#             demonstration written and run in the mounted directory, and
#             the owner of what the run wrote there
#
# NOT IN THE CENSUS: it fetches the dependencies from PyPI, and the later
# forms need a container engine. The page carries the label 'x/release'
# ('HWUT_ROOT/labels.txt'), exclusive: its cases run only where that label
# is named (intend/70). The release names it ('publish.yml'):
#
#     hwut.run --label x/release
#
# WHAT MOVES WITH EVERY RELEASE IS HELD AGAINST THE TREE, not written as a
# number: the version, the count of the faces ('against_tree'). The count of
# the demonstration's cases is '<n>', and never 0. MEASURED 2027-01-02: the
# GOOD files of 'wheel' and 'pipx' said 2.0.0 and 55 faces, 2.0.0a5 has 74;
# nobody had run the page since, and the next release would have stopped at
# its own number.
# WHAT A BUILDER OR AN ENGINE TALKS goes into a file; where the step fails,
# its last lines stand in the output ('step').
#
# A MISSING TOOL IS A MISSING PRECONDITION, said as one: the choice goes
# red, never green unasked.
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
HWUT=$(cd "$HERE/../../.." && pwd)
unset NO_COLOR CI PYTHONPATH

WORK=$(mktemp -d /tmp/hwut-install.XXXXXX)
trap 'rm -rf "$WORK"' EXIT

need() {                #  <program>: said and ended where it is absent
    command -v "$1" > /dev/null 2>&1 && return 0
    echo "MISSING PRECONDITION: '$1' is not on PATH"
    exit 0
}

step() {                #  <name> <command...>: stdout passed on, its talk kept;
                        #  where it fails: said, with its last lines
    local name=$1 status; shift
    "$@" 2> "$WORK/talk.txt"; status=$?
    [ $status = 0 ] && return 0
    echo "FAILED:       $name, status $status"
    tail -5 "$WORK/talk.txt" | sed "s#$WORK#<work>#g; s/^/    /"
    return $status
}

built() {               #  <form>: what 'build.py' built into $WORK/dist
    step "build $1" python3 "$HWUT/adm/packaging/build.py" "$1" "$WORK/dist" \
         > "$WORK/built.txt" || { cat "$WORK/built.txt"; return 1; }
    BUILT=$(sed -n 's/^BUILT: //p' "$WORK/built.txt")
}

against_tree() {        #  what moves with a release, held against the tree
    local version faces
    version=$(cd "$HWUT" && python3 -c 'from adm import version; print(version.string)')
    faces=$(cd "$HWUT/adm/packaging" && python3 -c 'import build; print(len(build.face_module_db()))')
    sed -e "s/${version//./\\.}/<version>/g" \
        -e "s/^faces:        $faces /faces:        as many as the tree /" \
        -e 's/^RESULTS: [1-9][0-9]* ok/RESULTS: <n> ok/' \
        -e 's/hold [1-9][0-9]* case/hold <n> case/'
}

asked() {               #  what the book shows, by the faces on PATH --
                        #  'hwut.pype.py' is none: a second name, for Windows
    echo "version:      $(hwut.about --version)"
    echo "faces:        $(compgen -c hwut | grep -E '^hwut(\.|$)' | grep -v '\.py$' | sort -u | wc -l) on PATH"
    echo "hwut.dev.*:   $(compgen -c hwut.dev. | wc -l) on PATH"
    hwut.support python "$WORK/demo" > "$WORK/support.txt" 2>&1
    cd "$WORK/demo/TEST"
    hwut.help > "$WORK/help.txt" 2>&1
    echo "hwut.help:    status $?, $(head -1 "$WORK/help.txt")"
    hwut --plain 2>&1 | grep '^RESULTS'
}

#  INSIDE A FRESH CONTAINER: the package installed, asked, removed.
inside() {
    export DEBIAN_FRONTEND=noninteractive WORK=/tmp/asked
    mkdir -p "$WORK"
    apt-get update -qq > /dev/null 2>&1
    apt-get install -y -qq /work/dist/hwut.deb /work/dist/python3-hwucon.deb > "$WORK/apt.txt" 2>&1
    status=$?
    echo "installed:    status $status, hwut_<version>_all.deb"
    if [ $status != 0 ]; then tail -8 "$WORK/apt.txt" | sed 's/^/    /'; return; fi
    (asked)
    apt-get remove -y -qq hwut > "$WORK/apt.txt" 2>&1
    echo "removed:      status $?"
    rm -rf "$WORK"
    left=$(find / -xdev \( -path /proc -o -path /work -o -path /tmp \) -prune \
                -o -iname '*hwut*' -print 2>/dev/null | wc -l)
    echo "left behind:  $left file(s) named '*hwut*'"
}

in_container() {        #  <image>: the deb built, installed in a fresh <image>
    engine_answering
    mkdir -p "$WORK/dist"
    built deb || return
    mv "$BUILT" "$WORK/dist/hwut.deb"
    step "fetch python3-hwucon" python3 "$HWUT/adm/packaging/build.py" hwucon-deb \
         "$WORK/dist" > "$WORK/fetched.txt" || { cat "$WORK/fetched.txt"; return; }
    step "pull $1" sh -c '"$0" pull --quiet "$1" > /dev/null' "$ENGINE" "$1" \
         || return
    { declare -f asked inside; echo inside; } > "$WORK/inside.sh"
    "$ENGINE" run --rm -v "$WORK":/work:Z "$1" bash /work/inside.sh
}

engine_answering() {    #  the engine that answers, or the precondition said
    ENGINE=$(command -v podman || command -v docker)
    if [ -z "$ENGINE" ] || ! "$ENGINE" info > /dev/null 2>&1; then
        echo "MISSING PRECONDITION: no container engine answers (podman, docker)"
        exit 0
    fi
}

image_asked() {         #  the image from outside, the host holding no hwut
    engine_answering
    built image || return
    TAG=$BUILT
    echo "built:        $TAG"
    #  THE CALLER OWNS WHAT THE RUN WRITES: podman maps the caller in,
    #  docker is told the caller.
    case "$ENGINE" in
        *podman) AS="--userns=keep-id"; MOUNT="$WORK/mounted:/work:Z" ;;
        *)       AS="--user=$(id -u):$(id -g)"; MOUNT="$WORK/mounted:/work" ;;
    esac
    mkdir -p "$WORK/mounted"
    run() { "$ENGINE" run --rm "$AS" -v "$MOUNT" -w /work "$TAG" "$@"; }
    echo "version:      $(run hwut.about --version)"
    echo "faces:        $(run bash -c 'compgen -c hwut | grep -E "^hwut(\.|$)" | grep -v "\.py$" | sort -u | wc -l') in the image"
    run hwut.help > "$WORK/help.txt" 2>&1
    echo "hwut.help:    status $?, $(head -1 "$WORK/help.txt")"
    run hwut.support python /work/demo > "$WORK/support.txt" 2>&1
    run bash -c 'cd /work/demo/TEST && hwut --plain' 2>&1 | grep '^RESULTS'
    foreign=$(find "$WORK/mounted" ! -user "$(id -u)" | wc -l)
    echo "written:      $(find "$WORK/mounted" | wc -l | sed 's/[0-9]*/<n>/') entries, $foreign not the caller's"
}

one_form() {            #  <choice>
case "$1" in
    wheel)
        need python3
        built wheel || exit 0
        WHEEL=$BUILT
        python3 -m venv "$WORK/venv"
        "$WORK/venv/bin/pip" install --quiet "$WHEEL" > "$WORK/pip.txt" 2>&1
        echo "installed:    status $?, $(basename "$WHEEL")"
        PATH="$WORK/venv/bin:/usr/bin:/bin" asked ;;
    pipx)
        need python3
        need pipx
        built wheel || exit 0
        WHEEL=$BUILT
        export PIPX_HOME="$WORK/pipx" PIPX_BIN_DIR="$WORK/pipx-bin"
        pipx install "$WHEEL" > "$WORK/pipx.txt" 2>&1
        echo "installed:    status $?, $(basename "$WHEEL")"
        PATH="$WORK/pipx-bin:/usr/bin:/bin" asked ;;
    deb-debian)
        need python3; need dpkg-deb
        in_container docker.io/library/debian:13 ;;
    deb-ubuntu)
        need python3; need dpkg-deb
        in_container docker.io/library/ubuntu:24.04 ;;
    image)
        need python3; need dpkg-deb
        image_asked ;;
    *)
        echo "choices: wheel, pipx, deb-debian, deb-ubuntu, image"; exit 1 ;;
esac
}

one_form "$1" | against_tree
echo "<hwut-end>"
