# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
#______________________________________________________________________________
#
# PURPOSE: Parse the HOCON subset of the specification language into the
#          ANNOTATED TREE -- the port of 'python/hwut_hocon.py'
#          (README-hwut_hocon.txt): every key, every value and every block
#          carries its file-relative position. A test author in any language
#          meets this grammar, and every language is given a parser that
#          behaves the same way: the same tree, the same faults, the same
#          words.
#
#     use Hwut::Hocon;
#     my @line = map { Hwut::Hocon::SourceLine->new($text[$_], $_ + 1, 0) } 0 .. $#text;
#     my ($document, $fault_list) = Hwut::Hocon::parse(\@line, "f.hocon");
#
#     $document->entry_list      [ Entry { key, key_position, node }, ... ]
#     $document->get("key")      the entry, or undef
#     Scalar  { value, kind, position }    kind: str int float bool null
#     List    { item_list, position }
#     Object  { position, entry_list }
#     Position, Fault            stringify as 'line:column' and
#                                'file:line:column: KIND: message'
#
# THE LANGUAGE, HWUCON ('hwut/hwucon/'): nested objects, lists, numbers in
# every radix, 'true'/'false', 'null', '#' and '//' comments, ':' before a
# value (or a brace directly after a key), ',' or the line's end between two
# entries. A bare key is HOCON's unquoted text and a dot in it a path; a key
# in quotes is one key. A string value is
# written in double quotes; a text of several lines in three. Refused by
# name: 'include', '${...}', '+='. The parser accumulates faults and recovers
# at the next line; it never dies. Every integer is 64-bit signed; hexadecimal,
# binary and octal are 64-bit patterns (0xFFFF_FFFF_FFFF_FFFF is -1).
# '$"..."' fills in the strings of keys above, '!{ ... }' computes an integer
# from them (intend/61). 'as_unsigned64' is an integer's unsigned reading.
#
# THE KIND IS PYTHON'S TYPE, said: Perl has one scalar, so a value carries
# the kind Python's parser gives it -- 'int' for '42', 'float' for '42.0'.
#______________________________________________________________________________
package Hwut::Hocon;
use strict;
use warnings;
# NESTING AS DEEP AS MEMORY ALLOWS (python hwut_hocon, ruled 2026-12-20: "I
# would not rely on the call stack size"): Perl's calls stand on the heap,
# not on a call stack of fixed size, and a nesting of 100 000 is read. Its
# warning past 100 calls deep says nothing here.
no warnings 'recursion';
use Math::BigInt;

#  ------------------------------------------------------------ the records
package Hwut::Hocon::Position {
    use overload '""' => sub { "$_[0]{line}:$_[0]{column}" }, fallback => 1;
    sub new    { my ($c, $l, $col) = @_; bless { line => $l, column => $col }, $c }
    sub line   { $_[0]{line} }
    sub column { $_[0]{column} }
}

package Hwut::Hocon::Fault {
    use overload '""' => sub { my $f = $_[0];
                               "$f->{file}:$f->{position}: $f->{kind}: $f->{message}" },
                 fallback => 1;
    sub new { my ($c, %a) = @_; bless {%a}, $c }
    sub kind     { $_[0]{kind} }            # 'SYNTAX' or 'REFUSED'
    sub file     { $_[0]{file} }
    sub position { $_[0]{position} }
    sub message  { $_[0]{message} }
}

