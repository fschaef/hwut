// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
// _____________________________________________________________________________
//
// THE SHOP'S FIXTURE -- no test, a helper the directory's 'hwut.conf' calls,
// built as 'fixture.exe' by 'on_entry' ('make -s fixture.exe').
//
//     fixture.exe open            a fresh 'TMP/stock.txt', stocked as below,
//                                 an empty 'TMP/journal.txt' and an empty
//                                 'TMP/frame.log' ('on_entry', and
//                                 'hwut.execute fixture open')
//     fixture.exe close           the three removed ('on_exit')
//     fixture.exe check <when> <app> [<choice>]
//                                 'when' is 'before' or 'after': whether the
//                                 stock adds up around the test run '<app>
//                                 <choice>', appended to 'TMP/frame.log'
//                                 ('on_before_test', 'on_after_test')
//
// 'hwut.conf' passes '<app>' and '<choice>' as '$HWUT_TEST $HWUT_CHOICE'. The
// stock ADDS UP where every item's quantity is its opening quantity plus
// every movement of the journal. 'check' needs no lock: hwut runs it inside
// the test run it stands around, and 'collision' keeps the shop's two writers
// apart.
// _____________________________________________________________________________
#include <cstdio>
#include <fstream>
#include <map>
#include <string>
#include <utility>
#include <vector>
#include <sys/stat.h>
#include <unistd.h>
#ifdef _WIN32
#   define WIN32_LEAN_AND_MEAN
#   include <windows.h>                      /* GetModuleFileNameA */
#endif
#include <limits.h>

static std::string here()
/* RETURN: std::string, the directory this executable stands in. */
{
    char path[PATH_MAX];
#ifdef _WIN32
    long n = (long)GetModuleFileNameA(nullptr, path, sizeof(path) - 1);
#else
    ssize_t n = readlink("/proc/self/exe", path, sizeof(path) - 1);
#endif
    std::string self = n > 0 ? std::string(path, (size_t)n) : std::string(".");
    size_t slash = self.find_last_of("/\\");
    return slash == std::string::npos ? "." : self.substr(0, slash);
}

static const std::string STOCK_PATH   = here() + "/TMP/stock.txt";      // 'item quantity'
static const std::string JOURNAL_PATH = here() + "/TMP/journal.txt";    // 'item change source'
static const std::string LOG_PATH     = here() + "/TMP/frame.log";
static const std::map<std::string, int> OPENING = { { "apple", 10 }, { "pear", 5 }, { "plum", 5 } };
static const std::vector<std::string> SHOP_TEST = { "delivery.json", "shop.cpp" };

static int open_shop()
/* RETURN: 0, the opening stock, an empty journal and an empty log written;
 *         1, where one of them cannot be.                                */
{
#ifdef _WIN32
    mkdir((here() + "/TMP").c_str());        // no mode on Windows
#else
    mkdir((here() + "/TMP").c_str(), 0777);
#endif
    std::ofstream stock(STOCK_PATH), journal(JOURNAL_PATH), log(LOG_PATH);
    for(const auto& [item, qty] : OPENING) stock << item << ' ' << qty << '\n';
    stock.close();
    return stock && journal && log ? 0 : 1;
}

static int close_shop()
/* RETURN: 0, stock, journal and log removed (where they stood). */
{
    std::remove(STOCK_PATH.c_str());
    std::remove(JOURNAL_PATH.c_str());
    std::remove(LOG_PATH.c_str());
    return 0;
}

static bool adds_up()
/* RETURN: true, if every item's stock is its opening quantity plus its
 *         journal's movements;
 *         false, else.                                                   */
{
    std::map<std::string, int> expected = OPENING, got;
    std::ifstream stock(STOCK_PATH), journal(JOURNAL_PATH);
    std::string   item, source;
    int           n;
    while( journal >> item >> n >> source ) expected[item] += n;
    while( stock   >> item >> n )           got[item]       = n;
    return got == expected;
}

static int check(const std::string& when, const std::string& test, const std::string& choice)
/* RETURN: 0, one line appended to the log for a shop test run (none for any
 *         other test).                                                   */
{
    bool shop_f = false;
    for(const std::string& name : SHOP_TEST) shop_f |= name == test;
    if( ! shop_f ) return 0;
    std::string run = choice.empty() ? test : test + " " + choice;
    FILE* fh = std::fopen(LOG_PATH.c_str(), "a");
    if( ! fh ) return 1;
    std::fprintf(fh, "%-6s %-15s %s\n", when.c_str(), run.c_str(), adds_up() ? "stock adds up" : "STOCK BROKEN");
    std::fclose(fh);
    return 0;
}

int main(int argc, char** argv)
/* RETURN: 0, the command 'argv[1]' done;
 *         2, where no known command is named (the usage on stderr).      */
{
    const std::string command = argc > 1 ? argv[1] : "";
    if( command == "open" )  return open_shop();
    if( command == "close" ) return close_shop();
    if( command == "check" && argc >= 4 ) return check(argv[2], argv[3], argc > 4 ? argv[4] : "");
    std::fprintf(stderr, "usage: fixture.exe open | close | check before|after <app> <choice>\n");
    return 2;
}
