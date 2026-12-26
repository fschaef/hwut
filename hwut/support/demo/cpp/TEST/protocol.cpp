/* @hwut {
 *     title:   "Demo: an order law, stated as scopes (a pype)"
 *     build   { framework: "make", target: "%.exe" }
 *     requirements: ["$p", "$p.pype.order_law_by_pype", "$p.pype.owns_terminal_token"]
 *     choices { clean  { }
 *               broken { requirements: ["$p.pype.law_breach_verdict"] }
 *               slow   { requirements: ["$p.pype.tick", "$p.pype.time_guard"] } }
 * }
 *
 * SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
 * _____________________________________________________________________________
 *
 * Five clients talk to a service at once, each a thread. The order of the
 * lines is the scheduler's. 'protocol.pype' holds the LAW -- every request
 * answered, once, before shutdown; nothing before its request; nothing after
 * shutdown -- and prints one verdict per exchange, sorted. The producer
 * reports as it happens and prints no '<hwut-end>': the pype's '<eof>' does
 * (pype manual 1b).
 *
 * THE PRODUCER IS THIS PROGRAM; the pype is started by it, its stdin a pipe
 * from this program, its stdout this program's -- what 'producer | hwut.pype
 * protocol.pype' does in the Python demonstration's 'protocol.sh'.
 *
 * 'broken' feeds the same pype a stream that breaks the law on purpose --
 * answered twice, never answered, an answer without its request, a request
 * after shutdown. The pype names each breach and says 'law: BROKEN'; that
 * report is the GOOD.
 *
 * 'slow' answers request 2 only after 3 s. The pype is fed LIVE, so its clock
 * is the service's: 'tick:' wakes it while no line arrives, and a wait guard
 * marks a request open for over 1 s as late.
 * _____________________________________________________________________________
 */
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <mutex>
#include <random>
#include <string>
#include <thread>
#include <vector>
#include <limits.h>
#ifdef _WIN32
#   define WIN32_LEAN_AND_MEAN
#   include <windows.h>                      // GetModuleFileNameA
#   include <stdlib.h>                       // _putenv_s
#else
#   include <sys/wait.h>
#   include <unistd.h>
#endif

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

static FILE* pype_open()
/* RETURN: FILE*, the stdin of 'hwut.pype protocol.pype', started; nullptr
 *         where it cannot be started.
 * THE PYPE IS THE FACE ON PATH in an installed hwut; in the clone, the
 * module 'hwut.services.pype' of the tree this directory stands in.      */
{
#ifdef _WIN32
    //  NO SHELL ON WINDOWS (intend/59 N-33): the module, the tree this
    //  directory stands in first on PYTHONPATH -- an installed hwut is found
    //  by the interpreter all the same.
    const std::string root = here() + "/../../../../..";
    const char* before = std::getenv("PYTHONPATH");
    const std::string path = root + (before && *before ? ";" + std::string(before) : "");
    _putenv_s("PYTHONPATH", path.c_str());
    const std::string command = "python -m hwut.services.pype \"" + here() + "/protocol.pype\"";
    std::fflush(stdout);
    return _popen(command.c_str(), "wb");
#else
    const std::string script = "'" + here() + "/protocol.pype'";
    const std::string command =
        "if command -v hwut.pype > /dev/null 2>&1; then exec hwut.pype " + script + "; "
        "else ROOT=$(cd '" + here() + "/../../../../..' && pwd); "
        "export PYTHONPATH=\"$ROOT${PYTHONPATH:+:$PYTHONPATH}\"; "
        "exec python3 -m hwut.services.pype " + script + "; fi";
    std::fflush(stdout);
    return popen(command.c_str(), "w");
#endif
}

static std::string reader_up;      // the file that says: the pype is up

