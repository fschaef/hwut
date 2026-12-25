/* @hwut {
 *     title:      "HWUCON parser: folded tables"
 *     build      { framework: "make", target: "%.exe" }
 *     choices {
 *         reads      { requirements: ["test_writing_support.cpp.hwucon_tables"] }
 *         "variants" { requirements: ["test_writing_support.cpp.hwucon_tables"] }
 *         faults     { requirements: ["test_writing_support.cpp.hwucon_tables"] }
 *     }
 *     interactive: true
 * }
 *
 * SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
 * _____________________________________________________________________________
 *
 * PURPOSE: FOLDED TABLES, the one subject of this page (ruled 2026-12-25:
 *          tests are grouped by subject, in every language): the C++ port of
 *          'python/TEST/test-tables.py', choice for choice, held against its
 *          GOOD files by '.link'.
 * _____________________________________________________________________________
 */
#include <cstdio>
#include <cstring>
#include <set>
#include <string>
#include <vector>
#include "hwut_runner.hpp"
#include "hwucon.hpp"


static void banner(const std::string& label) { std::printf("\n--- %s ---\n", label.c_str()); }

static std::vector<hwucon::SourceLine>
lines(const std::string& text, int line_offset = 0, int column_offset = 0)
/* RETURN: 'text' split at every newline (an ending one gives a last, empty
 *         line, as Python's 'split'), offsets applied uniformly.          */
{
    std::vector<hwucon::SourceLine> result;
    size_t                         begin = 0;
    while( true ) {
        size_t end = text.find('\n', begin);
        result.push_back({ text.substr(begin, end == std::string::npos ? std::string::npos : end - begin),
                           (int)result.size() + 1 + line_offset, column_offset });
        if( end == std::string::npos ) return result;
        begin = end + 1;
    }
}

static void
show(const hwucon::Node& node, int indent = 0)
/* RETURN: nothing; the annotated tree is printed, positions included.     */
{
    std::string pad(4 * (size_t)indent, ' ');
    switch( node.kind() ) {
    case hwucon::Node::OBJECT:
        std::printf("%s{ at %s\n", pad.c_str(), node.position().to_string().c_str());
        for(const auto& entry : node.entry_list()) {
            std::printf("%s  key '%s' at %s ->\n", pad.c_str(), entry.key.c_str(), entry.key_position.to_string().c_str());
            show(entry.node, indent + 1);
        }
        std::printf("%s}\n", pad.c_str());
        break;
    case hwucon::Node::LIST:
        std::printf("%s[ at %s\n", pad.c_str(), node.position().to_string().c_str());
        for(const auto& item : node.item_list()) show(item, indent + 1);
        std::printf("%s]\n", pad.c_str());
        break;
    default:
        std::printf("%s%s (%s) at %s\n", pad.c_str(), node.value_repr().c_str(), node.type_name().c_str(),
                    node.position().to_string().c_str());
    }
}

static void
run(const std::string& label, const std::string& text, int line_offset = 0, int column_offset = 0)
/* RETURN: nothing; 'text' is parsed, its tree and faults printed.         */
{
    banner(label);
    auto [document, fault_list] = hwucon::parse(lines(text, line_offset, column_offset), "f.hocon");
    show(document);
    for(const auto& fault : fault_list) std::printf("FAULT %s\n", fault.to_string().c_str());
}

typedef std::set<std::string> Names;

static std::string
joined(const std::vector<std::string>& name_list, const std::string& none)
/* RETURN: the names with ', ' between them; 'none' where there are none.   */
{
    std::string result;
    for(const auto& name : name_list) result += (result.empty() ? "" : ", ") + name;
    return result.empty() ? none : result;
}

static std::string
joined(const Names& name_set, const std::string& none)
{ return joined(std::vector<std::string>(name_set.begin(), name_set.end()), none); }

static void
run_for(const std::string& label, const std::string& text, const hwucon::Reading& reading)
/* RETURN: nothing; as 'run', 'text' read for 'reading'.                    */
{
    auto [document, fault_list] = hwucon::parse(lines(text), "f.hocon", reading);
    banner(label + joined(reading.variant_set, "no variant"));
    show(document);
    for(const auto& fault : fault_list) std::printf("FAULT %s\n", fault.to_string().c_str());
}

static hwucon::Reading
reading_for(const Names& name_set, Names* triggered = nullptr)
/* RETURN: the reading for the variants 'name_set'.                         */
{ hwucon::Reading reading; reading.variant_set = name_set; reading.triggered = triggered; return reading; }