package Hwut::Hocon::SourceLine {
    sub new { my ($c, $text, $line, $offset) = @_;
              bless { text => $text, line => $line, column_offset => $offset // 0 }, $c }
}

package Hwut::Hocon::Scalar {
    sub new      { my ($c, $value, $kind, $pos) = @_; bless { value => $value, kind => $kind, position => $pos }, $c }
    sub value    { $_[0]{value} }
    sub kind     { $_[0]{kind} }
    sub position { $_[0]{position} }
}

package Hwut::Hocon::List {
    sub new       { my ($c, $items, $pos) = @_; bless { item_list => $items, position => $pos }, $c }
    sub item_list { @{$_[0]{item_list}} }
    sub position  { $_[0]{position} }
}

package Hwut::Hocon::Entry {
    sub new          { my ($c, $k, $kp, $n) = @_; bless { key => $k, key_position => $kp, node => $n }, $c }
    sub key          { $_[0]{key} }
    sub key_position { $_[0]{key_position} }
    sub node         { $_[0]{node} }
}

package Hwut::Hocon::Object {
    sub new        { my ($c, $pos) = @_; bless { position => $pos, entry_list => [] }, $c }
    sub position   { $_[0]{position} }
    sub entry_list { @{$_[0]{entry_list}} }
    sub get {
        # RETURN: Hwut::Hocon::Entry named 'key'; undef where none is.
        my ($self, $key) = @_;
        for (@{$self->{entry_list}}) { return $_ if $_->{key} eq $key }
        return undef;
    }
    sub keys { map { $_->{key} } @{$_[0]{entry_list}} }
}

#  --------------------------------------------------------------- the cursor
package Hwut::Hocon::Cursor {
    sub new {
        my ($c, $lines) = @_;
        bless { line_list => $lines, line_n => scalar @$lines, i_line => 0, i_col => 0,
                text => @$lines ? $lines->[0]{text} : "" }, $c;
    }
    sub at_end { $_[0]{i_line} >= $_[0]{line_n} }
    sub peek {
        # RETURN: string, the character 'ahead' places from here on this line;
        #         "\n" at its end; '' beyond the last line.
        my ($self, $ahead) = @_;
        return "" if $self->{i_line} >= $self->{line_n};
        my $i = $self->{i_col} + ($ahead // 0);
        return $i < length $self->{text} ? substr($self->{text}, $i, 1) : "\n";
    }
    sub skip { $_[0]{i_col} += $_[1] }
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
    sub skip_line {
        my ($self) = @_;
        $self->{i_line} += 1;
        $self->{i_col}   = 0;
        $self->{text}    = $self->{i_line} < $self->{line_n}
                         ? $self->{line_list}[$self->{i_line}]{text} : "";
    }
    sub position {
        my ($self) = @_;
        if ($self->{i_line} >= $self->{line_n}) {
            return Hwut::Hocon::Position->new(1, 1) unless @{$self->{line_list}};
            my $last = $self->{line_list}[-1];
            return Hwut::Hocon::Position->new($last->{line},
                                              $last->{column_offset} + length($last->{text}) + 1);
        }
        my $line = $self->{line_list}[$self->{i_line}];
        return Hwut::Hocon::Position->new($line->{line}, $line->{column_offset} + $self->{i_col} + 1);
    }
}

package Hwut::Hocon;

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
my $TOKEN_RE  = qr/\G[^ \t{}\[\]=,:"#]*/;   # A BLANK IS ' ' OR TAB (2026-12-20)
my $QUOTED_PLAIN_RE = qr/\G([^"\\\n]*)"/;
my %ESCAPE    = (n => "\n", t => "\t", '"' => '"', "\\" => "\\");
my $INT64_MIN = Math::BigInt->new("-9223372036854775808");
my $INT64_MAX = Math::BigInt->new("9223372036854775807");
my $UINT64_TOP = Math::BigInt->new("18446744073709551616");
my $OPERATOR_SET  = "+-*/!%&|^~<>=";
my $DELIMITER_SET = ",:;[]{}()";

package Hwut::Hocon::OutOfRange {
    sub new     { my ($c, $m) = @_; bless { message => $m }, $c }
    sub message { $_[0]{message} }
}
package Hwut::Hocon;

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
    return (Hwut::Hocon::OutOfRange->new("'$raw' lies beyond the 64-bit signed integers (-9223372036854775808 .. 9223372036854775807)"));
}
my $TRIPLE    = '"""';

sub _fault {
    my ($list, $kind, $file, $position, $message) = @_;
    push @$list, Hwut::Hocon::Fault->new(kind => $kind, file => $file,
                                         position => $position, message => $message);
}

sub _token_at {
    # RETURN: string, the token -- a run of no binder, opener, closer,
    #         separator or blank -- at column 'i' of 'text'.
    my ($text, $i) = @_;
    pos($text) = $i;
    return $text =~ /$TOKEN_RE/gc ? substr($text, $-[0], $+[0] - $-[0]) : "";
}

sub _strip { my ($s) = @_; $s =~ s/^\s+|\s+$//g; return $s }

sub _bare_key {
    # RETURN: string, the bare key that begins at 'i' -- HOCON's unquoted
    #         text: up to the first character of $KEY_STOP, a '//' or the
    #         line's end, blanks at its end dropped; empty where none begins.
    my ($text, $i) = @_;
    my ($k, $n) = ($i, length $text);
    $k++ while $k < $n && index($KEY_STOP, substr($text, $k, 1)) < 0 && substr($text, $k, 2) ne "//";
    my $key = substr($text, $i, $k - $i);
    $key =~ s/[ \t]+$//;
    return $key;
}

sub parse {
    # RETURN: (Hwut::Hocon::Object, array ref of Hwut::Hocon::Fault) -- the
    #         document, every entry of the outermost level, possibly empty;
    #         and every fault found, empty on a clean parse. 'line_list' are
    #         SourceLines; 'file' names the file for faults.
    my ($line_list, $file) = @_;
    # A BYTE ORDER MARK before the first line's text is no part of it
    # (python hwut_hocon, ruled 2026-12-20) -- as a character or as bytes.
    if (@$line_list && $line_list->[0]{text} =~ /\A(?:\x{FEFF}|\xEF\xBB\xBF)/) {
        my $first = $line_list->[0];
        (my $text = $first->{text}) =~ s/\A(?:\x{FEFF}|\xEF\xBB\xBF)//;
        $line_list = [Hwut::Hocon::SourceLine->new($text, $first->{line}, $first->{column_offset}),
                      @$line_list[1 .. $#$line_list]];
    }
    my @fault;
    my $cursor   = Hwut::Hocon::Cursor->new($line_list);
    my $document = _parse_body($cursor, undef, $file, \@fault, undef);
    return ($document, \@fault);
}

sub _parse_body {
    #  'scope' are the objects around this one, a chain [innermost, outer]
    #  ending in undef -- a level costs one pair, not a copy: where a name
    #  of '$"..."' or '!{ ... }' is looked up (intend/61). 'into', where given,
    #  is the object that stands: the body DESCRIBES FURTHER MEMBERS of it
    #  (intend/61 o-10, ruled 2026-12-19).
    my ($cursor, $terminator, $file, $fault, $outer, $into) = @_;
    my $result = $into // Hwut::Hocon::Object->new($cursor->position);
    my $scope  = [$result, $outer];
    while (1) {
        _skip_blank($cursor);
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
            _parse_entry($cursor, $result, $file, $fault, $scope);
            next if $cursor->{i_col} == 0 && $cursor->{i_line} > $line_before;   # it left its line already
            next if $cursor->{i_line} >= $cursor->{line_n};
            # A '}' BEHIND A VALUE is no separator's business: it closes this
            # object, or the body says "unmatched '}'" itself.
            my $found = _rest_of_line_free($cursor, "}");
            if (defined $found) {
                _separator_fault($cursor, $file, $fault, "a value", $found);
                $cursor->skip_entry('}');
            }
        }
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
    return $c;
}

sub _separator_fault {
    my ($cursor, $file, $fault, $what, $found) = @_;
    my $at = $cursor->position;
    _fault($fault, "SYNTAX", $file,
           Hwut::Hocon::Position->new($at->{line}, $at->{column} + _blank_end($cursor->{text}, $cursor->{i_col}) - $cursor->{i_col}),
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
        $object->{private} //= Hwut::Hocon::Object->new($key_position);
        return $object->{private};
    }
    my $standing = $object->get($name);
    if (!defined $standing) {
        my $result = Hwut::Hocon::Object->new($key_position);
        push @{$object->{entry_list}}, Hwut::Hocon::Entry->new($name, $key_position, $result);
        return $result;
    }
    return $standing->node if ref $standing->node eq "Hwut::Hocon::Object";
    _fault($fault, "SYNTAX", $file, $key_position,
           "'$name' holds " . _kind_text($standing->node) . "; '$key' cannot describe a member of it");
    return undef;
}

sub _parse_entry {
    my ($cursor, $object, $file, $fault, $scope) = @_;
    my $key_position = $cursor->position;
    my $quoted_f     = $cursor->peek eq '"';
    my $key_col      = $cursor->{i_col};
    my $key = _parse_key($cursor, $file, $fault);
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
    $cursor->{i_col} = _blank_end($cursor->{text}, $cursor->{i_col});
    my $c = $cursor->peek;
    if ($c eq ":") {
        $cursor->skip(1);
        if (_value_missing($cursor->{text}, $cursor->{i_col})) {
            #  A BINDER WITH NO VALUE (intend/61 o-10): nothing is written 'null'.
            _fault($fault, "SYNTAX", $file, $cursor->position,
                   "a value is missing after ':'; nothing is written 'null'");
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
        $written = _strip($written // "");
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
    #  A DOT IN A BARE KEY IS A PATH, as in HOCON (intend/61 o-10): a key in
    #  quotes is one key, dots and all.
    my @path = ($quoted_f || index($key, ".") < 0) ? ($key) : split(/\./, $key, -1);
    if (grep { $_ eq "" } @path) {
        _fault($fault, "SYNTAX", $file, $key_position, "'$key' is no path: a name is missing beside a dot");
        $cursor->skip_entry('}');
        return;
    }
    for my $k (0 .. $#path - 1) {
        $object = _member_object($object, $path[$k], $quoted_f, $key, $key_position, $file, $fault);
        if (!defined $object) { $cursor->skip_entry('}'); return }
        $scope = [$object, $scope];
    }
    my $name = $path[-1];
    if ($name eq "given" && !$quoted_f) {
        # THE AUTHOR'S OWN KEYS (intend/61 o-7): seen by the templates and
        # expressions below, part of no result.
        if ($cursor->peek ne "{") {
            _parse_value($cursor, $file, $fault, 0, $scope);
            _fault($fault, "SYNTAX", $file, $key_position,
                   "'given' holds the keys that templates and expressions name; it is written 'given { ... }'");
            return;
        }
        $object->{private} //= Hwut::Hocon::Object->new($key_position);
        $cursor->skip(1);
        _parse_body($cursor, "}", $file, $fault, $scope, $object->{private});
        return;
    }
    my $standing = $object->get($name);
    if ($cursor->peek eq "{" && defined $standing && ref $standing->node eq "Hwut::Hocon::Object") {
        #  FURTHER MEMBERS OF AN OBJECT THAT STANDS: described, not merged.
        $cursor->skip(1);
        _parse_body($cursor, "}", $file, $fault, $scope, $standing->node);
        return;
    }
    my $node = _parse_value($cursor, $file, $fault, 0, $scope);
    return unless defined $node;
    if (defined $standing) {
        _fault($fault, "SYNTAX", $file, $key_position,
               "duplicate key '$key'; the first stands, this one is refused");
        return;
    }
    push @{$object->{entry_list}}, Hwut::Hocon::Entry->new($name, $key_position, $node);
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
    my ($cursor, $file, $fault, $in_list_f, $scope) = @_;
    _skip_space($cursor);
    my $position = $cursor->position;
    my $c = $cursor->peek;
    if ($c eq "{") { $cursor->skip(1); return _parse_body($cursor, "}", $file, $fault, $scope) }
    if ($c eq "[") { $cursor->skip(1); return _parse_list($cursor, $position, $file, $fault, $scope) }
    return _parse_template($cursor, $position, $file, $fault, $scope) if $c eq '$' && $cursor->peek(1) eq '"';
    return _parse_derived($cursor, $position, $file, $fault, $scope)  if $c eq '!' && $cursor->peek(1) eq '{';
    return _refused_quoted_expression($cursor, $position, $file, $fault) if $c eq '!' && $cursor->peek(1) eq '"';
    if ($c eq '"' && $cursor->peek(1) eq '"' && $cursor->peek(2) eq '"') {
        my $value = _parse_triple_quoted($cursor, $file, $fault);
        return defined $value ? Hwut::Hocon::Scalar->new($value, "str", $position) : undef;
    }
    if ($c eq '"') {
        my $value = _parse_quoted($cursor, $file, $fault);
        return defined $value ? Hwut::Hocon::Scalar->new($value, "str", $position) : undef;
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
    my ($cursor, $position, $file, $fault, $scope) = @_;
    my @item;
    while (1) {
        _skip_blank($cursor);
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
            my $item = _parse_value($cursor, $file, $fault, 1, $scope);
            push @item, $item if defined $item;
            if (!defined $item && $cursor->{i_line} == $before[0] && $cursor->{i_col} == $before[1]) {
                $cursor->skip(1);
            } elsif (defined $item && $cursor->{i_line} < $cursor->{line_n}) {
                my $found = _rest_of_line_free($cursor, "]");
                if (defined $found && $found ne "}") {
                    _separator_fault($cursor, $file, $fault, "an item", $found);
                    # THE JUNK IS ONE FAULT: stepped over to the next ',',
                    # closer or line end (python hwut_hocon, 2026-12-20).
                    $cursor->{i_col} = _blank_end($cursor->{text}, $cursor->{i_col});
                    $cursor->skip_unquoted;
                }
            }
        }
    }
    return Hwut::Hocon::List->new(\@item, $position);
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
        my $e = _member($link->[0], $path[0]);
        next unless defined $e;
        for my $further (@path[1 .. $#path]) {
            return undef if ref $e->node ne "Hwut::Hocon::Object";
            $e = _member($e->node, $further);
            return undef unless defined $e;
        }
        return $e->node;
    }
    return undef;
}

sub _kind_text {
    # RETURN: string, what a node holds, as a fault names it.
    my ($node) = @_;
    return "an object" if ref $node eq "Hwut::Hocon::Object";
    return "a list"    if ref $node eq "Hwut::Hocon::List";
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
        $place_of = $raw_f ? sub { Hwut::Hocon::Position->new($line->{line}, $line->{column_offset} + $begin_col + 3 + $_[0]) }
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
                   "'{$name->{shown}}': no key '" . join(".", @{$name->{path}}) . "' stands above, in this file");
            $faulty_f = 1;
        } elsif (ref $node ne "Hwut::Hocon::Scalar" || $node->kind ne "str") {
            _fault($fault, "SYNTAX", $file, $place_of->($i),
                   "'{$name->{shown}}' holds " . _kind_text($node) . "; a template fills in strings only");
            $faulty_f = 1;
        } else { $out .= $node->value }
        $i = $next;
    }
    return undef if $faulty_f;
    return Hwut::Hocon::Scalar->new($out, "str", $position);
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
                    _fault($fault, "SYNTAX", $file, Hwut::Hocon::Position->new($line->{line}, $line->{column_offset} + $k + 1),
                           "'{' opens no name: '}' missing");
                    $cursor->{i_line} = $i_line;
                    $cursor->skip_line;
                    return undef;
                }
                $k = $close;
            }
            $k++;
        }
        push @piece, [length $joined, $line->{line}, $line->{column_offset} + $start + 1];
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
                     Hwut::Hocon::Position->new($piece->[1], $piece->[2] + $_[0] - $piece->[0]) } };
    _d_blank($self);
    if ($self->{i} >= length $self->{text}) { _d_fault($self, $self->{i}, "an expression is empty"); return undef }
    my $value = _d_expression($self);
    return undef unless defined $value;
    _d_blank($self);
    if ($self->{i} < length $self->{text}) { _d_unexpected($self); return undef }
    return Hwut::Hocon::Scalar->new($value->numify, "int", $position);
}

sub _d_fault {
    my ($self, $i, $message) = @_;
    _fault($self->{fault}, "SYNTAX", $self->{file}, $self->{place_of}->($i), $message) unless $self->{faulty_f};
    $self->{faulty_f} = 1;
    return undef;
}

sub _d_blank { my ($self) = @_; $self->{i}++ while $self->{i} < length $self->{text} && substr($self->{text}, $self->{i}, 1) =~ /^[ \t\n]$/ }

sub _d_unexpected {
    my ($self) = @_;
    return _d_fault($self, $self->{i}, "the expression ends too early") if $self->{i} >= length $self->{text};
    my $c = substr($self->{text}, $self->{i}, 1);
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
        return _d_fault($self, $i, "'{$name->{shown}}': no key '" . join(".", @{$name->{path}}) . "' stands above, in this file") unless defined $node;
        return _d_fault($self, $i, "'{$name->{shown}}' holds " . _kind_text($node) . "; an expression computes with integers only")
            if ref $node ne "Hwut::Hocon::Scalar" || $node->kind ne "int";
        return Math::BigInt->new($node->value);
    }
    my $end = $i;
    $end++ while $end < length $self->{text} && substr($self->{text}, $end, 1) =~ /^[A-Za-z0-9_.]$/;
    return _d_unexpected($self) if $end == $i;
    my $raw = substr($self->{text}, $i, $end - $i);
    $self->{i} = $end;
    my @value = _number($raw);
    return _d_fault($self, $i, "'$raw' is no integer") if _is_not_token($value[0]);
    return _d_fault($self, $i, $value[0]->message) if ref $value[0] eq "Hwut::Hocon::OutOfRange";
    return _d_fault($self, $i, "'$raw' is a float; an expression computes with integers only") if $value[1] eq "float";
    return Math::BigInt->new($value[0]);
}

sub cleandoc {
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
            return cleandoc(join("\n", @piece));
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
            my $escaped = substr($text, $i + 1, 1);
            if (exists $ESCAPE{$escaped}) { $piece .= $ESCAPE{$escaped} }
            else {
                #  NO ESCAPE: '\q', '\u00e9', 'C:\data' (intend/61 #1).
                my $line = $cursor->{line_list}[$cursor->{i_line}];
                _fault($fault, "SYNTAX", $file,
                       Hwut::Hocon::Position->new($line->{line}, $line->{column_offset} + $i + 1),
                       "'\\$escaped' is no escape; a backslash is written '\\\\'");
                $faulty_f = 1;
            }
            $i += 2;
        }
        elsif ($c eq "\\") { $i += 1 }                 # at the line's end: unterminated
        elsif ($c eq "{" && $reference_f && substr($text, $i, 2) ne "{{") {
            my $end = _reference_end($text, $i);
            if ($end < 0) {
                my $line = $cursor->{line_list}[$cursor->{i_line}];
                _fault($fault, "SYNTAX", $file, Hwut::Hocon::Position->new($line->{line}, $line->{column_offset} + $i + 1),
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
        #  The two must make ONE number: '- -1.5e3' does not (python hwut_hocon).
        if ($after ne "" && !_is_not_token(_number($after))
                         && !_is_not_token(_number($raw . $after))) {
            $cursor->{i_col} = $start + length $after;
            my @value = _number($raw . $after);
            if (ref $value[0] eq "Hwut::Hocon::OutOfRange") {
                _fault($fault, "SYNTAX", $file, $position, $value[0]->message);
                return undef;
            }
            return Hwut::Hocon::Scalar->new(@value, $position);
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
        # no 'null' (python hwut_hocon, 2026-12-20).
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
        my $shown = substr($cursor->{text}, $begin, $cursor->{i_col} - $begin);
        $shown =~ s/[ \t]+\z//;
        _fault($fault, "SYNTAX", $file, $position, "a string is written in double quotes: \"$shown\"");
        return undef;
    }
    if (ref $value[0] eq "Hwut::Hocon::OutOfRange") {
        _fault($fault, "SYNTAX", $file, $position, $value[0]->message);
        $cursor->skip_unquoted;
        return undef;
    }
    return Hwut::Hocon::Scalar->new(@value, $position);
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
        return (Hwut::Hocon::OutOfRange->new("'$raw' has more than 64 bits")) if $pattern >= $UINT64_TOP;
        $pattern -= $UINT64_TOP if $pattern > $INT64_MAX;            # two's complement
        return _signed($raw, $pattern * $sign);
    }
    return ($NOT_A_TOKEN) unless $raw =~ $DECIMAL_RE;
    (my $text = $raw) =~ s/_//g;
    if ($text =~ /[.eE]/) {
        my $value = $text + 0.0;
        return (Hwut::Hocon::OutOfRange->new("'$raw' lies beyond the range of a float"))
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
