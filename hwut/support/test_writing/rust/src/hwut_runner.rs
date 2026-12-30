// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
//______________________________________________________________________________
//
// PURPOSE: FRONT END OF A HWUT TEST APPLICATION IN RUST -- the port of
//          'python/hwut_runner.py': the same modes, the same words.
//
//     app <choice>         one choice; test output on stdout and stderr,
//                          '<hwut-end>' after it. '-' runs a choice-less test.
//     app --interactive    choices started over stdin, output into two named
//                          sink files per choice, 'done' on the original stdout.
//     app                  the choice-less test; where the application has
//                          choices, refused, naming them.
//
// USAGE:
//
//     use hwut::hwut_runner::HwutRunner;
//     fn plain()  { ... }
//     fn tricky() { ... }
//     fn main() {
//         HwutRunner::new(std::env::args().collect(), "What this tests",
//                         vec![("plain", plain), ("tricky", tricky)]).exit();
//     }
//
// A choice-less test names its one function "-". Before 'run' a test may set
// 'parallel_f' (interactive: choices run concurrently); 'title', 'happy' and
// 'same_f' are kept and not read (O-66).
//
// THE INTERACTIVE PROTOCOL is Python's, line for line:
//     DOWN  run <choice> <sink-out> <sink-err> | quit | q | exit
//     UP    done <choice> <status> | fail <choice> <reason> | bye
// EVERY CHOICE RUNS IN A CHILD PROCESS of its own: a choice that calls
// 'std::process::exit' or panics ends that choice, not the session -- what
// Python gets by catching SystemExit -- and no choice inherits another's
// state. POSIX forks the child; Windows starts the program again, the
// choice named and 'HWUT_RUST_RUNNER_SINK' set (intend/59 N-33).
//______________________________________________________________________________
#[cfg(unix)]
use std::ffi::CString;
use std::io::{BufRead, Write};

#[cfg(unix)]
use crate::posix;

const NONE: &str = "-";

/// The variable that marks the child of the interactive mode on Windows.
#[cfg(windows)]
const SINK_VARIABLE: &str = "HWUT_RUST_RUNNER_SINK";

/// The front end of one test application.
pub struct HwutRunner {
    pub argv:        Vec<String>,
    pub title:       String,
    pub choice_list: Vec<(String, fn())>,
    pub happy:       Vec<String>,
    pub same_f:      bool,
    pub parallel_f:  bool,
    sorted:          Vec<String>,
    #[cfg(unix)]
    control_fd:      i32,
    #[cfg(unix)]
    pending:         Vec<(i32, String)>,          // (pid, token) of a running child
    #[cfg(windows)]
    control:         Option<std::fs::File>,       // the UP channel
    #[cfg(windows)]
    pending:         Vec<(std::process::Child, String)>,
}

impl HwutRunner {
    /// RETURN: HwutRunner, ready for 'run()'.
    ///
    /// 'argv' is the command line ('std::env::args()'), 'title' the
    /// application's title (kept, not read: O-66), 'choice_list' maps a choice's name to its
    /// function -- the one name "-" for a choice-less test.
    pub fn new(argv: Vec<String>, title: &str, choice_list: Vec<(&str, fn())>) -> HwutRunner {
        let choice_list: Vec<(String, fn())> =
            choice_list.into_iter().map(|(n, f)| (n.to_string(), f)).collect();
        let mut sorted: Vec<String> = choice_list.iter().map(|(n, _)| n.clone()).collect();
        sorted.sort();
        HwutRunner { argv, title: title.to_string(), choice_list, happy: Vec::new(),
                     same_f: false, parallel_f: false, sorted,
                     #[cfg(unix)]
                     control_fd: -1,
                     #[cfg(windows)]
                     control: None,
                     pending: Vec::new() }
    }

    /// RETURN: never; the process exits with what 'run()' returned.
    pub fn exit(mut self) -> ! {
        let status = self.run();
        let _ = std::io::stdout().flush();
        std::process::exit(status)
    }

