! SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
! _____________________________________________________________________________
!
! PURPOSE: PARSE THE HOCON SUBSET OF THE SPECIFICATION LANGUAGE INTO THE
!          ANNOTATED TREE -- the port of 'python/hwut_hocon.py': every key,
!          every value and every block carries its file-relative position.
!
!     use hwut_hocon
!     type(SourceLine), allocatable :: line(:)        -- text, line, column_offset
!     type(HoconDocument)           :: document
!     type(ParseFault), allocatable :: fault(:)
!     call parse(line, "f.hocon", document, fault)
!     k = document%get(document%root, "a")           -- a node's position, 0: none
!     document%node(k)%i                             -- its value, an int
!
! THE SUBSET, word for word Python's: nested objects, lists, numbers in every
! radix (with '_' as a visual helper, and roman '0rIV'), booleans
! (true/false/yes/no), the spellings of nothing (null/nil/none/nihil), '#'
! and '//' comments, '=' or ':' before a value, a brace directly after a key.
! A STRING VALUE IS WRITTEN IN DOUBLE QUOTES; a text of several lines in
! triple quotes, laid out as 'inspect.cleandoc' lays it out. 'include',
! '${...}' and '+=' are refused by name. The fault messages are Python's,
! character for character. Every integer is 64-bit signed; hexadecimal, binary
! and octal are 64-bit patterns (0xFFFF_FFFF_FFFF_FFFF is -1). '$"..."' fills
! in the strings of keys above, '!"..."' computes an integer from them
! (intend/61). 'as_unsigned64' is an integer's unsigned reading, as decimal
! TEXT: Fortran has no unsigned 64-bit type (intend/61 o-6).
!
! THE TREE IS AN ARENA: every node stands in ONE array, 'document%node', and
! a list or an object holds its children as POSITIONS in it ('child'). An
! object's child carries the key it is bound to ('key', 'key_position') --
! Python's Entry is the child itself. The kind of a node ('kind') and of a
! scalar's value ('value_kind') are integers; a scalar holds its value in
! the component of its kind ('b', 'i', 'f', 's'). Indices, not pointers: an
! array grows without invalidating one, and nothing is freed node by node.
!
! THE PARSE NEVER RAISES: faults accumulate and the parse recovers at the
! next line. AND IT ENDS: a parse that walks far longer than its text could
! need is stopped -- the text treated as ended -- and says so in 'hung'.
! Python bounds the fuzz's parse by a timer; Fortran has no signal to raise
! one with, and the bound is the parser's own, deterministic.
! _____________________________________________________________________________
module hwut_hocon
    use, intrinsic :: iso_fortran_env, only: int64, real64
    use hwut_text
    use hwut_pytext, only: float_repr, str_repr, bool_text
    implicit none
    private

    public :: parse, cleandoc, Position, ParseFault, SourceLine, HoconNode, HoconDocument
    public :: FAULT_SYNTAX, FAULT_REFUSED, SCALAR_NODE, LIST_NODE, OBJECT_NODE
    public :: VALUE_NULL, VALUE_BOOL, VALUE_INT, VALUE_FLOAT, VALUE_STR
    public :: as_unsigned64

    integer, parameter :: FAULT_SYNTAX = 1, FAULT_REFUSED = 2
    integer, parameter :: SCALAR_NODE = 1, LIST_NODE = 2, OBJECT_NODE = 3
    integer, parameter :: VALUE_NULL = 0, VALUE_BOOL = 1, VALUE_INT = 2, VALUE_FLOAT = 3, VALUE_STR = 4
    integer, parameter :: NOT_A_TOKEN = -1, OUT_OF_RANGE = -2
    character(*), parameter :: RANGE_TEXT = "(-9223372036854775808 .. 9223372036854775807)"
    character(*), parameter :: OPERATOR_SET = "+-*/!%&|^~<>=", DELIMITER_SET = ",:;[]{}()" 
    character,    parameter :: NONE = achar(0)          ! beyond the last line
    character(*), parameter :: TRIPLE_QUOTE = '"""'

    type :: Position                     ! one place in one file; 1-based
        integer :: line   = 1
        integer :: column = 1
    contains
        procedure :: str => position_str
    end type

    type :: ParseFault
        integer                   :: kind = FAULT_SYNTAX
        character(:), allocatable :: file
        type(Position)            :: position
        character(:), allocatable :: message
    contains
        procedure :: str => fault_str
    end type

    type :: SourceLine                   ! 'column_offset': removed before 'text'
        character(:), allocatable :: text
        integer                   :: line          = 1
        integer                   :: column_offset = 0
    end type

    type :: HoconNode
        integer                   :: kind       = SCALAR_NODE
        type(Position)            :: position
        character(:), allocatable :: key                    ! an object's child: its key
        type(Position)            :: key_position
        integer                   :: value_kind = VALUE_NULL
        logical                   :: b          = .false.
        integer(int64)            :: i          = 0
        real(real64)              :: f          = 0
        character(:), allocatable :: s
        integer, allocatable      :: child(:)               ! a list's items, an object's entries
    contains
        procedure :: value_repr => node_value_repr
        procedure :: type_name  => node_type_name
    end type

    type :: HoconDocument
        type(HoconNode), allocatable :: node(:)
        integer                      :: node_n = 0
        integer                      :: root   = 0
    contains
        procedure :: get  => document_get
        procedure :: keys => document_keys
    end type

    type :: Derived                      ! the expression of '!"..."', read by recursive descent
        character(:), allocatable :: text
        integer                   :: i = 0
        type(Position)            :: base, at
        logical                   :: faulty_f = .false.
    end type

    type :: Parser                       ! the cursor, and what the parse built
        type(SourceLine), allocatable :: line_list(:)
        integer                       :: line_n = 0, i_line = 1, i_col = 0     ! i_col: 0-based
        character(:), allocatable     :: text, file
        type(HoconDocument)           :: document
        type(ParseFault), allocatable :: fault(:)
        integer                       :: fault_n = 0, step_n = 0, step_max = 0
        logical                       :: hung_f = .false.
        integer, allocatable          :: scope(:)    ! the objects around, outermost first
    end type

