// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
//_____________________________________________________________________________
//
// PURPOSE: TEXT AS PYTHON PRINTS IT -- so a C# test and a Python test of the
//          same module print the same bytes, and share one GOOD file by a
//          '.link' (bookkeeper B-32).
//
//     PyText.FloatRepr(0.1)          "0.1"         repr(0.1)
//     PyText.FloatRepr(1e-05)        "1e-05"       exponential below 1e-4 ...
//     PyText.FloatRepr(1e16)         "1e+16"       ... and from 1e16 on
//     PyText.StrRepr("it's")         "\"it's\""    repr(str)
//     PyText.BytesRepr(b)            "b'\\x1b[A'"  repr(bytes)
//     PyText.Repr(new[] { 3, 1 })    "[3, 1]"      an array, a List: a list
//     PyText.Repr((3, "a"))          "(3, 'a')"    a tuple is a tuple
//     PyText.Repr(null)              "None"        true: True, false: False
//
// A double's shortest digits that read back are .NET's own ("R"), as Python's
// are; only the layout is Python's.
//_____________________________________________________________________________
#nullable disable
using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Runtime.CompilerServices;
using System.Text;

namespace Hwut
{
    public static class PyText
    {
        /// RETURN: string, 'x' as Python's 'repr(float)' writes it -- the
        ///         shortest decimal that reads back to the same double, fixed
        ///         notation where the decimal point falls in (-4, 16],
        ///         exponential else ('1e-05', '1e+16', 'nan', 'inf', '-0.0').
        public static string FloatRepr(double x)
        {
            if (double.IsNaN(x))      return "nan";
            if (double.IsInfinity(x)) return x < 0 ? "-inf" : "inf";
            if (x == 0.0)             return double.IsNegative(x) ? "-0.0" : "0.0";
            //  '123.45', '1E-05', '1.5E+16': digits, and where the point stands.
            string text     = Math.Abs(x).ToString("R", CultureInfo.InvariantCulture);
            int    e        = text.IndexOf('E');
            string mantissa = e < 0 ? text : text[..e];
            int    dot      = mantissa.IndexOf('.');
            int    point    = (dot < 0 ? mantissa.Length : dot) + (e < 0 ? 0 : int.Parse(text[(e + 1)..], CultureInfo.InvariantCulture));
            string digits   = mantissa.Replace(".", "");           // value = 0.<digits> * 10^point
            int    zeroN    = digits.Length - digits.TrimStart('0').Length;
            digits = digits.Trim('0');
            point -= zeroN;
            string sign = x < 0 ? "-" : "";
            if (point > -4 && point <= 16)
            {
                if (point <= 0)             return sign + "0." + new string('0', -point) + digits;
                if (point >= digits.Length) return sign + digits.PadRight(point, '0') + ".0";
                return sign + digits[..point] + "." + digits[point..];
            }
            int exponent = point - 1;
            return sign + digits[0] + (digits.Length > 1 ? "." + digits[1..] : "")
                   + "e" + (exponent < 0 ? "-" : "+") + Math.Abs(exponent).ToString("00", CultureInfo.InvariantCulture);
        }

        /// RETURN: string, 'text' as Python's 'repr(str)' writes it -- single
        ///         quotes, or double ones where it holds a single quote and no
        ///         double one; the backslash, that quote, tab, line feed and
        ///         carriage return escaped, what Python does not print as
        ///         '\xhh', '\uhhhh' or '\Uhhhhhhhh'.
        public static string StrRepr(string text)
        {
            char quote = text.Contains('\'') && !text.Contains('"') ? '"' : '\'';
            var  result = new StringBuilder().Append(quote);
            for (int i = 0; i < text.Length; ++i)
            {
                int code = text[i];
                if (char.IsHighSurrogate(text[i]) && i + 1 < text.Length && char.IsLowSurrogate(text[i + 1]))
                    code = char.ConvertToUtf32(text[i], text[++i]);
                result.Append(Escaped(code, quote) ?? (
                    code < 0x7f || Printable(code) ? (code < 0x10000 ? ((char)code).ToString() : char.ConvertFromUtf32(code))
                    : code < 0x100   ? $"\\x{code:x2}"
                    : code < 0x10000 ? $"\\u{code:x4}"
                    :                  $"\\U{code:x8}"));
            }
            return result.Append(quote).ToString();
        }