    /// RETURN: true where the application is choice-less ('-' its one choice).
    fn none_f(&self) -> bool { self.choice_list.len() == 1 && self.choice_list[0].0 == NONE }

    /// RETURN: Some(function) of the choice 'name'; None where none is.
    fn function_of(&self, name: &str) -> Option<fn()> {
        self.choice_list.iter().find(|(n, _)| n == name).map(|(_, f)| *f)
    }

    /// RETURN: i32, the exit status of the mode the command line selects (see
    ///         the head of this file); a refusal is 1.
    pub fn run(&mut self) -> i32 {
        let word = self.argv.get(1).cloned();
        let list = self.sorted.join(", ");
        match word.as_deref() {
            Some("--interactive") => self.mode_interactive(),
            #[cfg(windows)]
            Some(word) if std::env::var_os(SINK_VARIABLE).map_or(false, |v| !v.is_empty())
                          && self.function_of(word).is_some() => {
                let function = self.function_of(word).unwrap();
                self.mode_sink(function)
            }
            None => {
                if self.none_f() { return self.run_one(self.choice_list[0].1); }
                println!("error: a choice is required: {} -- name one, or let 'hwut.play' ask.", list);
                1
            }
            Some(word) => {
                if let Some(function) = self.function_of(word) { return self.run_one(function); }
                if self.none_f() {
                    println!("error: '{}': this application has no choices -- call it without one.", word);
                    return 1;
                }
                println!("error: choice '{}' not available.", word);
                println!("error: available: {}.", list);
                if let Some(best) = levenshtein_best_match(Some(word), &self.sorted) {
                    println!("error: did you mean '{}'?", best);
                }
                1
            }
        }
    }

    /// RETURN: i32, 0; the choice ran, then '<hwut-end>' was printed (R-70).
    fn run_one(&self, function: fn()) -> i32 {
        function();
        println!("<hwut-end>");
        let _ = std::io::stdout().flush();
        0
    }

    // ------------------------------------------------------ interactive mode
    #[cfg(unix)]
    /// RETURN: nothing; 'message' and a newline are written on the UP channel.
    fn up(&self, message: &str) {
        let text = format!("{}\n", message);
        unsafe { posix::write(self.control_fd, text.as_ptr() as *const _, text.len()); }
    }

    #[cfg(unix)]
    /// RETURN: nothing; every child that has ended is reported 'done'; where
    ///         'block_f' it waits until none is left.
    fn reap(&mut self, block_f: bool) {
        while !self.pending.is_empty() {
            let mut status = 0;
            let pid = unsafe { posix::waitpid(-1, &mut status, if block_f { 0 } else { posix::WNOHANG }) };
            if pid <= 0 { return; }
            if let Some(i) = self.pending.iter().position(|(p, _)| *p == pid) {
                let (_, token) = self.pending.swap_remove(i);
                self.up(&format!("done {} {}", token, posix::exit_code_of(status)));
            }
        }
    }