contains

    ! ============================================================ the records
    function as_unsigned64(value) result(text)
        ! RETURN: the UNSIGNED reading of the 64-bit integer 'value' -- its
        !         two's complement pattern -- in decimal digits: -1 reads
        !         '18446744073709551615' (intend/61 o-6).
        integer(int64), intent(in) :: value
        character(:), allocatable  :: text
        integer(int64)             :: half, q, r
        if( value >= 0 ) then
            text = str(value)
            return
        end if
        !  u = 2 * half + bit; floor(u / 10) = half / 5, the rest below ten.
        half = ishft(value, -1)
        q    = half / 5
        r    = 2 * (half - 5 * q) + iand(value, 1_int64)
        text = str(q) // achar(iachar("0") + int(r))
    end function

    pure logical function all_in(text, set)
        ! RETURN: .true. where 'text' is not empty and every character is in
        !         'set'.
        character(*), intent(in) :: text, set
        all_in = len(text) > 0 .and. verify(text, set) == 0
    end function

    function what_it_is(text) result(shown_text)
        ! RETURN: 'text' named as what it is where a key was expected.
        character(*), intent(in)  :: text
        character(:), allocatable :: shown_text
        if( text == "$" .and. len(text) == 1 ) then
            shown_text = "the template sign '$'"
        else if( all_in(text, OPERATOR_SET) ) then
            shown_text = "the operator '" // text // "'"
        else if( all_in(text, DELIMITER_SET) ) then
            shown_text = "the delimiter '" // text // "'"
        else
            shown_text = "'" // text // "'"
        end if
    end function

    function range_message(raw, kind_of_range) result(message)
        ! RETURN: the fault's message for a number 'raw' no value holds:
        !         'kind_of_range' 1 beyond 64-bit signed, 2 more than 64
        !         bits, 3 beyond a float.
        character(*), intent(in)  :: raw
        integer, intent(in)       :: kind_of_range
        character(:), allocatable :: message
        select case( kind_of_range )
        case( 2 );    message = "'" // raw // "' has more than 64 bits"
        case( 3 );    message = "'" // raw // "' lies beyond the range of a float"
        case default; message = "'" // raw // "' lies beyond the 64-bit signed integers " // RANGE_TEXT
        end select
    end function
    function position_str(self) result(text)
        ! RETURN: 'line:column'.
        class(Position), intent(in) :: self
        character(:), allocatable   :: text
        text = str(self%line) // ":" // str(self%column)
    end function

    function fault_str(self) result(text)
        ! RETURN: 'file:line:column: KIND: message'.
        class(ParseFault), intent(in) :: self
        character(:), allocatable     :: text
        text = self%file // ":" // self%position%str() // ": " &
               // trim(merge("SYNTAX ", "REFUSED", self%kind == FAULT_SYNTAX)) // ": " // self%message
    end function

    function node_value_repr(self) result(text)
        ! RETURN: the scalar's value as Python's '%r' prints it.
        class(HoconNode), intent(in) :: self
        character(:), allocatable    :: text
        select case( self%value_kind )
        case( VALUE_BOOL );  text = bool_text(self%b)
        case( VALUE_INT );   text = str(self%i)
        case( VALUE_FLOAT ); text = float_repr(self%f)
        case( VALUE_STR );   text = str_repr(self%s)
        case default;        text = "None"
        end select
    end function

    function node_type_name(self) result(text)
        ! RETURN: the name Python's 'type(value).__name__' gives the scalar's
        !         value: 'str', 'int', 'float', 'bool', 'NoneType'.
        class(HoconNode), intent(in) :: self
        character(:), allocatable    :: text
        select case( self%value_kind )
        case( VALUE_BOOL );  text = "bool"
        case( VALUE_INT );   text = "int"
        case( VALUE_FLOAT ); text = "float"
        case( VALUE_STR );   text = "str"
        case default;        text = "NoneType"
        end select
    end function

    integer function document_get(self, object, key) result(k)
        ! RETURN: the position of the entry 'key' of the object at position
        !         'object'; 0, no such entry.
        class(HoconDocument), intent(in) :: self
        integer, intent(in)              :: object
        character(*), intent(in)         :: key
        integer                          :: i
        do i = 1, size(self%node(object)%child)
            k = self%node(object)%child(i)
            if( len(self%node(k)%key) /= len(key) ) cycle
            if( self%node(k)%key == key ) return
        end do
        k = 0
    end function

    function document_keys(self, object) result(list)
        ! RETURN: the keys of the object at position 'object', in written
        !         order.
        class(HoconDocument), intent(in) :: self
        integer, intent(in)              :: object
        type(string), allocatable        :: list(:)
        integer                          :: i
        allocate(list(0))
        do i = 1, size(self%node(object)%child)
            call push(list, self%node(self%node(object)%child(i))%key)
        end do
    end function

    ! =========================================================== the building
    integer function new_node(p, kind, at) result(k)
        ! RETURN: the position of a new node of 'kind' at 'at' in the arena
        !         -- which doubles where it is full.
        type(Parser), intent(inout)  :: p
        integer, intent(in)          :: kind
        type(Position), intent(in)   :: at
        type(HoconNode), allocatable :: grown(:)
        integer                      :: n
        n = size(p%document%node)
        if( p%document%node_n == n ) then
            allocate(grown(max(16, 2 * n)))
            grown(1:n) = p%document%node(1:n)
            call move_alloc(grown, p%document%node)
        end if
        p%document%node_n = p%document%node_n + 1
        k = p%document%node_n
        p%document%node(k)%kind     = kind
        p%document%node(k)%position = at
        allocate(p%document%node(k)%child(0))
    end function

    subroutine add_fault(p, kind, at, message)
        ! RETURN: nothing; one fault more stands at the end of the list.
        type(Parser), intent(inout)   :: p
        integer, intent(in)           :: kind
        type(Position), intent(in)    :: at
        character(*), intent(in)      :: message
        type(ParseFault), allocatable :: grown(:)
        if( p%fault_n == size(p%fault) ) then
            allocate(grown(max(8, 2 * p%fault_n)))
            grown(1:p%fault_n) = p%fault(1:p%fault_n)
            call move_alloc(grown, p%fault)
        end if
        p%fault_n = p%fault_n + 1
        p%fault(p%fault_n)%kind     = kind
        p%fault(p%fault_n)%file     = p%file
        p%fault(p%fault_n)%position = at
        p%fault(p%fault_n)%message  = message
    end subroutine

    ! ============================================================= the cursor
    logical function at_end(p)
        ! RETURN: .true., no character remains; .false. else.
        type(Parser), intent(in) :: p
        at_end = p%i_line > p%line_n
    end function

    character function peek(p, ahead)
        ! RETURN: the character 'ahead' places from here on this line; NL at
        !         the line's end; NONE beyond the last line.
        type(Parser), intent(in) :: p
        integer, intent(in)      :: ahead
        integer                  :: i
        peek = NONE
        if( at_end(p) ) return
        i = p%i_col + ahead
        if( i < len(p%text) ) then
            peek = p%text(i + 1:i + 1)
        else
            peek = NL
        end if
    end function

    subroutine skip(p, n)
        ! RETURN: nothing; 'n' characters WITHIN the line are stepped over.
        type(Parser), intent(inout) :: p
        integer, intent(in)         :: n
        p%i_col = p%i_col + n
    end subroutine

    subroutine skip_line(p)
        ! RETURN: nothing; the cursor stands at the beginning of the next line.
        type(Parser), intent(inout) :: p
        p%i_line = p%i_line + 1
        p%i_col  = 0
        if( p%i_line <= p%line_n ) then
            p%text = p%line_list(p%i_line)%text
        else
            p%text = ""
        end if
    end subroutine

    function here(p) result(at)
        ! RETURN: the file-relative position of the character at the cursor
        !         -- after the last line's end where every line is read.
        type(Parser), intent(in) :: p
        type(Position)           :: at
        if( at_end(p) ) then
            if( p%line_n == 0 ) return
            at%line   = p%line_list(p%line_n)%line
            at%column = p%line_list(p%line_n)%column_offset + len(p%line_list(p%line_n)%text) + 1
            return
        end if
        at%line   = p%line_list(p%i_line)%line
        at%column = p%line_list(p%i_line)%column_offset + p%i_col + 1
    end function

    function shown(c) result(text)
        ! RETURN: the character 'c' as Python's 'c.strip()' leaves it: ''
        !         for white space and for nothing.
        character, intent(in)     :: c
        character(:), allocatable :: text
        text = strip(c)
        if( c == NONE ) text = ""
    end function

    ! ====================================================== characters, runs
    pure logical function space_f(c)
        ! RETURN: .true. for what Python's '\s' is among the ASCII characters.
        character, intent(in) :: c
        integer               :: k
        k = iachar(c)
        space_f = c == " " .or. (k >= 9 .and. k <= 13) .or. (k >= 28 .and. k <= 31)
    end function

    pure integer function token_length(text, i) result(n)
        ! RETURN: the length of the run '[^\s{}\[\]=,:"#]*' beginning at the
        !         0-based 'i' of 'text' -- 0 where 'i' is at or past its end.
        character(*), intent(in) :: text
        integer, intent(in)      :: i
        integer                  :: k
        k = i + 1
        do while( k <= len(text) )
            if( space_f(text(k:k)) .or. index('{}[]=,:"#', text(k:k)) > 0 ) exit
            k = k + 1
        end do
        n = max(0, k - 1 - i)
    end function

    pure integer function blank_end(text, i) result(k)
        ! RETURN: the 0-based index of the first character at or after 'i'
        !         that is no blank.
        character(*), intent(in) :: text
        integer, intent(in)      :: i
        k = i
        do while( k < len(text) )
            if( text(k + 1:k + 1) /= " " .and. text(k + 1:k + 1) /= TAB ) exit
            k = k + 1
        end do
    end function

    logical function comment_at(text, i)
        ! RETURN: .true. where a comment ('#', '//') begins at the 0-based
        !         'i' of 'text'; .false. else.
        character(*), intent(in) :: text
        integer, intent(in)      :: i
        comment_at = .false.
        if( i >= len(text) ) return
        if( text(i + 1:i + 1) == "#" ) then
            comment_at = .true.
        else if( i + 1 < len(text) ) then
            comment_at = text(i + 1:i + 2) == "//"
        end if
    end function

    subroutine skip_space(p)
        ! RETURN: nothing; blanks and a comment on the current line were
        !         skipped.
        type(Parser), intent(inout) :: p
        p%i_col = blank_end(p%text, p%i_col)
        if( comment_at(p%text, p%i_col) ) call skip_line(p)
    end subroutine

    subroutine skip_blank(p)
        ! RETURN: nothing; blanks, newlines, commas and comments were skipped.
        !         THE BOUND: past 'step_max' calls the text counts as ended
        !         and 'hung_f' says so.
        type(Parser), intent(inout) :: p
        integer                     :: i
        p%step_n = p%step_n + 1
        if( p%step_n > p%step_max ) then
            p%hung_f = .true.
            p%i_line = p%line_n + 1
            p%text   = ""
            return
        end if
        do while( p%i_line <= p%line_n )
            i = p%i_col
            do while( i < len(p%text) )
                if( index(" " // TAB // ",", p%text(i + 1:i + 1)) == 0 ) exit
                i = i + 1
            end do
            if( i >= len(p%text) ) then
                call skip_line(p)
                cycle
            end if
            p%i_col = i
            if( comment_at(p%text, i) ) then
                call skip_line(p)
                cycle
            end if
            return
        end do
    end subroutine

    ! ============================================================ the numbers
    pure integer function digit_run(s, i) result(n)
        ! RETURN: the length of '[0-9](?:_?[0-9])*' at the 1-based 'i' of
        !         's'; 0 where none.
        character(*), intent(in) :: s
        integer, intent(in)      :: i
        integer                  :: k
        n = 0
        if( i > len(s) ) return
        if( .not. digit_f(s(i:i)) ) return
        k = i + 1
        do
            if( k <= len(s) ) then
                if( digit_f(s(k:k)) ) then
                    k = k + 1; cycle
                end if
            end if
            if( k + 1 <= len(s) ) then
                if( s(k:k) == "_" .and. digit_f(s(k + 1:k + 1)) ) then
                    k = k + 2; cycle
                end if
            end if
            exit
        end do
        n = k - i
    end function

    pure logical function digit_f(c)
        ! RETURN: .true. for '0' .. '9'.
        character, intent(in) :: c
        digit_f = c >= "0" .and. c <= "9"
    end function

    pure logical function decimal_f(s)
        ! RETURN: .true. where 's' matches Python's '_DECIMAL_RE' whole:
        !         [-+]? (digits ('.' digits?)? | '.' digits) ([eE] [-+]? digits)?
        character(*), intent(in) :: s
        integer                  :: i, d, k
        decimal_f = .false.
        i = 1
        if( i <= len(s) ) then
            if( s(i:i) == "+" .or. s(i:i) == "-" ) i = i + 1
        end if
        d = digit_run(s, i)
        if( d > 0 ) then
            i = i + d
            if( i <= len(s) ) then
                if( s(i:i) == "." ) then
                    i = i + 1
                    i = i + digit_run(s, i)
                end if
            end if
        else
            if( i > len(s) ) return
            if( s(i:i) /= "." ) return
            d = digit_run(s, i + 1)
            if( d == 0 ) return
            i = i + 1 + d
        end if
        if( i <= len(s) ) then
            if( s(i:i) == "e" .or. s(i:i) == "E" ) then
                k = i + 1
                if( k <= len(s) ) then
                    if( s(k:k) == "+" .or. s(k:k) == "-" ) k = k + 1
                end if
                d = digit_run(s, k)
                if( d == 0 ) return
                i = k + d
            end if
        end if
        decimal_f = i == len(s) + 1
    end function

    pure function roman_of(value) result(text)
        ! RETURN: the canonical roman numeral of 1 <= 'value' <= 3999.
        integer, intent(in)       :: value
        character(:), allocatable :: text
        character(4), parameter   :: DIGIT(0:9, 3) = reshape([character(4) :: &
            "", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", &
            "", "X", "XX", "XXX", "XL", "L", "LX", "LXX", "LXXX", "XC", &
            "", "C", "CC", "CCC", "CD", "D", "DC", "DCC", "DCCC", "CM"], [10, 3])
        text = repeat("M", value / 1000) // trim(DIGIT(mod(value / 100, 10), 3)) &
               // trim(DIGIT(mod(value / 10, 10), 2)) // trim(DIGIT(mod(value, 10), 1))
    end function

    pure integer function roman(text) result(total)
        ! RETURN: the number the roman numeral 'text' spells; NOT_A_TOKEN,
        !         the text is no roman numeral -- 'IIII' and 'VX' among them.
        !         Python's regular expression admits exactly the CANONICAL
        !         numerals of 1 .. 3999: so a text is one where it is the
        !         numeral its own value writes back to.
        character(*), intent(in) :: text
        integer                  :: k, value, previous
        total = NOT_A_TOKEN
        if( len(text) == 0 .or. verify(text, "IVXLCDM") /= 0 ) return
        total    = 0
        previous = 0
        do k = len(text), 1, -1
            select case( text(k:k) )
            case( "I" ); value = 1
            case( "V" ); value = 5
            case( "X" ); value = 10
            case( "L" ); value = 50
            case( "C" ); value = 100
            case( "D" ); value = 500
            case default; value = 1000
            end select
            if( value < previous ) then
                total = total - value
            else
                total = total + value
            end if
            previous = max(previous, value)
        end do
        if( total < 1 .or. total > 3999 ) then
            total = NOT_A_TOKEN
        else if( roman_of(total) /= text .or. len(roman_of(total)) /= len(text) ) then
            total = NOT_A_TOKEN
        end if
    end function

    logical function without_helper(text, digit_set, digits) result(ok_f)
        ! RETURN: .true., 'digits' is 'text' with every '_' removed; .false.,
        !         the text carries no digit, a character no digit of the
        !         radix, or an '_' that separates nothing.
        character(*), intent(in)               :: text, digit_set
        character(:), allocatable, intent(out) :: digits
        ok_f   = .false.
        digits = ""
        if( len(text) == 0 ) return
        if( text(1:1) == "_" .or. text(len(text):len(text)) == "_" .or. index(text, "__") > 0 ) return
        digits = replace_all(text, "_", "")
        if( len(digits) == 0 .or. verify(digits, digit_set) /= 0 ) return
        ok_f = .true.
    end function

    integer function number(raw, i_value, f_value, why) result(kind)
        ! RETURN: VALUE_INT or VALUE_FLOAT, the number 'raw' spells in
        !         whatever radix it spells it ('_' enters no value), in
        !         'i_value' or 'f_value'; OUT_OF_RANGE, it spells one no value
        !         holds -- 'why' says which end (see 'range_message');
        !         NOT_A_TOKEN, it spells no number.
        character(*), intent(in)       :: raw
        integer(int64), intent(out)    :: i_value
        real(real64), intent(out)      :: f_value
        integer, intent(out), optional :: why
        character(:), allocatable      :: body, digits, set
        integer(int64)                 :: sign, d, radix
        integer                        :: k, ios, v, bits, first, shift
        i_value = 0
        f_value = 0
        kind    = NOT_A_TOKEN
        body    = raw
        sign    = 1
        if( len(raw) > 0 ) then
            if( raw(1:1) == "+" .or. raw(1:1) == "-" ) body = raw(2:)
            if( raw(1:1) == "-" ) sign = -1
        end if
        if( len(body) >= 2 ) then
            select case( body(1:2) )
            case( "0r", "0R" )
                v = roman(body(3:))
                if( v == NOT_A_TOKEN ) return
                i_value = sign * v
                kind    = VALUE_INT
                return
            case( "0x", "0X", "0b", "0B", "0o", "0O" )
                select case( body(2:2) )
                case( "x", "X" ); radix = 16; set = "0123456789abcdefABCDEF"
                case( "b", "B" ); radix = 2;  set = "01"
                case default;     radix = 8;  set = "01234567"
                end select
                if( .not. without_helper(body(3:), set, digits) ) return
                !  MORE THAN 64 BITS: counted on the digits, leading zeros dropped.
                first = verify(digits, "0")
                shift = merge(4, merge(1, 3, radix == 2), radix == 16)
                bits  = 0
                if( first > 0 ) then
                    d    = index("0123456789abcdef", achar(ior(iachar(digits(first:first)), 32))) - 1
                    bits = (len(digits) - first) * shift + (64 - leadz(d))
                end if
                if( bits > 64 ) then
                    kind = OUT_OF_RANGE
                    if( present(why) ) why = 2
                    return
                end if
                !  A 64-BIT PATTERN, two's complement: the bits are set, the
                !  top one makes it negative.
                do k = 1, len(digits)
                    d = index("0123456789abcdef", achar(ior(iachar(digits(k:k)), 32))) - 1   ! 'A' -> 'a'
                    i_value = ior(ishft(i_value, shift), d)
                end do
                if( sign < 0 ) then
                    if( i_value == -huge(i_value) - 1 ) then
                        kind = OUT_OF_RANGE
                        if( present(why) ) why = 1
                        return
                    end if
                    i_value = -i_value
                end if
                kind    = VALUE_INT
                return
            end select
        end if
        if( .not. decimal_f(raw) ) return
        digits = replace_all(raw, "_", "")
        if( scan(digits, ".eE") > 0 ) then
            read(digits, *, iostat = ios) f_value
            kind = VALUE_FLOAT
            if( ios /= 0 .or. abs(f_value) > huge(f_value) ) then
                kind = OUT_OF_RANGE
                if( present(why) ) why = 3
            end if
        else
            read(digits, *, iostat = ios) i_value
            kind = VALUE_INT
            if( ios /= 0 ) then
                kind = OUT_OF_RANGE
                if( present(why) ) why = 1
            end if
        end if
    end function

    ! ============================================================== strings
    function cleandoc(text) result(cleaned)
        ! RETURN: 'text' laid out as Python's 'inspect.cleandoc': tabs
        !         expanded, the blank indentation common to the lines after
        !         the first removed, the first line's leading blanks removed,
        !         empty lines at both ends dropped.
        character(*), intent(in)  :: text
        character(:), allocatable :: cleaned, expanded
        type(string), allocatable :: line(:)
        character(:), allocatable :: held
        integer                   :: i, column, margin, indent, first, last
        expanded = ""
        column   = 0
        do i = 1, len(text)
            if( text(i:i) == TAB ) then
                expanded = expanded // repeat(" ", 8 - mod(column, 8))
                column   = column + 8 - mod(column, 8)
            else
                expanded = expanded // text(i:i)
                column   = column + 1
                if( text(i:i) == NL .or. text(i:i) == achar(13) ) column = 0
            end if
        end do
        line   = split_lines(expanded)
        margin = huge(margin)
        do i = 2, size(line)
            indent = verify(line(i)%s, " ") - 1
            if( indent >= 0 ) margin = min(margin, indent)    ! a line with content
        end do
        indent = verify(line(1)%s, " ")
        if( indent == 0 ) then
            line(1)%s = ""
        else
            held      = line(1)%s(indent:)          ! not in place: a text and its own part
            line(1)%s = held
        end if
        if( margin < huge(margin) ) then
            do i = 2, size(line)
                held      = line(i)%s(min(margin, len(line(i)%s)) + 1:)
                line(i)%s = held
            end do
        end if
        last = size(line)
        do while( last >= 1 )
            if( len(line(last)%s) > 0 ) exit
            last = last - 1
        end do
        first = 1
        do while( first <= last )
            if( len(line(first)%s) > 0 ) exit
            first = first + 1
        end do
        cleaned = join(line(first:last), NL)
    end function

    logical function parse_triple_quoted(p, value) result(ok_f)
        ! RETURN: .true., 'value' is the text between three double quotes
        !         and the next three, over as many lines as it takes, AS
        !         WRITTEN and laid out by 'cleandoc'; .false., no closing
        !         three quotes stand before the end (fault recorded).
        type(Parser), intent(inout)            :: p
        character(:), allocatable, intent(out) :: value
        type(Position)                         :: begin
        type(string), allocatable              :: piece(:)
        integer                                :: k, from
        begin = here(p)
        call skip(p, 3)
        allocate(piece(0))
        ok_f = .false.
        do while( .not. at_end(p) )
            from = min(p%i_col, len(p%text))
            k    = index(p%text(from + 1:), TRIPLE_QUOTE)
            if( k > 0 ) then
                call push(piece, p%text(from + 1:from + k - 1))
                p%i_col = from + k - 1 + 3
                value   = cleandoc(join(piece, NL))
                ok_f    = .true.
                return
            end if
            call push(piece, p%text(from + 1:))
            call skip_line(p)
        end do
        call add_fault(p, FAULT_SYNTAX, begin, "unterminated triple-quoted string: closing '" // TRIPLE_QUOTE // "' missing")
    end function

    logical function parse_quoted(p, value) result(ok_f)
        ! RETURN: .true., 'value' is the string's content, escapes resolved;
        !         .false., the string is unterminated at its line's end
        !         (fault recorded).
        type(Parser), intent(inout)            :: p
        character(:), allocatable, intent(out) :: value
        type(Position)                         :: begin, at
        integer                                :: i
        character                              :: c, escaped
        logical                                :: faulty_f
        begin    = here(p)
        value    = ""
        faulty_f = .false.
        i        = p%i_col + 1                  ! 0-based, past the opening quote
        do
            if( i >= len(p%text) ) then
                call add_fault(p, FAULT_SYNTAX, begin, "unterminated string")
                p%i_col = i
                ok_f    = .false.
                return
            end if
            c = p%text(i + 1:i + 1)
            if( c == '"' ) then
                p%i_col = i + 1
                ok_f    = .not. faulty_f
                return
            else if( c == "\" ) then
                if( i + 1 < len(p%text) ) then
                    escaped = p%text(i + 2:i + 2)
                    select case( escaped )
                    case( "n" );       value = value // NL
                    case( "t" );       value = value // TAB
                    case( '"', "\" );  value = value // escaped
                    case default
                        ! NO ESCAPE: '\q', '\u00e9', 'C:\data' (intend/61 #1).
                        at%line   = p%line_list(p%i_line)%line
                        at%column = p%line_list(p%i_line)%column_offset + i + 1
                        call add_fault(p, FAULT_SYNTAX, at, "'\" // escaped // "' is no escape; a backslash is written '\\'")
                        faulty_f = .true.
                    end select
                end if
                i = i + 2
            else
                value = value // c
                i     = i + 1
            end if
        end do
    end function

    ! =============================================================== values
    integer function scalar(p, kind, at) result(k)
        ! RETURN: the position of a new scalar node of the value 'kind' at
        !         'at'.
        type(Parser), intent(inout) :: p
        integer, intent(in)         :: kind
        type(Position), intent(in)  :: at
        k = new_node(p, SCALAR_NODE, at)
        p%document%node(k)%value_kind = kind
    end function

    logical function parse_key(p, key) result(ok_f)
        ! RETURN: .true., 'key' is the key standing here; .false., none
        !         stands here (fault recorded).
        type(Parser), intent(inout)            :: p
        character(:), allocatable, intent(out) :: key
        integer                                :: n
        if( peek(p, 0) == '"' ) then
            ok_f = parse_quoted(p, key)
            return
        end if
        n = token_length(p%text, p%i_col)
        if( n == 0 ) then
            call add_fault(p, FAULT_SYNTAX, here(p), "expected a key, found " // what_it_is(shown(peek(p, 0))))
            ok_f = .false.
            return
        end if
        key  = p%text(p%i_col + 1:p%i_col + n)
        if( all_in(key, OPERATOR_SET) .or. key == "$" ) then
            call add_fault(p, FAULT_SYNTAX, here(p), "expected a key, found " // what_it_is(key))
            ok_f = .false.
            return
        end if
        call skip(p, n)
        ok_f = .true.
    end function

    integer function parse_bare(p, at, in_list_f) result(k)
        ! RETURN: the position of the scalar of the bare token here -- a
        !         boolean, a number, a spelling of nothing; 0, the token is
        !         none of those (fault recorded): a string value is written in
        !         double quotes.
        type(Parser), intent(inout) :: p
        type(Position), intent(in)  :: at
        logical, intent(in)         :: in_list_f
        character(:), allocatable   :: raw, after
        integer(int64)              :: i_value
        real(real64)                :: f_value
        integer                     :: from, n, kind, cut, why

        n   = token_length(p%text, p%i_col)
        raw = p%text(min(p%i_col, len(p%text)) + 1:min(p%i_col, len(p%text)) + n)
        k   = 0

        ! A SIGN STANDING APART from its digits: '- 0.12'. The two must make
        ! ONE number: '- -1.5e3' does not ('--1.5e3' spells none).
        if( raw == "+" .or. raw == "-" ) then
            if( len(raw) == 1 ) then
                from  = blank_end(p%text, p%i_col + 1)
                n     = token_length(p%text, from)
                after = p%text(min(from, len(p%text)) + 1:min(from, len(p%text)) + n)
                if( len(after) > 0 ) then
                    if( number(after, i_value, f_value) /= NOT_A_TOKEN ) then
                        kind = number(raw // after, i_value, f_value, why)
                        if( kind /= NOT_A_TOKEN ) then
                            p%i_col = from + len(after)
                            if( kind == OUT_OF_RANGE ) then
                                call add_fault(p, FAULT_SYNTAX, at, range_message(raw // after, why))
                                return
                            end if
                            k = scalar(p, kind, at)
                            p%document%node(k)%i = i_value
                            p%document%node(k)%f = f_value
                            return
                        end if
                    end if
                end if
            end if
        end if
        if( starts_with(raw, "${") ) then
            call add_fault(p, FAULT_REFUSED, here(p), "substitutions '${...}' do not exist here")
            call skip_line(p)
            return
        end if
        cut = index(raw, "//")
        if( cut > 0 ) raw = raw(:cut - 1)
        call skip(p, len(raw))

        if( len(raw) == 0 ) then
            if( in_list_f ) then
                call add_fault(p, FAULT_SYNTAX, at, "expected a value, found '" // shown(peek(p, 0)) // "'")
                return
            end if
            k = scalar(p, VALUE_NULL, at)                  ! an empty value is null
            return
        end if
        select case( raw )
        case( "null", "nil", "none", "nihil" )
            k = scalar(p, VALUE_NULL, at)
        case( "true", "yes", "false", "no" )
            k = scalar(p, VALUE_BOOL, at)
            p%document%node(k)%b = raw == "true" .or. raw == "yes"
        case default
            kind = number(raw, i_value, f_value, why)
            if( kind == NOT_A_TOKEN ) then
                call add_fault(p, FAULT_SYNTAX, at, 'a string is written in double quotes: "' // raw // '"')
                return
            end if
            if( kind == OUT_OF_RANGE ) then
                call add_fault(p, FAULT_SYNTAX, at, range_message(raw, why))
                return
            end if
            k = scalar(p, kind, at)
            p%document%node(k)%i = i_value
            p%document%node(k)%f = f_value
        end select
    end function

    ! ============================================ '$"..."' and '!"..."' (intend/61)
    integer function lookup(p, name) result(k)
        ! RETURN: the position of the node of the key 'name' stated ABOVE this
        !         place, looked up from the innermost object outwards; 0,
        !         none stands above.
        type(Parser), intent(in) :: p
        character(*), intent(in) :: name
        integer                  :: j
        do j = size(p%scope), 1, -1
            k = p%document%get(p%scope(j), name)
            if( k /= 0 ) return
        end do
        k = 0
    end function

    function kind_text(node) result(text)
        ! RETURN: what a node holds, as a fault names it.
        type(HoconNode), intent(in) :: node
        character(:), allocatable   :: text
        if( node%kind == OBJECT_NODE ) then
            text = "an object"
        else if( node%kind == LIST_NODE ) then
            text = "a list"
        else
            select case( node%value_kind )
            case( VALUE_NULL );  text = "nothing"
            case( VALUE_BOOL );  text = "a boolean"
            case( VALUE_INT );   text = "an integer"
            case( VALUE_FLOAT ); text = "a float"
            case default;        text = "a string"
            end select
        end if
    end function

    function place_of(raw_f, base, at, i) result(where)
        ! RETURN: the position of index 'i' (0-based) of a template's or an
        !         expression's text: 'base' plus 'i' where 'raw_f', 'at' else.
        logical, intent(in)        :: raw_f
        type(Position), intent(in) :: base, at
        integer, intent(in)        :: i
        type(Position)             :: where
        where = at
        if( raw_f ) then
            where%line   = base%line
            where%column = base%column + i
        end if
    end function

    logical function name_at(p, text, i, raw_f, base, at, name, next) result(ok_f)
        ! RETURN: .true., 'name' is the key between '{' at index 'i' (0-based)
        !         and its '}', 'next' the index behind it; .false., none
        !         stands there (fault recorded) -- 'next' the text's end
        !         where it never closes.
        type(Parser), intent(inout)            :: p
        character(*), intent(in)               :: text
        integer, intent(in)                    :: i
        logical, intent(in)                    :: raw_f
        type(Position), intent(in)             :: base, at
        character(:), allocatable, intent(out) :: name
        integer, intent(out)                   :: next
        integer                                :: e
        ok_f = .false.
        name = ""
        e    = index(text(i + 2:), "}")
        if( e == 0 ) then
            call add_fault(p, FAULT_SYNTAX, place_of(raw_f, base, at, i), &
                           "'{' opens no name: '}' missing; a brace is written '{{'")
            next = len(text)
            return
        end if
        name = text(i + 2:i + e)
        next = i + e + 1
        if( len(name) == 0 .or. token_length(name, 0) /= len(name) .or. all_in(name, OPERATOR_SET) ) then
            call add_fault(p, FAULT_SYNTAX, place_of(raw_f, base, at, i), &
                           "'{" // name // "}' names no key: between the braces stands a key and nothing else")
            return
        end if
        ok_f = .true.
    end function

    integer function parse_template(p, at) result(k)
        ! RETURN: the position of the string '$"..."' or '$' before three double quotes
        !         spells, every '{name}' replaced by the STRING the key 'name'
        !         holds above; 0 where faulty (fault recorded). '{{' and '}}'
        !         are one brace.
        type(Parser), intent(inout) :: p
        type(Position), intent(in)  :: at
        character(:), allocatable   :: text, out, name
        integer                     :: begin_line, begin_col, before, i, next, node
        logical                     :: ok_f, raw_f, triple_f, faulty_f
        type(Position)              :: base
        begin_line = p%i_line
        begin_col  = p%i_col
        before     = p%fault_n
        k          = 0
        call skip(p, 1)
        triple_f = peek(p, 1) == '"' .and. peek(p, 2) == '"'
        if( triple_f ) then
            ok_f = parse_triple_quoted(p, text)
        else
            ok_f = parse_quoted(p, text)
        end if
        if( .not. ok_f ) return
        raw_f = .not. triple_f .and. p%fault_n == before .and. p%i_line == begin_line &
                .and. p%i_col - begin_col - 3 == len(text)
        base%line   = p%line_list(begin_line)%line
        base%column = p%line_list(begin_line)%column_offset + begin_col + 3
        out      = ""
        faulty_f = .false.
        i        = 0
        do while( i < len(text) )
            if( text(i + 1:min(i + 2, len(text))) == "{{" ) then
                out = out // "{"; i = i + 2; cycle
            end if
            if( text(i + 1:min(i + 2, len(text))) == "}}" ) then
                out = out // "}"; i = i + 2; cycle
            end if
            if( text(i + 1:i + 1) == "}" ) then
                call add_fault(p, FAULT_SYNTAX, place_of(raw_f, base, at, i), "a lone '}': a brace is written '}}'")
                faulty_f = .true.; i = i + 1; cycle
            end if
            if( text(i + 1:i + 1) /= "{" ) then
                out = out // text(i + 1:i + 1); i = i + 1; cycle
            end if
            if( .not. name_at(p, text, i, raw_f, base, at, name, next) ) then
                faulty_f = .true.; i = next; cycle
            end if
            node = lookup(p, name)
            if( node == 0 ) then
                call add_fault(p, FAULT_SYNTAX, place_of(raw_f, base, at, i), &
                               "'{" // name // "}': no key '" // name // "' stands above, in this file")
                faulty_f = .true.
            else if( p%document%node(node)%kind /= SCALAR_NODE .or. p%document%node(node)%value_kind /= VALUE_STR ) then
                call add_fault(p, FAULT_SYNTAX, place_of(raw_f, base, at, i), "'{" // name // "}' holds " &
                               // kind_text(p%document%node(node)) // "; a template fills in strings only")
                faulty_f = .true.
            else
                out = out // p%document%node(node)%s
            end if
            i = next
        end do
        if( faulty_f ) return
        k = scalar(p, VALUE_STR, at)
        p%document%node(k)%s = out
    end function

    integer function parse_derived(p, at) result(k)
        ! RETURN: the position of the INTEGER '!"..."' computes -- '+', '-',
        !         '*' and parentheses over integer literals of any radix and
        !         '{name}' of integer keys above, 64-bit signed at every step;
        !         0 where faulty (fault recorded). There is no division.
        type(Parser), intent(inout) :: p
        type(Position), intent(in)  :: at
        type(Derived)               :: d
        integer                     :: e
        integer(int64)              :: value
        k = 0
        e = index(p%text(p%i_col + 3:), '"')
        if( e == 0 ) then
            call add_fault(p, FAULT_SYNTAX, at, "unterminated expression")
            p%i_col = len(p%text)
            return
        end if
        d%text        = p%text(p%i_col + 3:p%i_col + 2 + e - 1)
        d%base%line   = p%line_list(p%i_line)%line
        d%base%column = p%line_list(p%i_line)%column_offset + p%i_col + 3
        d%at          = at
        p%i_col       = p%i_col + 2 + e
        call d_blank(d)
        if( d%i >= len(d%text) ) then
            call d_fault(p, d, d%i, "an expression is empty")
            return
        end if
        call d_expression(p, d, value)
        if( d%faulty_f ) return
        call d_blank(d)
        if( d%i < len(d%text) ) then
            call d_unexpected(p, d)
            return
        end if
        k = scalar(p, VALUE_INT, at)
        p%document%node(k)%i = value
    end function

    subroutine d_fault(p, d, i, message)
        ! RETURN: nothing; the expression's first fault recorded at index 'i'.
        type(Parser), intent(inout)  :: p
        type(Derived), intent(inout) :: d
        integer, intent(in)          :: i
        character(*), intent(in)     :: message
        if( .not. d%faulty_f ) call add_fault(p, FAULT_SYNTAX, place_of(.true., d%base, d%at, i), message)
        d%faulty_f = .true.
    end subroutine

    subroutine d_blank(d)
        ! RETURN: nothing; blanks skipped.
        type(Derived), intent(inout) :: d
        do while( d%i < len(d%text) )
            if( d%text(d%i + 1:d%i + 1) /= " " .and. d%text(d%i + 1:d%i + 1) /= TAB ) exit
            d%i = d%i + 1
        end do
    end subroutine

    subroutine d_unexpected(p, d)
        ! RETURN: nothing; the fault that the character here has no place.
        type(Parser), intent(inout)  :: p
        type(Derived), intent(inout) :: d
        if( d%i >= len(d%text) ) then
            call d_fault(p, d, d%i, "the expression ends too early")
        else if( d%text(d%i + 1:d%i + 1) == "/" ) then
            call d_fault(p, d, d%i, "'/' does not exist here: there is no division")
        else
            call d_fault(p, d, d%i, "'" // d%text(d%i + 1:d%i + 1) // "' has no place in an expression")
        end if
    end subroutine

    subroutine d_checked(p, d, at, overflow_f)
        ! RETURN: nothing; where 'overflow_f', the fault that the step at
        !         'at' left 64-bit signed.
        type(Parser), intent(inout)  :: p
        type(Derived), intent(inout) :: d
        integer, intent(in)          :: at
        logical, intent(in)          :: overflow_f
        if( overflow_f ) call d_fault(p, d, at, "the expression leaves the 64-bit signed integers " // RANGE_TEXT)
    end subroutine

    recursive subroutine d_expression(p, d, value)
        ! RETURN: nothing; 'value' a sum of terms (d%faulty_f where faulty).
        type(Parser), intent(inout)  :: p
        type(Derived), intent(inout) :: d
        integer(int64), intent(out)  :: value
        integer(int64)               :: right
        integer                      :: at
        character                    :: sign
        call d_term(p, d, value)
        do while( .not. d%faulty_f )
            call d_blank(d)
            if( d%i >= len(d%text) ) return
            sign = d%text(d%i + 1:d%i + 1)
            if( sign /= "+" .and. sign /= "-" ) return
            at  = d%i
            d%i = d%i + 1
            call d_term(p, d, right)
            if( d%faulty_f ) return
            if( sign == "+" ) then
                call d_checked(p, d, at, (right > 0 .and. value > huge(value) - right) &
                                         .or. (right < 0 .and. value < -huge(value) - 1 - right))
                if( .not. d%faulty_f ) value = value + right
            else
                call d_checked(p, d, at, (right < 0 .and. value > huge(value) + right) &
                                         .or. (right > 0 .and. value < -huge(value) - 1 + right))
                if( .not. d%faulty_f ) value = value - right
            end if
        end do
    end subroutine

    recursive subroutine d_term(p, d, value)
        ! RETURN: nothing; 'value' a product of factors (d%faulty_f where
        !         faulty).
        type(Parser), intent(inout)  :: p
        type(Derived), intent(inout) :: d
        integer(int64), intent(out)  :: value
        integer(int64)               :: right, lo
        integer                      :: at
        logical                      :: overflow_f
        lo = -huge(value) - 1
        call d_factor(p, d, value)
        do while( .not. d%faulty_f )
            call d_blank(d)
            if( d%i >= len(d%text) ) return
            if( d%text(d%i + 1:d%i + 1) /= "*" ) return
            at  = d%i
            d%i = d%i + 1
            call d_factor(p, d, right)
            if( d%faulty_f ) return
            overflow_f = .false.
            if( value > 0 ) then
                if( right > 0 ) then
                    overflow_f = value > huge(value) / right
                else
                    overflow_f = right < lo / value
                end if
            else if( value < 0 ) then
                if( right > 0 ) then
                    overflow_f = value < lo / right
                else if( right < 0 ) then
                    overflow_f = right < huge(value) / value
                end if
            end if
            call d_checked(p, d, at, overflow_f)
            if( .not. d%faulty_f ) value = value * right
        end do
    end subroutine

    recursive subroutine d_factor(p, d, value)
        ! RETURN: nothing; 'value' one factor (d%faulty_f where faulty).
        type(Parser), intent(inout)  :: p
        type(Derived), intent(inout) :: d
        integer(int64), intent(out)  :: value
        character(:), allocatable    :: name, raw
        character                    :: c
        integer                      :: at, next, node, kind, why, e
        real(real64)                 :: f_value
        value = 0
        call d_blank(d)
        if( d%i >= len(d%text) ) then
            call d_unexpected(p, d)
            return
        end if
        at = d%i
        c  = d%text(at + 1:at + 1)
        if( c == "+" .or. c == "-" ) then
            d%i = d%i + 1
            call d_factor(p, d, value)
            if( d%faulty_f .or. c == "+" ) return
            call d_checked(p, d, at, value == -huge(value) - 1)
            if( .not. d%faulty_f ) value = -value
        else if( c == "(" ) then
            d%i = d%i + 1
            call d_expression(p, d, value)
            if( d%faulty_f ) return
            call d_blank(d)
            if( d%i >= len(d%text) ) then
                call d_fault(p, d, d%i, "'(' is not closed: ')' missing")
            else if( d%text(d%i + 1:d%i + 1) /= ")" ) then
                call d_fault(p, d, d%i, "'(' is not closed: ')' missing")
            else
                d%i = d%i + 1
            end if
        else if( c == "{" ) then
            if( .not. name_at(p, d%text, at, .true., d%base, d%at, name, next) ) then
                d%i = next
                d%faulty_f = .true.
                return
            end if
            d%i  = next
            node = lookup(p, name)
            if( node == 0 ) then
                call d_fault(p, d, at, "'{" // name // "}': no key '" // name // "' stands above, in this file")
            else if( p%document%node(node)%kind /= SCALAR_NODE .or. p%document%node(node)%value_kind /= VALUE_INT ) then
                call d_fault(p, d, at, "'{" // name // "}' holds " // kind_text(p%document%node(node)) &
                                       // "; an expression computes with integers only")
            else
                value = p%document%node(node)%i
            end if
        else
            e = at
            do while( e < len(d%text) )
                if( verify(d%text(e + 1:e + 1), "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.") /= 0 ) exit
                e = e + 1
            end do
            if( e == at ) then
                call d_unexpected(p, d)
                return
            end if
            raw = d%text(at + 1:e)
            d%i = e
            kind = number(raw, value, f_value, why)
            select case( kind )
            case( NOT_A_TOKEN );  call d_fault(p, d, at, "'" // raw // "' is no integer")
            case( OUT_OF_RANGE ); call d_fault(p, d, at, range_message(raw, why))
            case( VALUE_FLOAT );  call d_fault(p, d, at, "'" // raw // "' is a float; an expression computes with integers only")
            end select
        end if
    end subroutine

    recursive integer function parse_list(p, at) result(k)
        ! RETURN: the position of the list of the items up to ']'.
        type(Parser), intent(inout) :: p
        type(Position), intent(in)  :: at
        integer                     :: item, line, column
        character                   :: c
        k = new_node(p, LIST_NODE, at)
        do
            call skip_blank(p)
            if( at_end(p) ) then
                call add_fault(p, FAULT_SYNTAX, here(p), "unterminated list: ']' missing")
                exit
            end if
            c = peek(p, 0)
            if( c == "]" ) then
                call skip(p, 1)
                exit
            else if( c == "," ) then
                call skip(p, 1)
            else if( c == "}" ) then
                ! A BRACE CLOSES THE OBJECT AROUND THE LIST: the ']' forgotten.
                call add_fault(p, FAULT_SYNTAX, here(p), "unterminated list: ']' missing before '}'")
                exit
            else
                line   = p%i_line
                column = p%i_col
                item   = parse_value(p, .true.)
                if( item > 0 ) then
                    p%document%node(k)%child = [p%document%node(k)%child, item]
                else if( p%i_line == line .and. p%i_col == column ) then
                    call skip(p, 1)           ! NOTHING CONSUMED: step over what was refused
                end if
            end if
        end do
    end function

    recursive integer function parse_value(p, in_list_f) result(k)
        ! RETURN: the position of the value here -- a scalar, a list or an
        !         object; 0, nothing usable stands here (fault recorded).
        !         'in_list_f': an empty value is a fault, not null.
        type(Parser), intent(inout) :: p
        logical, intent(in)         :: in_list_f
        type(Position)              :: at
        character(:), allocatable   :: value
        character                   :: c
        logical                     :: ok_f
        call skip_space(p)
        at = here(p)
        c  = peek(p, 0)
        k  = 0
        if( c == "{" ) then
            call skip(p, 1)
            k = parse_body(p, "}")
        else if( c == "[" ) then
            call skip(p, 1)
            k = parse_list(p, at)
        else if( c == '"' ) then
            if( peek(p, 1) == '"' .and. peek(p, 2) == '"' ) then
                ok_f = parse_triple_quoted(p, value)
            else
                ok_f = parse_quoted(p, value)
            end if
            if( .not. ok_f ) return
            k = scalar(p, VALUE_STR, at)
            p%document%node(k)%s = value
        else if( c == "$" .and. peek(p, 1) == '"' ) then
            k = parse_template(p, at)
        else if( c == "!" .and. peek(p, 1) == '"' ) then
            k = parse_derived(p, at)
        else if( c == "$" .and. peek(p, 1) == "{" ) then
            call add_fault(p, FAULT_REFUSED, at, "substitutions '${...}' do not exist here: a specification " &
                                                 // "refers to nothing outside its file")
            call skip_line(p)
        else
            k = parse_bare(p, at, in_list_f)
        end if
    end function

    recursive subroutine parse_entry(p, object)
        ! RETURN: nothing; one 'key = value' pair entered the object at
        !         position 'object', or a fault was recorded and the parse
        !         recovers at the next line.
        type(Parser), intent(inout) :: p
        integer, intent(in)         :: object
        type(Position)              :: key_position, at
        character(:), allocatable   :: key
        character                   :: c
        integer                     :: node
        key_position = here(p)
        if( .not. parse_key(p, key) ) then
            call skip_line(p)
            return
        end if
        if( key == "include" .and. len(key) == 7 ) then
            call add_fault(p, FAULT_REFUSED, key_position, "'include' does not exist here: a specification " &
                                                           // "refers to nothing outside its file")
            call skip_line(p)
            return
        end if
        call skip_space(p)
        c = peek(p, 0)
        if( c == "=" .or. c == ":" ) then
            call skip(p, 1)
            call skip_space(p)
        else if( c == "{" ) then
            continue                                     ! a brace binds without a sign
        else if( c == "+" .and. peek(p, 1) == "=" ) then
            at = here(p)
            call add_fault(p, FAULT_REFUSED, at, "'+=' does not exist here")
            call skip_line(p)
            return
        else
            at = here(p)
            call add_fault(p, FAULT_SYNTAX, at, "expected '=', ':' or '{' after key '" // key // "'")
            call skip_line(p)
            return
        end if
        ! The value parser recovers by itself; a second skip would eat a line.
        node = parse_value(p, .false.)
        if( node == 0 ) return
        if( p%document%get(object, key) /= 0 ) then
            call add_fault(p, FAULT_SYNTAX, key_position, "duplicate key '" // key &
                                                          // "'; the first stands, this one is refused")
            return
        end if
        p%document%node(node)%key          = key
        p%document%node(node)%key_position = key_position
        p%document%node(object)%child      = [p%document%node(object)%child, node]
    end subroutine

    recursive integer function parse_body(p, terminator) result(k)
        ! RETURN: the position of the object of the entries up to
        !         'terminator' -- '}', or NONE for the end of the text.
        type(Parser), intent(inout) :: p
        character, intent(in)       :: terminator
        character                   :: c
        k = new_node(p, OBJECT_NODE, here(p))
        p%scope = [p%scope, k]
        do
            call skip_blank(p)
            if( at_end(p) ) then
                if( terminator /= NONE ) &
                    call add_fault(p, FAULT_SYNTAX, here(p), "unterminated object: '" // terminator // "' missing")
                p%scope = p%scope(:size(p%scope) - 1)
                return
            end if
            c = peek(p, 0)
            if( terminator /= NONE .and. c == terminator ) then
                call skip(p, 1)
                p%scope = p%scope(:size(p%scope) - 1)
                return
            end if
            if( c == "}" ) then
                call add_fault(p, FAULT_SYNTAX, here(p), "unmatched '}'")
                call skip(p, 1)
            else
                call parse_entry(p, k)
            end if
        end do
    end function

    subroutine parse(line_list, file, document, fault_list, hung)
        ! RETURN: nothing; 'document' holds the tree -- 'document%root' the
        !         object of every entry of the outermost level, possibly none
        !         -- and 'fault_list' every fault found, none on a clean
        !         parse. 'file' names the file in the faults. 'hung' is
        !         .true. where the parse was stopped by its bound (see the
        !         head) -- never, for a parser without a fault of its own.
        type(SourceLine), intent(in)               :: line_list(:)
        character(*), intent(in)                   :: file
        type(HoconDocument), intent(out)           :: document
        type(ParseFault), allocatable, intent(out) :: fault_list(:)
        logical, intent(out), optional             :: hung
        type(Parser)                               :: p
        integer                                    :: i, n
        p%line_list = line_list
        p%line_n    = size(line_list)
        p%file      = file
        p%text      = ""
        if( p%line_n > 0 ) p%text = line_list(1)%text
        n = 0
        do i = 1, p%line_n
            n = n + len(line_list(i)%text) + 1
        end do
        p%step_max = 16 * n + 64
        allocate(p%document%node(16), p%fault(8), p%scope(0))
        p%document%root = parse_body(p, NONE)
        document   = p%document
        fault_list = p%fault(1:p%fault_n)
        if( present(hung) ) hung = p%hung_f
    end subroutine

end module hwut_hocon