        /// RETURN: string, the bytes 'data' as Python's 'repr(bytes)' writes
        ///         them -- "b'\x1b[A'".
        public static string BytesRepr(byte[] data)
        {
            char quote = data.Contains((byte)'\'') && !data.Contains((byte)'"') ? '"' : '\'';
            return "b" + quote + string.Concat(data.Select(c => Escaped(c, quote)
                                                                ?? (c < 0x7f ? ((char)c).ToString() : $"\\x{c:x2}"))) + quote;
        }

        /// RETURN: string, how Python escapes 'code' in a str and in bytes
        ///         alike; null where the two differ or it stands as it is.
        static string Escaped(int code, char quote) =>
            code == '\\' || code == quote ? "\\" + (char)code
            : code == '\t' ? "\\t" : code == '\n' ? "\\n" : code == '\r' ? "\\r"
            : code < 0x20 || code == 0x7f ? $"\\x{code:x2}" : null;

        /// RETURN: bool, true where Python's 'str.isprintable' holds for the
        ///         code point 'code' (no control, format, surrogate, private,
        ///         unassigned or separator character).
        static bool Printable(int code) => CharUnicodeInfo.GetUnicodeCategory(code) is not (
            UnicodeCategory.Control or UnicodeCategory.Format or UnicodeCategory.Surrogate
            or UnicodeCategory.PrivateUse or UnicodeCategory.OtherNotAssigned or UnicodeCategory.LineSeparator
            or UnicodeCategory.ParagraphSeparator or UnicodeCategory.SpaceSeparator);

        /// RETURN: string, "True" for true, "False" for false.
        public static string Bool(bool value) => value ? "True" : "False";

        /// RETURN: string, 'value' as Python's 'repr' writes the value it stands
        ///         for: null 'None'; bool 'True'/'False'; a double by
        ///         'FloatRepr'; a string by 'StrRepr'; byte[] by 'BytesRepr';
        ///         a tuple '(a, b)', '(a,)'; a dictionary '{k: v}'; any other
        ///         collection a list '[a, b]'; anything else by its 'ToString'.
        public static string Repr(object value) => value switch
        {
            null          => "None",
            bool b        => Bool(b),
            double d      => FloatRepr(d),
            float f       => FloatRepr(f),
            string s      => StrRepr(s),
            char c        => StrRepr(c.ToString()),
            byte[] b      => BytesRepr(b),
            ITuple t      => TupleRepr(Enumerable.Range(0, t.Length).Select(i => t[i])),
            IDictionary d => "{" + string.Join(", ", d.Cast<DictionaryEntry>().Select(e => Repr(e.Key) + ": " + Repr(e.Value))) + "}",
            IEnumerable c => "[" + string.Join(", ", c.Cast<object>().Select(Repr)) + "]",
            IFormattable n => n.ToString(null, CultureInfo.InvariantCulture),
            _             => value.ToString(),
        };

        /// RETURN: string, 'value' as Python's 'str' writes it: a string as it
        ///         stands, everything else as 'Repr' writes it.
        public static string Str(object value) => value as string ?? Repr(value);

        /// RETURN: string, 'items' as Python prints a tuple of them -- '()',
        ///         "('a',)", "('a', 'b')".
        public static string TupleRepr(IEnumerable items)
        {
            List<string> part = items.Cast<object>().Select(Repr).ToList();
            return "(" + string.Join(", ", part) + (part.Count == 1 ? ",)" : ")");
        }

        /// RETURN: int, the characters (code points) of 'text', as Python's
        ///         'len' counts them.
        public static int Length(string text) => text.Length - text.Count(char.IsLowSurrogate);

        /// RETURN: string, 'text' filled with blanks on the right to 'width'
        ///         characters (code points), as Python's '%-6s' counts.
        public static string Ljust(string text, int width) => text + new string(' ', Math.Max(0, width - Length(text)));

        /// RETURN: string, 'text' filled with blanks on the left to 'width'
        ///         characters (code points), as Python's '%6s' counts.
        public static string Rjust(string text, int width) => new string(' ', Math.Max(0, width - Length(text))) + text;
    }
}
