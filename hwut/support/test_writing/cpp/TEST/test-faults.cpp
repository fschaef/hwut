/* @hwut {
 *     title:      "HWUCON parser: faults"
 *     build      { framework: "make", target: "%.exe" }
 *     choices {
 *         faults    { requirements: ["test_writing_support.cpp.hwucon_faults"] }
 *         fuzz      { requirements: ["test_writing_support.cpp.hwucon_faults"] }
 *         refused   { requirements: ["test_writing_support.cpp.hwucon_faults"] }
 *         room      { requirements: ["test_writing_support.cpp.hwucon_faults"] }
 *         unclosed  { requirements: ["test_writing_support.cpp.hwucon_faults"] }
 *     }
 *     interactive: true
 * }
 *
 * SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
 * _____________________________________________________________________________
 *
 * PURPOSE: The C++ port of 'python/TEST/test-faults.py', choice for
 *          choice, held against its GOOD files by '.link'. A value prints as
 *          Python's '%r (type)' prints it; the fuzz draws the same edits from
 *          the same seed ('deterministic_random') and bounds every parse by
 *          a timer. A parse past the bound cannot be abandoned from C++: the
 *          timer ends the choice, saying the text (the GOOD wants 0 hangs).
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
run(const std::string& label, const std::string& text)
/* RETURN: nothing; 'text' is parsed, its tree and faults printed.         */
{
    banner(label);
    auto [document, fault_list] = hwucon::parse(text, "f.hocon");
    show(document);
    for(const auto& fault : fault_list) std::printf("FAULT %s\n", fault.to_string().c_str());
}

static void
run_refused()
{
    run("refused, each by name",
        "include \"other.conf\"\n"
        "\"include\": \"a.conf\"\n"
        "a: ${outside.value}\n"
        "b += appended\n"
        "d: survives\n");
}

static void
run_faults()
{
    run("faults accumulate",
        "a: 1\n"
        "a: 2\n"
        "b: \"unterminated\n"
        "}\n"
        "c {\n"
        "    d: 3\n");
    run("a fault inside an object on one line: one fault each",
        "a { c++: 1 }\n"
        "b { c = 1 }\n"
        "d { e: 1 f: 2 }\n"
        "g { h: ${x} }\n"
        "i { j { k: 1 x } }\n"
        "l: [1, ${y}, 2]\n"
        "m: 1 }\n"
        "n: 2\n");
    run("one mistake, one fault: an unquoted string is one",
        "a: xx 1\n"
        "b: [1 zz, 2]\n"
        "c: [k: 1]\n"
        "d: =1\n"
        "e:1\n"
        "f: [1, 2]\n"
        "g: yes please\n"
        "h: 99999999999999999999 x\n"
        "i: [xx yy, 2]\n"
        "j: 3\n");
}

static void
run_unclosed()
{
    run("a list closed by the object's brace",
        "\"@hwut\" { title: \"B\", choices: [ }\n"
        "after: 1\n");
    run("a stray character in a list",
        "a: [1, ; 2]\n");
}

/* ------------------------------------------------------------------- fuzz */
static const std::array<std::string, 2> FUZZ_SEED = { {
    "\"@hwut\" {\n"
    "    title:    \"T\"\n"
    "    choices:  [\"a\", \"b\"]\n"
    "    tolerance { eq_pattern: [\"x.*\"] }\n"
    "    n:        -1.5e3\n"
    "    f:        true\n"
    "}\n",
    "hwut {\n"
    "    target     { clean: \"./c.sh\" }\n"
    "    dependency { \"a.py\": [\"b.py one\"] }\n"
    "    ignore:     [\"x\"]   // comment\n"
    "    # comment\n"
    "}\n"
} };
/* WHAT A TYPO IS MADE OF: the characters HWUCON gives meaning to, a few that
 * it refuses by name, and some ordinary ones.                             */
static const std::vector<std::string> FUZZ_ALPHABET = {
    "{", "}", "[", "]", "\"", ",", "=", ":", "#", "/", "\\", "$", " ", "\n", "\t", "-", "+", ".", "e", "E",
    "0", "a", "\"\"\"", "${", "//", "+="
};
static const int  FUZZ_INPUT_N = 3000;
static const long FUZZ_BOUND_US = 60000000L;   // no parse comes near it: it only ends one that never would

