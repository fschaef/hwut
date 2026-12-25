#! /bin/bash
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#
# @hwut {
#     title:   "hwucon.to.<name>, hwucon.from.<name>: json, toml, xml, hocon, csv"
#     choices {
#         to             {}
#         to-refused     {}
#         from-json      {}
#         from-toml      {}
#         from-xml       {}
#         from-hocon     {}
#         hocon-refused  {}
#         hocon-relation {}
#         hocon-value    {}
#         round          {}
#         keys           {}
#         "variants"     {}
#         usage          {}
#         fold         { requirements: ["test_writing_support.python.hwucon_written_folded"] }
#         from-csv     { requirements: ["test_writing_support.python.hwucon_from_csv"] }
#         csv-refused  { requirements: ["test_writing_support.python.hwucon_from_csv"] }
#         to-csv       { requirements: ["test_writing_support.python.hwucon_to_csv"] }
#     }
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
# fold            elements of one kind are written as a folded table, from
#                 every format (H-88); what is not of one kind, and why; a
#                 table in every other format, HOCON without one
# from-csv        the first line the columns, a cell TEXT unless the caller
#                 names its column (H-89)
# csv-refused     what is no table with a name and one kind of line
# to-csv          a list of objects, objects with names; what is no table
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
fold)
    cat > kind.json <<'TEXT'
{"address": {"Heinz":  {"street": "Normalstreet", "zip": 89123, "country": "West Carolina"},
             "Otto":   {"street": "Otherstreet",  "country": "East Cologne", "zip": 64021},
             "a b/c":  {"street": "", "zip": null, "country": "-"}},
 "person":  [{"name": "Gerald", "given": 1, "x.y": [1, [2]]}, {"name": "Claire", "given": 2, "x.y": []}],
 "deep":    {"er": [{"in": [{"a": 1, "b": 2}, {"a": 3, "b": 4}]}]}}
TEXT
    run hwucon.from.json kind.json
    "$BIN/hwucon.from.json" kind.json > kind.conf
    for name in json toml xml hocon; do
        "$BIN/hwucon.to.$name" --variant=none $([ $name = toml ] && echo --null=string) kind.conf > kind.$name
        "$BIN/hwucon.from.$name" kind.$name > "from-$name.conf"
        echo "from.$name: $(grep -c ' \[ .* \]\(:\| {\)' "from-$name.conf") tables"
    done
    run hwucon.to.hocon kind.conf
    cat > other.json <<'TEXT'
{"one element":       [{"a": 1, "b": 2}],
 "one member":        [{"a": 1}, {"a": 2}],
 "a member missing":  [{"a": 1, "b": 2}, {"a": 1}],
 "no objects":        [[1, 2], [3, 4]],
 "a cell an object":  [{"a": 1, "b": {"c": 1}}, {"a": 1, "b": {"c": 2}}],
 "a row too long":    [{"a": "0123456789012345678901234567890123456789", "b": "0123456789012345678901234567890123456789"}, {"a": "", "b": ""}],
 "too long below each other": [{"a": "0123456789012345678901234567890123456789", "b": ""}, {"a": "", "b": "0123456789012345678901234567890123456789"}]}
TEXT
    run hwucon.from.json other.json
    cat > comment.hocon <<'TEXT'
root = "/opt"
# comments around the rows stay
tool {
    # the compiler
    cc { exe = "gcc", call = ${tool.cc.exe}" -c" }   # as usual
    ld { exe = "ld",  call = ${tool.ld.exe}" -o" }
}
order {
    cc { exe = "gcc", call = ${order.cc.exe}" -c" }
    ld { call = "ld", exe = "ld" }
}
inside {
    a { x = 1     # why one
        y = 2 }
    b { x = 3, y = 4 }
}
TEXT
    run hwucon.from.hocon --substitution=relation comment.hocon ;;
from-csv)
    printf 'id,zip,name,x.y\r\n1,01067,"Dresden, Mitte",\r\n-2,,"two\nlines, a ""quote""",z\r\n' > a.csv
    run hwucon.from.csv --root=place a.csv
    run hwucon.from.csv --root=place --integer=id,zip --empty=null a.csv
    printf 'n;f;ok\n1;.5;true\n2;1e3;false\n' > b.csv
    run hwucon.from.csv --root=t --delimiter=semicolon --integer=n --float=f --boolean=ok b.csv
    printf 'a,,b\n1,2,3\n' > c.csv
    run hwucon.from.csv --root=t --key =between c.csv
    run hwucon.from.csv --root=t b.csv
    printf 'a,b\n' > head.csv
    run hwucon.from.csv --root=t head.csv
    printf 'a\n1\n\n' > one.csv
    run hwucon.from.csv --root=t one.csv
    printf '\xef\xbb\xbfa\tb\n1\t2\n' > tab.csv
    run hwucon.from.csv --root=t --delimiter=tab tab.csv
    "$BIN/hwucon.from.csv" --root=place --integer=id a.csv > a.conf
    run hwucon.to.csv a.conf ;;
csv-refused)
    printf 'id,zip\n1,01067\n2\n3,x\n,4\n' > a.csv
    run hwucon.from.csv a.csv
    run hwucon.from.csv --root=t --integer=id,zip,size --float=id a.csv
    printf 'a,a,\n1,2,3\n' > head.csv
    run hwucon.from.csv --root=t head.csv
    printf 'a;b\n1;2,5\n' > semicolon.csv
    run hwucon.from.csv --root=t semicolon.csv
    printf 'a,b\n1,"2\n' > open.csv
    run hwucon.from.csv --root=t open.csv
    printf 'n\n99999999999999999999\n' > big.csv
    run hwucon.from.csv --root=t --integer=n big.csv
    : > empty.csv
    run hwucon.from.csv --root=t empty.csv ;;
to-csv)
    cat > t.conf <<'TEXT'
person [ name, age, ok, ratio, note ]: [
    [ "Gerald",   41, true,  0.5, "a, b" ]
    [ "Claire", 0x2A, false, 1.0, "say \"x\"\nand y" ]
]
address { "Heinz" { zip: "01067", city: "Ulm" }
          "Otto"  { city: "Bonn", zip: null } }
gap:   [ { a: 1, b: 2 }, { a: 1 } ]
more:  [ { a: 1 }, { a: 1, b: 2 } ]
lists: [ { a: [1] } ]
plain: 1
none:  [ ]
TEXT
    run hwucon.to.csv t.conf
    run hwucon.to.csv --root=person t.conf
    run hwucon.to.csv --root=address t.conf
    run hwucon.to.csv --root=address --row-name=who t.conf
    run hwucon.to.csv --root=address --row-name=who --null=empty --delimiter=semicolon t.conf
    run hwucon.to.csv --root=address --row-name=zip --null=string t.conf
    for key in gap more lists plain none nowhere; do
        run hwucon.to.csv --root=$key t.conf
    done ;;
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