static const std::string TABLE_TEXT =
    "variants [ @OS [ LINUX, WINDOWS ], @T [ TCP ] ]\n"
    "given { root: \"/opt\", one: 1, base: [ \"-g\" ] }\n"
    "address [ street, house_number, zip, country ] {\n"
    "    \"Heinz\": [ \"Normalstreet\", 5,    89123, \"West Carolina\" ]\n"
    "    \"Otto\":  [ \"Otherstreet\",  4711, 64021, \"East Cologne\"  ]\n"
    "}\n"
    "person [ name, parents ]: [\n"
    "    [ \"Gerald\", \"Erwin&Marry\"  ]\n"
    "    [ \"Claire\", \"Klaus&Martha\" ]\n"
    "]\n"
    "line [ a, b ]: { r: [ 1, 2 ], s: [ 3, 4 ] }\n"
    "wide [ a      # the first\n"
    "       b ] {\n"
    "    r: [ 1,    # one\n"
    "         \"\303\274\" ]   // two\n"
    "}\n"
    "kind [ dir, log, n, m, flags, sub, none ] {\n"
    "    r: [ \"rig\", $\"{root}/{dir}/log\", 0x10, !{ {n} + {one} }, ~[ {base}, \"-c\" ], { x: 1, y: [ 2 ] }, null ]\n"
    "}\n"
    "name [ \"a.b\", c.d, c.e, \"given\" ] {\n"
    "    x.y:   [ 1, 2, 3, 4 ]\n"
    "    \"x.y\": [ 5, 6, 7, 8 ]\n"
    "}\n"
    "more [ a ] { r: [ 1 ] }\n"
    "more [ b ] { r: [ 2 ] }\n"
    "more { r { c: 3 }, s: 4 }\n"
    "empty [ a ] { }\n"
    "none [ a ]: [ ]\n"
    "deep { y.z [ a ] { r: [ 1 ] } }\n"
    "tool [ exe, call ] {\n"
    "    cc: [ \"gcc\", $\"{exe} -c\" ]\n"
    "    ld: [ \"ld\",  $\"{exe} -o\" ]\n"
    "}\n"
    "box {\n"
    "    @OS.WINDOWS { early { cc { exe: \"cl\" } } }\n"
    "    early [ exe, call ] {\n"
    "        cc: [ \"gcc\", $\"{exe} -c\" ]\n"
    "    }\n"
    "}\n"
    "both [ exe, n ] {\n"
    "    cc: [ \"gcc\", 1 ]\n"
    "    ld: [ \"ld\",  2 ]\n"
    "}\n"
    "nest [ exe, n ] { cc: [ \"gcc\", 1 ] }\n"
    "rows [ a, b ]: [ [ 1, 2 ], [ 3, 4 ] ]\n"
    "cell [ a, sub ] {\n"
    "    r: [ 1, { x: 1\n"
    "              @OS.WINDOWS { x: 2 } } ]\n"
    "}\n"
    "@OS.WINDOWS {\n"
    "    tool { cc { exe: $\"{exe}.exe\" } }\n"
    "    both [ exe ] {\n"
    "        cc: [ \"cl\" ]\n"
    "        ld: [ $\"{exe}.exe\" ]\n"
    "    }\n"
    "    nest { cc { exe: \"cl\", n: 2 } }\n"
    "    @T.TCP { nest { cc { n: 3 } } }\n"
    "    rows [ a, b ]: [ [ 5, 6 ] ]\n"
    "}\n"
    "end: true\n";