    #[cfg(unix)]
    /// RETURN: Some(status), the child's exit status where the choice ran to
    ///         its end in this call (sequential); None where it runs on
    ///         (parallel, reported when reaped). A child that cannot be made
    ///         is status 1.
    fn run_into_sinks(&mut self, function: fn(), sink_out: &str, sink_err: &str, token: &str) -> Option<i32> {
        let _ = std::io::stdout().flush();
        let _ = std::io::stderr().flush();
        let out_path = CString::new(sink_out).unwrap_or_default();
        let err_path = CString::new(sink_err).unwrap_or_default();
        let pid = unsafe { posix::fork() };
        if pid < 0 { return Some(1); }
        if pid == 0 {
            unsafe {
                let mode = posix::O_WRONLY | posix::O_CREAT | posix::O_TRUNC;
                let out = posix::open(out_path.as_ptr(), mode, 0o644);
                let err = posix::open(err_path.as_ptr(), mode, 0o644);
                if out < 0 || err < 0 { posix::_exit(1); }
                posix::dup2(out, 1); posix::dup2(err, 2);
                posix::close(out); posix::close(err);
                posix::close(self.control_fd);
            }
            //  A PANIC IS AN EXCEPTION: its message stands in the error sink,
            //  the status is 1 -- as Python's traceback and status.
            let status = match std::panic::catch_unwind(function) {
                Ok(()) => {
                    if std::env::var_os("HWUT_NO_TERMINAL").map_or(true, |v| v.is_empty()) {
                        println!("<hwut-end>");
                    }
                    0
                }
                Err(_) => 1,
            };
            let _ = std::io::stdout().flush();
            let _ = std::io::stderr().flush();
            unsafe { posix::_exit(status) }
        }
        if self.parallel_f {
            self.pending.push((pid, token.to_string()));
            return None;
        }
        let mut status = 0;
        while unsafe { posix::waitpid(pid, &mut status, 0) } < 0 {}
        Some(posix::exit_code_of(status))
    }

    /// RETURN: Some(function) where 'token' names a choice -- by name, by its
    ///         decimal index into the sorted list, or '-' for the choice-less
    ///         test; None else.
    fn find_choice(&self, token: &str) -> Option<fn()> {
        if let Some(function) = self.function_of(token) { return Some(function); }
        if !token.is_empty() && token.bytes().all(|b| b.is_ascii_digit()) {
            if let Ok(i) = token.parse::<usize>() {
                if i < self.sorted.len() { return self.function_of(&self.sorted[i]); }
            }
        }
        None
    }

    /// RETURN: bool, true where the session goes on; false where it ends.
    fn interprete(&mut self, line: &str) -> bool {
        let owned = wire_fields(line);
        let field: Vec<&str> = owned.iter().map(|s| s.as_str()).collect();
        match field.as_slice() {
            ["quit"] | ["q"] | ["exit"] => return false,
            ["run", token, sink_out, sink_err] => {
                match self.find_choice(token) {
                    None => self.up(&format!("fail {} unknown-choice", token)),
                    Some(function) => {
                        if let Some(status) = self.run_into_sinks(function, sink_out, sink_err, token) {
                            self.up(&format!("done {} {}", token, status));
                        }
                    }
                }
            }
            _ => self.up("fail - bad-command"),
        }
        true
    }

    #[cfg(unix)]
    /// RETURN: i32, 0, once the session ended ('quit' or end of input). The
    ///         original stdout is the UP channel; fd 1 and fd 2 point at a
    ///         stray sink for output outside a running choice.
    fn mode_interactive(&mut self) -> i32 {
        let _ = std::io::stdout().flush();
        let _ = std::io::stderr().flush();
        unsafe {
            self.control_fd = posix::dup(1);
            let mut path = *b"/tmp/hwut_stray_XXXXXX\0";
            let stray = posix::mkstemp(path.as_mut_ptr() as *mut _);
            // THE FILE HAS NO NAME ANY MORE once it is open: nobody reads it, and none is left behind, however the session ends.
            if stray >= 0 {
                posix::unlink(path.as_ptr() as *const _);
                posix::dup2(stray, 1); posix::dup2(stray, 2); posix::close(stray);
            }
        }
        let stdin = std::io::stdin();
        let mut input = stdin.lock();
        let mut line = String::new();
        loop {
            self.reap(false);
            line.clear();
            match input.read_line(&mut line) {
                Ok(0) | Err(_) => break,
                Ok(_) => {}
            }
            let text = line.trim();
            if text.is_empty() { continue; }
            let text = text.to_string();
            if !self.interprete(&text) { break; }
        }
        self.reap(true);
        self.up("bye");
        0
    }
}