static std::string reader_up_named()
/* RETURN: std::string, the file that 'protocol.pype' makes at its start: a
 *         name of this process, told to the pype by the environment word
 *         'PROTOCOL_READER_UP'. To be called before the pype is started. */
{
    const char* directory = std::getenv("TMPDIR");
#ifdef _WIN32
    if( ! directory || ! *directory ) directory = std::getenv("TEMP");
    const std::string file = std::string(directory && *directory ? directory : ".")
                             + "\\protocol-reader-up." + std::to_string((long)GetCurrentProcessId());
    _putenv_s("PROTOCOL_READER_UP", file.c_str());
#else
    const std::string file = std::string(directory && *directory ? directory : "/tmp")
                             + "/protocol-reader-up." + std::to_string((long)getpid());
    setenv("PROTOCOL_READER_UP", file.c_str(), 1);
#endif
    return file;
}

static void reader_awaited()
/* RETURN: nothing. The pype is up -- its file stands --, or 60 s have
 *         passed: the service goes on without it.                        */
{
    for(int n = 0; n < 1200; ++n) {
        if( FILE* up = std::fopen(reader_up.c_str(), "r") ) { std::fclose(up); return; }
        std::this_thread::sleep_for(std::chrono::milliseconds(50));
    }
}

static void say(FILE* pype, std::mutex& lock, const std::string& text)
/* RETURN: nothing. 'text' given to the pype as one line, at once. */
{
    std::lock_guard<std::mutex> guard(lock);
    std::fprintf(pype, "%s\n", text.c_str());
    std::fflush(pype);
}

static void producer(FILE* pype)
/* RETURN: nothing. Five clients, each a thread, send a request and receive
 *         its response; then the service shuts down.                     */
{
    std::mutex lock;
    std::mt19937_64 rng((uint64_t)std::chrono::system_clock::now().time_since_epoch().count());
    std::uniform_int_distribution<int> delay_us(0, 20000);
    std::vector<std::thread> pool;
    for(int n = 1; n <= 5; ++n) {
        int before = delay_us(rng), between = delay_us(rng);
        pool.emplace_back([&, n, before, between] {
            std::this_thread::sleep_for(std::chrono::microseconds(before));
            say(pype, lock, "request " + std::to_string(n));
            std::this_thread::sleep_for(std::chrono::microseconds(between));
            say(pype, lock, "response " + std::to_string(n));
        });
    }
    for(auto& thread : pool) thread.join();
    say(pype, lock, "shutdown");
}

static void breaking(FILE* pype)
/* RETURN: nothing. A stream that breaks the law, four ways. */
{
    std::mutex lock;
    for(const char* line : { "request 1", "response 1", "response 1", "request 2",
                             "response 3", "shutdown", "request 4" })
        say(pype, lock, line);
}

static void slow(FILE* pype)
/* RETURN: nothing. Request 2 answered only after 3 s.
 * THE SERVICE BEGINS WHEN ITS READER IS UP: the pype's clock then times the
 * service, and not how long a pype takes to start.                       */
{
    std::mutex lock;
    reader_awaited();
    for(const char* line : { "request 1", "response 1", "request 2", "request 3", "response 3" })
        say(pype, lock, line);
    std::this_thread::sleep_for(std::chrono::seconds(3));
    say(pype, lock, "response 2");
    say(pype, lock, "shutdown");
}

int main(int argc, char** argv)
/* RETURN: int, the pype's exit status, the choice 'argv[1]' fed to it;
 *         1, where no known choice is named (the choices are printed)
 *            or the pype cannot be started.                              */
{
    const std::string choice = argc > 1 ? argv[1] : "";
    void (*feed)(FILE*) = choice == "clean"  ? producer
                        : choice == "broken" ? breaking
                        : choice == "slow"   ? slow
                        :                      nullptr;
    if( ! feed ) { std::printf("choices: clean, broken, slow\n"); return 1; }
    if( feed == slow ) reader_up = reader_up_named();
    FILE* pype = pype_open();
    if( ! pype ) { std::perror("protocol.exe: popen"); return 1; }
    feed(pype);
#ifdef _WIN32
    int status = _pclose(pype);
#else
    int status = pclose(pype);
    status = WIFEXITED(status) ? WEXITSTATUS(status) : 1;
#endif
    if( ! reader_up.empty() ) std::remove(reader_up.c_str());
    return status;
}
