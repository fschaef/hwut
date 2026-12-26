/* @hwut {
 *     title:      "HWUCON parser: access"
 *     build      { framework: "make", target: "%.exe" }
 *     choices {
 *         positions { requirements: ["test_writing_support.cpp.hwucon_access"] }
 *         symbol-tables     { requirements: ["test_writing_support.cpp.hwucon_access"] }
 *     }
 *     interactive: true
 * }
 *
 * SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
 * _____________________________________________________________________________
 *
 * PURPOSE: The C++ port of 'python/TEST/test-access.py', choice for choice,
 *          held against its GOOD files by '.link'. A value prints as Python's
 *          '%r (type)' prints it.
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
run_positions()
{
    const std::string text = "hwut {\n" "    title: \"T\"\n" "}";
    run("plain: as its own file", text);
    run("offset: same text, region begins at line 40, 3 columns stripped", text, 39, 3);
}

static const std::string SHARED_TEXT =
    "variants [ @OS [ WINDOWS, LINUX ] ]\n"
    "given { root: \"/opt/rig\"\n"
    "        base: 0x4000_0000\n"
    "        @OS.WINDOWS { root: \"C:/rig\" } }\n"
    "title: \"shared\"\n";

static const std::string USING_TEXT =
    "log:   $\"{root}/log\"\n"
    "hsync: !{ {base} + 0x10 }\n"
    "run:   $\"{test} {choice}\"\n"
    "given { base: 7 }\n"
    "own:   !{ {base} }\n"
    "shell: \"sh\"\n"
    "@OS.WINDOWS { shell: \"pwsh\" }\n"
    "lost:  $\"{nowhere}\"\n";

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
run_symbol_tables()
{
    run("the shared text", SHARED_TEXT);
    for(const Names& name_set : { Names{}, Names{ "OS.WINDOWS" } }) {
        hwucon::Reading reading = reading_for(name_set);
        hwucon::Node   table   = *hwucon::givens(hwucon::parse(lines(SHARED_TEXT), "shared.conf", reading).first);
        banner("its givens, read for " + joined(name_set, "no variant"));
        show(table);
        std::printf("variants declared: %s\n", joined(table.variants(), "none").c_str());
        reading.given = { table, hwucon::symbol_table({ { "test", "test-a.py" }, { "choice", "fast" } }) };
        run_for("handed in, with {test, choice}, read for ", USING_TEXT, reading);
    }
    run("nothing handed in", USING_TEXT);
    banner("a text without givens");
    std::printf("%s\n", hwucon::givens(hwucon::parse(lines("a: 1\n"), "f.hocon").first) ? "a table" : "None");
}

int
main(int argc, char** argv)
{
    hwut::HwutRunner runner(argc, argv, "HWUCON parser: access;", {
        { "positions", run_positions },
        { "symbol-tables", run_symbol_tables },
    });
    return runner.run();
}