static std::string
mutated(hwut::DeterministicStream& stream, std::string text)
/* RETURN: 'text' edited by one to four random insertions, deletions and
 *         duplications of a short stretch.                                */
{
    for(int64_t edit = 0, edit_n = stream.next_int(1, 4); edit < edit_n; ++edit) {
        size_t i = (size_t)stream.next_int(0, (int64_t)text.size());
        switch( stream.next_int(0, 2) ) {
        case 0:  text.insert(i, stream.select(FUZZ_ALPHABET)); break;
        case 1:  if( i < text.size() ) text.erase(i, 1);       break;
        default: {
            size_t j = (size_t)stream.next_int(0, (int64_t)text.size());
            text.insert(i, text.substr(j, 5));
        }
        }
    }
    return text;
}

static std::string the_text;                       // what the parse under way reads

static void
alarmed(int)
/* RETURN: never; a parse ran past the bound -- said, with its text, and the
 *         choice ends.                                                     */
{
    static const char said[] = "FIRST HANG:\n";
    if( write(1, said, sizeof(said) - 1) < 0 || write(1, the_text.data(), the_text.size()) < 0 ) {}
    _exit(1);
}

static void
set_timer(long microseconds)
{
    struct itimerval t;
    std::memset(&t, 0, sizeof(t));
    t.it_value.tv_sec  = microseconds / 1000000;
    t.it_value.tv_usec = microseconds % 1000000;
    setitimer(ITIMER_REAL, &t, nullptr);
}

static void
run_fuzz()
{
    hwut::DeterministicStream stream(4711);
    int         clean = 0, with_faults = 0, hang = 0, exception = 0;
    std::string first_exception;
    std::signal(SIGALRM, alarmed);
    for(int k = 0; k < FUZZ_INPUT_N; ++k) {
        std::string text = mutated(stream, stream.select(FUZZ_SEED));
        the_text = text;
        try {
            set_timer(FUZZ_BOUND_US);
            auto fault_list = hwucon::parse(text, "f.hocon").second;
            set_timer(0);
            if( fault_list.empty() ) ++clean; else ++with_faults;
        } catch( const std::exception& error ) {
            set_timer(0);
            ++exception;
            if( first_exception.empty() ) first_exception = std::string(error.what()) + "\n" + text;
        }
    }
    banner(std::to_string(FUZZ_INPUT_N) + " mutated headers");
    std::printf("    %-12s %d\n", "clean", clean);
    std::printf("    %-12s %d\n", "with faults", with_faults);
    std::printf("    %-12s %d\n", "hang", hang);
    std::printf("    %-12s %d\n", "exception", exception);
    if( ! first_exception.empty() ) std::printf("FIRST EXCEPTION:\n%s\n", first_exception.c_str());
}

static void
run_room()
/* RETURN: nothing; the room for faults is the caller's to give: with none
 *         given every fault is collected; with N the reading stops at the
 *         N-th, and there is no document.                                 */
{
    const std::string text = "a: 1\n" "b = 2\n" "c: yes\n" "d: [1, ${x}]\n" "e: 5\n";
    for(size_t room : { 0, 1, 2, 3, 9 }) {
        hwucon::Reading reading;
        reading.fault_max = room;
        banner(room ? "room for " + std::to_string(room) : std::string("room for every fault"));
        auto [document, fault_list] = hwucon::parse(text, "f.hocon", reading);
        for(const auto& fault : fault_list) std::printf("FAULT %s\n", fault.to_string().c_str());
        std::printf("entries: %d\n", (int)document.entry_list().size());
    }
}

int
main(int argc, char** argv)
{
    hwut::HwutRunner runner(argc, argv, "HWUCON parser: faults;", {
        { "refused", run_refused }, { "unclosed", run_unclosed },
        { "fuzz", run_fuzz }, { "faults", run_faults }, { "room", run_room },
    });
    return runner.run();
}
