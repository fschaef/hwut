/* @hwut {
 *     title:      "HWUCON parser: variants"
 *     build      { framework: "make", target: "%.exe" }
 *     choices {
 *         "variants"        { requirements: ["test_writing_support.cpp.hwucon_variants"] }
 *         variant-faults    { requirements: ["test_writing_support.cpp.hwucon_variants"] }
 *     }
 *     interactive: true
 * }
 *
 * SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
 * _____________________________________________________________________________
 *
 * PURPOSE: The C++ port of 'python/TEST/test-variants.py', choice for choice,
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

static const std::string VARIANT_TEXT =
    "variants [\n"
    "    @OS        [ WINDOWS [ 10 [ SERVER, DESKTOP ], 11 [ SERVER, DESKTOP ] ],\n"
    "                 LINUX, MACOS, BSD, QNX ]\n"
    "    @TRANSPORT [ TCP, UDP, CAN, MOST ]\n"
    "]\n"
    "# general first, the sections of an object at its end\n"
    "env { PYTHON:  \"python3\"\n"
    "      path:    [\"adm/tools\"]\n"
    "      command: $\"{PYTHON} -m hwut\"\n"
    "      @OS.WINDOWS { PYTHON: \"python\"\n"
    "                    @OS.WINDOWS.10 { @OS.WINDOWS.10.SERVER  { PYTHON: \"py -3.9\" }\n"
    "                                     @OS.WINDOWS.10.DESKTOP { PYTHON: \"py\" } } }\n"
    "      @OS.LINUX   { path: [\"/usr/local/bin\"] } }\n"
    "# an object in a section adapts the members it names, no more\n"
    "greeting { x: \"Hi\", y: \"world\" }\n"
    "@OS.WINDOWS { greeting { x: \"Hallo\" } }\n"
    "line: $\"{greeting.x} {greeting.y}\"\n"
    "# a section above the key it overrides\n"
    "@OS.BSD { tmp: \"/var/tmp\" }\n"
    "tmp: \"/tmp\"\n"
    "log: $\"{tmp}/hwut.log\"\n"
    "link { port: 5000, retries: 0\n"
    "       @OS.BSD { @TRANSPORT.TCP { port: 7000 }\n"
    "                 @TRANSPORT.UDP { port: 7001, retries: 3 } } }\n"
    "# an object in a list; a given block\n"
    "step: [ { run: \"make\", @OS.WINDOWS { run: \"nmake\" } }, { run: \"test\" } ]\n"
    "given { root: \"/opt\"\n"
    "        @OS.WINDOWS { root: \"C:/hwut\" } }\n"
    "bin: $\"{root}/bin\"\n";

static const std::string VARIANT_FAULT_TEXT =
    "variants [ @OS [ WINDOWS [ 10, 11 ], LINUX ], @TRANSPORT [ TCP, UDP ] ]\n"
    "a: 1\n"
    "@OS.WINDOWS.12 { a: 2 }\n"
    "@WINDOWS { a: 2 }\n"
    "@OS.WINDOWS a: 2\n"
    "b { x: 0, @TRANSPORT.TCP { x: 1 }\n"
    "          @OS.WINDOWS    { x: 2 } }\n"
    "c { x: 0, @OS.LINUX { x: 1 }\n"
    "          @OS.LINUX { x: 2 } }\n"
    "d { x: 0, @OS.LINUX { @OS.WINDOWS.10 { x: 1 } } }\n"
    "e { b { c: 0 }, @OS.WINDOWS { b.c: 1 }\n"
    "                @OS.LINUX { given { p: 1 } } }\n"
    "# a variant adapts what stands: no new key, an object as an object\n"
    "g { x: 1, h { y: 2 } }\n"
    "@OS.LINUX { g { z: 3, x { q: 1 }, h: 5, h2 { y: 4 } } }\n"
    "variants [ @X [ Y ] ]\n"
    "f { variants [ @X [ Y ] ] }\n"
    "variants: 5\n";

static const std::string DECLARATION_FAULT_TEXT =
    "variants [ @os [ windows ], OS [ A ], @B, @C [ D, D, @E ] ]\n";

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
run_variants()
{
    for(const Names& name_set : { Names{}, Names{ "OS.WINDOWS" },
                                  Names{ "OS.WINDOWS", "OS.WINDOWS.10", "OS.WINDOWS.10.SERVER" },
                                  Names{ "OS.BSD", "TRANSPORT.UDP" } }) {
        Names triggered;
        run_for("read for ", VARIANT_TEXT, reading_for(name_set, &triggered));
        std::printf("triggered: %s\n", joined(triggered, "none").c_str());
    }
}

static void
run_variant_faults()
{
    for(const Names& name_set : { Names{}, Names{ "OS.LINUX" } })
        run_for("faults, read for ", VARIANT_FAULT_TEXT, reading_for(name_set));
    run("faults of a declaration", DECLARATION_FAULT_TEXT);
    for(const Names& name_set : { Names{ "OS.WINDOWS", "OS.LINUX" }, Names{ "OS.WINDOWS.12" }, Names{ "WINDOWS" } }) {
        banner("handed in: " + joined(name_set, ""));
        try {
            hwucon::parse(lines(VARIANT_FAULT_TEXT), "f.hocon", reading_for(name_set));
            std::printf("read\n");
        } catch( const std::invalid_argument& error ) { std::printf("ValueError: %s\n", error.what()); }
    }
    banner("a text that declares nothing, read for OS.WINDOWS");
    Names triggered;
    auto [document, fault_list] = hwucon::parse(lines("a: 1\n"), "f.hocon", reading_for({ "OS.WINDOWS" }, &triggered));
    show(document);
    std::printf("faults: %d; triggered: %s\n", (int)fault_list.size(), joined(triggered, "none").c_str());
}

int
main(int argc, char** argv)
{
    hwut::HwutRunner runner(argc, argv, "HWUCON parser: variants;", {
        { "variants", run_variants }, { "variant-faults", run_variant_faults },
    });
    return runner.run();
}
