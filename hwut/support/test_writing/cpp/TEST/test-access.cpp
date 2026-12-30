/* @hwut {
 *     title:      "HWUCON parser: access"
 *     build      { framework: "make", target: "%.exe" }
 *     choices {
 *         positions { requirements: ["test_writing_support.cpp.hwucon_access"] }
 *         symbol-tables     { requirements: ["test_writing_support.cpp.hwucon_access"] }
 *         sources   { requirements: ["test_writing_support.cpp.hwucon_access"] }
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
#include <cstdarg>
#include <sstream>
#include <string_view>
#include "hwucon.hpp"
#include "deterministic_random.hpp"


static void banner(const std::string& label) { std::printf("\n--- %s ---\n", label.c_str()); }

static std::string* show_out = nullptr;   // where 'show' writes; nullptr: the standard output

static void
put(const char* format, ...)
/* RETURN: nothing; the formatted text stands where 'show_out' says.       */
{
    char    buffer[8192];
    va_list arg;
    va_start(arg, format); std::vsnprintf(buffer, sizeof(buffer), format, arg); va_end(arg);
    if( show_out ) *show_out += buffer; else std::fputs(buffer, stdout);
}

static void
show(const hwucon::Node& node, int indent = 0)
/* RETURN: nothing; the annotated tree is printed, positions included.     */
{
    std::string pad(4 * (size_t)indent, ' ');
    switch( node.kind() ) {
    case hwucon::Node::OBJECT:
        put("%s{ at %s\n", pad.c_str(), node.position().to_string().c_str());
        for(const auto& entry : node.entry_list()) {
            put("%s  key '%s' at %s ->\n", pad.c_str(), entry.key.c_str(), entry.key_position.to_string().c_str());
            show(entry.node, indent + 1);
        }
        put("%s}\n", pad.c_str());
        break;
    case hwucon::Node::LIST:
        put("%s[ at %s\n", pad.c_str(), node.position().to_string().c_str());
        for(const auto& item : node.item_list()) show(item, indent + 1);
        put("%s]\n", pad.c_str());
        break;
    default:
        put("%s%s (%s) at %s\n", pad.c_str(), node.value_repr().c_str(), node.type_name().c_str(),
                    node.position().to_string().c_str());
    }
}

static void
run(const std::string& label, const std::string& text)
/* RETURN: nothing; 'text' is parsed, its tree and faults printed.         */
{
    banner(label);
    auto [document, fault_list] = hwucon::parse(text, "f.hocon");
    show(document);
    for(const auto& fault : fault_list) std::printf("FAULT %s\n", fault.to_string().c_str());
}

static void
run_positions()
{
    const std::string text = "hwut {\n" "    title: \"T\"\n" "}";
    run("plain: as its own file", text);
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
    auto [document, fault_list] = hwucon::parse(text, "f.hocon", reading);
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
        hwucon::Node   table   = *hwucon::givens(hwucon::parse(SHARED_TEXT, "shared.conf", reading).first);
        banner("its givens, read for " + joined(name_set, "no variant"));
        show(table);
        std::printf("variants declared: %s\n", joined(table.variants(), "none").c_str());
        reading.given = { table, hwucon::symbol_table({ { "test", "test-a.py" }, { "choice", "fast" } }) };
        run_for("handed in, with {test, choice}, read for ", USING_TEXT, reading);
    }
    run("nothing handed in", USING_TEXT);
    banner("a text without givens");
    std::printf("%s\n", hwucon::givens(hwucon::parse("a: 1\n", "f.hocon").first) ? "a table" : "None");
}

static const std::string SOURCE_TEXT = "name: \"probe\"\n"
                                       "city: \"K\xC3\xB6ln \xF0\x9F\x98\x80\"\n"
                                       "port = 7\n"
                                       "last: [1, 2]\n";