//  ------------------------------------------------ interactive mode, Windows
//  WINDOWS HAS NO 'fork' (intend/59 N-33): the child of a choice is this
//  program started again, the choice named, 'HWUT_RUST_RUNNER_SINK' set, its
//  stdout and stderr the sinks. The UP channel is the original stdout; the
//  standard handles then point at 'NUL'.
#[cfg(windows)]
mod windows_handle {
    use std::os::raw::c_void;
    pub const STD_OUTPUT_HANDLE: u32 = -11i32 as u32;
    pub const STD_ERROR_HANDLE:  u32 = -12i32 as u32;
    #[link(name = "kernel32")]
    extern "system" {
        pub fn SetStdHandle(which: u32, handle: *mut c_void) -> i32;
    }
}

#[cfg(windows)]
impl HwutRunner {
    /// RETURN: i32, 0; the child of the interactive mode ran its choice into
    ///         the sinks its stdout and stderr are, then '<hwut-end>' unless
    ///         HWUT_NO_TERMINAL is set; 1 where the choice panicked.
    fn mode_sink(&self, function: fn()) -> i32 {
        let status = match std::panic::catch_unwind(function) {
            Ok(()) => {
                if std::env::var_os("HWUT_NO_TERMINAL").map_or(true, |v| v.is_empty()) {
                    println!("<hwut-end>");
                }
                0
            }
            Err(_) => 1,
        };
        let _ = std::io::stdout().flush();
        let _ = std::io::stderr().flush();
        status
    }

    /// RETURN: &str, the name of the choice whose function is 'function';
    ///         "-" where none is.
    fn name_of(&self, function: fn()) -> String {
        self.choice_list.iter().find(|(_, f)| *f as usize == function as usize)
            .map(|(n, _)| n.clone()).unwrap_or_else(|| NONE.to_string())
    }

    /// RETURN: nothing; 'message' and a newline are written on the UP channel.
    fn up(&mut self, message: &str) {
        if let Some(control) = self.control.as_mut() {
            let _ = writeln!(control, "{}", message);
            let _ = control.flush();
        }
    }

    /// RETURN: nothing; every child that has ended is reported 'done'; where
    ///         'block_f' it waits until none is left.
    fn reap(&mut self, block_f: bool) {
        while !self.pending.is_empty() {
            let mut ended = None;
            for (i, (child, _)) in self.pending.iter_mut().enumerate() {
                if let Ok(Some(status)) = child.try_wait() {
                    ended = Some((i, status.code().unwrap_or(1)));
                    break;
                }
            }
            match ended {
                Some((i, code)) => {
                    let (_, token) = self.pending.swap_remove(i);
                    self.up(&format!("done {} {}", token, code));
                }
                None if block_f => std::thread::sleep(std::time::Duration::from_millis(10)),
                None => return,
            }
        }
    }

    /// RETURN: Some(status), the child's exit status where the choice ran to
    ///         its end in this call (sequential); None where it runs on
    ///         (parallel, reported when reaped). A child that cannot be made
    ///         is status 1.
    fn run_into_sinks(&mut self, function: fn(), sink_out: &str, sink_err: &str, token: &str) -> Option<i32> {
        let out = std::fs::File::create(sink_out);
        let err = std::fs::File::create(sink_err);
        let program = std::env::current_exe();
        let (out, err, program) = match (out, err, program) {
            (Ok(o), Ok(e), Ok(p)) => (o, e, p),
            _ => return Some(1),
        };
        let child = std::process::Command::new(program).arg(self.name_of(function))
            .env(SINK_VARIABLE, "1")
            .stdin(std::process::Stdio::null())
            .stdout(std::process::Stdio::from(out))
            .stderr(std::process::Stdio::from(err))
            .spawn();
        let mut child = match child { Ok(c) => c, Err(_) => return Some(1) };
        if self.parallel_f {
            self.pending.push((child, token.to_string()));
            return None;
        }
        Some(child.wait().ok().and_then(|s| s.code()).unwrap_or(1))
    }

