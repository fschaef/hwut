/* @hwut {
 *     title:      "HWUCON parser: relations"
 *     build      { framework: "make", target: "%.exe" }
 *     choices {
 *         own-keys  { requirements: ["test_writing_support.cpp.hwucon_relations"] }
 *         derived   { requirements: ["test_writing_support.cpp.hwucon_relations"] }
 *         template  { requirements: ["test_writing_support.cpp.hwucon_relations"] }
 *         relations         { requirements: ["test_writing_support.cpp.hwucon_relations"] }
 *         relation-faults   { requirements: ["test_writing_support.cpp.hwucon_relations"] }
 *     }
 *     interactive: true
 * }
 *
 * SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
 * _____________________________________________________________________________
 *
 * PURPOSE: The C++ port of 'python/TEST/test-relations.py', choice for
 *          choice, held against its GOOD files by '.link'. A value prints as
 *          Python's '%r (type)' prints it.
 * _____________________________________________________________________________
 */
#include <array>
#include <csignal>
#include <cstdio>
#include <cstring>
#include <exception>
#include <set>
#include <string>
#include <vector>
#include <sys/time.h>
#include <unistd.h>
#include "hwut_runner.hpp"
#include "hwucon.hpp"
#include "deterministic_random.hpp"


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

static void
run_template()
{
    run("names filled in, from the enclosing object outwards",
        "root: \"/opt/gateway\"\n"
        "caps {\n"
        "    log:  $\"{root}/log\"\n"
        "    deep: $\"{log}/deep\"\n"
        "}\n"
        "plain: \"{root} stays as written\"\n"
        "brace: $\"{{root}} and }}\"\n"
        "esc:   $\"\\t{root}\\n\"\n"
        "list:  [$\"{root}/a\", \"{root}\"]\n");
    run("several lines: laid out first, then filled in",
        "two: \"x\\ny\"\n"
        "doc: $\"\"\"\n"
        "    head {two}\n"
        "      tail {{ok}}\n"
        "    \"\"\"\n");
    run("faults: each at its place",
        "port: 8080\n"
        "a: $\"{a}\"\n"
        "b: $\"{nowhere}\"\n"
        "c: $\"port {port}\"\n"
        "d: $\"lone } brace\"\n"
        "e: $\"{ root }\"\n"
        "f: $\"{open\"\n"
        "g: $\"{}\"\n"
        "h: $\"{-}\"\n"
        "$\"k\": 1\n"
        "later: \"L\"\n"
        "i: $\"{caps}\"\n"
        "caps { x: 1 }\n"
        "j: $\"{caps}\"\n");
}

static void
run_derived()
{
    run("computed from keys above",
        "vga_base:  0x4000_1000\n"
        "adr_hsync: !{ {vga_base} + 0x10 }\n"
        "adr_vsync: !{ {vga_base} + 0x14 }\n"
        "stride:    !{ {vga_base} + 4 * (2 + 1) }\n"
        "seconds:   !{ 5 * 60 * 60 }\n"
        "negative:  !{ -(1 + 2) * - 0rIII }\n"
        "pattern:   !{ 0xFFFF_FFFF_FFFF_FFFF + 2 }\n"
        "list:      [!{ 1 + 1 }, !{ {adr_vsync} - {adr_hsync} }]\n");
    run("over several lines: a line end is a blank",
        "base: 0x4000_0000\n"
        "adr:  !{\n"
        "          {base}\n"
        "        + 4 * ( 2\n"
        "              + 1 ) }\n"
        "next: !{ {\"adr\"} + 1 }, last: 1\n");
    run("the ends of 64-bit signed: reached, and left",
        "max:  9223372036854775807\n"
        "a: !{ {max} }\n"
        "b: !{ {max} + 1 }\n"
        "c: !{ - {max} - 1 }\n"
        "d: !{ - {max} - 2 }\n"
        "e: !{ {max} * 2 }\n"
        "f: !{ - 0x8000_0000_0000_0000 }\n");
    run("faults: each at its place",
        "text: \"x\"\n"
        "flag: true\n"
        "a: !{ 10 / 2 }\n"
        "b: !{ 1.5 + 1 }\n"
        "c: !{ {text} + 1 }\n"
        "d: !{ {flag} + 1 }\n"
        "e: !{ {nowhere} }\n"
        "f: !{}\n"
        "g: !{ 1 + }\n"
        "h: !{ (1 + 2 }\n"
        "i: !{ 1 2 }\n"
        "j: !{ 0x }\n"
        "k: !\"1 + 1\"\n"
        "l: !{ 1 + 1\n"
        "l: 1\n");
}


