# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#______________________________________________________________________________
#
# PURPOSE: Parse HWUCON, the specification language, into the
#          ANNOTATED TREE -- the port of 'python/hwucon.py'
#          (README-hwucon.txt): every key, every value and every block
#          carries its file-relative position. A test author in any language
#          meets this grammar, and every language is given a parser that
#          behaves the same way: the same tree, the same faults, the same
#          words.
#
#     use Hwucon;
#     my ($document, $fault_list) = Hwucon::parse($text, "f.hocon");
#
#     open(my $fh, "<:raw", "rig.conf") or die;          # or a file handle
#     my ($document, $fault_list) = Hwucon::parse($fh, "rig.conf");
#
#     $document->entry_list      [ Entry { key, key_position, node }, ... ]
#     $document->get("key")      the entry, or undef
#     Scalar  { value, kind, position }    kind: str int float bool null
#     List    { item_list, position }
#     Object  { position, entry_list }
#     Position, Fault            stringify as 'line:column' and
#                                'file:line:column: KIND: message'
#
# VARIANTS AND SYMBOL TABLES (README of 'hwut/hwucon/', sections 5 and 16):
#
#     my %triggered;
#     Hwucon::parse($text, "f.hocon", variant_set => ["OS.WINDOWS"],
#                        given     => [Hwucon::givens($other),
#                                      Hwucon::symbol_table([test => "test-a.pl"])],
#                        triggered => \%triggered);
#
# THE LANGUAGE, HWUCON ('hwut/hwucon/'): nested objects, lists, numbers in
# every radix, 'true'/'false', 'null', '#' and '//' comments, ':' before a
# value (or a brace directly after a key), ',' or the line's end between two
# entries. A bare key is HOCON's unquoted text and a dot in it a path; a key
# in quotes is one key. A string value is
# written in double quotes; a text of several lines in three. Refused by
# name: 'include', '${...}', '+='. The parser accumulates faults and recovers
# at the next line; it never dies for a text. A STRING OF BYTES is read as
# the bytes of a text file -- UTF-8, with or without its mark, or UTF-16
# behind its mark; a string of characters as it stands; a line ends by LF,
# CR LF or CR (README H-67). NOTHING IS REFUSED BUT BY A FAULT: bytes that are
# no text are one fault (H-84); a reading that cannot be is one of the kind
# READING, at no place. Then, and where the room for faults is full, the
# document is empty. Every integer is 64-bit signed; hexadecimal,
# binary and octal are 64-bit patterns (0xFFFF_FFFF_FFFF_FFFF is -1).
# '$"..."' fills in the strings of keys above, '!{ ... }' computes an integer
# from them (intend/61). 'as_unsigned64' is an integer's unsigned reading.
#
# THE KIND IS PYTHON'S TYPE, said: Perl has one scalar, so a value carries
# the kind Python's parser gives it -- 'int' for '42', 'float' for '42.0'.
#______________________________________________________________________________
package Hwucon;
use strict;
use warnings;
# NESTING AS DEEP AS MEMORY ALLOWS (python hwucon, ruled 2026-12-20: "I
# would not rely on the call stack size"): Perl's calls stand on the heap,
# not on a call stack of fixed size, and a nesting of 100 000 is read. Its
# warning past 100 calls deep says nothing here.
no warnings 'recursion';
use Math::BigInt;

#  ------------------------------------------------------------ the records
package Hwucon::Position {
    use overload '""' => sub { "$_[0]{line}:$_[0]{column}" }, fallback => 1;
    sub new    { my ($c, $l, $col) = @_; bless { line => $l, column => $col }, $c }
    sub line   { $_[0]{line} }
    sub column { $_[0]{column} }
}

package Hwucon::Fault {
    # 'file:line:column: KIND: message'; 'file: KIND: message' for a fault
    # at no place -- one of the kind READING ('position' undef).
    use overload '""' => sub { my $f = $_[0];
                               defined $f->{position} ? "$f->{file}:$f->{position}: $f->{kind}: $f->{message}"
                                                      : "$f->{file}: $f->{kind}: $f->{message}" },
                 fallback => 1;
    sub new { my ($c, %a) = @_; bless {%a}, $c }
    sub kind     { $_[0]{kind} }            # 'SYNTAX', 'REFUSED' or 'READING'
    sub file     { $_[0]{file} }
    sub position { $_[0]{position} }
    sub message  { $_[0]{message} }
}