static std::string
utf16(const std::string& text, bool big_f)
/* RETURN: the UTF-8 'text' as UTF-16 of the byte order 'big_f' says, behind
 *         its mark. The page's own means: no converter of the standard
 *         library is left standing.                                       */
{
    std::string result = big_f ? "\xFE\xFF" : "\xFF\xFE";
    for(size_t i = 0; i < text.size(); ) {
        unsigned char lead   = (unsigned char)text[i];
        size_t        length = lead < 0x80 ? 1 : lead < 0xE0 ? 2 : lead < 0xF0 ? 3 : 4;
        unsigned long code   = length == 1 ? lead : lead & (0xFFu >> (length + 1));
        for(size_t k = 1; k < length; ++k) code = (code << 6) | ((unsigned char)text[i + k] & 0x3F);
        i += length;
        std::vector<unsigned long> unit_list;
        if( code < 0x10000 ) unit_list = { code };
        else                 unit_list = { 0xD800 + ((code - 0x10000) >> 10), 0xDC00 + ((code - 0x10000) & 0x3FF) };
        for(unsigned long unit : unit_list) {
            result += (char)(big_f ? unit >> 8 : unit & 0xFF);
            result += (char)(big_f ? unit & 0xFF : unit >> 8);
        }
    }
    return result;
}

template <class Source> static std::string
shown(Source&& source)
/* RETURN: what reading 'source' gives -- the tree and the faults, as 'run'
 *         prints them.                                                    */
{
    std::string result;
    auto [document, fault_list] = hwucon::parse(source, "f.hocon");
    show_out = &result; show(document); show_out = nullptr;
    for(const auto& fault : fault_list) result += "FAULT " + fault.to_string() + "\n";
    return result;
}

static void
run_sources()
/* RETURN: nothing; one text in eighteen forms reads alike, and bytes that
 *         are no text are one fault. "A string" is a 'std::string', "UTF-8"
 *         a view of bytes: C++ holds both alike.                          */
{
    banner("the text, lines ended by LF, a string");
    const std::string first = shown(SOURCE_TEXT);
    std::printf("%s", first.c_str());
    banner("the same text in every form");
    for(const auto& [end_name, end] : std::vector<std::pair<std::string, std::string>>{ { "LF", "\n" }, { "CR LF", "\r\n" }, { "CR", "\r" } }) {
        std::string text;
        for(char c : SOURCE_TEXT) { if( c == '\n' ) text += end; else text += c; }
        std::istringstream stream(text, std::ios::binary);
        const std::vector<std::pair<std::string, std::string>> answer_list = {
            { "a string",        shown(text) },
            { "UTF-8",           shown(std::string_view(text.data(), text.size())) },
            { "UTF-8 with mark", shown("\xEF\xBB\xBF" + text) },
            { "UTF-16 LE",       shown(utf16(text, false)) },
            { "UTF-16 BE",       shown(utf16(text, true)) },
            { "a stream",        shown(stream) },
        };
        for(const auto& [form_name, answer] : answer_list)
            std::printf("%-6s %-16s %s\n", end_name.c_str(), form_name.c_str(),
                        answer == first ? "as the first" : ("DIFFERS:\n" + answer).c_str());
    }
    banner("bytes that are no text");
    const std::string no_utf8  = "a: 1\nb: \"\xff\"\n";
    const std::string no_utf16 = utf16("a: 1\nb", false) + std::string("\x00\xd8", 2) + "c" + std::string(1, '\0');
    for(const std::string& data : { no_utf8, no_utf16 }) {
        auto [document, fault_list] = hwucon::parse(data, "f.hocon");
        for(const auto& fault : fault_list) std::printf("FAULT %s\n", fault.to_string().c_str());
        std::printf("entries: %d\n", (int)document.entry_list().size());
    }
}

int
main(int argc, char** argv)
{
    hwut::HwutRunner runner(argc, argv, "HWUCON parser: access;", {
        { "positions", run_positions },
        { "symbol-tables", run_symbol_tables },
        { "sources", run_sources },
    });
    return runner.run();
}