    /// RETURN: i32, 0, once the session ended ('quit' or end of input). The
    ///         original stdout is the UP channel; the standard handles point
    ///         at 'NUL' for output outside a running choice.
    fn mode_interactive(&mut self) -> i32 {
        use std::os::windows::io::{AsRawHandle, FromRawHandle};
        let _ = std::io::stdout().flush();
        let _ = std::io::stderr().flush();
        let original = std::io::stdout().as_raw_handle();
        self.control = Some(unsafe { std::fs::File::from_raw_handle(original) });
        if let Ok(stray) = std::fs::OpenOptions::new().write(true).open("NUL") {
            let handle = stray.as_raw_handle();
            std::mem::forget(stray);                 // held for the session
            unsafe {
                windows_handle::SetStdHandle(windows_handle::STD_OUTPUT_HANDLE, handle as *mut _);
                windows_handle::SetStdHandle(windows_handle::STD_ERROR_HANDLE,  handle as *mut _);
            }
        }
        let stdin = std::io::stdin();
        let mut input = stdin.lock();
        let mut line = String::new();
        loop {
            self.reap(false);
            line.clear();
            match input.read_line(&mut line) {
                Ok(0) | Err(_) => break,
                Ok(_) => {}
            }
            let text = line.trim();
            if text.is_empty() { continue; }
            let text = text.to_string();
            if !self.interprete(&text) { break; }
        }
        self.reap(true);
        self.up("bye");
        0
    }
}

/// RETURN: Option<&str>, the element of 'haystack' least distant from
///         'needle' (Levenshtein; the first of equally distant ones);
///         None where 'needle' is None or 'haystack' is empty.
pub fn levenshtein_best_match<'a>(needle: Option<&str>, haystack: &'a [String]) -> Option<&'a str> {
    let needle = needle?;
    if haystack.is_empty() { return None; }
    if let Some(same) = haystack.iter().find(|h| *h == needle) { return Some(same); }
    let mut best: Option<(&'a str, usize)> = None;
    for key in haystack {
        let distance = levenshtein_distance(needle, key);
        if best.map_or(true, |(_, d)| distance < d) { best = Some((key, distance)); }
    }
    best.map(|(key, _)| key)
}

/// RETURN: usize, the Levenshtein distance between 'a' and 'b', counted in
///         characters.
pub fn levenshtein_distance(a: &str, b: &str) -> usize {
    let (mut a, mut b): (Vec<char>, Vec<char>) = (a.chars().collect(), b.chars().collect());
    if a == b { return 0; }
    if a.is_empty() { return b.len(); }
    if b.is_empty() { return a.len(); }
    if a.len() < b.len() { std::mem::swap(&mut a, &mut b); }
    let mut previous: Vec<usize> = (0..=b.len()).collect();
    for (i, ca) in a.iter().enumerate() {
        let mut current = vec![i + 1];
        for (j, cb) in b.iter().enumerate() {
            let insert   = current[j] + 1;
            let delete   = previous[j + 1] + 1;
            let exchange = previous[j] + if ca == cb { 0 } else { 1 };
            current.push(insert.min(delete).min(exchange));
        }
        previous = current;
    }
    previous[b.len()]
}

/// RETURN: Vec<String>, the fields of a DOWN line: split at blanks; a
/// backslash makes the next character part of the field -- '\ ' a blank,
/// '\\' a backslash (B-45: an absolute path may hold a space).
fn wire_fields(line: &str) -> Vec<String> {
    let mut field_list = Vec::new();
    let mut field = String::new();
    let (mut escaped, mut open) = (false, false);
    for c in line.chars() {
        if escaped {
            field.push(c); escaped = false; open = true;
        } else if c == '\\' {
            escaped = true; open = true;
        } else if c == ' ' || c == '\t' || c == '\r' || c == '\n' {
            if open { field_list.push(std::mem::take(&mut field)); }
            open = false;
        } else {
            field.push(c); open = true;
        }
    }
    if open { field_list.push(field); }
    field_list
}
