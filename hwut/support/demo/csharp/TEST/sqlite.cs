/* ______________________________________________________________________________
 * SQLITE FOR THE SHOP AND ITS FIXTURE -- no test, a helper 'shop.cs' and
 * 'fixture.cs' are compiled with (the Makefile).
 *
 *     using var db = new Sqlite(path, trace: line => Console.Error.WriteLine(line));
 *     db.Execute("UPDATE stock SET qty = qty + ? WHERE item = ?", -1, "apple");
 *     foreach (object[] row in db.Query("SELECT item, qty FROM stock")) ...
 *
 * .NET brings no SQLite; the packages that do ('Microsoft.Data.Sqlite') come
 * from NuGet, and a test here fetches nothing. So the library itself,
 * 'libsqlite3.so.0', is called through P/Invoke -- the way the port's 'Vterm'
 * calls libvterm. What Python's 'sqlite3' gives the Python shop is given here: a
 * connection in autocommit ('isolation_level=None'), a busy timeout
 * ('timeout='), every statement told to a trace ('set_trace_callback'),
 * parameters bound by '?', an error thrown with SQLite's own message.
 * ______________________________________________________________________________
 */
using System;
using System.Collections.Generic;
using System.Linq;
using System.Runtime.InteropServices;

/// A statement SQLite refused, or a database it could not open.
class SqliteError(string message) : Exception(message) { }

sealed class Sqlite : IDisposable
{
    const string LIB = "libsqlite3.so.0";
    const int    OK = 0, ROW = 100, DONE = 101, INTEGER = 1, NULL = 5;
    const int    OPEN_READWRITE = 0x2, OPEN_CREATE = 0x4, OPEN_FULLMUTEX = 0x10000;
    //  SQLITE_TRANSIENT: SQLite copies a bound text before the call returns.
    static readonly IntPtr TRANSIENT = new(-1);

    [DllImport(LIB)] static extern int    sqlite3_open_v2([MarshalAs(UnmanagedType.LPUTF8Str)] string path, out IntPtr db, int flags, IntPtr vfs);
    [DllImport(LIB)] static extern int    sqlite3_close_v2(IntPtr db);
    [DllImport(LIB)] static extern int    sqlite3_busy_timeout(IntPtr db, int ms);
    [DllImport(LIB)] static extern IntPtr sqlite3_errmsg(IntPtr db);
    [DllImport(LIB)] static extern int    sqlite3_prepare_v2(IntPtr db, [MarshalAs(UnmanagedType.LPUTF8Str)] string sql, int n, out IntPtr statement, IntPtr tail);
    [DllImport(LIB)] static extern int    sqlite3_bind_int64(IntPtr statement, int i, long value);
    [DllImport(LIB)] static extern int    sqlite3_bind_text(IntPtr statement, int i, [MarshalAs(UnmanagedType.LPUTF8Str)] string value, int n, IntPtr destructor);
    [DllImport(LIB)] static extern int    sqlite3_step(IntPtr statement);
    [DllImport(LIB)] static extern int    sqlite3_column_count(IntPtr statement);
    [DllImport(LIB)] static extern int    sqlite3_column_type(IntPtr statement, int i);
    [DllImport(LIB)] static extern long   sqlite3_column_int64(IntPtr statement, int i);
    [DllImport(LIB)] static extern IntPtr sqlite3_column_text(IntPtr statement, int i);
    [DllImport(LIB)] static extern int    sqlite3_finalize(IntPtr statement);

    readonly IntPtr         handle;
    readonly Action<string> trace;

    /// RETURN: Sqlite, a connection to the database 'path', created where it does
    ///         not stand, waiting up to 'busyMs' for a lock, every statement told
    ///         to 'trace' (null: none) before it runs; throws SqliteError where
    ///         SQLite cannot open it.
    public Sqlite(string path, int busyMs = 10000, Action<string> trace = null)
    {
        this.trace = trace;
        Check(sqlite3_open_v2(path, out handle, OPEN_READWRITE | OPEN_CREATE | OPEN_FULLMUTEX, IntPtr.Zero));
        sqlite3_busy_timeout(handle, busyMs);
    }

    /// RETURN: List<object[]>, the rows 'sql' yields with 'args' bound to its '?'
    ///         in order (int, long or string), each value a long, a string or
    ///         null; empty for a statement that yields none; throws SqliteError
    ///         with SQLite's message where it fails.
    public List<object[]> Query(string sql, params object[] args)
    {
        trace?.Invoke(sql);
        var rowList = new List<object[]>();
        Check(sqlite3_prepare_v2(handle, sql, -1, out IntPtr statement, IntPtr.Zero));
        try
        {
            for (int i = 0; i < args.Length; ++i)
                Check(args[i] is string text ? sqlite3_bind_text(statement, i + 1, text, -1, TRANSIENT)
                                             : sqlite3_bind_int64(statement, i + 1, Convert.ToInt64(args[i])));
            int code;
            while ((code = sqlite3_step(statement)) == ROW)
                rowList.Add(Enumerable.Range(0, sqlite3_column_count(statement)).Select(i => (object)(sqlite3_column_type(statement, i) switch
                {
                    NULL    => null,
                    INTEGER => sqlite3_column_int64(statement, i),
                    _       => Marshal.PtrToStringUTF8(sqlite3_column_text(statement, i)),
                })).ToArray());
            if (code != DONE) Check(code);
        }
        finally { sqlite3_finalize(statement); }
        return rowList;
    }

    /// RETURN: nothing; 'sql' ran with 'args' bound, its rows (if any) dropped;
    ///         throws SqliteError with SQLite's message where it fails.
    public void Execute(string sql, params object[] args) => Query(sql, args);

    /// RETURN: nothing, where 'code' is SQLITE_OK; throws SqliteError with the
    ///         connection's last message, else.
    void Check(int code)
    {
        if (code != OK) throw new SqliteError(Marshal.PtrToStringUTF8(sqlite3_errmsg(handle)));
    }

    /// RETURN: nothing; the connection is closed.
    public void Dispose() => sqlite3_close_v2(handle);
}
