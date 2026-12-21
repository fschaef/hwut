#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:   "hwucon.to.<name>, hwucon.from.<name>: json, toml, xml, hocon"
#     choices: ["to", "to-refused", "from-json", "from-toml", "from-xml",
#               "from-hocon", "hocon-refused", "hocon-relation",
#               "hocon-value", "round", "keys", "variants", "usage"]
# }
#
# ---------------------------------------------------------------------------
# README section 15, rulings of 2026-12-20: 'to' writes the COOKED values;
# a text that does not convert writes NOTHING and names, for each thing not
# covered, the command line option that helps.
#
# to              one HWUCON text in each of the four formats
# to-refused      a faulty text; an integer JSON's readers round; a null
#                 TOML has not; a character XML admits nowhere -- each
#                 refused, then written as its option says
# from-json       a document read; twice a key, a list as the document, a
#                 number beyond HWUCON's -- refused, then as the options say
# from-toml       tables and arrays; a date refused, then '--date=string'
# from-xml        the document 'hwucon.to.xml' writes; another refused
# from-hocon      what both languages share, written HWUCON's way; the
#                 comments carried
# hocon-refused   everything HOCON DOES, each refused by name with its option
# hocon-relation  '--substitution=relation': templates and expressions, the
#                 keys named as HWUCON finds them; what has no relation
# hocon-value     '--substitution=value' and the other cooking options
# round           to <name>, from <name>: the same cooked tree, four times
# keys            the empty key, which no HWUCON text states, '--key';
#                 "include" written in quotes (H-40); control characters
# variants        a text with '@OS.WINDOWS { }' sections: refused without
#                 '--variant' (H-74), then read for OS.WINDOWS, for OS.LINUX
#                 (which no section answers: a warning), for none; two of
#                 one namespace and an undeclared one refused
# usage           the command line not understood: exit 2
# ---------------------------------------------------------------------------
HERE=$(cd "$(dirname "$0")" && pwd)
BIN="$HERE/../bin"
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
cd "$WORK" || exit 1

run() {         # <face> <args...>: the call, what it says, its exit status
    local face=$1; shift
    echo "\$ $face $*"
    "$BIN/$face" "$@" > out.txt 2> err.txt
    local status=$?
    sed 's/^\(.\)/    \1/' out.txt
    sed 's/^/    stderr: /' err.txt
    echo "    [exit $status]"
}

cat > rig.conf <<'TEXT'
# the rig
given { root: "/opt/rig", base: 0x4000_0000 }
title: $"{root} probe"          # a template, filled
hsync: !{ {base} + 0x10 }
"test-a.py" { choices: ["a", "b"], ratio: 0.5, on: true }
caps.platform.local { timeout_sec: 30 }
list: [ { x: 1 }, [1, 2], "tab\there", "a < b & c" ]
TEXT

cat > app.hocon <<'TEXT'
// an application
{
  include "base.conf"
  app {
    name = demo                 # an unquoted string
    home = "/opt/"${app.name}
    log  = ${app.home}/log
    port = 8080
    next = ${app.port}
    path = [ /bin, /usr/bin ]
    path += /opt/bin
    user = ${?USER}
  }
  app.port = 9090

  # the flags
  flags = [ ${app.port}, true ]
}
TEXT

case "$1" in
to)
    for name in json toml xml hocon; do run hwucon.to.$name rig.conf; done ;;
to-refused)
    printf 'a = 1\nb: yes\n' > faulty.conf
    run hwucon.to.json faulty.conf
    printf 'big: 0x7FFF_FFFF_FFFF_FFFF\nsmall: 9007199254740992\n' > big.conf
    run hwucon.to.json big.conf
    run hwucon.to.json --big-integer=number big.conf
    run hwucon.to.json --big-integer=string big.conf
    printf 'a: null\nlist: [1, null, 2]\nb { c: null }\n' > null.conf
    run hwucon.to.toml null.conf
    run hwucon.to.toml --null=omit null.conf
    run hwucon.to.toml --null=string null.conf
    printf 'bell: "\007"\n' > bell.conf
    run hwucon.to.xml bell.conf
    run hwucon.to.xml --unwritable=drop bell.conf
    run hwucon.to.xml --unwritable=mark bell.conf
    run hwucon.to.hocon bell.conf ;;
from-json)
    printf '{"title": "T", "n": [1, 2.5, true, null], "caps": {"platform": {"local": {"timeout_sec": 30}}}, "test-a.py": {"k": "a\\"b"}, "e": {}, "l": []}\n' > a.json
    run hwucon.from.json a.json
    printf '{"a": 1, "a": 2, "big": 18446744073709551616, "f": 1e999, "x": NaN}\n' > b.json
    run hwucon.from.json b.json
    run hwucon.from.json --duplicate=last --big-integer=string --non-finite=null b.json
    run hwucon.from.json --duplicate=first --big-integer=float --non-finite=string b.json
    printf '[1, 2]\n' > c.json
    run hwucon.from.json c.json
    run hwucon.from.json --root=items c.json
    printf '{"a": \n' > d.json
    run hwucon.from.json d.json ;;
from-toml)
    printf 'title = "T"\nports = [8001, 8002]\n\n[owner]\nname = "x y"\n\n[servers.alpha]\nip = "10.0.0.1"\n\n[[fruit]]\nname = "apple"\n\n[[fruit]]\nname = "pear"\n' > a.toml
    run hwucon.from.toml a.toml
    printf 'born = 1979-05-27T07:32:00Z\nx = inf\n' > b.toml
    run hwucon.from.toml b.toml
    run hwucon.from.toml --date=string --non-finite=string b.toml
    printf 'a = \n' > c.toml
    run hwucon.from.toml c.toml ;;