static void
run_ownkeys()
{
    run("named below; no entry of the object",
        "given {\n"
        "    root: \"/opt/rig\"\n"
        "    base: 0x4000_0000\n"
        "    log:  $\"{root}/log\"\n"
        "}\n"
        "title: $\"{root} probe\"\n"
        "hsync: !{ {base} + 0x10 }\n"
        "caps { deep: $\"{log}/deep\" }\n");
    run("an entry of the object stands before its given key",
        "given { x: \"given\" }\n"
        "x: \"entry\"\n"
        "y: $\"{x}\"\n");
    run("seen from inside the object only; stated above only",
        "a: $\"{later}\"\n"
        "given { later: \"now\" }\n"
        "inner { given { own: \"mine\" } }\n"
        "b: $\"{own}\"\n");
    run("no braces: a fault; a second block describes further keys",
        "given: 5\n"
        "given { a: \"1\" }\n"
        "given { b: \"2\" }\n"
        "c: $\"{a}\"\n"
        "d: $\"{b}\"\n");
}


static const std::string RELATION_TEXT =
    "variants [ @OS [ WINDOWS, LINUX, BSD, MACOS ] ]\n"
    "base:  [\"-Wall\"]\n"
    "extra: [\"-g\", \"-O0\"]\n"
    "all:   ~[ {base}, \"-O2\", {extra} ]\n"
    "none:  ~[]\n"
    "tool {\n"
    "    flags: ~[ {base}, \"-c\" ]\n"
    "    exe:   \"hwut\"\n"
    "    @OS.WINDOWS { flags: ~[ {flags}, \"/utf-8\" ], exe: $\"{exe}.exe\" }\n"
    "    license: \"free\"\n"
    "    shell:   \"sh\"\n"
    "    retries: 1\n"
    "    port:    !{ {retries} * 2 }\n"
    "    @OS.BSD   { shell: \"csh\", retries: 3, port: !{ {port} + 1 } }\n"
    "    @OS.LINUX : @OS.BSD { }\n"
    "    @OS.MACOS : @OS.LINUX { license: \"commercial\" }\n"
    "}\n"
    "env { PATH: \"/bin\" }\n"
    "@OS.WINDOWS { env { PATH: $\"{PATH};C:/rig\" } }\n";

static const std::string RELATION_FAULT_TEXT =
    "variants [ @OS [ WINDOWS, LINUX, BSD, MACOS, SOLARIS ], @CPU [ ARM ] ]\n"
    "n: 3\n"
    "a: ~[ {n} ]\n"
    "b: ~[ {nowhere} ]\n"
    "c: ~[ \"x\" \"y\" ]\n"
    "d: ~[ {d} ]\n"
    "t { k: 1\n"
    "    @OS.LINUX : @OS.BSD { k: 2 }\n"
    "    @OS.BSD { k: 3 }\n"
    "    @OS.WINDOWS : @CPU.ARM { k: 4 }\n"
    "    @OS.MACOS : { k: 5 }\n"
    "    @OS.SOLARIS { k: $\"{k}\", j: $\"{j}\" }\n"
    "    j: \"late\" }\n";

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

static void
run_relations()
{
    for(const char* name : { "", "OS.WINDOWS", "OS.BSD", "OS.LINUX", "OS.MACOS" })
        run_for("read for ", RELATION_TEXT, reading_for(*name ? Names{ name } : Names{}));
}

static void
run_relation_faults()
{
    for(const char* name : { "", "OS.LINUX", "OS.WINDOWS", "OS.SOLARIS" })
        run_for("faults, read for ", RELATION_FAULT_TEXT, reading_for(*name ? Names{ name } : Names{}));
}

int
main(int argc, char** argv)
{
    hwut::HwutRunner runner(argc, argv, "HWUCON parser: relations;", {
        { "template", run_template }, { "derived", run_derived }, { "own-keys", run_ownkeys },
        { "relations", run_relations }, { "relation-faults", run_relation_faults },
    });
    return runner.run();
}