package Hwucon::SourceLine {
    sub new { my ($c, $text, $line, $offset) = @_;
              bless { text => $text, line => $line, column_offset => $offset // 0 }, $c }
    sub place {
        # RETURN: Hwucon::Position of the index 'i' of the text. A COLUMN COUNTS
        #         CODE POINTS (README H-7, ruled 2026-12-22): 'i' counts bytes
        #         where the text came as bytes.
        my ($self, $i) = @_;
        return Hwucon::Position->new($self->{line}, $self->{column_offset}
                                                    + Hwucon::_code_point_n(substr($self->{text}, 0, $i)) + 1);
    }
}

package Hwucon::Scalar {
    sub new      { my ($c, $value, $kind, $pos) = @_; bless { value => $value, kind => $kind, position => $pos }, $c }
    sub value    { $_[0]{value} }
    sub kind     { $_[0]{kind} }
    sub position { $_[0]{position} }
}

package Hwucon::List {
    sub new       { my ($c, $items, $pos) = @_; bless { item_list => $items, position => $pos }, $c }
    sub item_list { @{$_[0]{item_list}} }
    sub position  { $_[0]{position} }
}

package Hwucon::Entry {
    sub new          { my ($c, $k, $kp, $n) = @_; bless { key => $k, key_position => $kp, node => $n }, $c }
    sub key          { $_[0]{key} }
    sub key_position { $_[0]{key_position} }
    sub node         { $_[0]{node} }
}

package Hwucon::Object {
    sub new        { my ($c, $pos) = @_; bless { position => $pos, entry_list => [] }, $c }
    sub position   { $_[0]{position} }
    sub entry_list { @{$_[0]{entry_list}} }
    sub get {
        # RETURN: Hwucon::Entry named 'key'; undef where none is.
        my ($self, $key) = @_;
        for (@{$self->{entry_list}}) { return $_ if $_->{key} eq $key }
        return undef;
    }
    sub keys { map { $_->{key} } @{$_[0]{entry_list}} }
    # RETURN: list, the variants declared -- "OS", "OS.WINDOWS" -- in the order
    #         declared; the document's and a symbol table's alone.
    sub variants { @{$_[0]{variants} // []} }
}

#  --------------------------------------------------------------- the cursor
package Hwucon::Cursor {
    sub new {
        my ($c, $lines) = @_;
        bless { line_list => $lines, line_n => scalar @$lines, i_line => 0, i_col => 0,
                text => @$lines ? $lines->[0]{text} : "" }, $c;
    }
    sub at_end { $_[0]{i_line} >= $_[0]{line_n} || $Hwucon::STOPPED }
    sub peek {
        # RETURN: string, the character 'ahead' places from here on this line;
        #         "\n" at its end; '' beyond the last line.
        my ($self, $ahead) = @_;
        return "" if $self->{i_line} >= $self->{line_n} || $Hwucon::STOPPED;
        my $i = $self->{i_col} + ($ahead // 0);
        return $i < length $self->{text} ? substr($self->{text}, $i, 1) : "\n";
    }
    sub skip { $_[0]{i_col} += $_[1] }
    # RETURN: array ref, the cursor's place, for 'restore'.
    sub saved { [@{$_[0]}{qw(i_line i_col)}] }
    sub restore {
        # RETURN: nothing; the cursor stands at 'place'.
        my ($self, $place) = @_;
        return $self->stop if $Hwucon::STOPPED;
        @$self{qw(i_line i_col)} = @$place;
        $self->{text} = $self->{i_line} < $self->{line_n} ? $self->{line_list}[$self->{i_line}]{text} : "";
    }
    sub child {
        # RETURN: integer, the path of the member 'name' of the object at
        #         'path'; 'name' begins with what it is: 'k' a key, 'i' a
        #         list's index, 'g' the 'given' block, '@' a section.
        my ($self, $path, $name) = @_;
        my $path_db = $self->{path_db};
        return $path_db->{"$path $name"} //= 1 + keys %$path_db;
    }
    # RETURN: nothing. Steps over what is left of a faulty entry or value:
    # to the beginning of the next line -- or, where it stands on this line,
    # to the closer of 'closer_set' that closes what was open before the
    # fault, outside a string. A fault in 'a { c++: 1 }' so leaves the brace
    # to its object (reported 2026-12-20). An entry stops at '}' alone,
    # which a body always takes; a value at ']' too, which its list takes.
    # RETURN: nothing. Steps over the rest of a bare value that is no value --
    # to the ',', the closer, the comment or the line's end that ends what
    # HOCON would read as ONE unquoted string: 'a: xx 1' and the item
    # '[1 zz]' say one fault, not two (2026-12-20).
    sub skip_unquoted {
        my ($self) = @_;
        my ($text, $k, $depth) = ($self->{text}, $self->{i_col}, 0);
        my $n = length $text;
        while ($k < $n) {
            my $c = substr($text, $k, 1);
            if ($c eq '"') {
                for (++$k; $k < $n && substr($text, $k, 1) ne '"'; $k += substr($text, $k, 1) eq "\\" ? 2 : 1) {}
                ++$k;
                next;
            }
            last if $c eq "#" || substr($text, $k, 2) eq "//";
            if ($c eq "{" || $c eq "[") { ++$depth }
            elsif ($c eq "}" || $c eq "]") { last if $depth == 0; --$depth }
            elsif ($c eq "," && $depth == 0) { last }
            ++$k;
        }
        $self->{i_col} = $k < $n ? $k : $n;
    }
    sub skip_entry {
        my ($self, $closer_set) = @_;
        my ($text, $k, $depth) = ($self->{text}, $self->{i_col}, 0);
        my $n = length $text;
        while ($k < $n) {
            my $c = substr($text, $k, 1);
            if ($c eq '"') {
                for (++$k; $k < $n && substr($text, $k, 1) ne '"'; $k += substr($text, $k, 1) eq "\\" ? 2 : 1) {}
                ++$k;
                next;
            }
            last if $c eq "#" || substr($text, $k, 2) eq "//";
            if ($c eq "{" || $c eq "[") { ++$depth }
            elsif ($c eq "}" || $c eq "]") {
                if ($depth == 0 && index($closer_set, $c) >= 0) { $self->{i_col} = $k; return }
                --$depth;
            }
            ++$k;
        }
        $self->skip_line;
    }
    sub stop {
        # RETURN: nothing; the cursor stands behind the last line: the room
        #         for faults is full, and nothing more is read.
        my ($self) = @_;
        @$self{qw(i_line i_col text)} = ($self->{line_n}, 0, "");
        return;
    }
    sub skip_line {
        my ($self) = @_;
        return $self->stop if $Hwucon::STOPPED;
        $self->{i_line} += 1;
        $self->{i_col}   = 0;
        $self->{text}    = $self->{i_line} < $self->{line_n}
                         ? $self->{line_list}[$self->{i_line}]{text} : "";
    }
    sub position {
        my ($self) = @_;
        if ($self->{i_line} >= $self->{line_n}) {
            return Hwucon::Position->new(1, 1) unless @{$self->{line_list}};
            my $last = $self->{line_list}[-1];
            return $last->place(length $last->{text});
        }
        my $line = $self->{line_list}[$self->{i_line}];
        return $line->place($self->{i_col});
    }
}

package Hwucon;

my %BOOL      = (true => 1, false => 0);
my %NULL      = (null => 1);
#  WORDS THAT ARE NO VALUE ANY MORE (intend/61 o-10, ruled 2026-12-19): 'yes'
#  and 'no' -- the Norway problem -- and the other spellings of nothing.
my %RETIRED   = (yes => "true", no => "false", nil => "null", none => "null", nihil => "null");
#  A BARE KEY FOLLOWS HOCON'S UNQUOTED TEXT (intend/61 o-10): none of these
#  characters, no '//', no line end; a blank INSIDE it is part of the key.
my $KEY_STOP  = '$"{}[]:=,+#`^?!@*&\\';
my $DECIMAL_RE = qr/^[-+]?(?:[0-9](?:_?[0-9])*(?:\.(?:[0-9](?:_?[0-9])*)?)?|\.[0-9](?:_?[0-9])*)(?:[eE][-+]?[0-9](?:_?[0-9])*)?$/;
my %RADIX     = ("0x" => 16, "0X" => 16, "0b" => 2, "0B" => 2, "0o" => 8, "0O" => 8);
my %RADIX_DIGIT = (16 => "0123456789abcdefABCDEF", 2 => "01", 8 => "01234567");
my $ROMAN_RE  = qr/^M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})$/;
my %ROMAN     = (I => 1, V => 5, X => 10, L => 50, C => 100, D => 500, M => 1000);
my $NOT_A_TOKEN = \"not a token";
#  A CHARACTER THAT LOOKS LIKE A BLANK, OR LIKE NOTHING, IS NONE OF THEM (README
#  H-83, ruled 2026-12-22): it ends a token and is a fault where it stands. One
#  fixed list, the same in every parser, never '\s'.
my @FOREIGN_RANGE_LIST = (
    [0x0001, 0x0008], [0x000B, 0x000C], [0x000E, 0x001F], [0x007F, 0x00A0],
    [0x00AD, 0x00AD], [0x061C, 0x061C], [0x1680, 0x1680], [0x2000, 0x200B],
    [0x200E, 0x200F], [0x2028, 0x202F], [0x205F, 0x2060], [0x2066, 0x2069],
    [0x3000, 0x3000], [0xFEFF, 0xFEFF],
);
my $QUOTED_PLAIN_RE = qr/\G([^"\\\n]*)"/;
my %ESCAPE    = (n => "\n", t => "\t", '"' => '"', "\\" => "\\");
my $INT64_MIN = Math::BigInt->new("-9223372036854775808");
my $INT64_MAX = Math::BigInt->new("9223372036854775807");
my $UINT64_TOP = Math::BigInt->new("18446744073709551616");
#  VARIANTS (ruled 2026-12-20, README section 16): '@' and a path of names opens
#  a section -- '@OS.WINDOWS' -- which applies where the caller reads for it.
my $VARIANT_PATH_RE = qr/[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)*/;
my $OPERATOR_SET  = "+-*/!%&|^~<>=";
my $DELIMITER_SET = ",:;[]{}()";

package Hwucon::OutOfRange {
    sub new     { my ($c, $m) = @_; bless { message => $m }, $c }
    sub message { $_[0]{message} }
}
package Hwucon;

sub as_unsigned64 {
    # RETURN: integer, the UNSIGNED reading of a 64-bit integer -- its two's
    #         complement pattern, -1 reads 18446744073709551615 (intend/61
    #         o-6); undef where 'kind' says it is no integer.
    my ($value, $kind) = @_;
    return undef unless defined $kind && $kind eq "int";
    return $value & ~0;
}

sub _all_in { my ($text, $set) = @_; return 0 if $text eq ""; index($set, $_) >= 0 || return 0 for split //, $text; 1 }

sub _what_it_is {
    # RETURN: string, 'text' named as what it is where a key was expected.
    my ($text) = @_;
    return "the template sign '\$'"      if $text eq '$';
    return "the operator '$text'"       if _all_in($text, $OPERATOR_SET);
    return "the delimiter '$text'"      if _all_in($text, $DELIMITER_SET);
    return "'$text'";
}

sub _signed {
    # RETURN: (value, 'int') where the Math::BigInt 'big' lies in 64-bit
    #         signed; (OutOfRange) else.
    my ($raw, $big) = @_;
    return ($big->numify, "int") if $big >= $INT64_MIN && $big <= $INT64_MAX;
    return (Hwucon::OutOfRange->new("'$raw' lies beyond the 64-bit signed integers (-9223372036854775808 .. 9223372036854775807)"));
}
my $TRIPLE    = '"""';

#  THE ROOM FOR FAULTS (intend/67 o-17), of the reading that runs: its list of
#  faults, how many it has room for (undef: for all), its cursor, and whether
#  it is full -- then the cursor stands at the text's end.
our ($FAULT_LIST, $FAULT_MAX, $CURSOR, $STOPPED);

sub _room_checked {
    # RETURN: nothing; where the reading's list has no room for a further
    #         fault, the reading is stopped.
    my ($list) = @_;
    return if $STOPPED || !defined $FAULT_MAX || !defined $FAULT_LIST || $list != $FAULT_LIST || @$list < $FAULT_MAX;
    $STOPPED = 1;
    $CURSOR->stop if $CURSOR;
    return;
}

sub _fault {
    my ($list, $kind, $file, $position, $message) = @_;
    push @$list, Hwucon::Fault->new(kind => $kind, file => $file,
                                         position => $position, message => $message);
    _room_checked($list);
}

my $UTF8_RE = qr/[\x00-\x7F]|[\xC2-\xDF][\x80-\xBF]|\xE0[\xA0-\xBF][\x80-\xBF]|[\xE1-\xEC\xEE\xEF][\x80-\xBF]{2}
                 |\xED[\x80-\x9F][\x80-\xBF]|\xF0[\x90-\xBF][\x80-\xBF]{2}|[\xF1-\xF3][\x80-\xBF]{3}
                 |\xF4[\x80-\x8F][\x80-\xBF]{2}/x;

sub _no_text_fault {
    # RETURN: Hwucon::Fault, 'no UTF-8 stands here' (or UTF-16) behind
    #         'before', the text that stood before the byte that does not fit
    #         -- UTF-8, as bytes.
    my ($file, $name, $before) = @_;
    my @line = split /\r\n|\r|\n/, $before, -1;
    @line = ("") unless @line;
    return Hwucon::Fault->new(kind => "SYNTAX", file => $file, message => "no $name stands here",
                              position => Hwucon::Position->new(scalar @line, _code_point_n($line[-1]) + 1));
}

sub _decoded {
    # RETURN: (string, undef), the text of 'source': a string of characters
    #         as it stands; a string of bytes read as its byte order mark
    #         says -- UTF-16 of either order behind its mark, made UTF-8, else
    #         UTF-8, its mark dropped -- and still bytes;
    #         (undef, Hwucon::Fault), the bytes are no such text.
    my ($source, $file) = @_;
    if (utf8::is_utf8($source)) { $source =~ s/\A\x{FEFF}//; return ($source, undef); }
    if ($source =~ /\A(\xFF\xFE|\xFE\xFF)/) {
        my $form = $1 eq "\xFF\xFE" ? "v" : "n";
        my $text = "";
        my $i    = 2;
        my $n    = length $source;
        while ($i < $n) {
            return (undef, _no_text_fault($file, "UTF-16", $text)) if $i + 2 > $n;
            my $code = unpack($form, substr($source, $i, 2));
            my $step = 2;
            if ($code >= 0xD800 && $code <= 0xDFFF) {
                my $low = $code <= 0xDBFF && $i + 4 <= $n ? unpack($form, substr($source, $i + 2, 2)) : 0;
                return (undef, _no_text_fault($file, "UTF-16", $text)) unless $low >= 0xDC00 && $low <= 0xDFFF;
                $code = 0x10000 + (($code - 0xD800) << 10) + ($low - 0xDC00);
                $step = 4;
            }
            my $character = chr $code;
            utf8::encode($character);
            $text .= $character;
            $i    += $step;
        }
        return ($text, undef);
    }
    $source =~ s/\A\xEF\xBB\xBF//;
    pos($source) = 0;
    $source =~ /\G(?:$UTF8_RE)*+/gc;
    return (undef, _no_text_fault($file, "UTF-8", substr($source, 0, pos($source)))) if pos($source) < length $source;
    return ($source, undef);
}

sub _char_at {
    # RETURN: string, the character at 'i' of 'text' -- all its bytes, where the
    #         text came as UTF-8 bytes; '' at its end.
    my ($text, $i) = @_;
    return "" if $i >= length $text;
    my $c = substr($text, $i, 1);
    return $c if ord $c < 0xC2 || utf8::is_utf8($text);
    return substr($text, $i, 4) =~ /\A([\xC2-\xDF][\x80-\xBF]|[\xE0-\xEF][\x80-\xBF]{2}|[\xF0-\xF4][\x80-\xBF]{3})/ ? $1 : $c;
}

sub _code_point_n {
    # RETURN: integer, the number of characters of 'text', bytes or not.
    my ($text) = @_;
    return length $text if $text !~ /[^\x00-\x7F]/ || utf8::is_utf8($text);
    my ($i, $n) = (0, 0);
    while ($i < length $text) { $i += length _char_at($text, $i); $n++ }
    return $n;
}

sub _foreign_at {
    # RETURN: integer, the code point of the foreign character at 'i' of 'text';
    #         0, none stands there.
    my ($text, $i) = @_;
    my $c = _char_at($text, $i);
    return 0 if $c eq "" || $c =~ /\A[ -~\t\r\n]\z/;
    if    (length $c > 1)                         { utf8::decode($c) }
    elsif (ord $c > 0x7F && !utf8::is_utf8($text)) { return 0 }     # inside a character, or no UTF-8
    my $code = ord $c;
    for my $range (@FOREIGN_RANGE_LIST) { return $code if $code >= $range->[0] && $code <= $range->[1] }
    return 0;
}

sub _foreign_text {
    # RETURN: string, the fault's message for the foreign character 'code'.
    return sprintf "U+%04X cannot stand outside quotes and comments: a blank is a space or a tab", $_[0];
}

sub _gap_end {
    # RETURN: integer, the index of the first character at or after 'i' that is
    #         neither a blank nor foreign.
    my ($text, $i) = @_;
    while ($i < length $text) {
        if (substr($text, $i, 1) =~ /[ \t]/) { $i++ }
        elsif (_foreign_at($text, $i))       { $i += length _char_at($text, $i) }
        else                                 { last }
    }
    return $i;
}

sub _foreign_index {
    # RETURN: integer, the index of the first foreign character in [i, end) that
    #         stands in no double quotes; -1, none.
    my ($text, $i, $end) = @_;
    for (; $i < $end; $i++) {
        return $i if _foreign_at($text, $i);
        next if substr($text, $i, 1) ne '"';
        for ($i++; $i < $end && substr($text, $i, 1) ne '"'; $i += substr($text, $i, 1) eq "\\" ? 2 : 1) {}
    }
    return -1;
}

sub _say_foreign {
    # RETURN: nothing; the foreign character at index 'i' of the line is a fault
    #         at its own place -- where the entry being read has named none on
    #         this line yet (README H-83).
    my ($cursor, $i, $file, $fault) = @_;
    return if ($cursor->{foreign_line} // -1) == $cursor->{i_line};
    $cursor->{foreign_line} = $cursor->{i_line} unless $cursor->{mute};
    _fault($fault, "SYNTAX", $file, $cursor->{line_list}[$cursor->{i_line}]->place($i),
           _foreign_text(_foreign_at($cursor->{text}, $i)));
}

sub _step_foreign {
    # RETURN: 1, a foreign character stood at the cursor, blanks before it passed
    #         over: it is named, and the cursor stands behind it, further ones
    #         and the blanks among them; 0, none did, the cursor stays.
    my ($cursor, $file, $fault) = @_;
    return 0 if $cursor->{i_line} >= $cursor->{line_n};
    my $k = _blank_end($cursor->{text}, $cursor->{i_col});
    return 0 unless _foreign_at($cursor->{text}, $k);
    _say_foreign($cursor, $k, $file, $fault);
    $cursor->{i_col} = _gap_end($cursor->{text}, $k);
    return 1;
}

sub _token_at {
    # RETURN: string, the token -- a run of no binder, opener, closer,
    #         separator, blank (' ' or tab, 2026-12-20) or foreign character --
    #         at column 'i' of 'text'.
    my ($text, $i) = @_;
    my $k = $i;
    $k++ while $k < length $text && substr($text, $k, 1) =~ /[^ \t{}\[\]=,:"#]/ && !_foreign_at($text, $k);
    return substr($text, $i, $k - $i);
}

sub _strip { my ($s) = @_; $s =~ s/^[ \t\r\n]+|[ \t\r\n]+$//g; return $s }

sub _bare_key {
    # RETURN: string, the bare key that begins at 'i' -- HOCON's unquoted
    #         text: up to the first character of $KEY_STOP, a foreign one, a '//' or the
    #         line's end, blanks at its end dropped; empty where none begins.
    my ($text, $i) = @_;
    my ($k, $n) = ($i, length $text);
    $k++ while $k < $n && index($KEY_STOP, substr($text, $k, 1)) < 0 && substr($text, $k, 2) ne "//"
               && !_foreign_at($text, $k);
    my $key = substr($text, $i, $k - $i);
    $key =~ s/[ \t]+$//;
    return $key;
}

sub parse {
    # RETURN: (Hwucon::Object, array ref of Hwucon::Fault) -- the
    #         document, every entry of the outermost level, possibly empty;
    #         and every fault found, empty on a clean parse. 'file' names the
    #         file for faults; nothing is opened by it.
    #         THE DOCUMENT IS EMPTY where the reading did not reach the text's
    #         end: the bytes are no text; 'variant_set' names no variant, two
    #         of one namespace, or one that neither the text nor a symbol
    #         table handed in declares (one fault of the kind READING, at no
    #         place); or the room for faults is full.
    #
    # 'source' IS WHAT IS READ (README H-67, H-84): a string -- of characters,
    # or of the bytes of a text file -- or a file handle, read from where it
    # stands to its end and not closed.
    #
    # %reading says what the text is read for (README sections 5 and 16):
    #   variant_set  array ref, the variants, without '@', at most one per
    #                namespace
    #   given        array ref, the symbol tables handed in ('givens',
    #                'symbol_table'), the first looked at first
    #   triggered    hash ref, takes the variants whose section applied
    #   seen         hash ref, takes every variant the text holds a section for
    #   fault_max    THE ROOM FOR FAULTS: undef, every fault is collected; N,
    #                the reading stops at the N-th -- 1, and below, at the first
    my ($source, $file, %reading) = @_;
    my $nothing = sub { return (Hwucon::Object->new(Hwucon::Position->new(1, 1)), [@_]) };
    my $refused = sub { return $nothing->(Hwucon::Fault->new(kind => "READING", file => $file,
                                                                position => undef, message => $_[0])) };
    if (ref $source eq "GLOB" || ref \$source eq "GLOB" || (ref $source && eval { $source->can("read") })) {
        local $/;
        $source = readline($source) // "";
    }
    (my $text, my $no_text) = _decoded($source, $file);
    return $nothing->($no_text) if $no_text;
    my @text = split /\r\n|\r|\n/, $text, -1;
    @text = ("") unless @text;
    my $line_list = [map { Hwucon::SourceLine->new($text[$_], $_ + 1, 0) } 0 .. $#text];
    my (%name, %namespace);
    $name{$_} = 1 for @{$reading{variant_set} // []};
    my @name = sort keys %name;
    for my $name (@name) {
        return $refused->("'$name' names no variant: a variant is '<NAMESPACE>.<NAME>', without '\@'")
            unless $name =~ /\A$VARIANT_PATH_RE\z/ && index($name, ".") >= 0;
        my $namespace = _namespace_of($name);
        return $refused->("'$namespace{$namespace}' and '$name' lie in one namespace, '$namespace': "
                          . "a reading selects one variant of a namespace") if exists $namespace{$namespace};
        $namespace{$namespace} = $name;
    }
    my ($outer, @declared);
    for my $table (reverse @{$reading{given} // []}) {
        $outer = [$table, $outer, "handed in"]             # else a declaration of variants alone
            if $table->entry_list || defined $table->{private};
    }
    for my $table (@{$reading{given} // []}) {
        for my $v ($table->variants) { push @declared, $v unless grep { $_ eq $v } @declared }
    }
    my $read = sub {
        my ($vary) = @_;
        my @fault;
        my $cursor = Hwucon::Cursor->new($line_list);
        #  vary          what the parse for the variants knows; undef, none
        #  discard       > 0: a statement read into nothing
        #  mute          > 0: a section's text read a second time
        #  general_kind  what the objects state GENERALLY -- what a variant may
        #                adapt (H-73): member path -> 1 an object, 0 a value
        #  pending       every key a section states: [owner's path, key, whether
        #                it holds an object, position]
        #  around        THE SECTIONS AROUND the place, innermost first, a chain
        #                [variant, applies, depth, outer]
        #  self_value    [key, general value], where a section's entry is read
        #                in the general one's place
        #  path_db       AN OBJECT'S PATH IS A NUMBER, both readings'
        @$cursor{qw(vary seen triggered declared own_declared discard mute general_kind pending path_db)}
            = ($vary, @reading{qw(seen triggered)}, [@declared], {}, 0, 0, {}, [], $vary ? $vary->{path_db} : {});
        my $room = defined $reading{fault_max} ? ($reading{fault_max} < 1 ? 1 : $reading{fault_max}) : undef;
        local ($FAULT_LIST, $FAULT_MAX, $CURSOR, $STOPPED) = (\@fault, $room, $cursor, 0);
        my $document = _parse_body($cursor, undef, $file, \@fault, $outer);
        $document->{variants} = $cursor->{declared};
        _check_adapted($cursor, $file, \@fault);
        if ($STOPPED) {
            #  THE ROOM FOR FAULTS IS FULL: what stands is of a text cut short.
            splice @fault, $room;
            return (Hwucon::Object->new(Hwucon::Position->new(1, 1)), \@fault, $cursor, 1);
        }
        return ($document, \@fault, $cursor, 0);
    };
    return ($read->(undef))[0, 1] unless @name;
    #  TWO READINGS (README H-73): the first finds where the sections that
    #  apply stand; where none does, it is the answer. The second puts each
    #  section's entry where the general one stands, so that every relation
    #  below it reads the variant's value.
    my $vary = { name_set => \%name, apply_f => 0, pick_db => {}, applied => {}, path_db => {} };
    my ($document, $fault, $cursor, $stopped_f) = $read->($vary);
    return ($document, $fault) if $stopped_f;
    my @known = @{$cursor->{declared}};
    for my $name (@known ? @name : ()) {
        return $refused->("'$name' is not declared by the text or a symbol table handed in; declared: "
                          . join(", ", map { "\@$_" } grep { /\./ } @known)) unless grep { $_ eq $name } @known;
    }
    #  A VARIANT ADAPTS WHAT STANDS (H-73): an entry picked for a key that the
    #  object does not state as a value is a fault, and applies nowhere.
    for my $path (keys %{$vary->{pick_db}}) {
        delete $vary->{pick_db}{$path} if $cursor->{general_kind}{$path} // 1;
    }
    return ($document, $fault) unless %{$vary->{pick_db}};
    $vary->{apply_f} = 1;
    return ($read->($vary))[0, 1];
}

sub givens {
    # RETURN: Object, the SYMBOL TABLE of the text (README H-75): the keys of
    #         its outermost 'given { }' block and the variants it declares, for
    #         the 'given' of another parse; undef, the text states no 'given'
    #         block and declares no variant.
    my ($document) = @_;
    my $block = $document->{private};
    return undef unless defined $block || $document->variants;
    my $table = Hwucon::Object->new(($block // $document)->position);
    $table->{entry_list} = [defined $block ? $block->entry_list : ()];
    $table->{private}    = $block->{private} if defined $block;
    $table->{variants}   = $document->{variants};
    return $table;
}

sub symbol_table {
    # RETURN: Object, a symbol table of 'pairs' -- [key => value, ...] of
    #         strings and Hwucon::Scalar, which says another kind than
    #         'str' --, in that order, every node at 1:1.
    my ($pairs) = @_;
    my $position = Hwucon::Position->new(1, 1);
    my $table    = Hwucon::Object->new($position);
    for (my $k = 0; $k < @$pairs; $k += 2) {
        my ($key, $value) = @$pairs[$k, $k + 1];
        $value = Hwucon::Scalar->new($value, "str", $position) unless ref $value;
        push @{$table->{entry_list}}, Hwucon::Entry->new($key, $position, $value);
    }
    return $table;
}

sub _namespace_of {
    # RETURN: string, the namespace of the variant 'name': what stands before
    #         its last dot; all of it, where it has none.
    my ($name) = @_;
    my $k = rindex($name, ".");
    return $k < 0 ? $name : substr($name, 0, $k);
}

sub _parse_body {
    #  'scope' are the objects around this one, a chain [innermost, outer,
    #  handed in, key] ending in undef: the third is set for a symbol table
    #  handed in, the fourth for the entry of a section read for that key,
    #  whose general value stands first -- a level costs one pair, not a copy: where a name
    #  of '$"..."' or '!{ ... }' is looked up (intend/61). 'into', where given,
    #  is the object that stands: the body DESCRIBES FURTHER MEMBERS of it
    #  (intend/61 o-10, ruled 2026-12-19). 'path' names the body from the
    #  document; 'owner', [object, path], is whose sections stand here, the
    #  body's own where undef; 'section' the section the body is of.
    #  'form', the rows of a folded table: the entries are its rows.
    my ($cursor, $terminator, $file, $fault, $outer, $into, $path, $owner, $section, $form) = @_;
    my $result = $into // Hwucon::Object->new($cursor->position);
    my $scope  = [$result, $outer];
    $path  //= 0;
    $owner //= [$result, $path];
    #  THE SECTIONS OF THIS LEVEL (README H-71): the first of them and, by
    #  variant, every one: [place, path, the one it relates to].
    my $level = { first => undef, section_db => {} };
    while (1) {
        _skip_blank($cursor);
        next if _step_foreign($cursor, $file, $fault);
        if ($cursor->at_end) {
            _fault($fault, "SYNTAX", $file, $cursor->position,
                   "unterminated object: '$terminator' missing") if defined $terminator;
            return $result;
        }
        my $c = $cursor->peek;
        if (defined $terminator && $c eq $terminator) { $cursor->skip(1); return $result }
        elsif ($c eq "}") {
            _fault($fault, "SYNTAX", $file, $cursor->position, "unmatched '}'");
            $cursor->skip(1);
        }
        else {
            my $line_before = $cursor->{i_line};
            if (defined $section) { _section_entry($cursor, $section, $file, $fault, $scope, $path, $owner, $level, $form) }
            else                  { _parse_entry($cursor, $result, $file, $fault, $scope, $path, undef, $owner, $level, $form) }
            next if $cursor->{i_col} == 0 && $cursor->{i_line} > $line_before;   # it left its line already
            next if $cursor->{i_line} >= $cursor->{line_n};
            # A '}' BEHIND A VALUE is no separator's business: it closes this
            # object, or the body says "unmatched '}'" itself.
            my $found = _rest_of_line_free($cursor, "}");
            if (_step_foreign($cursor, $file, $fault)) {
                $cursor->skip_entry('}') if defined _rest_of_line_free($cursor, "}");
            }
            elsif (defined $found) {
                _separator_fault($cursor, $file, $fault, "a value", $found);
                $cursor->skip_entry('}');
            }
            $cursor->{foreign_line} = -1 unless $cursor->{mute};
        }
    }
}

sub _section_entry {
    # RETURN: nothing; one entry of 'section' is read into its body, and its key
    #         noted, to be checked against what the object states
    #         ('_check_adapted'). ITS FAULTS ARE SAID HERE, in every reading. In
    #         the first, a value of a section that applies is PICKED for its
    #         key where no deeper section picks one.
    #
    # A section is a hash: 'owner_path', the path of the object adapted; 'body',
    # 'body_path', what its entries are read into; 'depth'; 'context', the
    # sections around and itself; 'record_f', its entries are picked.
    my ($cursor, $section, $file, $fault, $scope, $path, $owner, $level, $form) = @_;
    my ($begin, $body) = ($cursor->saved, $section->{body});
    my $cell_f = ref $form eq "Hwucon::Cell";
    my $bare_f = $cell_f ? !$form->{quoted_f} : $cursor->peek ne '"';
    my ($key, $object_f) = $cell_f ? ($form->{key}, $cursor->peek eq "{" ? 1 : 0) : _peeked_key($cursor, $form);
    #  ONE MISTAKE, ONE FAULT: a key stated twice in the section, a path
    #  ('a.b') or 'given' -- refused as written -- is not checked too.
    if (defined $key && !$cursor->{mute} && !defined $body->get($key)
        && !($bare_f && (index($key, ".") >= 0 || $key eq "given"))) {
        #  The columns of a table behind the key are passed over.
        (undef, $object_f) = _peeked_key($cursor, undef, 1) if !defined $form;
        push @{$cursor->{pending}}, [$section->{owner_path}, $key, $object_f, $cursor->position];
    }
    my $n = @{$body->{entry_list}};
    _parse_entry($cursor, $body, $file, $fault, $scope, $path, $section, $owner, $level, $form);
    return if !$section->{record_f} || @{$body->{entry_list}} <= $n;
    my $entry = $body->{entry_list}[-1];
    return if ref $entry->node eq "Hwucon::Object";
    my $member   = $cursor->child($section->{owner_path}, "k" . $entry->key);
    my $pick_db  = $cursor->{vary}{pick_db};
    $pick_db->{$member} = { place => $begin, %$section{qw(body_path depth context)}, form => $cell_f ? $form : undef }
        if !defined $pick_db->{$member} || $pick_db->{$member}{depth} < $section->{depth};
}

sub _peeked_key {
    # RETURN: (key, object_f), the key that begins at the cursor, and whether
    #         its entry holds an object ('k { }', 'k: { }' -- with 'head_f', a
    #         table 'k [ ... ] { }': its columns are passed over -- or a row of
    #         one, 'form' its rows); (undef, 0), no key begins there. The
    #         cursor stays, no fault is said.
    my ($cursor, $form, $head_f) = @_;
    return (undef, 0) if $cursor->peek eq '@';
    my $place = $cursor->saved;
    my $key   = _parse_key($cursor, "", []);
    #  A key that a foreign character parts from no binder is none: the entry says
    #  that alone (H-83).
    my $k = _gap_end($cursor->{text}, $cursor->{i_col});
    $key = undef if $k != _blank_end($cursor->{text}, $cursor->{i_col}) && _char_at($cursor->{text}, $k) !~ /[:{]/;
    $cursor->{i_col} = $k;
    _parse_head($cursor, "", [], "") if $head_f && !defined $form && $cursor->peek eq "[";
    if ($cursor->peek eq ":") { $cursor->skip(1); $cursor->{i_col} = _gap_end($cursor->{text}, $cursor->{i_col}) }
    my $object_f = defined $form || $cursor->peek eq "{" ? 1 : 0;
    $cursor->restore($place);
    return ($key, $object_f);
}

sub _check_adapted {
    # RETURN: nothing. A VARIANT ADAPTS WHAT STANDS (ruled 2026-12-21, README
    #         H-73): every key a section states must be stated by its object
    #         generally, an object as an object and a value as a value; a fault
    #         each, else -- the same in every reading.
    my ($cursor, $file, $fault) = @_;
    my %refused;                      # paths below a key refused: no second fault there
    for my $p (sort { $a->[3]{line} <=> $b->[3]{line} || $a->[3]{column} <=> $b->[3]{column} } @{$cursor->{pending}}) {
        my ($path, $key, $object_f, $position) = @$p;
        my $member = $cursor->child($path, "k$key");
        if ($refused{$path}) { $refused{$member} = 1 if $object_f; next }
        my $kind = $cursor->{general_kind}{$member};
        $refused{$member} = 1 if $object_f && !$kind;
        _fault($fault, "SYNTAX", $file, $position,
               !defined $kind ? "'$key': the object states no '$key'; a variant adapts what stands"
               : $kind        ? "'$key' is an object; a variant adapts its members: '$key { ... }'"
                              : "'$key' is a value, not an object; a variant replaces it as a value")
            if !defined $kind || $kind != $object_f;
    }
}

sub _rest_of_line_free {
    # RETURN: undef, what follows a value on its line is a ',', the line's
    #         end, a comment, or 'closer'; else what stands there. A BLANK
    #         NEVER SEPARATES (intend/61 o-10, ruled 2026-12-19).
    my ($cursor, $closer) = @_;
    my $text = $cursor->{text};
    my $k    = _blank_end($text, $cursor->{i_col});
    return undef if $k >= length $text;
    my $c = substr($text, $k, 1);
    return undef if $c eq "#" || $c eq "," || substr($text, $k, 2) eq "//";
    return undef if defined $closer && $c eq $closer;
    return _char_at($text, $k);
}

sub _separator_fault {
    my ($cursor, $file, $fault, $what, $found) = @_;
    my $at = $cursor->position;
    _fault($fault, "SYNTAX", $file,
           Hwucon::Position->new($at->{line}, $at->{column} + _blank_end($cursor->{text}, $cursor->{i_col}) - $cursor->{i_col}),
           "after $what stands ',' or the line's end, not " . _what_it_is($found));
}

sub _value_missing {
    # RETURN: 1, nothing but blanks, a comment, or a ',', '}' or ']' follows
    #         'i' on the line: a binder stands without its value.
    my ($text, $i) = @_;
    my $k = _blank_end($text, $i);
    return 1 if $k >= length $text;
    return 1 if index("#,}]", substr($text, $k, 1)) >= 0 || substr($text, $k, 2) eq "//";
    return 0;
}

sub _member_object {
    # RETURN: Object, the object the member 'name' of 'object' holds -- made,
    #         and empty, where none stands yet; undef, the member stands and
    #         holds no object: the path 'key' cannot describe a member of it
    #         (fault recorded).
    my ($object, $name, $quoted_f, $key, $key_position, $file, $fault) = @_;
    if ($name eq "given" && !$quoted_f) {
        $object->{private} //= Hwucon::Object->new($key_position);
        return $object->{private};
    }
    my $standing = $object->get($name);
    if (!defined $standing) {
        my $result = Hwucon::Object->new($key_position);
        push @{$object->{entry_list}}, Hwucon::Entry->new($name, $key_position, $result);
        return $result;
    }
    return $standing->node if ref $standing->node eq "Hwucon::Object";
    _fault($fault, "SYNTAX", $file, $key_position,
           "'$name' holds " . _kind_text($standing->node) . "; '$key' cannot describe a member of it");
    return undef;
}

sub _parse_entry {
    # RETURN: nothing; one 'key: value' pair -- or a variant section, or the
    #         declaration 'variants [ ... ]' -- is read into 'object', whose
    #         path is 'path'; faults recover at the next line. 'section' is the
    #         one the entry stands in directly (undef: none), 'owner', [object,
    #         path], whose sections stand here, 'level' the sections of this
    #         level.
    #         'form': a cell, the entry is a cell of a folded table and
    #         begins with its value; rows, it is a row of one; undef, any other.
    my ($cursor, $object, $file, $fault, $scope, $path, $section, $owner, $level, $form) = @_;
    my $cell = ref $form eq "Hwucon::Cell" ? $form : undef;
    my $rows = ref $form eq "Hwucon::Rows" ? $form : undef;
    if ($cursor->peek eq '@' && !defined $cell) {
        return _refused_section($cursor, $rows, $file, $fault) if defined $rows;
        return _parse_section($cursor, $owner, $path, $level, $file, $fault, $scope);
    }
    my ($begin, $entry_scope, $entry_path) = ($cursor->saved, $scope, $path);
    my $key_position = $cursor->position;
    my $quoted_f     = defined $cell ? $cell->{quoted_f} : $cursor->peek eq '"';
    my $key_col      = $cursor->{i_col};
    my $key = defined $cell ? $cell->{key} : _parse_key($cursor, $file, $fault);
    if (!defined $key) { $cursor->skip_entry('}'); return }
    if (!$quoted_f && $key eq "include") {
        #  'include' BARE IS REFUSED, IN QUOTES IT IS A KEY (2026-12-20).
        _fault($fault, "REFUSED", $file, $key_position,
               "'include' is not supported: a specification refers to nothing outside its file; a key of that name carries quotes: \"include\"");
        $cursor->skip_entry('}');
        return;
    }
    #  Blanks only: a comment between a key and its binder leaves the key
    #  without one.
    #  A cell stands where its value begins; no binder is looked for.
    $cursor->{i_col} = _blank_end($cursor->{text}, $cursor->{i_col}) unless defined $cell;
    #  A FOREIGN CHARACTER IS NAMED AND STEPPED OVER: where the binder stands
    #  behind it, the entry is read on (README H-83).
    if (!defined $cell && _step_foreign($cursor, $file, $fault) && $cursor->peek ne ":" && $cursor->peek ne "{"
        && !($cursor->peek eq "[" && ($quoted_f || $key ne "given"))) {
        $cursor->skip_entry('}');
        return;
    }
    if (!$quoted_f && $key eq "variants") {
        _declaration($cursor, $key_position, $path == 0 && !defined $section && !defined $cursor->{around}
                                             && !$cursor->{discard}, $file, $fault);
        return;
    }
    #  A FOLDED TABLE (README H-85): the columns stand behind the key.
    my $head;
    if (defined $rows) {
        if ($cursor->peek ne ":") {
            _fault($fault, "SYNTAX", $file, $cursor->position,
                   "a row of a table is written '" . ($quoted_f ? "\"$key\"" : $key) . ": [ ... ]'");
            _skip_block($cursor);
            return;
        }
    }
    elsif (!defined $cell && $cursor->peek eq "[" && ($quoted_f || $key ne "given")) {
        $head = _parse_head($cursor, $file, $fault, $key);
        if (!defined $head) { $cursor->skip_entry('}'); return }
    }
    my $c = $cursor->peek;
    if (defined $cell) { }                 # the head bound it
    elsif ($c eq ":") {
        $cursor->skip(1);
        my $foreign_f = _step_foreign($cursor, $file, $fault);
        if (_value_missing($cursor->{text}, $cursor->{i_col})) {
            #  A BINDER WITH NO VALUE (intend/61 o-10): nothing is written 'null'.
            _fault($fault, "SYNTAX", $file, $cursor->position,
                   "a value is missing after ':'; nothing is written 'null'") unless $foreign_f;
            my $k = _blank_end($cursor->{text}, $cursor->{i_col});
            if ($k < length $cursor->{text} && index(",}]", substr($cursor->{text}, $k, 1)) >= 0) { $cursor->{i_col} = $k }
            else { $cursor->skip_entry('}') }
            return;
        }
        _skip_space($cursor);
    }
    elsif ($c eq "{") { }
    elsif ($c eq "+" && $cursor->peek(1) eq "=") {
        _fault($fault, "REFUSED", $file, $cursor->position, "'+=' does not exist here");
        $cursor->skip_entry('}');
        return;
    }
    elsif ($c eq "=") {
        #  ONLY ':' BINDS (intend/61 o-10, ruled 2026-12-19).
        _fault($fault, "REFUSED", $file, $cursor->position, "'=' does not exist here: a key is bound with ':'");
        $cursor->skip_entry('}');
        return;
    }
    elsif ($c ne "" && $c ne "\n" && index($KEY_STOP, $c) >= 0 && index(",}]#", $c) < 0) {
        my $written = substr($cursor->{text}, $key_col);
        ($written) = split /[:{=]/, $written, 2;
        ($written //= "") =~ s/^[ \t]+|[ \t]+$//g;
        _fault($fault, "SYNTAX", $file, $cursor->position,
               "'$c' cannot stand in a bare key: a key with it carries quotes: \"$written\"");
        $cursor->skip_entry('}');
        return;
    }
    else {
        _fault($fault, "SYNTAX", $file, $cursor->position, "expected ':' or '{' after key '$key'");
        $cursor->skip_entry('}');
        return;
    }
    if (defined $rows && $cursor->peek ne "[") {
        _fault($fault, "SYNTAX", $file, $cursor->position, "a row of a table is written '[ ... ]', a cell per column");
        _skip_block($cursor);
        return;
    }
    #  A DOT IN A BARE KEY IS A PATH, as in HOCON (intend/61 o-10): a key in
    #  quotes is one key, dots and all.
    my @name = ($quoted_f || index($key, ".") < 0) ? ($key) : split(/\./, $key, -1);
    if (grep { $_ eq "" } @name) {
        _fault($fault, "SYNTAX", $file, $key_position, "'$key' is no path: a name is missing beside a dot");
        $cursor->skip_entry('}');
        return;
    }
    if (defined $section && (@name > 1 || (!$quoted_f && $key eq "given"))) {
        #  A SECTION ADAPTS ITS OBJECT MEMBER BY MEMBER, an object in it the
        #  members of the object of that name: written as the object is.
        _fault($fault, "SYNTAX", $file, $key_position,
               @name == 1 ? "'given' stands in no variant section"
               : "a variant section states keys as its object does, not '$key': '" . join(" { ", @name)
                 . ": ... }'" . " }" x (@name - 2));
        $cursor->skip_entry('}');
        return;
    }
    my $vary      = $cursor->{vary};
    my $general_f = !defined $section && !$cursor->{mute};
    my $apply_f   = defined $vary && $vary->{apply_f} && !$cursor->{discard} && !defined $section;
    my $member;
    for my $k (0 .. $#name) {
        my $given_f = !$quoted_f && $name[$k] eq "given";
        $member = $cursor->child($path, $given_f ? "g" : "k$name[$k]");
        if (!$given_f) {
            $cursor->{general_kind}{$member} = 1 if $general_f && $k < $#name;
            return _overridden($cursor, $begin, $entry_scope, $entry_path, $object, $path, $member,
                               $file, $fault, $scope, [@name[0 .. $k]], $form)
                if $apply_f && exists $vary->{pick_db}{$member};
        }
        last if $k == $#name;
        $object = _member_object($object, $name[$k], $quoted_f, $key, $key_position, $file, $fault);
        if (!defined $object) { $cursor->skip_entry('}'); return }
        $scope = [$object, $scope];
        $path  = $member;
    }
    my $name = $name[-1];
    if ($name eq "given" && !$quoted_f) {
        # THE AUTHOR'S OWN KEYS (intend/61 o-7): seen by the templates and
        # expressions below, part of no result.
        if ($cursor->peek ne "{") {
            _parse_value($cursor, $file, $fault, 0, $scope, 0);
            _fault($fault, "SYNTAX", $file, $key_position,
                   "'given' holds the keys that templates and expressions name; it is written 'given { ... }'");
            return;
        }
        $object->{private} //= Hwucon::Object->new($key_position);
        $cursor->skip(1);
        _parse_body($cursor, "}", $file, $fault, $scope, $object->{private}, $member);
        return;
    }
    if (defined $section) {
        $scope = [_general_value($cursor, $name, $owner, $scope), $scope, undef, $name];
        $cursor->{self_value} = undef;
    }
    my $standing = $object->get($name);
    my $stands   = defined $standing && ref $standing->node eq "Hwucon::Object" ? $standing->node : undef;
    #  AN OBJECT, HOWEVER IT IS WRITTEN: '{ }', a table of named rows, a row.
    my $brace_f  = $cursor->peek eq "{" || defined $rows;
    my $body     = sub {
        # RETURN: the object that begins at the cursor, read by the form it is
        #         written in: (into, path, owner, section).
        $cursor->skip(1);
        return _parse_row($cursor, $rows, $file, $fault, $scope, @_) if defined $rows;
        return _parse_body($cursor, "}", $file, $fault, $scope, @_[0 .. 3], $head);
    };
    if (defined $rows && !$cursor->{discard}) {
        if ($rows->{row_set}{"$path/$name"}++) {
            #  ONE MISTAKE, ONE FAULT: a row stated twice is refused whole.
            _fault($fault, "SYNTAX", $file, $key_position, "duplicate key '$key'; the first stands, this one is refused");
            _skip_block($cursor);
            return;
        }
    }
    my $enter    = sub {
        if (defined $standing) {
            _fault($fault, "SYNTAX", $file, $key_position, "duplicate key '$key'; the first stands, this one is refused");
        }
        else { push @{$object->{entry_list}}, Hwucon::Entry->new($name, $key_position, $_[0]) }
    };
    if (defined $section && $brace_f) {
        #  AN OBJECT IN A SECTION ADAPTS THE MEMBERS of the general object of
        #  its name (ruled 2026-12-21): read as a section of that object.
        my $into  = $stands // Hwucon::Object->new($key_position);
        my $inner = { %$section, owner_path => $cursor->child($section->{owner_path}, "k$name"),
                      body => $into, body_path => $member };
        $body->($into, $member, [undef, $inner->{owner_path}], $inner);
        $enter->($into) unless defined $stands;
        return;
    }
    $cursor->{general_kind}{$member} = $brace_f || defined $stands ? 1 : 0 if $general_f;
    if ($brace_f && defined $stands) {
        #  FURTHER MEMBERS OF AN OBJECT THAT STANDS: described, not merged.
        $body->($stands, $member, undef, undef);
        return;
    }
    my $node = defined $head && !$brace_f      ? _parse_row_list($cursor, $head, $file, $fault, $scope, $member)
             : defined $head || defined $rows  ? $body->(undef, $member, undef, undef)
             : _parse_value($cursor, $file, $fault, defined $cell ? 1 : 0, $scope, $member);
    return unless defined $node;
    $cursor->{general_kind}{$member} = ref $node eq "Hwucon::Object" ? 1 : 0 if $general_f;
    $enter->($node);
}

#  ------------------------------------------------------------ folded tables
#  A CELL of a folded table is an entry whose key stands in the table's head:
#  { key, quoted_f }, blessed 'Hwucon::Cell'. THE ROWS of one, blessed
#  'Hwucon::Rows': 'cell_list', a cell per column, undef for a column whose
#  name is a fault; 'fault_f', the head holds one: no row is held to its
#  count; 'list_f', the rows stand in a list, without names; 'row_set', path
#  and name of each row read (README H-85, H-86).
sub _parse_head {
    # RETURN: rows, the columns of the folded table 'key'; the cursor stands on
    #         the '{' or ':' that opens its rows. undef, no table stands here
    #         (fault recorded). A column is a key, written as a key. A COLUMN
    #         THAT IS NONE is a fault, and the rows are read all the same: one
    #         mistake, one fault.
    my ($cursor, $file, $fault, $key) = @_;
    my (@found, @cell, @column);   # 'found' is said only where rows follow
    $cursor->skip(1);
    while (1) {
        _skip_blank($cursor);
        next if _step_foreign($cursor, $file, \@found);
        if ($cursor->at_end) {
            _fault($fault, "SYNTAX", $file, $cursor->position, "unterminated columns of '$key': ']' missing");
            return undef;
        }
        if ($cursor->peek eq "]") { $cursor->skip(1); last }
        my $position = $cursor->position;
        my $quoted_f = $cursor->peek eq '"' ? 1 : 0;
        my $name     = _parse_key($cursor, $file, \@found);
        if (!defined $name) { push @cell, undef; $cursor->skip_entry(']'); next }
        my $stray = _rest_of_line_free($cursor, "]");
        if (_step_foreign($cursor, $file, \@found)) {
            $cursor->skip_unquoted if defined _rest_of_line_free($cursor, "]");
        }
        elsif (defined $stray) {
            $cursor->{i_col} = _blank_end($cursor->{text}, $cursor->{i_col});
            _fault(\@found, "SYNTAX", $file, $cursor->position,
                   "after a column stands ',' or the line's end, not " . _what_it_is($stray));
            $cursor->skip_unquoted;
        }
        my @path    = $quoted_f ? ($name) : split(/\./, $name, -1);
        my $message = _column_refused($name, \@path, $quoted_f, \@column);
        _fault(\@found, "SYNTAX", $file, $position, $message) if defined $message;
        push @cell, defined $message ? undef : bless({ key => $name, quoted_f => $quoted_f }, "Hwucon::Cell");
    }
    my $text = $cursor->{text};
    my $k    = $cursor->{i_col} = _blank_end($text, $cursor->{i_col});
    my $at   = sub { $_[0] < length $text ? substr($text, $_[0], 1) : "" };
    if    ($at->($k) eq ":") { $k = _blank_end($text, $k + 1) }
    elsif ($at->($k) eq "[") { $k = length $text }
    if ($at->($k) ne "{" && $at->($k) ne "[") {
        _fault($fault, "SYNTAX", $file, $cursor->position,
               "behind the columns of '$key' stand its rows, '{' or ': ['; a list is written '$key: [ ... ]'");
        return undef;
    }
    _fault(\@found, "SYNTAX", $file, $cursor->position, "a table has a column") unless @cell;
    push @$fault, @found;
    _room_checked($fault);
    return bless { cell_list => \@cell, fault_f => @found ? 1 : 0, list_f => $at->($k) eq "[" ? 1 : 0, row_set => {} },
                 "Hwucon::Rows";
}

sub _column_refused {
    # RETURN: string, why the key 'name', the path 'path', is no column beside
    #         those of 'column' -- [name, path] each; undef, it is one, and
    #         'column' has taken it.
    my ($name, $path, $quoted_f, $column) = @_;
    return "'$name' is no column; a key of that name carries quotes: \"$name\""
        if !$quoted_f && grep { $path->[0] eq $_ } qw(given variants include);
    return "'$name' is no path: a name is missing beside a dot" if !@$path || grep { $_ eq "" } @$path;
    my $begins = sub {
        my ($longer, $shorter) = @_;
        return 0 if @$shorter > @$longer;
        $shorter->[$_] eq $longer->[$_] || return 0 for 0 .. $#$shorter;
        return 1;
    };
    return "column '$name' stands twice" if grep { @{$_->[1]} == @$path && $begins->($_->[1], $path) } @$column;
    #  THE FIRST COLUMN THAT LEADS THROUGH ITS PATH -- or, where none does,
    #  the one whose path is the shortest beginning of it.
    my ($other) = grep { $begins->($_->[1], $path) } @$column;
    if (!defined $other) {
        for my $c (@$column) {
            $other = $c if $begins->($path, $c->[1]) && (!defined $other || @{$c->[1]} < @{$other->[1]});
        }
    }
    return "column '$name' and column '$other->[0]' state the same member" if defined $other;
    push @$column, [$name, $path];
    return undef;
}

sub _parse_row_list {
    # RETURN: Hwucon::List, the rows of a folded table up to ']', an object each.
    my ($cursor, $rows, $file, $fault, $scope, $path) = @_;
    my $position = $cursor->position;
    my @row;
    $cursor->skip(1);
    while (1) {
        _skip_blank($cursor);
        next if _step_foreign($cursor, $file, $fault);
        if ($cursor->at_end || $cursor->peek eq "}") {
            _fault($fault, "SYNTAX", $file, $cursor->position,
                   "unterminated table: ']' missing" . ($cursor->at_end ? "" : " before '}'"));
            last;
        }
        if ($cursor->peek eq "]") { $cursor->skip(1); last }
        if ($cursor->peek eq "@") { _refused_section($cursor, $rows, $file, $fault); next }
        if ($cursor->peek ne "[") {
            _fault($fault, "SYNTAX", $file, $cursor->position, "a row of a table is written '[ ... ]', a cell per column");
            _skip_block($cursor, "]");
            next;
        }
        $cursor->skip(1);
        my $line = $cursor->{i_line};
        push @row, _parse_row($cursor, $rows, $file, $fault, $scope, undef, $cursor->child($path, "i" . @row));
        next if $cursor->{i_line} >= $cursor->{line_n} || ($cursor->{i_col} == 0 && $cursor->{i_line} > $line);
        my $found = _rest_of_line_free($cursor, "]");
        if (defined $found && $found ne "}"
            && !_foreign_at($cursor->{text}, _blank_end($cursor->{text}, $cursor->{i_col}))) {
            $cursor->{i_col} = _blank_end($cursor->{text}, $cursor->{i_col});
            _fault($fault, "SYNTAX", $file, $cursor->position,
                   "after a row stands ',' or the line's end, not " . _what_it_is($found));
            $cursor->skip_unquoted;
        }
    }
    return Hwucon::List->new(\@row, $position);
}

sub _parse_row {
    # RETURN: Hwucon::Object, the cells up to ']' as the members the columns
    #         name -- 'into' itself, where it is given. A CELL IS READ BY
    #         '_parse_entry', its column as the key: only so does a variant
    #         reach it (README H-86). 'owner', 'section': as '_parse_body'
    #         takes them.
    my ($cursor, $rows, $file, $fault, $outer, $into, $path, $owner, $section) = @_;
    my $result = $into // Hwucon::Object->new($cursor->position);
    my $begin  = Hwucon::Position->new($cursor->position->{line}, $cursor->position->{column} - 1);
    my $scope  = [$result, $outer];
    $path  //= 0;
    $owner //= [$result, $path];
    my $level     = { first => undef, section_db => {} };
    my $cell_list = $rows->{cell_list};
    my $n         = 0;                      # cells read
    my $fault_f   = $rows->{fault_f};       # the count is not held against the row
    my $line      = $cursor->{i_line};
    while (1) {
        _skip_blank($cursor);
        next if _step_foreign($cursor, $file, $fault);
        if ($cursor->peek eq "]") { $cursor->skip(1); last }
        my $lost_f = $cursor->{i_line} > $line && _row_begins($cursor, $fault_f || $n >= @$cell_list);
        if ($cursor->at_end || $cursor->peek eq "}" || $lost_f) {
            #  THE NEXT ROW, or what holds the table, begins: the ']' is
            #  missing -- said once, and never where a fault ate it.
            _fault($fault, "SYNTAX", $file, $begin, "unterminated row: ']' missing")
                unless $lost_f && $fault_f && !$rows->{fault_f};
            $cursor->restore([$cursor->{i_line}, 0]) if $lost_f;
            $fault_f = 1;
            last;
        }
        my $fault_n = @$fault;
        my @before  = @$cursor{qw(i_line i_col)};
        $line = $cursor->{i_line};
        my $cell = $n < @$cell_list ? $cell_list->[$n] : undef;
        if ($cursor->peek eq "@") { _refused_section($cursor, $rows, $file, $fault) }
        elsif (!defined $cell) {
            _fault($fault, "SYNTAX", $file, $cursor->position,
                   "the row has more cells than the table columns (" . @$cell_list . ")")
                if $n >= @$cell_list && !$fault_f;
            _parse_value($cursor, $file, [], 1, $scope, 0);
        }
        elsif (!defined $section) { _parse_entry($cursor, $result, $file, $fault, $scope, $path, undef, $owner, $level, $cell) }
        else                      { _section_entry($cursor, $section, $file, $fault, $scope, $path, $owner, $level, $cell) }
        $n++;
        if ($cursor->{i_line} == $before[0] && $cursor->{i_col} == $before[1]) { $cursor->skip(1) }
        elsif (@$fault == $fault_n && $cursor->{i_line} < $cursor->{line_n}) {
            my $found = _rest_of_line_free($cursor, "]");
            if (_step_foreign($cursor, $file, $fault)) {
                my $again = _rest_of_line_free($cursor, "]");
                $cursor->skip_unquoted if defined $again && $again ne "}";
            }
            elsif (defined $found && $found ne "}") {
                $cursor->{i_col} = _blank_end($cursor->{text}, $cursor->{i_col});
                _fault($fault, "SYNTAX", $file, $cursor->position,
                       "after a cell stands ',' or the line's end, not " . _what_it_is($found));
                $cursor->skip_unquoted;
            }
        }
        $fault_f = 1 if @$fault > $fault_n;
    }
    _fault($fault, "SYNTAX", $file, $begin,
           "the row lacks " . join(", ", map { "'$_->{key}'" } @$cell_list[$n .. $#$cell_list])
           . "; a cell that holds nothing is written 'null'")
        if $n < @$cell_list && !$fault_f;
    return $result;
}

sub _row_begins {
    # RETURN: 1, what begins at the cursor is the table's next row and no cell:
    #         'key: [' -- or a bare '[' where 'bare_f' says that no cell is
    #         due: behind a fault, behind the last column; 0, else. The cursor
    #         stays.
    my ($cursor, $bare_f) = @_;
    my $c = $cursor->peek;
    return $bare_f ? 1 : 0 if $c eq "[";
    return 0 if $c eq "" || $c eq "\n" || index(']}@$!~{', $c) >= 0;
    my $place = $cursor->saved;
    my $key   = _parse_key($cursor, "", []);
    my $text  = $cursor->{text};
    my $k     = _blank_end($text, $cursor->{i_col});
    $cursor->restore($place);
    return 0 unless defined $key && $k < length $text && substr($text, $k, 1) eq ":";
    $k = _blank_end($text, $k + 1);
    return $k < length $text && substr($text, $k, 1) eq "[" ? 1 : 0;
}

sub _refused_section {
    # RETURN: nothing. A variant section stands inside the folded table of
    #         'rows': a fault that names the form that adapts it, and the
    #         section is stepped over (README H-86).
    my ($cursor, $rows, $file, $fault) = @_;
    my ($named) = substr($cursor->{text}, $cursor->{i_col}) =~ /\A(\@[A-Z0-9_.]*)/;
    _fault($fault, "SYNTAX", $file, $cursor->position,
           "a table holds rows only; a variant adapts "
           . ($rows->{list_f} ? "the list of rows from outside, as a whole: '$named { <table> [ ... ]: [ ... ] }'"
                              : "a cell from outside: '$named { <table> { <row> { <column>: ... } } }'"));
    _skip_block($cursor, "}]");
    return;
}

sub _skip_block {
    # RETURN: nothing. Steps over what is left of a faulty entry as
    #         'skip_entry' does -- and over the '{ }' and '[ ]' it opens, over
    #         as many lines as they take, texts and comments passed over.
    my ($cursor, $closer_set) = @_;
    $closer_set //= "}";
    my $depth = 0;
    while (!$cursor->at_end) {
        my ($text, $k) = ($cursor->{text}, $cursor->{i_col});
        my $n = length $text;
        while ($k < $n) {
            my $c = substr($text, $k, 1);
            if ($c eq '"') {
                for (++$k; $k < $n && substr($text, $k, 1) ne '"'; $k += substr($text, $k, 1) eq "\\" ? 2 : 1) {}
            }
            elsif ($c eq "#" || substr($text, $k, 2) eq "//") { last }
            elsif ($c eq "{" || $c eq "[") { ++$depth }
            elsif ($c eq "}" || $c eq "]") {
                if ($depth == 0 && index($closer_set, $c) >= 0) { $cursor->{i_col} = $k; return }
                --$depth;
            }
            elsif ($c eq "," && $depth <= 0) { $cursor->{i_col} = $k; return }
            ++$k;
        }
        $cursor->skip_line;
        return if $depth <= 0;
    }
}

sub _general_value {
    # RETURN: node | undef, the value that '{name}' names in the section's entry
    #         for 'name' (ruled 2026-12-21): what the object states generally
    #         ABOVE the section (H-23) -- or, where the entry is read in the
    #         general key's place, the value standing there; undef, none.
    my ($cursor, $name, $owner, $scope) = @_;
    my $held = $cursor->{self_value};
    return $held->[1] if defined $held && $held->[0] eq $name;
    my $stated = $owner->[0];
    if (!defined $stated) {
        #  An object in a section: its general object is the value the
        #  enclosing entry names, the innermost in scope.
        $scope  = $scope->[1] while defined $scope && !defined $scope->[3];
        $stated = $scope->[0] if defined $scope && ref $scope->[0] eq "Hwucon::Object";
    }
    my $entry = defined $stated ? $stated->get($name) : undef;
    return defined $entry ? $entry->node : undef;
}

sub _overridden {
    # RETURN: nothing. The entry beginning at 'begin' states the member 'member'
    #         of 'object', at 'path', that a section applying overrides: the
    #         statement is read into nothing -- its faults remain faults -- and,
    #         where the member is stated the first time, THE ENTRY OF THE
    #         DEEPEST SECTION THAT APPLIES IS READ HERE, with the scope of this
    #         place: every relation below sees the variant's value (README
    #         H-73). Its faults were said where the section stands; here it is
    #         read without a word, '{name}' standing for the general value.
    my ($cursor, $begin, $entry_scope, $entry_path, $object, $path, $member, $file, $fault, $scope, $name_list, $form) = @_;
    my $vary = $cursor->{vary};
    $cursor->restore($begin);
    $cursor->{discard}++;
    my $held = Hwucon::Object->new($cursor->position);
    _parse_entry($cursor, $held, $file, $fault, $entry_scope, $entry_path, undef, [$held, $entry_path],
                 { first => undef, section_db => {} }, $form);
    $cursor->{discard}--;
    return if $vary->{applied}{$member}++;
    #  THE GENERAL VALUE: the statement just read into nothing holds it,
    #  perhaps down a path.
    for my $further (@$name_list) {
        my $entry = ref $held eq "Hwucon::Object" ? $held->get($further) : undef;
        $held = defined $entry ? $entry->node : undef;
        last unless defined $held;
    }
    my $pick   = $vary->{pick_db}{$member};
    my $after  = $cursor->saved;
    my $around = $cursor->{around};
    $cursor->restore($pick->{place});
    $cursor->{around}     = $pick->{context};
    $cursor->{self_value} = [$name_list->[-1], $held];
    $cursor->{mute}++;
    _parse_entry($cursor, $object, $file, [], $scope, $pick->{body_path},
                 { owner_path => $path, record_f => 0, %$pick{qw(body_path depth context)} }, [$object, $path],
                 { first => undef, section_db => {} }, $pick->{form});
    $cursor->{mute}--;
    $cursor->{self_value} = undef;
    $cursor->{around}     = $around;
    $cursor->restore($after);
}

sub _section_word {
    # RETURN: string, the variant named behind the '@' at the cursor, '' where
    #         none is; it is stepped over, and the blanks behind it. 'step'
    #         steps over a foreign character behind the '@'.
    my ($cursor, $step) = @_;
    $cursor->skip(1);
    $step->();
    my $rest = $cursor->{i_col} < length $cursor->{text} ? substr($cursor->{text}, $cursor->{i_col}) : "";
    my $word = $rest =~ /\A($VARIANT_PATH_RE)/ ? $1 : "";
    $cursor->{i_col} = _blank_end($cursor->{text}, $cursor->{i_col} + length $word);
    return $word;
}

sub _section_wrong {
    # RETURN: string, what is wrong with a section for the variant 'word' at this
    #         place; undef, nothing.
    my ($cursor, $word, $level) = @_;
    return q('@' alone names no variant: a section is '@<NAMESPACE>.<VARIANT> { ... }') if $word eq "";
    my $namespace = _namespace_of($word);
    my @declared  = @{$cursor->{declared}};
    if ($namespace eq $word) {
        my @full = map { "'\@$_'" } grep { /\.\Q$word\E\z/ } @declared;
        return "'\@$word' names no variant: a section names a variant with its namespace, "
               . (@full ? join(" or ", @full) : "'\@<NAMESPACE>.$word'");
    }
    if (!grep { $_ eq $word } @declared) {
        my @member = map { "\@$_" } grep { /\./ && _namespace_of($_) eq $namespace } @declared;
        return "'\@$word' is not declared"
               . (@member ? "; '$namespace' has " . join(", ", @member)
                          : ": 'variants [ ... ]' above declares no namespace '$namespace'");
    }
    return "'\@$word' stands beside '\@$level->{first}': the sections of one level select within one namespace"
        if defined $level->{first} && _namespace_of($level->{first}) ne $namespace;
    return "'\@$word' stands twice at this level" if exists $level->{section_db}{$word};
    my ($root) = split /\./, $word;
    for (my $at = $cursor->{around}; defined $at; $at = $at->[3]) {
        next if (split /\./, $at->[0])[0] ne $root;
        return undef if index($word, "$at->[0].") == 0;
        return "'\@$word' inside '\@$at->[0]' can never apply";
    }
    return undef;
}

sub _parse_section {
    # RETURN: nothing; the variant section '@NAMESPACE.NAME { ... }' at the cursor
    #         is read, at the level 'level' of the body 'path'; its entries
    #         belong to 'owner'. It applies where its variant is read for and
    #         every section around it applies; every section is read for its
    #         faults in every reading (README H-70 .. H-74).
    my ($cursor, $owner, $path, $level, $file, $fault, $scope) = @_;
    my $position = $cursor->position;
    my $foreign_f = 0;
    my $step     = sub { $foreign_f = 1 if _step_foreign($cursor, $file, $fault) };
    my $word     = _section_word($cursor, $step);
    $step->();
    #  A VARIANT RELATION (ruled 2026-12-21): '@OS.MACOS : @OS.BSD { ... }' --
    #  here MACOS reads as BSD does, and as its own entries say.
    my ($base, $base_position);
    if ($cursor->peek eq ":") {
        $cursor->skip(1);
        $cursor->{i_col} = _blank_end($cursor->{text}, $cursor->{i_col});
        $step->();
        $base_position   = $cursor->position;
        $base            = $cursor->peek eq '@' ? _section_word($cursor, sub { }) : "";
        $step->();
    }
    if ($cursor->peek ne "{") {
        _fault($fault, "SYNTAX", $file, $cursor->position,
               "a variant section is written '\@" . ($word eq "" ? "<NAMESPACE>.<VARIANT>" : $word) . " { ... }'") unless $foreign_f;
        $cursor->skip_entry('}');
        return;
    }
    $cursor->skip(1);
    my $place = $cursor->saved;
    my $wrong = _section_wrong($cursor, $word, $level);
    if (defined $wrong) { _fault($fault, "SYNTAX", $file, $position, $wrong); $base = undef }
    if (defined $base) {
        my $faulty = $base eq ""
                     ? "'\@$word :' relates to a section: '\@$word : \@<NAMESPACE>.<VARIANT> { ... }'"
                   : _namespace_of($base) ne _namespace_of($word)
                     ? "'\@$base' lies in another namespace than '\@$word': a variant relates to one of its own namespace"
                   : !exists $level->{section_db}{$base}
                     ? "'\@$word : \@$base': no section '\@$base' stands above at this level; a variant relates to one stated before it"
                   : undef;
        if (defined $faulty) { _fault($fault, "SYNTAX", $file, $base_position, $faulty); $base = undef }
    }
    my $vary      = $cursor->{vary};
    my $body_path = $cursor->child($path, "\@$word");
    if (!defined $wrong) {
        $level->{first} //= $word;
        $level->{section_db}{$word} = [$place, $body_path, $base];
        $cursor->{seen}{$word} = 1 if defined $cursor->{seen};
    }
    my $outer    = $cursor->{around};
    my $applies  = !defined $wrong && defined $vary && !$cursor->{discard} && $vary->{name_set}{$word}
                   && (!defined $outer || $outer->[1]);
    my $record_f = $applies && !$vary->{apply_f};
    $cursor->{triggered}{$word} = 1 if $applies && defined $cursor->{triggered};
    my $depth    = 1 + (defined $outer ? $outer->[2] : 0);
    my $context  = $cursor->{around} = [$word, $applies, $depth, $outer];
    if ($record_f) {
        #  THE SECTIONS IT RELATES TO apply here as well, beneath it: read again
        #  in silence, picking, each a step shallower than the one that names it.
        $cursor->{mute}++;
        for (my $k = 1; defined $base; $k++) {
            my ($further_place, $further_path, $further) = @{$level->{section_db}{$base}};
            $cursor->restore($further_place);
            _parse_body($cursor, "}", $file, [], $scope, Hwucon::Object->new($position), $further_path, $owner,
                        { owner_path => $owner->[1], body => Hwucon::Object->new($position), body_path => $further_path,
                          depth => $depth - $k / 1000, context => $context, record_f => 1 });
            $base = $further;
        }
        $cursor->{mute}--;
        $cursor->restore($place);
    }
    my $body = Hwucon::Object->new($position);
    _parse_body($cursor, "}", $file, $fault, $scope, $body, $body_path, $owner,
                { owner_path => $owner->[1], body => $body, body_path => $body_path,
                  depth => $depth, context => $context, record_f => $record_f });
    $cursor->{around} = $outer;
}

sub _declaration {
    # RETURN: nothing; 'variants [ ... ]' is read at the cursor (behind the key)
    #         -- a tree of names, '@' before each namespace -- into the cursor's
    #         'declared' where it is the text's one declaration at its outermost
    #         level ('top_f'); read for its faults alone, else (README H-70).
    my ($cursor, $key_position, $top_f, $file, $fault) = @_;
    my $say = sub { _fault($fault, "SYNTAX", $file, @_) };
    if ($cursor->peek eq ":") {
        $cursor->skip(1);
        $cursor->{i_col} = _blank_end($cursor->{text}, $cursor->{i_col});
        _step_foreign($cursor, $file, $fault);
    }
    if ($cursor->peek ne "[") {
        $say->($key_position, q('variants' declares the variants of a text: 'variants [ @OS [ WINDOWS, LINUX ] ]'));
        $cursor->skip_entry('}');
        return;
    }
    if (!$top_f)                    { $say->($key_position, "'variants' is declared at the outermost level of a text") }
    elsif ($cursor->{declared_f})   { $say->($key_position, "'variants' is declared once in a text") }
    my $keep_f = $top_f && !$cursor->{declared_f};
    $cursor->{declared_f} = 1 if $keep_f;
    $cursor->skip(1);
    #  THE LISTS OPEN, innermost last: the path they declare members of ('' the
    #  outermost). 'last' is the name just read, undef where none was; '?' stands
    #  for one that was refused, or is missing.
    my @open = ("");
    my ($last, $bare);
    while (1) {
        _skip_blank($cursor);
        next if _step_foreign($cursor, $file, $fault);
        return $say->($cursor->position, "unterminated declaration: ']' missing") if $cursor->at_end;
        my ($c, $position) = ($cursor->peek, $cursor->position);
        if ($c ne "[" && defined $bare) {
            $say->($bare->[1], "'\@$bare->[0]' declares no variant: '\@$bare->[0] [ <NAME>, ... ]'");
            $bare = undef;
        }
        if ($c eq "]") {
            $cursor->skip(1);
            pop @open;
            $last = undef;
            return unless @open;
            next;
        }
        if ($c eq "[") {
            $cursor->skip(1);
            $say->($position, "'[' follows a name: '<NAME> [ ... ]'") unless defined $last;
            push @open, $last // "?";
            ($last, $bare) = (undef, undef);
            next;
        }
        my ($prefix, $at_f) = ($open[-1], $c eq '@');
        if ($at_f) { $cursor->skip(1); _step_foreign($cursor, $file, $fault) }
        my $rest = $cursor->{i_col} < length $cursor->{text} ? substr($cursor->{text}, $cursor->{i_col}) : "";
        if ($rest !~ /\A([A-Za-z0-9_]+)/) {
            $say->($position, _what_it_is(_strip(_char_at($cursor->{text}, $cursor->{i_col}))) . " cannot stand in 'variants [ ... ]'");
            $cursor->skip(length(_char_at($cursor->{text}, $cursor->{i_col})) || 1);
            $last = undef;
            next;
        }
        my $word = $1;
        $cursor->skip(length $word);
        $last = "?";
        if    ($prefix eq "?")             { }                  # inside a list already refused
        elsif ($word =~ /[a-z]/)           { $say->($position, "'$word': a variant is written in capitals, digits and '_'") }
        elsif ($prefix eq "" && !$at_f)    { $say->($position, "'$word': a namespace is written '\@$word'") }
        elsif ($prefix ne "" && $at_f)     { $say->($position, "'\@$word': a member is written without '\@'") }
        else {
            $last = $prefix eq "" ? $word : "$prefix.$word";
            if    ($keep_f && $cursor->{own_declared}{$last}++) { $say->($position, "'\@$last' is declared twice") }
            #  A NAME A TABLE HANDED IN DECLARES TOO is the same name: the
            #  declarations meet, they do not collide.
            elsif ($keep_f && !grep { $_ eq $last } @{$cursor->{declared}}) { push @{$cursor->{declared}}, $last }
            $bare = [$word, $position] if $prefix eq "";
        }
        my $k = _blank_end($cursor->{text}, $cursor->{i_col});
        if ($k < length $cursor->{text} && index(",[]#", substr($cursor->{text}, $k, 1)) < 0
            && substr($cursor->{text}, $k, 2) ne "//" && !_foreign_at($cursor->{text}, $k)) {
            $say->($position, "after a name stands ',', '[', ']' or the line's end, not "
                              . _what_it_is(_char_at($cursor->{text}, $k)));
            $cursor->{i_col} = $k;
            $cursor->skip_unquoted;
        }
    }
}

sub _parse_key {
    my ($cursor, $file, $fault) = @_;
    if ($cursor->peek eq '"') {
        my $begin = $cursor->position;
        if (substr($cursor->{text}, $cursor->{i_col}, 3) eq $TRIPLE) {
            _fault($fault, "SYNTAX", $file, $begin,
                   "a text of several lines is no key: a key stands in one pair of double quotes");
            return undef;
        }
        my $key = _parse_quoted($cursor, $file, $fault);
        if (defined $key && $key eq "") {
            _fault($fault, "SYNTAX", $file, $begin, "a key is not empty");
            return undef;
        }
        return $key;
    }
    my $text = _bare_key($cursor->{text}, $cursor->{i_col});
    if ($text eq "") {
        _fault($fault, "SYNTAX", $file, $cursor->position,
               "expected a key, found " . _what_it_is(_strip($cursor->peek)));
        return undef;
    }
    if (_all_in($text, $OPERATOR_SET) || $text eq '$') {
        _fault($fault, "SYNTAX", $file, $cursor->position, "expected a key, found " . _what_it_is($text));
        return undef;
    }
    $cursor->skip(length $text);
    return $text;
}

sub _parse_value {
    my ($cursor, $file, $fault, $in_list_f, $scope, $path) = @_;
    _skip_space($cursor);
    my $position = $cursor->position;
    my $c = $cursor->peek;
    if ($c eq "{") { $cursor->skip(1); return _parse_body($cursor, "}", $file, $fault, $scope, undef, $path) }
    if ($c eq "[") { $cursor->skip(1); return _parse_list($cursor, $position, $file, $fault, $scope, $path) }
    return _parse_joined($cursor, $position, $file, $fault, $scope, $path) if $c eq '~' && $cursor->peek(1) eq '[';
    return _parse_template($cursor, $position, $file, $fault, $scope) if $c eq '$' && $cursor->peek(1) eq '"';
    return _parse_derived($cursor, $position, $file, $fault, $scope)  if $c eq '!' && $cursor->peek(1) eq '{';
    return _refused_quoted_expression($cursor, $position, $file, $fault) if $c eq '!' && $cursor->peek(1) eq '"';
    if ($c eq '"' && $cursor->peek(1) eq '"' && $cursor->peek(2) eq '"') {
        my $value = _parse_triple_quoted($cursor, $file, $fault);
        return defined $value ? Hwucon::Scalar->new($value, "str", $position) : undef;
    }
    if ($c eq '"') {
        my $value = _parse_quoted($cursor, $file, $fault);
        return defined $value ? Hwucon::Scalar->new($value, "str", $position) : undef;
    }
    if ($c eq '$' && $cursor->peek(1) eq "{") {
        _fault($fault, "REFUSED", $file, $position,
               "substitutions '\${...}' do not exist here: a specification refers to nothing outside its file");
        $cursor->skip_entry('}]');
        return undef;
    }
    return _parse_bare($cursor, $position, $file, $fault, $in_list_f);
}

sub _parse_list {
    my ($cursor, $position, $file, $fault, $scope, $path) = @_;
    my @item;
    while (1) {
        _skip_blank($cursor);
        next if _step_foreign($cursor, $file, $fault);
        if ($cursor->at_end) {
            _fault($fault, "SYNTAX", $file, $cursor->position, "unterminated list: ']' missing");
            last;
        }
        my $c = $cursor->peek;
        if    ($c eq "]") { $cursor->skip(1); last }
        elsif ($c eq ",") { $cursor->skip(1) }
        elsif ($c eq "}") {
            _fault($fault, "SYNTAX", $file, $cursor->position,
                   "unterminated list: ']' missing before '}'");
            last;
        }
        else {
            my @before = @$cursor{qw(i_line i_col)};
            my $item = _parse_value($cursor, $file, $fault, 1, $scope, $cursor->child($path, "i" . @item));
            push @item, $item if defined $item;
            if (!defined $item && $cursor->{i_line} == $before[0] && $cursor->{i_col} == $before[1]) {
                $cursor->skip(1);
            } elsif (defined $item) {
                _item_end_f($cursor, $file, $fault);
            }
        }
    }
    return Hwucon::List->new(\@item, $position);
}

sub _item_end_f {
    # RETURN: 1, what follows an item on its line may; 0, not: one fault, the
    #         junk stepped over to the next ',', closer or line end (python
    #         hwucon, 2026-12-20).
    my ($cursor, $file, $fault) = @_;
    return 1 if $cursor->{i_line} >= $cursor->{line_n};
    if (_step_foreign($cursor, $file, $fault)) {
        $cursor->skip_unquoted if (_rest_of_line_free($cursor, "]") // "}") ne "}";
        return 0;
    }
    my $found = _rest_of_line_free($cursor, "]");
    return 1 if !defined $found || $found eq "}";
    _separator_fault($cursor, $file, $fault, "an item", $found);
    $cursor->{i_col} = _blank_end($cursor->{text}, $cursor->{i_col});
    $cursor->skip_unquoted;
    return 0;
}

sub _parse_joined {
    # RETURN: List, the LIST RELATION '~[ ... ]' (ruled 2026-12-21): the items in
    #         the order written, every '{name}' replaced by the items of the LIST
    #         the key 'name' holds above this place; undef, it is faulty (faults
    #         recorded). It joins, and nothing else.
    my ($cursor, $position, $file, $fault, $scope, $path) = @_;
    my $say = sub { _fault($fault, "SYNTAX", $file, @_); undef };
    $cursor->skip(2);
    my (@item, $faulty_f);
    while (1) {
        _skip_blank($cursor);
        if (_step_foreign($cursor, $file, $fault)) { $faulty_f = 1; next }
        return $say->($cursor->position, "unterminated list: ']' missing") if $cursor->at_end;
        my $c = $cursor->peek;
        if ($c eq "]") { $cursor->skip(1); last }
        if ($c eq ",") { $cursor->skip(1); next }
        return $say->($cursor->position, "unterminated list: ']' missing before '}'") if $c eq "}";
        if ($c eq "{") {
            my ($at, $line) = ($cursor->position, $cursor->{line_list}[$cursor->{i_line}]);
            my ($name, $next) = _name_at($cursor->{text}, $cursor->{i_col}, $file,
                sub { $line->place($_[0]) }, $fault);
            my $node = defined $name ? _lookup($name, $scope) : undef;
            $cursor->{i_col} = $next;
            if (defined $node && ref $node eq "Hwucon::List") { push @item, $node->item_list }
            else {
                $faulty_f = 1;
                $say->($at, defined $node ? "'{$name->{shown}}' holds " . _kind_text($node) . "; a list relation joins lists only"
                                          : _not_found($name, $scope)) if defined $name;
            }
        }
        else {
            my $before = $cursor->saved;
            my $item = _parse_value($cursor, $file, $fault, 1, $scope, $cursor->child($path, "i" . @item));
            if (!defined $item) {
                $faulty_f = 1;
                $cursor->skip(1) if $cursor->{i_line} == $before->[0] && $cursor->{i_col} == $before->[1];
                next;
            }
            push @item, $item;
        }
        $faulty_f = 1 unless _item_end_f($cursor, $file, $fault);
    }
    return $faulty_f ? undef : Hwucon::List->new(\@item, $position);
}

# --------------------------------------------- '$"..."' and '!{ ... }' (intend/61)
sub _member {
    # RETURN: Entry | undef, the member 'name' of 'object': an entry of it
    #         first, then a key of its 'given { }' block.
    my ($object, $name) = @_;
    my $e = $object->get($name);
    $e = $object->{private}->get($name) if !defined $e && defined $object->{private};
    return $e;
}

sub _lookup {
    # RETURN: the node of the key the name (a hash: 'shown', 'path') stands
    #         for, stated ABOVE this place, looked up from the innermost
    #         object outwards -- THE FIRST NAME decides where the path begins;
    #         undef where none is.
    my ($name, $scope) = @_;
    my @path = @{$name->{path}};
    for (my $link = $scope; defined $link; $link = $link->[1]) {
        if (defined $link->[3]) {
            #  In a section's entry '{key}' of its own key: the GENERAL value.
            return $link->[0] if @path == 1 && $path[0] eq $link->[3];
            next;
        }
        my $e = _member($link->[0], $path[0]);
        next unless defined $e;
        for my $further (@path[1 .. $#path]) {
            return undef if ref $e->node ne "Hwucon::Object";
            $e = _member($e->node, $further);
            return undef unless defined $e;
        }
        return $e->node;
    }
    return undef;
}

sub _not_found {
    # RETURN: string, the fault for the name 'name' that no key answers, naming
    #         the symbol tables handed in where the parse has any.
    my ($name, $scope) = @_;
    my $handed_f = 0;
    for (my $link = $scope; defined $link; $link = $link->[1]) { $handed_f = 1 if defined $link->[2] }
    return "'{$name->{shown}}': no key '" . join(".", @{$name->{path}}) . "' stands above, in this file"
           . ($handed_f ? ", nor in the symbol tables handed in" : "");
}

sub _kind_text {
    # RETURN: string, what a node holds, as a fault names it.
    my ($node) = @_;
    return "an object" if ref $node eq "Hwucon::Object";
    return "a list"    if ref $node eq "Hwucon::List";
    my %text = (null => "nothing", bool => "a boolean", int => "an integer", float => "a float", str => "a string");
    return $text{$node->kind};
}

sub _reference_end {
    # RETURN: integer, the index of the '}' that closes the '{' at 'i'; inside
    #         the braces a double quote opens a KEY in quotes, which runs to
    #         its own closing quote. -1, it never closes.
    my ($text, $i) = @_;
    my ($k, $n) = ($i + 1, length $text);
    if ($k < $n && substr($text, $k, 1) eq '"') {
        $k++;
        $k += substr($text, $k, 1) eq "\\" ? 2 : 1 while $k < $n && substr($text, $k, 1) ne '"';
        return -1 if $k >= $n;
        $k++;
    }
    while ($k < $n && substr($text, $k, 1) ne "}") {
        return -1 if substr($text, $k, 1) eq '"';
        $k++;
    }
    return $k < $n ? $k : -1;
}

sub _unescaped {
    # RETURN: string, 'text' with a string's escapes resolved; undef, it holds
    #         a backslash that is no escape, or a double quote not escaped.
    my ($text) = @_;
    my ($out, $k, $n) = ("", 0, length $text);
    while ($k < $n) {
        my $c = substr($text, $k, 1);
        return undef if $c eq '"';
        if ($c ne "\\") { $out .= $c; $k++; next }
        my $e = substr($text, $k + 1, 1);
        return undef if $k + 1 >= $n || !exists $ESCAPE{$e};
        $out .= $ESCAPE{$e}; $k += 2;
    }
    return $out;
}

sub _name_at {
    # RETURN: (name | undef, next) -- the key named between '{' at 'i' and its
    #         '}', a hash { shown, path } (undef: none stands there, fault
    #         recorded), and the index behind the '}' -- the text's end where
    #         it never closes. A NAME IS A KEY, WRITTEN AS A KEY IS WRITTEN.
    my ($text, $i, $file, $place_of, $fault) = @_;
    my $end = _reference_end($text, $i);
    if ($end < 0) {
        _fault($fault, "SYNTAX", $file, $place_of->($i), "'{' opens no name: '}' missing; a brace is written '{{'");
        return (undef, length $text);
    }
    my $k = _foreign_index($text, $i + 1, $end);
    if ($k >= 0) {
        _fault($fault, "SYNTAX", $file, $place_of->($k), _foreign_text(_foreign_at($text, $k)));
        return (undef, $end + 1);
    }
    my $shown = substr($text, $i + 1, $end - $i - 1);
    my $path;
    if (length $shown >= 2 && substr($shown, 0, 1) eq '"' && substr($shown, -1) eq '"') {
        my $key = _unescaped(substr($shown, 1, length($shown) - 2));
        $path = [$key] if defined $key && $key ne "";
    } elsif ($shown ne "" && $shown !~ /^[ \t]/ && _bare_key($shown, 0) eq $shown
             && !_all_in($shown, $OPERATOR_SET) && !grep { $_ eq "" } split(/\./, $shown, -1)) {
        $path = [split /\./, $shown, -1];
    }
    if (!defined $path) {
        _fault($fault, "SYNTAX", $file, $place_of->($i),
               "'{$shown}' names no key: between the braces stands a key and nothing else");
        return (undef, $end + 1);
    }
    return ({ shown => $shown, path => $path }, $end + 1);
}

sub _parse_template {
    # RETURN: Scalar, the string '$"..."' or '$"""..."""' spells, every
    #         '{name}' replaced by the STRING the key 'name' holds above; undef
    #         where faulty (fault recorded). '{{' and '}}' are one brace.
    my ($cursor, $position, $file, $fault, $scope) = @_;
    my ($begin_line, $begin_col) = @$cursor{qw(i_line i_col)};
    my $line = $cursor->{line_list}[$begin_line];
    $cursor->skip(1);
    my ($text, $place_of);
    if ($cursor->peek(1) eq '"' && $cursor->peek(2) eq '"') {
        $text = _parse_triple_quoted($cursor, $file, $fault);
        $place_of = sub { $position };
    } else {
        my $before = @$fault;
        $text = _parse_quoted($cursor, $file, $fault, 1);
        my $raw_f = defined $text && @$fault == $before && $cursor->{i_line} == $begin_line
                    && $cursor->{i_col} - $begin_col - 3 == length $text;
        $place_of = $raw_f ? sub { $line->place($begin_col + 2 + $_[0]) }
                           : sub { $position };
    }
    return undef unless defined $text;
    my ($out, $faulty_f, $i, $n) = ("", 0, 0, length $text);
    while ($i < $n) {
        my $c = substr($text, $i, 1);
        if ($c eq "{" && substr($text, $i, 2) eq "{{") { $out .= "{"; $i += 2; next }
        if ($c eq "}" && substr($text, $i, 2) eq "}}") { $out .= "}"; $i += 2; next }
        if ($c eq "}") {
            _fault($fault, "SYNTAX", $file, $place_of->($i), "a lone '}': a brace is written '}}'");
            $faulty_f = 1; $i += 1; next;
        }
        if ($c ne "{") { $out .= $c; $i += 1; next }
        my ($name, $next) = _name_at($text, $i, $file, $place_of, $fault);
        if (!defined $name) { $faulty_f = 1; $i = $next; next }
        my $node = _lookup($name, $scope);
        if (!defined $node) {
            _fault($fault, "SYNTAX", $file, $place_of->($i),
                   _not_found($name, $scope));
            $faulty_f = 1;
        } elsif (ref $node ne "Hwucon::Scalar" || $node->kind ne "str") {
            _fault($fault, "SYNTAX", $file, $place_of->($i),
                   "'{$name->{shown}}' holds " . _kind_text($node) . "; a template fills in strings only");
            $faulty_f = 1;
        } else { $out .= $node->value }
        $i = $next;
    }
    return undef if $faulty_f;
    return Hwucon::Scalar->new($out, "str", $position);
}

sub _refused_quoted_expression {
    # RETURN: undef. '!"..."', the expression's former spelling, is refused,
    #         naming the one it has now (ruled 2026-12-21); the cursor steps
    #         over it.
    my ($cursor, $position, $file, $fault) = @_;
    my $text = $cursor->{text};
    my $k    = $cursor->{i_col} + 2;
    while ($k < length $text && substr($text, $k, 1) ne '"') {
        if (substr($text, $k, 1) eq "{") {
            my $close = _reference_end($text, $k);
            if ($close < 0) { $k = length $text; last }
            $k = $close;
        }
        $k++;
    }
    _fault($fault, "SYNTAX", $file, $position, "an expression is written '!{ ... }', not '!\"...\"'");
    $cursor->{i_col} = $k < length $text ? $k + 1 : length $text;
    return undef;
}

sub _parse_derived {
    # RETURN: Scalar, the INTEGER '!{ ... }' computes -- '+', '-', '*' and
    #         parentheses over integer literals of any radix and '{name}' of
    #         integer keys above, 64-bit signed at every step; undef where
    #         faulty (fault recorded). There is no division. THE BRACES BOUND
    #         IT (ruled 2026-12-21): it closes at the first '}' that closes no
    #         name, on this line or a later one; a line end inside is a blank.
    my ($cursor, $position, $file, $fault, $scope) = @_;
    my ($i_line, $k, $joined, @piece) = ($cursor->{i_line}, $cursor->{i_col} + 2, "");
    while (1) {
        if ($i_line >= $cursor->{line_n}) {
            _fault($fault, "SYNTAX", $file, $position, "unterminated expression: '}' missing");
            @$cursor{qw(i_line i_col text)} = ($i_line, 0, "");
            return undef;
        }
        my $line  = $cursor->{line_list}[$i_line];
        my $text  = $line->{text};
        my ($start, $end) = ($k, -1);
        while ($k < length $text) {
            my $c = substr($text, $k, 1);
            if ($c eq "}") { $end = $k; last }
            if ($c eq "{") {
                my $close = _reference_end($text, $k);
                if ($close < 0) {
                    _fault($fault, "SYNTAX", $file, $line->place($k),
                           "'{' opens no name: '}' missing");
                    $cursor->{i_line} = $i_line;
                    $cursor->skip_line;
                    return undef;
                }
                $k = $close;
            }
            $k++;
        }
        push @piece, [length $joined, $line, $start];
        $joined .= substr($text, $start, ($end >= 0 ? $end : length $text) - $start);
        if ($end >= 0) { @$cursor{qw(i_line i_col text)} = ($i_line, $end + 1, $text); last }
        $joined .= "\n";
        ($i_line, $k) = ($i_line + 1, 0);
    }
    my $self = { text => $joined, i => 0, scope => $scope,
                 file => $file, fault => $fault, faulty_f => 0,
                 place_of => sub {
                     my ($piece) = grep { $_->[0] <= $_[0] } reverse @piece;
                     $piece //= $piece[0];
                     $piece->[1]->place($piece->[2] + $_[0] - $piece->[0]) } };
    _d_blank($self);
    if ($self->{i} >= length $self->{text}) { _d_fault($self, $self->{i}, "an expression is empty"); return undef }
    my $value = _d_expression($self);
    return undef unless defined $value;
    _d_blank($self);
    if ($self->{i} < length $self->{text}) { _d_unexpected($self); return undef }
    return Hwucon::Scalar->new($value->numify, "int", $position);
}

sub _d_fault {
    # RETURN: undef; the expression's first fault recorded; where a foreign
    #         character stands at 'i', that is the fault (README H-83).
    my ($self, $i, $message) = @_;
    my $code = _foreign_at($self->{text}, $i);
    $message = _foreign_text($code) if $code;
    _fault($self->{fault}, "SYNTAX", $self->{file}, $self->{place_of}->($i), $message) unless $self->{faulty_f};
    $self->{faulty_f} = 1;
    return undef;
}

sub _d_blank { my ($self) = @_; $self->{i}++ while $self->{i} < length $self->{text} && substr($self->{text}, $self->{i}, 1) =~ /^[ \t\n]$/ }

sub _d_unexpected {
    my ($self) = @_;
    return _d_fault($self, $self->{i}, "the expression ends too early") if $self->{i} >= length $self->{text};
    my $c = _char_at($self->{text}, $self->{i});
    return _d_fault($self, $self->{i}, "'/' does not exist here: there is no division") if $c eq "/";
    return _d_fault($self, $self->{i}, "'$c' has no place in an expression");
}

sub _d_checked {
    my ($self, $i, $value) = @_;
    return $value if $value >= $INT64_MIN && $value <= $INT64_MAX;
    return _d_fault($self, $i, "the expression leaves the 64-bit signed integers (-9223372036854775808 .. 9223372036854775807)");
}

sub _d_expression {
    my ($self) = @_;
    my $value = _d_term($self);
    while (defined $value) {
        _d_blank($self);
        my $c = substr($self->{text}, $self->{i}, 1);
        return $value if $self->{i} >= length $self->{text} || ($c ne "+" && $c ne "-");
        my $i = $self->{i}++;
        my $right = _d_term($self);
        return undef unless defined $right;
        $value = _d_checked($self, $i, $c eq "+" ? $value + $right : $value - $right);
    }
    return undef;
}

sub _d_term {
    my ($self) = @_;
    my $value = _d_factor($self);
    while (defined $value) {
        _d_blank($self);
        return $value if $self->{i} >= length $self->{text} || substr($self->{text}, $self->{i}, 1) ne "*";
        my $i = $self->{i}++;
        my $right = _d_factor($self);
        return undef unless defined $right;
        $value = _d_checked($self, $i, $value * $right);
    }
    return undef;
}

sub _d_factor {
    my ($self) = @_;
    _d_blank($self);
    return _d_unexpected($self) if $self->{i} >= length $self->{text};
    my $i = $self->{i};
    my $c = substr($self->{text}, $i, 1);
    if ($c eq "+" || $c eq "-") {
        $self->{i}++;
        my $value = _d_factor($self);
        return undef unless defined $value;
        return $c eq "+" ? $value : _d_checked($self, $i, -$value);
    }
    if ($c eq "(") {
        $self->{i}++;
        my $value = _d_expression($self);
        return undef unless defined $value;
        _d_blank($self);
        return _d_fault($self, $self->{i}, "'(' is not closed: ')' missing")
            if $self->{i} >= length $self->{text} || substr($self->{text}, $self->{i}, 1) ne ")";
        $self->{i}++;
        return $value;
    }
    if ($c eq "{") {
        my ($name, $next) = _name_at($self->{text}, $i, $self->{file}, $self->{place_of}, $self->{fault});
        $self->{i} = $next;
        if (!defined $name) { $self->{faulty_f} = 1; return undef }
        my $node = _lookup($name, $self->{scope});
        return _d_fault($self, $i, _not_found($name, $self->{scope})) unless defined $node;
        return _d_fault($self, $i, "'{$name->{shown}}' holds " . _kind_text($node) . "; an expression computes with integers only")
            if ref $node ne "Hwucon::Scalar" || $node->kind ne "int";
        return Math::BigInt->new($node->value);
    }
    my $end = $i;
    $end++ while $end < length $self->{text} && substr($self->{text}, $end, 1) =~ /^[A-Za-z0-9_.]$/;
    return _d_unexpected($self) if $end == $i;
    my $raw = substr($self->{text}, $i, $end - $i);
    $self->{i} = $end;
    my @value = _number($raw);
    return _d_fault($self, $i, "'$raw' is no integer") if _is_not_token($value[0]);
    return _d_fault($self, $i, $value[0]->message) if ref $value[0] eq "Hwucon::OutOfRange";
    return _d_fault($self, $i, "'$raw' is a float; an expression computes with integers only") if $value[1] eq "float";
    return Math::BigInt->new($value[0]);
}

sub _cleandoc {
    # RETURN: string, 'text' laid out as Python's 'inspect.cleandoc' lays out
    #         a docstring: tabs expanded, the first line's leading blanks and
    #         the indentation common to the other lines removed, empty lines
    #         at both ends dropped.
    my ($text) = @_;
    my @line = map { _expandtabs($_) } split /\n/, $text, -1;
    my $margin;
    for my $line (@line[1 .. $#line]) {
        (my $content = $line) =~ s/^\s+//;
        next unless length $content;
        my $indent = length($line) - length($content);
        $margin = $indent if !defined $margin || $indent < $margin;
    }
    $line[0] =~ s/^\s+// if @line;
    if (defined $margin) {
        $_ = length($_) >= $margin ? substr($_, $margin) : "" for @line[1 .. $#line];
    }
    pop @line   while @line && $line[-1] eq "";
    shift @line while @line && $line[0] eq "";
    return join("\n", @line);
}

sub _expandtabs {
    my ($line) = @_;
    my $out = "";
    for my $c (split //, $line) {
        if ($c eq "\t") { $out .= " " x (8 - length($out) % 8) }
        else            { $out .= $c; $out = "" if $c eq "\n" }
    }
    return $out;
}

sub _parse_triple_quoted {
    my ($cursor, $file, $fault) = @_;
    my $begin = $cursor->position;
    $cursor->skip(3);
    my @piece;
    while (!$cursor->at_end) {
        my $text = $cursor->{text};
        my $end  = index($text, $TRIPLE, $cursor->{i_col});
        if ($end >= 0) {
            push @piece, substr($text, $cursor->{i_col}, $end - $cursor->{i_col});
            $cursor->{i_col} = $end + 3;
            return _cleandoc(join("\n", @piece));
        }
        push @piece, substr($text, $cursor->{i_col});
        $cursor->skip_line;
    }
    _fault($fault, "SYNTAX", $file, $begin,
           "unterminated triple-quoted string: closing '\"\"\"' missing");
    return undef;
}

sub _parse_quoted {
    #  With 'reference_f' (a template) what stands between '{' and its '}' is
    #  taken AS WRITTEN: there a double quote opens a key and ends no string.
    my ($cursor, $file, $fault, $reference_f) = @_;
    my $begin = $cursor->position;
    my $text  = $cursor->{text};
    my $i     = $cursor->{i_col} + 1;
    pos($text) = $i;
    if ($text =~ /$QUOTED_PLAIN_RE/gc && !($reference_f && index($1, "{") >= 0)) {
        $cursor->{i_col} = $+[0];
        return $1;
    }
    my $piece    = "";
    my $faulty_f = 0;
    while (1) {
        if ($i >= length $text) {
            _fault($fault, "SYNTAX", $file, $begin, "unterminated string");
            $cursor->{i_col} = $i;
            return undef;
        }
        my $c = substr($text, $i, 1);
        if ($c eq '"') { $cursor->{i_col} = $i + 1; return $faulty_f ? undef : $piece }
        if ($c eq "\\" && $i + 1 < length $text) {
            my $escaped = _char_at($text, $i + 1);
            if (exists $ESCAPE{$escaped}) { $piece .= $ESCAPE{$escaped} }
            else {
                #  NO ESCAPE: '\q', '\u00e9', 'C:\data' (intend/61 #1).
                my $line = $cursor->{line_list}[$cursor->{i_line}];
                _fault($fault, "SYNTAX", $file,
                       $line->place($i),
                       "'\\$escaped' is no escape; a backslash is written '\\\\'");
                $faulty_f = 1;
            }
            $i += 1 + length $escaped;
        }
        elsif ($c eq "\\") { $i += 1 }                 # at the line's end: unterminated
        elsif ($c eq "{" && $reference_f && substr($text, $i, 2) ne "{{") {
            my $end = _reference_end($text, $i);
            if ($end < 0) {
                my $line = $cursor->{line_list}[$cursor->{i_line}];
                _fault($fault, "SYNTAX", $file, $line->place($i),
                       "'{' opens no name: '}' missing; a brace is written '{{'");
                $cursor->{i_col} = length $text;
                return undef;
            }
            $piece .= substr($text, $i, $end + 1 - $i);
            $i = $end + 1;
        }
        elsif ($c eq "{" && $reference_f) { $piece .= "{{"; $i += 2 }
        else { $piece .= $c; $i += 1 }
    }
}

sub _parse_bare {
    my ($cursor, $position, $file, $fault, $in_list_f) = @_;
    my $raw = _token_at($cursor->{text}, $cursor->{i_col});
    #  A SIGN STANDING APART from its digits: '- 0.12'.
    if ($raw eq "+" || $raw eq "-") {
        my $text  = $cursor->{text};
        my $start = _blank_end($text, $cursor->{i_col} + 1);
        my $after = _token_at($text, $start);
        #  The two must make ONE number: '- -1.5e3' does not (python hwucon).
        if ($after ne "" && !_is_not_token(_number($after))
                         && !_is_not_token(_number($raw . $after))) {
            $cursor->{i_col} = $start + length $after;
            my @value = _number($raw . $after);
            if (ref $value[0] eq "Hwucon::OutOfRange") {
                _fault($fault, "SYNTAX", $file, $position, $value[0]->message);
                return undef;
            }
            return Hwucon::Scalar->new(@value, $position);
        }
    }
    if (substr($raw, 0, 2) eq '${') {
        _fault($fault, "REFUSED", $file, $cursor->position, "substitutions '\${...}' do not exist here");
        $cursor->skip_entry('}]');
        return undef;
    }
    my $i_comment = index($raw, "//");
    $raw = substr($raw, 0, $i_comment) if $i_comment != -1;
    my $begin = $cursor->{i_col};
    $cursor->skip(length $raw);
    if ($raw eq "") {
        # NO VALUE STANDS HERE, in a list or behind a key: an empty value is
        # no 'null' (python hwucon, 2026-12-20).
        _fault($fault, "SYNTAX", $file, $position,
               "expected a value, found " . _what_it_is($cursor->peek));
        $cursor->skip_unquoted;
        return undef;
    }
    if (exists $RETIRED{$raw}) {
        _fault($fault, "SYNTAX", $file, $position, "'$raw' is no value here: write $RETIRED{$raw}");
        $cursor->skip_unquoted;
        return undef;
    }
    my @value = _interpret($raw);
    if (_is_not_token($value[0])) {
        # WHAT HOCON READS AS ONE UNQUOTED STRING is one fault, named whole.
        $cursor->skip_unquoted;
        my $k = _foreign_index($cursor->{text}, $begin, $cursor->{i_col});
        if ($k >= 0) { _say_foreign($cursor, $k, $file, $fault); return undef }
        my $shown = substr($cursor->{text}, $begin, $cursor->{i_col} - $begin);
        $shown =~ s/[ \t]+\z//;
        _fault($fault, "SYNTAX", $file, $position, "a string is written in double quotes: \"$shown\"");
        return undef;
    }
    if (ref $value[0] eq "Hwucon::OutOfRange") {
        _fault($fault, "SYNTAX", $file, $position, $value[0]->message);
        $cursor->skip_unquoted;
        return undef;
    }
    return Hwucon::Scalar->new(@value, $position);
}

sub _is_not_token { my ($v) = @_; return ref $v eq "SCALAR" && $v == $NOT_A_TOKEN }

sub _interpret {
    # RETURN: (value, kind) -- what the bare text says: (undef, 'null') for
    #         'null', (1|0, 'bool'), or a number; or
    #         ($NOT_A_TOKEN) where it is an unquoted string.
    my ($raw) = @_;
    return (undef, "null")       if $NULL{$raw};
    return ($BOOL{$raw}, "bool") if exists $BOOL{$raw};
    return _number($raw);
}

sub _number {
    # RETURN: (value, 'int' | 'float') -- the number the text spells in
    #         whatever radix; ($NOT_A_TOKEN) where it spells none.
    my ($raw) = @_;
    my $first = substr($raw, 0, 1);
    my $body  = ($first eq "+" || $first eq "-") ? substr($raw, 1) : $raw;
    my $sign  = $first eq "-" ? -1 : 1;
    my $prefix = substr($body, 0, 2);
    if ($prefix eq "0r" || $prefix eq "0R") {
        my $value = _roman(substr($body, 2));
        return _is_not_token($value) ? ($value) : ($sign * $value, "int");
    }
    if (my $radix = $RADIX{$prefix}) {
        my $digit = _without_helper(substr($body, 2), $RADIX_DIGIT{$radix});
        return ($NOT_A_TOKEN) unless defined $digit;
        my $pattern = Math::BigInt->new(0);
        $pattern = $pattern * $radix + index($RADIX_DIGIT{16}, lc $_) for split //, $digit;
        return (Hwucon::OutOfRange->new("'$raw' has more than 64 bits")) if $pattern >= $UINT64_TOP;
        $pattern -= $UINT64_TOP if $pattern > $INT64_MAX;            # two's complement
        return _signed($raw, $pattern * $sign);
    }
    return ($NOT_A_TOKEN) unless $raw =~ $DECIMAL_RE;
    (my $text = $raw) =~ s/_//g;
    if ($text =~ /[.eE]/) {
        my $value = $text + 0.0;
        return (Hwucon::OutOfRange->new("'$raw' lies beyond the range of a float"))
            if $value == 9**9**9 || $value == -9**9**9;
        return ($value, "float");
    }
    return _signed($raw, Math::BigInt->new($text));
}

sub _without_helper {
    my ($text, $digit_set) = @_;
    return undef if $text eq "" || substr($text, 0, 1) eq "_" || substr($text, -1) eq "_";
    return undef if index($text, "__") >= 0;
    (my $stripped = $text) =~ s/_//g;
    return undef if $stripped eq "";
    for my $c (split //, $stripped) { return undef if index($digit_set, $c) < 0 }
    return $stripped;
}

sub _roman {
    my ($text) = @_;
    return $NOT_A_TOKEN if $text eq "" || $text !~ $ROMAN_RE;
    my ($total, $previous) = (0, 0);
    for my $c (reverse split //, $text) {
        my $value = $ROMAN{$c};
        $total = $value < $previous ? $total - $value : $total + $value;
        $previous = $value if $value > $previous;
    }
    return $total;
}

sub _blank_end {
    my ($text, $i) = @_;
    my $n = length $text;
    $i++ while $i < $n && (substr($text, $i, 1) eq " " || substr($text, $i, 1) eq "\t");
    return $i;
}

sub _skip_space {
    my ($cursor) = @_;
    my $text = $cursor->{text};
    my $i = _blank_end($text, $cursor->{i_col});
    $cursor->{i_col} = $i;
    $cursor->skip_line if $i < length $text
                       && (substr($text, $i, 1) eq "#" || substr($text, $i, 2) eq "//");
}

sub _skip_blank {
    my ($cursor) = @_;
    while ($cursor->{i_line} < $cursor->{line_n}) {
        my $text = $cursor->{text};
        my $n = length $text;
        my $i = $cursor->{i_col};
        $i++ while $i < $n && substr($text, $i, 1) =~ /^[ \t,]$/;
        if ($i >= $n) { $cursor->skip_line; next }
        $cursor->{i_col} = $i;
        my $c = substr($text, $i, 1);
        if ($c eq "#" || ($c eq "/" && substr($text, $i, 2) eq "//")) { $cursor->skip_line; next }
        return;
    }
}

1;