from-xml)
    "$BIN/hwucon.to.xml" rig.conf > rig.xml
    run hwucon.from.xml rig.xml
    printf '<config><title>T</title></config>\n' > other.xml
    run hwucon.from.xml other.xml
    printf '<hwucon><entry key="a"><number>1</number></entry><entry key="b"><integer>x</integer></entry><item/></hwucon>\n' > bad.xml
    run hwucon.from.xml bad.xml
    printf '<hwucon><entry key="a">\n' > broken.xml
    run hwucon.from.xml broken.xml ;;
from-hocon)
    cat > plain.hocon <<'TEXT'
# what both languages share

server {
    host = localhost            # unquoted: a string
    port : 8080
    timeout = 10 seconds
    "log.dir" = /var/log
    tls.enabled = true
    tls.ciphers = [ "a", "b" ]
}
// a text of several lines
motd = """one
two"""
path = "C:\\data\u00e9"
server { retries = 3 }
"include" = "a key, in quotes"
empty = {}
# the end
TEXT
    run hwucon.from.hocon plain.hocon ;;
hocon-refused)
    run hwucon.from.hocon app.hocon
    printf 'a = c++\n' > syntax.hocon
    run hwucon.from.hocon syntax.hocon
    printf '[1, 2]\n' > list.hocon
    run hwucon.from.hocon list.hocon
    run hwucon.from.hocon --root=items list.hocon
    printf 'a = ${b}\nb = ${a}\n' > circle.hocon
    run hwucon.from.hocon --substitution=value circle.hocon ;;
hocon-relation)
    run hwucon.from.hocon --include=key --substitution=relation --unresolved=string --append=value --duplicate=last app.hocon
    printf 'l = [1]\nm = ${l}\nf = 1.5\ng = ${f}\nt = true\nu = "is "${t}\n' > kind.hocon
    run hwucon.from.hocon --substitution=relation kind.hocon
    printf 'a = ${b}\nb = "below"\nx = "outer"\no { x = "nearer", y = ${x} }\n"k 1" = "q"\nh = ${"k 1"}/z\n' > place.hocon
    run hwucon.from.hocon --substitution=relation place.hocon
    run hwucon.from.hocon --substitution=value place.hocon ;;
hocon-value)
    run hwucon.from.hocon --include=comment --substitution=value --unresolved=omit --append=value --duplicate=last app.hocon
    printf 'path = "/bin"\npath = ${path}":/usr/bin"\nbase { a = 1 }\nmore = ${base} { b = 2 }\nl = [1] [2]\nn = ${l} [3]\n' > join.hocon
    run hwucon.from.hocon --substitution=value join.hocon ;;
round)
    "$BIN/hwucon.to.hocon" rig.conf > cooked.conf
    for name in json toml xml hocon; do
        "$BIN/hwucon.to.$name" rig.conf > rig.$name && "$BIN/hwucon.from.$name" rig.$name > back.conf \
            && "$BIN/hwucon.to.json" back.conf > back.json && "$BIN/hwucon.to.json" cooked.conf > cooked.json
        python3 - "$name" <<'PY'
import json, sys
a, b = json.load(open("cooked.json")), json.load(open("back.json"))
print("%-5s the same values: %s; the same order: %s"
      % (sys.argv[1], a == b, json.dumps(a) == json.dumps(b)))
PY
    done ;;
keys)
    printf '{"include": 1, "": 2, "given": 3, "a b": 4, "c.d": 5, "true": 6, "private": 7}\n' > k.json
    run hwucon.from.json k.json
    run hwucon.from.json --key =none k.json
    run hwucon.from.json --key =include k.json
    printf '{"s": "a\\rb\\u0001c"}\n' > ctl.json
    printf '{"s": "a\\u0002b\\u0001c"}\n' > ctl2.json
    run hwucon.from.json ctl.json
    run hwucon.from.json --control=drop ctl.json
    run hwucon.from.json --control=keep ctl.json
    run hwucon.from.json ctl2.json
    "$BIN/hwucon.from.json" --control=keep ctl2.json \
        | python3 -c 'import sys; print("    --control=keep writes", repr(sys.stdin.read()))' ;;
variants)
    cat > os.conf <<'TEXT'
variants [ @OS [ WINDOWS, LINUX, MACOS ] ]
env { PYTHON: "python3"
      shell:   "sh"
      command: $"{PYTHON} -m hwut"
      @OS.WINDOWS { PYTHON: "python" }
      @OS.MACOS   { shell: "zsh" } }
TEXT
    run hwucon.to.json os.conf
    run hwucon.to.json --variant=OS.WINDOWS os.conf
    run hwucon.to.toml --variant=OS.LINUX os.conf
    run hwucon.to.hocon --variant=none os.conf
    run hwucon.to.json --variant=OS.WINDOWS --variant=OS.LINUX os.conf
    run hwucon.to.json --variant=OS.BSD os.conf ;;
usage)
    #  argparse words these itself, differently from version to version:
    #  the status is what is held.
    for call in "hwucon.to.json --null=omit rig.conf" \
                "hwucon.from.hocon --substitution=cook app.hocon" \
                "hwucon.from.json --key a= rig.conf" \
                "hwucon.to.json --help"; do
        "$BIN"/$call > /dev/null 2>&1
        echo "\$ $call    [exit $?]"
    done
    run hwucon.to.json no-such-file.conf
    run hwucon.to.json -o written.json rig.conf
    head -3 written.json ;;
*)  echo "no such choice: $1"; exit 1 ;;
esac

#  THE STREAM COMPLETED (R-70).
echo "<hwut-end>"