static const std::string TABLE_FAULT_TEXT =
    "variants [ @OS [ LINUX, WINDOWS ] ]\n"
    "# a column twice\n"
    "t01 [ a, a ] {\n"
    "  r: [ 1, 2 ]\n"
    "  s: [ 3, 4 ]\n"
    "}\n"
    "ok01: true\n"
    "# two columns, one member\n"
    "t02 [ a, a.b ] {\n"
    "  r: [ 1, 2 ]\n"
    "}\n"
    "ok02: true\n"
    "# the same, the longer first\n"
    "t03 [ a.b.c, a.b ] {\n"
    "  r: [ 1, 2 ]\n"
    "}\n"
    "ok03: true\n"
    "# a column that is no path\n"
    "t04 [ a..b, c ] {\n"
    "  r: [ 1, 2 ]\n"
    "}\n"
    "ok04: true\n"
    "# a word of the language\n"
    "t05 [ given, b ] {\n"
    "  r: [ 1, 2 ]\n"
    "}\n"
    "ok05: true\n"
    "# junk behind a column\n"
    "t06 [ a \"b\", c ] {\n"
    "  r: [ 1, 2 ]\n"
    "}\n"
    "ok06: true\n"
    "# no column\n"
    "t07 [ ] {\n"
    "  r: [ ]\n"
    "}\n"
    "ok07: true\n"
    "# a cell missing\n"
    "t08 [ a, b, c ] {\n"
    "  r: [ 1 ]\n"
    "  s: [ 2, 3, 4 ]\n"
    "}\n"
    "ok08: true\n"
    "# cells too many\n"
    "t09 [ a ] {\n"
    "  r: [ 1, 2, 3 ]\n"
    "  s: [ 4 ]\n"
    "}\n"
    "ok09: true\n"
    "# a cell that is no value\n"
    "t10 [ a, b ] {\n"
    "  r: [ yes, 1 ]\n"
    "  s: [ 2, \"x ]\n"
    "  u: [ 3, 4 ]\n"
    "}\n"
    "ok10: true\n"
    "# a blank separates no cells\n"
    "t11 [ a, b ] {\n"
    "  r: [ 1 2, 3 ]\n"
    "}\n"
    "ok11: true\n"
    "# a cell with a key\n"
    "t12 [ a, b ] {\n"
    "  r: [ 1, b: 2 ]\n"
    "}\n"
    "ok12: true\n"
    "# a cell names one behind it\n"
    "t13 [ a, b ] {\n"
    "  r: [ $\"{b}\", \"x\" ]\n"
    "}\n"
    "ok13: true\n"
    "# a row does not end\n"
    "t14 [ a, b ] {\n"
    "  r: [ 1, 2\n"
    "  s: [ 3, 4 ]\n"
    "}\n"
    "ok14: true\n"
    "# a row of a list does not end\n"
    "t15 [ a ]: [\n"
    "  [ 1\n"
    "  [ 2 ]\n"
    "]\n"
    "ok15: true\n"
    "# a row before the brace\n"
    "t16 [ a ] { r: [ 1 }\n"
    "ok16: true\n"
    "# a row twice\n"
    "t17 [ a ] {\n"
    "  r: [ 1 ]\n"
    "  r: [ 2 ]\n"
    "}\n"
    "ok17: true\n"
    "# a row written as an object\n"
    "t18 [ a ] {\n"
    "  r { a: 1 }\n"
    "  s: { a: 1\n"
    "  }\n"
    "  u: [ 1 ]\n"
    "}\n"
    "ok18: true\n"
    "# a row that is a value\n"
    "t19 [ a ] {\n"
    "  r: 1\n"
    "  s: [ 2 ]\n"
    "}\n"
    "ok19: true\n"
    "# the same in a list\n"
    "t20 [ a ]: [\n"
    "  { a: 1 }\n"
    "  1\n"
    "  [ 2 ]\n"
    "]\n"
    "ok20: true\n"
    "# junk behind a row\n"
    "t21 [ a ]: [\n"
    "  [ 1 ] 5\n"
    "  [ 2 ]\n"
    "]\n"
    "ok21: true\n"
    "# a section between the rows\n"
    "t22 [ a ] {\n"
    "  r: [ 1 ]\n"
    "  @OS.WINDOWS { r {\n"
    "    a: 2 } }\n"
    "  s: [ 3 ]\n"
    "}\n"
    "ok22: true\n"
    "# a section in a row\n"
    "t23 [ a ] {\n"
    "  r: [ @OS.WINDOWS { a: 1 } ]\n"
    "}\n"
    "ok23: true\n"
    "# a section in a list of rows\n"
    "t24 [ a ]: [\n"
    "  @OS.WINDOWS { a: 1 }\n"
    "  [ 1 ]\n"
    "]\n"
    "ok24: true\n"
    "# a value stands under the name\n"
    "t25: 1\n"
    "t25 [ a ] {\n"
    "  r: [ 1 ]\n"
    "}\n"
    "ok25: true\n"
    "# the ':' of a list forgotten\n"
    "t26 [ \"a\", \"b\" ]\n"
    "ok26: true\n"
    "# the ':' before rows forgotten\n"
    "t27 [ a ] [ [ 1 ] ]\n"
    "ok27: true\n"
    "# a no-break space\n"
    "t28\302\240[ a,\302\240b ] {\n"
    "  r: [ 1,\302\2402 ]\n"
    "}\n"
    "ok28: true\n"
    "# what the table does not state\n"
    "o29 {\n"
    "  t29 [ a ] { r: [ 1 ] }\n"
    "  @OS.WINDOWS { t29 { r { b: 1 }, s { a: 1 } } }\n"
    "}\n"
    "ok29: true\n"
    "# a cell is a value, and stays one\n"
    "o30 {\n"
    "  t30 [ a ] { r: [ 1 ] }\n"
    "  @OS.WINDOWS { t30 { r { a { x: 1 } } } }\n"
    "}\n"
    "ok30: true\n"
    "# 'given' is no table\n"
    "given [ a ]\n"
    "ok31: true\n";

static void
run_reads()
{ run_for("read for ", TABLE_TEXT, reading_for(Names{})); }

static void
run_variants()
{
    for(const Names& name_set : { Names{ "OS.WINDOWS" }, Names{ "OS.WINDOWS", "T.TCP" } })
        run_for("read for ", TABLE_TEXT, reading_for(name_set));
}

static void
run_faults()
{
    for(const Names& name_set : { Names{}, Names{ "OS.WINDOWS" } })
        run_for("faults, read for ", TABLE_FAULT_TEXT, reading_for(name_set));
    run("the columns do not end", "t [ a, b");
}

int
main(int argc, char** argv)
{
    hwut::HwutRunner runner(argc, argv, "HWUCON parser: folded tables;", {
        { "reads", run_reads }, { "variants", run_variants }, { "faults", run_faults },
    });
    return runner.run();
}
