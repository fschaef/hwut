! SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
! _____________________________________________________________________________
!
! PURPOSE: PARSE HWUCON, THE SPECIFICATION LANGUAGE, INTO THE
!          ANNOTATED TREE -- the port of 'python/hwucon.py': every key,
!          every value and every block carries its file-relative position.
!
!     use hwucon
!     type(HwuconDocument)          :: document
!     type(ParseFault), allocatable :: fault(:)
!     call parse(text, "f.hocon", document, fault)    -- a text: the bytes of a file
!     call parse(unit, "f.hocon", document, fault)    -- or a unit, opened as a stream
!
! 'parse' READS A TEXT OR A UNIT (README H-67): UTF-8, with or without its
! mark, or UTF-16 behind its mark; a line ends by LF, CR LF or CR. NOTHING IS
! REFUSED BUT BY A FAULT: bytes that are no text are one fault (H-84); a
! reading that cannot be is one of the kind FAULT_READING, at no place. Then,
! and where the room for faults is full, the document is empty.
!     k = document%get(document%root, "a")           -- a node's position, 0: none
!     document%node(k)%i                             -- its value, an int
!
! VARIANTS AND SYMBOL TABLES (README of 'hwut/hwucon/', sections 5 and 16):
!
!     type(HwuconReading) :: reading                   -- variants, given
!     call table%add("test", "a.py")                  -- a symbol table is a document
!     reading%variants = [string("OS.WINDOWS")]
!     reading%given    = [table]
!     call parse(text, "f.hocon", document, fault, reading)
!     reading%triggered, reading%seen; givens(document, table)
!
! THE SUBSET, word for word Python's: nested objects, lists, numbers in every
! radix (with '_' as a visual helper, and roman '0rIV'), true and false,
! null, '#' and '//' comments, ':' before a value (or a brace directly after
! a key; '=' is refused), a dot in a bare key a path.
! A STRING VALUE IS WRITTEN IN DOUBLE QUOTES; a text of several lines in
! triple quotes, laid out as 'inspect.cleandoc' lays it out. 'include',
! '${...}' and '+=' are refused by name. The fault messages are Python's,
! character for character. Every integer is 64-bit signed; hexadecimal, binary
! and octal are 64-bit patterns (0xFFFF_FFFF_FFFF_FFFF is -1). '$"..."' fills
! in the strings of keys above, '!{ ... }' computes an integer from them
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
! next line.
! _____________________________________________________________________________
module hwucon
    use, intrinsic :: iso_fortran_env, only: int64, real64
    use hwut_text
    use, intrinsic :: ieee_arithmetic, only: ieee_is_nan, ieee_is_finite
    implicit none
    private

    public :: parse, cleandoc, Position, ParseFault, HwuconNode, HwuconDocument
    public :: FAULT_SYNTAX, FAULT_REFUSED, FAULT_READING, SCALAR_NODE, LIST_NODE, OBJECT_NODE
    public :: VALUE_NULL, VALUE_BOOL, VALUE_INT, VALUE_FLOAT, VALUE_STR
    public :: as_unsigned64, givens, HwuconReading

    ! ONE 'parse': of a text, or of a unit's number; the reading is optional.
    interface parse
        module procedure parse_text, parse_unit
    end interface

    ! FAULT_READING: what the text was to be read for cannot be; such a fault
    ! stands at no place (line 0): 'file: READING: message'.
    integer, parameter :: FAULT_SYNTAX = 1, FAULT_REFUSED = 2, FAULT_READING = 3
    integer, parameter :: SCALAR_NODE = 1, LIST_NODE = 2, OBJECT_NODE = 3
    integer, parameter :: VALUE_NULL = 0, VALUE_BOOL = 1, VALUE_INT = 2, VALUE_FLOAT = 3, VALUE_STR = 4
    integer, parameter :: NOT_A_TOKEN = -1, OUT_OF_RANGE = -2
    character(*), parameter :: RANGE_TEXT = "(-9223372036854775808 .. 9223372036854775807)"
    character(*), parameter :: OPERATOR_SET = "+-*/!%&|^~<>=", DELIMITER_SET = ",:;[]{}()" 
    character,    parameter :: NONE = achar(0)          ! beyond the last line
    ! A CHARACTER THAT LOOKS LIKE A BLANK, OR LIKE NOTHING, IS NONE OF THEM (README
    ! H-83, ruled 2026-12-22): it ends a token and is a fault where it stands. One
    ! fixed list, the same in every parser: the first and the last of each range.
    integer, parameter :: FOREIGN_RANGE(2, 14) = reshape([ &
        int(z'0001'), int(z'0008'), int(z'000B'), int(z'000C'), int(z'000E'), int(z'001F'), &
        int(z'007F'), int(z'00A0'), int(z'00AD'), int(z'00AD'), int(z'061C'), int(z'061C'), &
        int(z'1680'), int(z'1680'), int(z'2000'), int(z'200B'), int(z'200E'), int(z'200F'), &
        int(z'2028'), int(z'202F'), int(z'205F'), int(z'2060'), int(z'2066'), int(z'2069'), &
        int(z'3000'), int(z'3000'), int(z'FEFF'), int(z'FEFF') &
    ], [2, 14])
    character(*), parameter :: FOREIGN_TEXT = " cannot stand outside quotes and comments: a blank is a space or a tab"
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

    type :: HwuconNode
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
        integer                   :: private_keys = 0       ! an object: its 'given { }' block, no
                                                            ! entry of it (intend/61 o-7); 0, none
    contains
        procedure :: value_repr => node_value_repr
        procedure :: type_name  => node_type_name
    end type

    type :: HwuconDocument
        type(HwuconNode), allocatable :: node(:)
        integer                      :: node_n = 0
        integer                      :: root   = 0
        type(string), allocatable    :: variants(:)          ! those it declares: 'OS', 'OS.WINDOWS'
    contains
        procedure, private :: add_str, add_int, add_float, add_bool, add_null
        generic   :: add  => add_str, add_int, add_float, add_bool, add_null
        procedure :: get  => document_get
        procedure :: keys => document_keys
    end type

    type :: Derived                      ! the expression of '!{ ... }', read on its own stack
        character(:), allocatable :: text
        integer                   :: i = 0
        type(Position)            :: base, at
        logical                   :: faulty_f = .false.
        ! one per line it spans: where in 'text' the line's part begins, and
        ! the position of its first character
        integer, allocatable      :: piece_at(:), piece_line(:), piece_column(:)
    end type

    ! WHAT A TEXT IS READ FOR (README of 'hwut/hwucon/', sections 5 and 16) --
    ! the variants, without '@', at most one per namespace; the symbol tables
    ! handed in, the first looked at first -- and what that made of it: the
    ! variants read for whose section applied, and every variant the text holds a
    ! section for, both sorted.
    type :: HwuconReading
        type(string), allocatable        :: variants(:)
        type(HwuconDocument), allocatable :: given(:)
        type(string), allocatable        :: triggered(:), seen(:)
        integer                          :: fault_max = 0     ! the room for faults; 0: for all
    end type

    ! WHAT A NAME MAY BE LOOKED UP IN, and what is around it ('outer', 0:
    ! nothing): an object of the text; the entry of a section read for 'key',
    ! 'object' its general value (0: none stands above); a symbol table.
    integer, parameter :: SCOPE_OBJECT = 0, SCOPE_GENERAL = 1, SCOPE_HANDED = 2
    type :: Scope
        integer                   :: kind = SCOPE_OBJECT, outer = 0, object = 0
        character(:), allocatable :: key
    end type

    ! AN OBJECT'S PATH IS A NUMBER, made of its owner's and the member's name,
    ! which begins with what it is: 'k' a key, 'i' a list's index, 'g' the
    ! 'given' block, '@' a section. With it stands what is known of the member:
    ! what the objects state GENERALLY for it -- what a variant may adapt (H-73)
    ! --, and the entry of the deepest section applying that states a value of
    ! it: where it stands, the path of its body, its depth, the sections around.
    integer, parameter :: STATES_NOTHING = 0, STATES_VALUE = 1, STATES_OBJECT = 2
    type :: PathRecord
        integer                   :: owner = 0, next = 0
        character(:), allocatable :: name
        integer                   :: general = STATES_NOTHING
        logical                   :: pick_f = .false., applied_f = .false., refused_f = .false.
        integer                   :: pick_line = 0, pick_col = 0, pick_body = 0, pick_depth = 0, pick_around = 0
        integer                   :: pick_cell = 0       ! the cell the picked entry is; 0, it is none
        integer                   :: row_of = 0          ! the table that read the member as a row
    end type

    ! A FOLDED TABLE (README H-85). A CELL is an entry whose key stands in the
    ! table's head: 'key', written in quotes or not, and the path it is; 'none_f',
    ! the column's name is a fault. THE ROWS of a table: its cells, one per column,
    ! 'n' from 'first' + 1 on; 'fault_f', the head holds a fault: no row is held to
    ! its count; 'list_f', the rows stand in a list, without names.
    type :: CellRecord
        character(:), allocatable :: key
        logical                   :: quoted_f = .false., none_f = .false.
        type(string), allocatable :: path(:)
    end type
    type :: RowsRecord
        integer :: first = 0, n = 0
        logical :: fault_f = .false., list_f = .false.
    end type

    ! THE SECTIONS AROUND a place, innermost first: the variant, whether it
    ! applies, how deep it lies.
    type :: AroundRecord
        integer                   :: outer = 0, depth = 0
        character(:), allocatable :: word
        logical                   :: applies = .false.
    end type

    ! A SECTION BEING READ -- or an object inside one, which adapts the members of
    ! the general object of its name: the path of the object it adapts; where its
    ! entries go, and their path; its depth, in thousandths; whether its entries
    ! are picked.
    type :: SectionRecord
        integer :: owner_path = 0, body = 0, body_path = 0, depth = 0, around = 0
        logical :: record_f = .false.
    end type

    ! THE SECTIONS OF ONE LEVEL (README H-71): 'next' the one stated before it at
    ! its level (0: the first), where its body begins, the one it relates to.
    type :: LevelSection
        integer                   :: next = 0, line = 0, column = 0, body_path = 0
        character(:), allocatable :: word, base
    end type

    ! A KEY THAT A SECTION STATES, to be checked against what the object states.
    type :: StatedKey
        integer                   :: owner_path = 0
        character(:), allocatable :: key
        logical                   :: object_f = .false.
        type(Position)            :: at
    end type

    ! THE PARSE KEEPS ITS OWN STACK (python hwucon, ruled 2026-12-20: "a
    ! 'stack' instead of recursion ... so that I would not rely on the call stack
    ! size"): one frame per object, list, entry or section being read, on the heap.
    ! What a frame needs read first it pushes, and ends its step; when that frame
    ! has ended, 'done' is the node it read (0: none), and the frame below goes on
    ! in its phase.
    integer, parameter :: FRAME_BODY = 1, FRAME_LIST = 2, FRAME_JOINED = 3, FRAME_ENTRY = 4, FRAME_SECTION = 5
    integer, parameter :: FRAME_ROW = 6          ! the cells of one row of a table
    integer, parameter :: FRAME_ROWS = 7         ! the rows of a table, in a list
    integer, parameter :: AT_BEGIN = 0, AT_READ = 1, AT_DONE = 2
    integer, parameter :: AT_VALUE = 3, AT_GIVEN_VALUE = 4, AT_SECTION_OBJECT = 5, AT_DISCARDED = 6, AT_PICKED = 7
    integer, parameter :: AT_BASE = 8, AT_BODY = 9
    type :: Frame
        integer                   :: kind = FRAME_BODY, phase = AT_BEGIN
        integer                   :: node = 0            ! an entry's: the object the member is entered in
        integer                   :: scope = 0, path = 0
        integer                   :: owner = 0           ! whose sections stand here; 0, an object in a section
        integer                   :: owner_path = 0
        integer                   :: section = 0         ! the one read, or read in; 0, none
        integer                   :: level = 0
        integer                   :: line = 0, column = 0, entry_n = 0
        character                 :: terminator = achar(0)
        logical                   :: faulty_f = .false., general_f = .false.
        type(Position)            :: key_position
        character(:), allocatable :: key
        type(string), allocatable :: name(:)
        integer                   :: name_n = 0, member = 0, standing = 0, into = 0
        integer                   :: after_line = 0, after_col = 0, around = 0     ! what a silent reading puts back
        integer                   :: base = 0, base_k = 0
        ! a folded table. ENTRY: 'cell', it is that cell and begins with its value;
        ! 'rows', it is a row of that table. BODY: 'rows', its entries are rows.
        ! ROW, ROWS: 'rows', the table read; ROW: 'cell', the one being read,
        ! 'cell_n' those read, 'fault_f' the count is not held against the row,
        ! 'said_n' the faults said before the cell, 'silent_f' it is read into
        ! nothing: 'fault_keep' and 'said_keep' are what stood before it.
        integer                   :: cell = 0, rows = 0, cell_n = 0, said_n = 0, fault_keep = 0, said_keep = 0
        logical                   :: fault_f = .false., silent_f = .false.
    end type

    ! THE CURSOR, WHAT THE PARSE BUILT, and what a reading knows about variants
    ! (README of 'hwut/hwucon/', section 16).
    type :: Parser
        type(SourceLine), allocatable :: line_list(:)
        integer                       :: line_n = 0, i_line = 1, i_col = 0     ! i_col: 0-based
        character(:), allocatable     :: text, file
        type(HwuconDocument)          :: document
        type(ParseFault), allocatable :: fault(:)
        integer                       :: fault_n = 0
        integer                       :: said_n = 0        ! the faults said, those said without a word too
        type(CellRecord), allocatable :: cell(:)
        type(RowsRecord), allocatable :: rows(:)
        integer                       :: cell_n = 0, rows_n = 0
        type(Frame), allocatable      :: stack(:)
        integer                       :: stack_n = 0, done = 0
        type(Scope), allocatable      :: scope(:)
        integer                       :: scope_n = 0
        integer                       :: scope_at = 0     ! where a value looks its names up
        type(PathRecord), allocatable :: path(:)
        integer                       :: path_n = 0
        integer                       :: bucket(0:4095) = 0
        type(AroundRecord), allocatable  :: around(:)
        integer                       :: around_n = 0, around_at = 0
        type(SectionRecord), allocatable :: section(:)
        integer                       :: section_n = 0
        type(LevelSection), allocatable  :: level_section(:)
        integer                       :: level_section_n = 0
        integer, allocatable          :: level(:)         ! its section stated last
        integer                       :: level_n = 0
        type(StatedKey), allocatable  :: stated(:)
        integer                       :: stated_n = 0
        type(string), allocatable     :: name(:)          ! the variants the text is read for
        type(string), allocatable     :: declared(:)      ! by the tables handed in, then by the text
        type(string), allocatable     :: own(:)           ! by the text
        type(string), allocatable     :: seen(:), triggered(:)
        logical                       :: declared_f = .false.
        logical                       :: apply_f = .false. ! the second reading: the picks stand
        integer                       :: discard = 0      ! > 0: a statement read into nothing
        integer                       :: foreign_line = 0 ! the line whose foreign character the entry read has named (H-83)
        integer                       :: mute = 0         ! > 0: a section's text read a second time
        logical                       :: self_f = .false. ! an entry is read in the place of a general key ...
        character(:), allocatable     :: self_key
        integer                       :: self_node = 0    ! ... whose value this is; 0, none
    end type

    integer, parameter :: STEP_READ = 0, STEP_OBJECT = 1, STEP_LIST = 2, STEP_JOINED = 3
    integer, parameter :: D_SUM = 1, D_PRODUCT = 2, D_SIGN = 3, D_BRACKET = 4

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
        ! RETURN: 'file:line:column: KIND: message'; 'file: READING: message'
        !         for a reading that cannot be -- it stands at no place.
        class(ParseFault), intent(in) :: self
        character(:), allocatable     :: text
        if( self%kind == FAULT_READING ) then
            text = self%file // ": READING: " // self%message
            return
        end if
        text = self%file // ":" // self%position%str() // ": " &
               // trim(merge("SYNTAX ", "REFUSED", self%kind == FAULT_SYNTAX)) // ": " // self%message
    end function

    function node_value_repr(self) result(text)
        ! RETURN: the scalar's value as Python's '%r' prints it.
        class(HwuconNode), intent(in) :: self
        character(:), allocatable    :: text
        select case( self%value_kind )
        case( VALUE_BOOL );  text = trim(merge("True ", "False", self%b))
        case( VALUE_INT );   text = str(self%i)
        case( VALUE_FLOAT ); text = float_repr(self%f)
        case( VALUE_STR );   text = str_repr(self%s)
        case default;        text = "None"
        end select
    end function

    ! TEXT AS PYTHON PRINTS IT, what 'node_value_repr' needs of it: the parser
    ! takes hwut's 'hwut_text' (the string type) and nothing else of it.

    function float_repr(x) result(text)
        ! RETURN: 'x' as Python's 'repr(float)' writes it -- the shortest
        !         decimal that reads back to the same double, fixed notation
        !         where the decimal point falls in (-4, 16], exponential
        !         else; 'nan', 'inf', '-inf', '0.0', '-0.0' as Python.
        real(real64), intent(in)  :: x
        character(:), allocatable :: text
        character(48)             :: buffer, fmt
        character(:), allocatable :: digits, sign
        real(real64)              :: back
        integer                   :: precision, exponent, point, k, n

        if( ieee_is_nan(x) ) then
            text = "nan"; return
        else if( .not. ieee_is_finite(x) ) then
            text = merge("-inf", " inf", x < 0); text = trim(adjustl(text)); return
        else if( x == 0.0_real64 ) then
            text = merge("-0.0", " 0.0", sign_bit_f(x)); text = trim(adjustl(text)); return
        end if

        do precision = 0, 16
            write(fmt, '(a, i0, a)') "(es40.", precision, "e4)"
            write(buffer, fmt) x
            read(buffer, *) back
            if( back == x ) exit
        end do
        ! buffer: [-]d.[ddd]E[+-]xxxx
        buffer = adjustl(buffer)
        sign   = merge("-", " ", buffer(1:1) == "-")
        sign   = trim(sign)
        k      = len(sign) + 1
        digits = ""
        do while( buffer(k:k) /= "E" )
            if( buffer(k:k) /= "." ) digits = digits // buffer(k:k)
            k = k + 1
        end do
        read(buffer(k + 1:), *) exponent
        n = len(digits)
        do while( n > 1 .and. digits(n:n) == "0" )
            n = n - 1
        end do
        digits = digits(1:n)
        point  = exponent + 1                   ! value = 0.<digits> * 10^point

        if( point > -4 .and. point <= 16 ) then
            if( point <= 0 ) then
                text = sign // "0." // repeat("0", -point) // digits
            else if( point >= n ) then
                text = sign // digits // repeat("0", point - n) // ".0"
            else
                text = sign // digits(1:point) // "." // digits(point + 1:)
            end if
        else
            exponent = point - 1
            text = sign // digits(1:1)
            if( n > 1 ) text = text // "." // digits(2:)
            text = text // "e" // merge("-", "+", exponent < 0)
            if( abs(exponent) < 10 ) text = text // "0"
            text = text // str(abs(exponent))
        end if
    end function

    pure logical function sign_bit_f(x)
        ! RETURN: .true. where the sign bit of 'x' is set -- '-0.0' among
        !         them, which '<' cannot tell from '0.0'; .false. else.
        real(real64), intent(in) :: x
        sign_bit_f = sign(1.0_real64, x) < 0
    end function

    function str_repr(s) result(text)
        ! RETURN: 's' in the quotes Python's repr chooses -- single, or
        !         double where it holds a single quote and no double one --
        !         the backslash, that quote and what does not print escaped;
        !         UTF-8 as it stands.
        character(*), intent(in)  :: s
        character(:), allocatable :: text
        character                 :: quote
        character(4)              :: hex
        integer                   :: i, c

        quote = "'"
        if( index(s, "'") > 0 .and. index(s, '"') == 0 ) quote = '"'
        text = ""
        text = text // quote
        do i = 1, len(s)
            c = iachar(s(i:i))
            if( s(i:i) == "\" ) then
                text = text // "\\"
            else if( s(i:i) == quote ) then
                text = text // "\" // quote
            else if( c == 10 ) then
                text = text // "\n"
            else if( c == 9 ) then
                text = text // "\t"
            else if( c == 13 ) then
                text = text // "\r"
            else if( c < 32 .or. c == 127 ) then
                write(hex, '(a, z2.2)') "\x", c
                text = text // to_lower(hex)
            else
                text = text // s(i:i)
            end if
        end do
        text = text // quote
    end function

    pure function to_lower(text) result(lowered)
        ! RETURN: 'text' with every ASCII capital letter made small.
        character(*), intent(in)   :: text
        character(len(text))       :: lowered
        integer                    :: i
        lowered = text
        do i = 1, len(text)
            if( text(i:i) >= "A" .and. text(i:i) <= "Z" ) lowered(i:i) = achar(iachar(text(i:i)) + 32)
        end do
    end function

    function node_type_name(self) result(text)
        ! RETURN: the name Python's 'type(value).__name__' gives the scalar's
        !         value: 'str', 'int', 'float', 'bool', 'NoneType'.
        class(HwuconNode), intent(in) :: self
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
        class(HwuconDocument), intent(in) :: self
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
        class(HwuconDocument), intent(in) :: self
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
        type(HwuconNode), allocatable :: grown(:)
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
        p%said_n = p%said_n + 1
        if( p%mute > 0 ) return                    ! read a second time, without a word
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

    subroutine skip_unquoted(p)
        ! RETURN: nothing; the rest of a bare value that is no value is
        !         stepped over -- to the ',', the closer, the comment or the
        !         line's end that ends what HOCON would read as ONE unquoted
        !         string: 'a: xx 1' and the item '[1 zz]' say one fault, not
        !         two (2026-12-20).
        type(Parser), intent(inout) :: p
        integer   :: k, n, depth
        character :: c
        n = len(p%text); k = p%i_col; depth = 0
        do while( k < n )
            c = p%text(k + 1:k + 1)
            if( c == '"' ) then
                k = k + 1
                do while( k < n )
                    if( p%text(k + 1:k + 1) == '"' ) exit
                    if( p%text(k + 1:k + 1) == achar(92) ) then
                        k = k + 2
                    else
                        k = k + 1
                    end if
                end do
                k = k + 1
                cycle
            end if
            if( c == "#" ) exit
            if( c == "/" .and. k + 1 < n ) then
                if( p%text(k + 2:k + 2) == "/" ) exit
            end if
            if( c == "{" .or. c == "[" ) then
                depth = depth + 1
            else if( c == "}" .or. c == "]" ) then
                if( depth == 0 ) exit
                depth = depth - 1
            else if( c == "," .and. depth == 0 ) then
                exit
            end if
            k = k + 1
        end do
        p%i_col = min(k, n)
    end subroutine

    subroutine skip_entry(p, closer_set)
        ! RETURN: nothing; what is left of a faulty entry or value is stepped
        !         over: to the beginning of the next line -- or, where it
        !         stands on this line, to the closer of 'closer_set' that
        !         closes what was open before the fault, outside a string. A
        !         fault in 'a { c++: 1 }' so leaves the brace to its object
        !         (reported 2026-12-20). An entry stops at '}' alone, which a
        !         body always takes; a value at ']' too, which its list takes.
        type(Parser), intent(inout) :: p
        character(*), intent(in)    :: closer_set
        integer   :: k, n, depth
        character :: c
        n = len(p%text); k = p%i_col; depth = 0
        do while( k < n )
            c = p%text(k + 1:k + 1)
            if( c == '"' ) then
                k = k + 1
                do while( k < n )
                    if( p%text(k + 1:k + 1) == '"' ) exit
                    if( p%text(k + 1:k + 1) == achar(92) ) then
                        k = k + 2
                    else
                        k = k + 1
                    end if
                end do
                k = k + 1
                cycle
            end if
            if( c == "#" ) exit
            if( c == "/" .and. k + 1 < n ) then
                if( p%text(k + 2:k + 2) == "/" ) exit
            end if
            if( c == "{" .or. c == "[" ) then
                depth = depth + 1
            else if( c == "}" .or. c == "]" ) then
                if( depth == 0 .and. index(closer_set, c) > 0 ) then
                    p%i_col = k
                    return
                end if
                depth = depth - 1
            end if
            k = k + 1
        end do
        call skip_line(p)
    end subroutine

    function here(p) result(at)
        ! RETURN: the file-relative position of the character at the cursor
        !         -- after the last line's end where every line is read.
        type(Parser), intent(in) :: p
        type(Position)           :: at
        if( at_end(p) ) then
            if( p%line_n == 0 ) return
            at%line   = p%line_list(p%line_n)%line
            at%column = p%line_list(p%line_n)%column_offset + code_point_n(p%line_list(p%line_n)%text) + 1
            return
        end if
        at = place(p, p%i_col)
    end function

    function place(p, i) result(at)
        ! RETURN: the file-relative position of the 0-based byte 'i' of the
        !         cursor's line. A COLUMN COUNTS CODE POINTS (README H-7, ruled
        !         2026-12-22): it counted bytes, and what stood behind a letter
        !         with an umlaut was placed one column too far.
        type(Parser), intent(in) :: p
        integer, intent(in)      :: i
        type(Position)           :: at
        at%line   = p%line_list(p%i_line)%line
        at%column = p%line_list(p%i_line)%column_offset + code_point_n(p%text(:min(i, len(p%text)))) + 1
    end function

    pure integer function code_point_n(text) result(n)
        ! RETURN: the number of code points that begin in 'text', UTF-8.
        character(*), intent(in) :: text
        integer                  :: k
        n = 0
        do k = 1, len(text)
            if( iand(iachar(text(k:k)), int(z'C0')) /= int(z'80') ) n = n + 1
        end do
    end function

    pure function character_at(text, i) result(c)
        ! RETURN: the whole character, UTF-8, that begins at the 0-based 'i' of
        !         'text'; '' at its end.
        character(*), intent(in)  :: text
        integer, intent(in)       :: i
        character(:), allocatable :: c
        integer                   :: k
        c = ""
        if( i >= len(text) ) return
        k = i + 1
        do while( k < len(text) )
            if( code_point_n(text(k + 1:k + 1)) > 0 ) exit
            k = k + 1
        end do
        c = text(i + 1:k)
    end function

    pure integer function foreign_code(text, i) result(code)
        ! RETURN: the code point of the foreign character at the 0-based 'i' of
        !         'text'; 0, none stands there.
        character(*), intent(in) :: text
        integer, intent(in)      :: i
        integer                  :: k, n, byte
        code = 0
        if( i < 0 .or. i >= len(text) ) return
        byte = iand(iachar(text(i + 1:i + 1)), 255)
        if( byte < 128 ) then
            n = 1; code = byte
        else if( byte >= int(z'C0') .and. byte < int(z'E0') ) then
            n = 2; code = iand(byte, int(z'1F'))
        else if( byte >= int(z'E0') .and. byte < int(z'F0') ) then
            n = 3; code = iand(byte, int(z'0F'))
        else
            return
        end if
        if( i + n > len(text) ) then
            code = 0; return
        end if
        do k = 2, n
            byte = iand(iachar(text(i + k:i + k)), 255)
            if( iand(byte, int(z'C0')) /= int(z'80') ) then
                code = 0; return
            end if
            code = 64 * code + iand(byte, 63)
        end do
        do k = 1, size(FOREIGN_RANGE, 2)
            if( code >= FOREIGN_RANGE(1, k) .and. code <= FOREIGN_RANGE(2, k) ) return
        end do
        code = 0
    end function

    pure integer function foreign_n(code) result(n)
        ! RETURN: the bytes of the foreign character 'code' in UTF-8.
        integer, intent(in) :: code
        n = merge(1, merge(2, 3, code < 2048), code < 128)
    end function

    pure integer function foreign_index(text, i, end) result(k)
        ! RETURN: the 0-based index of the first foreign character in [i, end) of
        !         'text' that stands in no double quotes; 'end', none.
        character(*), intent(in) :: text
        integer, intent(in)      :: i, end
        k = i
        do while( k < end )
            if( foreign_code(text(:end), k) /= 0 ) return
            if( text(k + 1:k + 1) == '"' ) then
                k = k + 1
                do while( k < end )
                    if( text(k + 1:k + 1) == '"' ) exit
                    k = k + merge(2, 1, text(k + 1:k + 1) == "\")
                end do
            end if
            k = k + 1
        end do
        k = end
    end function

    pure integer function gap_end(text, i) result(k)
        ! RETURN: the 0-based index of the first character at or after 'i' that is
        !         neither a blank nor foreign.
        character(*), intent(in) :: text
        integer, intent(in)      :: i
        integer                  :: code
        k = i
        do
            k    = blank_end(text, k)
            code = foreign_code(text, k)
            if( code == 0 ) return
            k = k + foreign_n(code)
        end do
    end function

    function foreign_message(code) result(text)
        ! RETURN: the fault's message for the foreign character 'code'.
        integer, intent(in)       :: code
        character(:), allocatable :: text
        character(8)              :: number
        write( number, "(z4.4)" ) code
        text = "U+" // trim(number) // FOREIGN_TEXT
    end function

    subroutine say_foreign(p, i)
        ! RETURN: nothing; the foreign character at the 0-based 'i' of the line is a
        !         fault at its own place -- where the entry being read has named
        !         none on this line yet (README H-83).
        type(Parser), intent(inout) :: p
        integer, intent(in)         :: i
        if( p%foreign_line == p%i_line .or. p%mute > 0 ) return
        p%foreign_line = p%i_line
        call add_fault(p, FAULT_SYNTAX, place(p, i), foreign_message(foreign_code(p%text, i)))
    end subroutine

    logical function step_foreign(p) result(ok_f)
        ! RETURN: .true., a foreign character stood at the cursor, blanks before it
        !         passed over: it is named, and the cursor stands behind it, further
        !         ones and the blanks among them; .false., none did, the cursor
        !         stays.
        type(Parser), intent(inout) :: p
        integer                     :: k
        ok_f = .false.
        if( at_end(p) ) return
        k = blank_end(p%text, p%i_col)
        if( foreign_code(p%text, k) == 0 ) return
        call say_foreign(p, k)
        p%i_col = gap_end(p%text, k)
        ok_f = .true.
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
        ! RETURN: the length of the run '[^ \t{}\[\]=,:"#]*' beginning at the
        !         0-based 'i' of 'text' -- 0 where 'i' is at or past its end. A
        !         BLANK IS ' ' OR TAB, as the grammar says (2026-12-20).
        character(*), intent(in) :: text
        integer, intent(in)      :: i
        integer                  :: k
        k = i + 1
        do while( k <= len(text) )
            if( text(k:k) == " " .or. text(k:k) == achar(9) .or. index('{}[]=,:"#', text(k:k)) > 0 ) exit
            if( foreign_code(text, k - 1) /= 0 ) exit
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
        type(Parser), intent(inout) :: p
        integer                     :: i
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

    logical function parse_quoted(p, value, reference_f) result(ok_f)
        ! RETURN: .true., 'value' is the string's content, escapes resolved
        !         -- with 'reference_f' (a template) what stands between '{'
        !         and its '}' AS WRITTEN: there a double quote opens a key and
        !         ends no string (intend/61, ruled 2026-12-19); .false., the
        !         string is unterminated at its line's end (fault recorded).
        type(Parser), intent(inout)            :: p
        character(:), allocatable, intent(out) :: value
        logical, intent(in), optional          :: reference_f
        type(Position)                         :: begin, at
        integer                                :: i, e
        character                              :: c, escaped
        logical                                :: faulty_f, ref_f
        ref_f = .false.
        if( present(reference_f) ) ref_f = reference_f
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
            if( ref_f .and. c == "{" ) then
                if( p%text(i + 1:min(i + 2, len(p%text))) == "{{" ) then
                    value = value // "{{"
                    i     = i + 2
                    cycle
                end if
                e = reference_end(p%text, i)
                if( e < 0 ) then
                    ! NOTHING BEHIND IT CAN BE TOLD from the string any more:
                    ! said once, and the line is left.
                    at = place(p, i)
                    call add_fault(p, FAULT_SYNTAX, at, "'{' opens no name: '}' missing; a brace is written '{{'")
                    p%i_col = len(p%text)
                    ok_f    = .false.
                    return
                end if
                value = value // p%text(i + 1:e + 1)
                i     = e + 1
                cycle
            end if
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
                        at = place(p, i)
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

    pure logical function key_stop_f(c)
        ! RETURN: .true., 'c' ends a bare key -- A BARE KEY FOLLOWS HOCON'S
        !         UNQUOTED TEXT (intend/61 o-10, ruled 2026-12-19); a blank
        !         INSIDE it is part of the key.
        character, intent(in) :: c
        key_stop_f = index('$"{}[]:=,+#`^?!@*&\', c) > 0
    end function

    pure integer function bare_key_length(text, i) result(n)
        ! RETURN: the length of the bare key beginning at the 0-based 'i' of
        !         'text': up to the first stop character, a foreign one, a
        !         '//' or the end, blanks at its end dropped; 0 where none begins there.
        character(*), intent(in) :: text
        integer, intent(in)      :: i
        integer                  :: k
        k = i
        do while( k < len(text) )
            if( key_stop_f(text(k + 1:k + 1)) ) exit
            if( foreign_code(text, k) /= 0 ) exit
            if( k + 1 < len(text) ) then
                if( text(k + 1:k + 2) == "//" ) exit
            end if
            k = k + 1
        end do
        do while( k > i )
            if( text(k:k) /= " " .and. text(k:k) /= TAB ) exit
            k = k - 1
        end do
        n = max(0, k - i)
    end function

    logical function parse_key(p, key) result(ok_f)
        ! RETURN: .true., 'key' is the key standing here -- in quotes, or
        !         HOCON's unquoted text; .false., none stands here (fault
        !         recorded).
        type(Parser), intent(inout)            :: p
        character(:), allocatable, intent(out) :: key
        type(Position)                         :: at
        integer                                :: n
        at = here(p)
        if( peek(p, 0) == '"' ) then
            if( peek(p, 1) == '"' .and. peek(p, 2) == '"' ) then
                call add_fault(p, FAULT_SYNTAX, at, "a text of several lines is no key: a key stands in one pair " &
                                                    // "of double quotes")
                key  = ""
                ok_f = .false.
                return
            end if
            ok_f = parse_quoted(p, key)
            if( ok_f .and. len(key) == 0 ) then
                call add_fault(p, FAULT_SYNTAX, at, "a key is not empty")
                ok_f = .false.
            end if
            return
        end if
        n = bare_key_length(p%text, p%i_col)
        if( n == 0 ) then
            call add_fault(p, FAULT_SYNTAX, at, "expected a key, found " // what_it_is(shown(peek(p, 0))))
            ok_f = .false.
            return
        end if
        key  = p%text(p%i_col + 1:p%i_col + n)
        if( all_in(key, OPERATOR_SET) .or. key == "$" ) then
            call add_fault(p, FAULT_SYNTAX, at, "expected a key, found " // what_it_is(key))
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
        integer                     :: from, n, kind, cut, why, begin, last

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
            call skip_entry(p, "}]")
            return
        end if
        cut = index(raw, "//")
        if( cut > 0 ) raw = raw(:cut - 1)
        begin = p%i_col
        call skip(p, len(raw))

        if( len(raw) == 0 ) then
            ! NO VALUE STANDS HERE, in a list or behind a key: an empty value
            ! is no 'null' (python hwucon, 2026-12-20).
            call add_fault(p, FAULT_SYNTAX, at, "expected a value, found " // what_it_is(peek(p, 0)))
            call skip_unquoted(p)
            return
        end if
        select case( raw )
        case( "null" )
            k = scalar(p, VALUE_NULL, at)
        case( "true", "false" )
            k = scalar(p, VALUE_BOOL, at)
            p%document%node(k)%b = raw == "true"
        ! WORDS THAT ARE NO VALUE ANY MORE (intend/61 o-10, ruled 2026-12-19):
        ! 'yes' and 'no' -- the Norway problem -- and the other spellings of
        ! nothing, each refused with its remedy.
        case( "yes" )
            call add_fault(p, FAULT_SYNTAX, at, "'yes' is no value here: write true")
            call skip_unquoted(p)
        case( "no" )
            call add_fault(p, FAULT_SYNTAX, at, "'no' is no value here: write false")
            call skip_unquoted(p)
        case( "nil", "none", "nihil" )
            call add_fault(p, FAULT_SYNTAX, at, "'" // raw // "' is no value here: write null")
            call skip_unquoted(p)
        case default
            kind = number(raw, i_value, f_value, why)
            if( kind == NOT_A_TOKEN ) then
                ! WHAT HOCON READS AS ONE UNQUOTED STRING is one fault, named whole.
                call skip_unquoted(p)
                last = foreign_index(p%text, begin, p%i_col)
                if( last < p%i_col ) then
                    call say_foreign(p, last)
                    return
                end if
                do while( last > begin )
                    if( p%text(last:last) /= " " .and. p%text(last:last) /= achar(9) ) exit
                    last = last - 1
                end do
                call add_fault(p, FAULT_SYNTAX, at, 'a string is written in double quotes: "' &
                                                    // p%text(begin + 1:last) // '"')
                return
            end if
            if( kind == OUT_OF_RANGE ) then
                call add_fault(p, FAULT_SYNTAX, at, range_message(raw, why))
                call skip_unquoted(p)
                return
            end if
            k = scalar(p, kind, at)
            p%document%node(k)%i = i_value
            p%document%node(k)%f = f_value
        end select
    end function

    ! ============================================ '$"..."' and '!{ ... }' (intend/61)
    integer function member_of(p, object, name) result(k)
        ! RETURN: the position of the member 'name' of the object 'object':
        !         an entry first, then a key of its 'given { }'; 0, neither.
        type(Parser), intent(in) :: p
        integer, intent(in)      :: object
        character(*), intent(in) :: name
        k = p%document%get(object, name)
        if( k /= 0 .or. p%document%node(object)%private_keys == 0 ) return
        k = p%document%get(p%document%node(object)%private_keys, name)
    end function

    integer function lookup(p, path) result(k)
        ! RETURN: the position of the node of the key the names 'path' stand
        !         for, stated ABOVE this place, looked up from the innermost
        !         scope outwards -- THE FIRST NAME decides where the path
        !         begins; 0, none stands above.
        type(Parser), intent(in) :: p
        type(string), intent(in) :: path(:)
        integer                  :: s, m
        k = 0
        s = p%scope_at
        do while( s /= 0 )
            if( p%scope(s)%kind == SCOPE_GENERAL ) then
                ! In a section's entry '{key}' of its own key: the GENERAL value.
                if( size(path) == 1 ) then
                    if( same_text(path(1)%s, p%scope(s)%key) ) then
                        k = p%scope(s)%object
                        return
                    end if
                end if
            else
                k = member_of(p, p%scope(s)%object, path(1)%s)
                if( k /= 0 ) exit
            end if
            s = p%scope(s)%outer
        end do
        if( k == 0 ) return
        do m = 2, size(path)
            if( p%document%node(k)%kind /= OBJECT_NODE ) then
                k = 0
                return
            end if
            k = member_of(p, k, path(m)%s)
            if( k == 0 ) return
        end do
    end function

    function no_key(p, name, path) result(message)
        ! RETURN: the fault for the name as written that no key answers -- naming
        !         the symbol tables handed in where the parse has any.
        type(Parser), intent(in)  :: p
        character(*), intent(in)  :: name
        type(string), intent(in)  :: path(:)
        character(:), allocatable :: message
        integer                   :: s
        message = "'{" // name // "}': no key '" // join(path, ".") // "' stands above, in this file"
        s = p%scope_at
        do while( s /= 0 )
            if( p%scope(s)%kind == SCOPE_HANDED ) then
                message = message // ", nor in the symbol tables handed in"
                return
            end if
            s = p%scope(s)%outer
        end do
    end function

    pure logical function same_text(a, b)
        ! RETURN: .true., the texts are the same, blanks at their ends too.
        character(*), intent(in) :: a, b
        same_text = len(a) == len(b)
        if( same_text ) same_text = a == b
    end function

    function kind_text(node) result(text)
        ! RETURN: what a node holds, as a fault names it.
        type(HwuconNode), intent(in) :: node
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

    function place_of(raw_f, base, at, text, i) result(where)
        ! RETURN: the position of index 'i' (0-based) of 'text', a template's or an
        !         expression's: 'base' plus the code points before 'i' where
        !         'raw_f', 'at' else.
        logical, intent(in)        :: raw_f
        character(*), intent(in)   :: text
        type(Position), intent(in) :: base, at
        integer, intent(in)        :: i
        type(Position)             :: where
        where = at
        if( raw_f ) then
            where%line   = base%line
            where%column = base%column + code_point_n(text(:min(i, len(text))))
        end if
    end function

    pure integer function reference_end(text, i) result(e)
        ! RETURN: the 0-based index of the '}' that closes the '{' at the
        !         0-based 'i' of 'text' -- inside the braces a double quote
        !         opens a KEY in quotes, which runs to its own closing quote;
        !         -1, it never closes.
        character(*), intent(in) :: text
        integer, intent(in)      :: i
        integer                  :: k, n
        n = len(text)
        e = -1
        k = i + 1
        if( k < n ) then
            if( text(k + 1:k + 1) == '"' ) then
                k = k + 1
                do
                    if( k >= n ) return
                    if( text(k + 1:k + 1) == '"' ) then
                        k = k + 1
                        exit
                    else if( text(k + 1:k + 1) == "\" ) then
                        k = k + 2
                    else
                        k = k + 1
                    end if
                end do
            end if
        end if
        do while( k < n )
            if( text(k + 1:k + 1) == "}" ) then
                e = k
                return
            end if
            if( text(k + 1:k + 1) == '"' ) return
            k = k + 1
        end do
    end function

    logical function unescaped(text, out) result(ok_f)
        ! RETURN: .true., 'out' is 'text' with a string's escapes resolved;
        !         .false., it holds a backslash that is no escape, or a
        !         double quote.
        character(*), intent(in)               :: text
        character(:), allocatable, intent(out) :: out
        integer                                :: k
        ok_f = .false.
        out  = ""
        k    = 1
        do while( k <= len(text) )
            if( text(k:k) == '"' ) return
            if( text(k:k) /= "\" ) then
                out = out // text(k:k)
                k   = k + 1
                cycle
            end if
            if( k == len(text) ) return
            select case( text(k + 1:k + 1) )
            case( "n" );      out = out // NL
            case( "t" );      out = out // TAB
            case( '"', "\" ); out = out // text(k + 1:k + 1)
            case default;     return
            end select
            k = k + 2
        end do
        ok_f = .true.
    end function

    logical function name_path(shown, path) result(ok_f)
        ! RETURN: .true., 'path' holds the keys the name 'shown' states;
        !         .false., it names no key. A NAME IS A KEY, WRITTEN AS A KEY
        !         IS WRITTEN (intend/61, ruled 2026-12-19): bare -- a blank
        !         inside belongs to it, a dot parts a path -- or in double
        !         quotes, with a string's escapes.
        character(*), intent(in)               :: shown
        type(string), allocatable, intent(out) :: path(:)
        character(:), allocatable              :: key
        integer                                :: m
        ok_f = .false.
        allocate(path(0))
        if( len(shown) >= 2 ) then
            if( shown(1:1) == '"' .and. shown(len(shown):len(shown)) == '"' ) then
                if( .not. unescaped(shown(2:len(shown) - 1), key) ) return
                if( len(key) == 0 ) return
                call push(path, key)
                ok_f = .true.
                return
            end if
        end if
        if( len(shown) == 0 ) return
        if( shown(1:1) == " " .or. shown(1:1) == TAB ) return
        if( bare_key_length(shown, 0) /= len(shown) .or. all_in(shown, OPERATOR_SET) ) return
        path = split_dots(shown)
        do m = 1, size(path)
            if( len(path(m)%s) == 0 ) return
        end do
        ok_f = .true.
    end function

    logical function name_at(p, text, i, raw_f, base, at, name, path, next) result(ok_f)
        ! RETURN: .true., 'name' is the name between '{' at index 'i'
        !         (0-based) and its '}' as written, 'path' the keys it names,
        !         'next' the index behind the '}'; .false., none stands there
        !         (fault recorded) -- 'next' the text's end where it never
        !         closes.
        type(Parser), intent(inout)            :: p
        character(*), intent(in)               :: text
        integer, intent(in)                    :: i
        logical, intent(in)                    :: raw_f
        type(Position), intent(in)             :: base, at
        character(:), allocatable, intent(out) :: name
        type(string), allocatable, intent(out) :: path(:)
        integer, intent(out)                   :: next
        integer                                :: e, k
        ok_f = .false.
        name = ""
        allocate(path(0))
        e    = reference_end(text, i)
        if( e < 0 ) then
            call add_fault(p, FAULT_SYNTAX, place_of(raw_f, base, at, text, i), &
                           "'{' opens no name: '}' missing; a brace is written '{{'")
            next = len(text)
            return
        end if
        name = text(i + 2:e)
        next = e + 1
        k    = foreign_index(text, i + 1, e)
        if( k < e ) then
            call add_fault(p, FAULT_SYNTAX, place_of(raw_f, base, at, text, k), foreign_message(foreign_code(text, k)))
            return
        end if
        if( .not. name_path(name, path) ) then
            call add_fault(p, FAULT_SYNTAX, place_of(raw_f, base, at, text, i), &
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
        type(string), allocatable   :: path(:)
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
            ok_f = parse_quoted(p, text, .true.)
        end if
        if( .not. ok_f ) return
        raw_f = .not. triple_f .and. p%fault_n == before .and. p%i_line == begin_line &
                .and. p%i_col - begin_col - 3 == len(text)
        base        = at
        base%column = at%column + 2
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
                call add_fault(p, FAULT_SYNTAX, place_of(raw_f, base, at, text, i), "a lone '}': a brace is written '}}'")
                faulty_f = .true.; i = i + 1; cycle
            end if
            if( text(i + 1:i + 1) /= "{" ) then
                out = out // text(i + 1:i + 1); i = i + 1; cycle
            end if
            if( .not. name_at(p, text, i, raw_f, base, at, name, path, next) ) then
                faulty_f = .true.; i = next; cycle
            end if
            node = lookup(p, path)
            if( node == 0 ) then
                call add_fault(p, FAULT_SYNTAX, place_of(raw_f, base, at, text, i), no_key(p, name, path))
                faulty_f = .true.
            else if( p%document%node(node)%kind /= SCALAR_NODE .or. p%document%node(node)%value_kind /= VALUE_STR ) then
                call add_fault(p, FAULT_SYNTAX, place_of(raw_f, base, at, text, i), "'{" // name // "}' holds " &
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

    integer function refused_quoted_expression(p, at) result(k)
        ! RETURN: 0; '!"..."', the expression's former spelling, is refused,
        !         naming the one it has now (ruled 2026-12-21); the cursor
        !         steps over it.
        type(Parser), intent(inout) :: p
        type(Position), intent(in)  :: at
        integer                     :: e, r
        k = 0
        e = p%i_col + 2
        do
            if( e >= len(p%text) ) exit
            if( p%text(e + 1:e + 1) == '"' ) exit
            if( p%text(e + 1:e + 1) == "{" ) then
                r = reference_end(p%text, e)
                if( r < 0 ) then
                    e = len(p%text)
                    exit
                end if
                e = r + 1
                cycle
            end if
            e = e + 1
        end do
        call add_fault(p, FAULT_SYNTAX, at, "an expression is written '!{ ... }', not '!""...""'")
        p%i_col = min(e + 1, len(p%text))
    end function

    integer function parse_derived(p, at) result(k)
        ! RETURN: the position of the INTEGER '!{ ... }' computes -- '+', '-',
        !         '*' and parentheses over integer literals of any radix and
        !         '{name}' of integer keys above, 64-bit signed at every step;
        !         0 where faulty (fault recorded). There is no division. THE
        !         BRACES BOUND IT (ruled 2026-12-21): it closes at the first
        !         '}' that closes no name, on this line or a later one; a line
        !         end inside is a blank.
        type(Parser), intent(inout) :: p
        type(Position), intent(in)  :: at
        type(Derived)               :: d
        type(Position)              :: open_at
        integer                     :: e, r, start
        integer(int64)              :: value
        k = 0
        d%text = ""
        allocate(d%piece_at(0), d%piece_line(0), d%piece_column(0))
        e = p%i_col + 2
        do
            if( p%i_line > p%line_n ) then
                call add_fault(p, FAULT_SYNTAX, at, "unterminated expression: '}' missing")
                return
            end if
            start = e
            do
                if( e >= len(p%text) ) exit
                if( p%text(e + 1:e + 1) == "}" ) exit
                if( p%text(e + 1:e + 1) == "{" ) then
                    r = reference_end(p%text, e)
                    if( r < 0 ) then
                        open_at = place(p, e)
                        call add_fault(p, FAULT_SYNTAX, open_at, "'{' opens no name: '}' missing")
                        call skip_line(p)
                        return
                    end if
                    e = r + 1
                    cycle
                end if
                e = e + 1
            end do
            d%piece_at     = [d%piece_at, len(d%text)]
            d%piece_line   = [d%piece_line, p%line_list(p%i_line)%line]
            open_at        = place(p, start)
            d%piece_column = [d%piece_column, open_at%column]
            d%text = d%text // p%text(start + 1:e)
            if( e < len(p%text) ) then
                p%i_col = e + 1
                exit
            end if
            d%text = d%text // achar(10)
            call skip_line(p)
            e = 0
        end do
        d%base%line   = d%piece_line(1)
        d%base%column = d%piece_column(1)
        d%at          = at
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

    function d_base(d, i) result(base)
        ! RETURN: the position 'place_of' adds index 'i' of the expression's
        !         text to: that of the line's part 'i' stands in.
        type(Derived), intent(in) :: d
        integer, intent(in)       :: i
        type(Position)            :: base
        integer                   :: q, r
        base = d%base
        if( .not. allocated(d%piece_at) ) return
        q = 1
        do r = 1, size(d%piece_at)
            if( d%piece_at(r) <= i ) q = r
        end do
        base%line   = d%piece_line(q)
        base%column = d%piece_column(q) - code_point_n(d%text(:d%piece_at(q)))
    end function

    subroutine d_fault(p, d, i, message)
        ! RETURN: nothing; the expression's first fault recorded at index 'i';
        !         where a foreign character stands there, that is the fault (README
        !         H-83).
        type(Parser), intent(inout)  :: p
        type(Derived), intent(inout) :: d
        integer, intent(in)          :: i
        character(*), intent(in)     :: message
        character(:), allocatable    :: text
        text = message
        if( foreign_code(d%text, i) /= 0 ) text = foreign_message(foreign_code(d%text, i))
        if( .not. d%faulty_f ) call add_fault(p, FAULT_SYNTAX, place_of(.true., d_base(d, i), d%at, d%text, i), text)
        d%faulty_f = .true.
    end subroutine

    subroutine d_blank(d)
        ! RETURN: nothing; blanks skipped.
        type(Derived), intent(inout) :: d
        do while( d%i < len(d%text) )
            if( d%text(d%i + 1:d%i + 1) /= " " .and. d%text(d%i + 1:d%i + 1) /= TAB &
                .and. d%text(d%i + 1:d%i + 1) /= achar(10) ) exit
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
            call d_fault(p, d, d%i, "'" // character_at(d%text, d%i) // "' has no place in an expression")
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

    pure logical function mul_overflow_f(a, b)
        ! RETURN: .true., 'a * b' leaves 64-bit signed.
        integer(int64), intent(in) :: a, b
        integer(int64)             :: lo
        lo = -huge(a) - 1
        mul_overflow_f = .false.
        if( a > 0 ) then
            if( b > 0 ) then
                mul_overflow_f = a > huge(a) / b
            else
                mul_overflow_f = b < lo / a
            end if
        else if( a < 0 ) then
            if( b > 0 ) then
                mul_overflow_f = a < lo / b
            else if( b < 0 ) then
                mul_overflow_f = b < huge(a) / a
            end if
        end if
    end function

    subroutine d_expression(p, d, value)
        ! RETURN: nothing; 'value' a sum of terms (d%faulty_f where faulty).
        !         THE EXPRESSION KEEPS ITS OWN STACK (python hwucon, ruled
        !         2026-12-20): one frame per rule the descent would call -- a
        !         sum, a product, a sign, a bracket -- on the heap, so that
        !         brackets nest as deep as memory allows. The order of the
        !         steps, and so the fault said first, is the descent's.
        type(Parser), intent(inout)  :: p
        type(Derived), intent(inout) :: d
        integer(int64), intent(out)  :: value
        integer, allocatable         :: rule(:), phase(:), at(:)
        character, allocatable       :: op(:)
        integer(int64), allocatable  :: acc(:)
        integer(int64)               :: v, lo
        integer                      :: n, i0
        character                    :: c, next
        logical                      :: factor_f, product_f, goes_on_f
        lo = -huge(v) - 1
        allocate(rule(16), phase(16), at(16), op(16), acc(16))
        n     = 0
        v     = 0
        value = 0
        call d_push(D_SUM, " ", 0)
        do while( n > 0 .and. .not. d%faulty_f )
            factor_f = .false.
            select case( rule(n) )
            case( D_SUM, D_PRODUCT )
                product_f = rule(n) == D_PRODUCT
                if( phase(n) == 0 ) then
                    phase(n) = 1
                    if( .not. product_f ) then
                        call d_push(D_PRODUCT, " ", 0)
                        cycle
                    end if
                    factor_f = .true.
                else
                    if( phase(n) == 1 ) then
                        acc(n) = v
                    else if( product_f ) then
                        call d_checked(p, d, at(n), mul_overflow_f(acc(n), v))
                        if( d%faulty_f ) exit
                        acc(n) = acc(n) * v
                    else if( op(n) == "+" ) then
                        call d_checked(p, d, at(n), (v > 0 .and. acc(n) > huge(v) - v) .or. (v < 0 .and. acc(n) < lo - v))
                        if( d%faulty_f ) exit
                        acc(n) = acc(n) + v
                    else
                        call d_checked(p, d, at(n), (v < 0 .and. acc(n) > huge(v) + v) .or. (v > 0 .and. acc(n) < lo + v))
                        if( d%faulty_f ) exit
                        acc(n) = acc(n) - v
                    end if
                    call d_blank(d)
                    next = " "
                    if( d%i < len(d%text) ) next = d%text(d%i + 1:d%i + 1)
                    if( product_f ) then
                        goes_on_f = next == "*"
                    else
                        goes_on_f = next == "+" .or. next == "-"
                    end if
                    if( .not. goes_on_f ) then
                        v = acc(n)
                        n = n - 1
                        cycle
                    end if
                    at(n)    = d%i
                    op(n)    = next
                    d%i      = d%i + 1
                    phase(n) = 2
                    if( .not. product_f ) then
                        call d_push(D_PRODUCT, " ", 0)
                        cycle
                    end if
                    factor_f = .true.
                end if
            case( D_SIGN )
                c  = op(n)
                i0 = at(n)
                n  = n - 1
                if( c == "-" ) then
                    call d_checked(p, d, i0, v == lo)
                    if( d%faulty_f ) exit
                    v = -v
                end if
            case default                           ! D_BRACKET: its sum ended
                n = n - 1
                call d_blank(d)
                if( d%i >= len(d%text) ) then
                    call d_fault(p, d, d%i, "'(' is not closed: ')' missing")
                else if( d%text(d%i + 1:d%i + 1) /= ")" ) then
                    call d_fault(p, d, d%i, "'(' is not closed: ')' missing")
                else
                    d%i = d%i + 1
                end if
            end select
            if( .not. factor_f ) cycle
            ! A FACTOR: '+' or '-' and a factor, '(' a sum ')', or a leaf.
            do
                call d_blank(d)
                if( d%i >= len(d%text) ) then
                    call d_unexpected(p, d)
                    exit
                end if
                i0 = d%i
                c  = d%text(i0 + 1:i0 + 1)
                if( c == "+" .or. c == "-" ) then
                    d%i = d%i + 1
                    call d_push(D_SIGN, c, i0)
                    cycle
                end if
                if( c == "(" ) then
                    d%i = d%i + 1
                    call d_push(D_BRACKET, " ", i0)
                    call d_push(D_SUM, " ", 0)
                    exit
                end if
                call d_leaf(p, d, i0, v)
                exit
            end do
        end do
        value = v
    contains
        subroutine d_push(r, o, a)
            ! RETURN: nothing; a fresh frame of rule 'r' on top.
            integer, intent(in)   :: r, a
            character, intent(in) :: o
            if( n == size(rule) ) then
                rule = [rule, rule]; phase = [phase, phase]; at = [at, at]; op = [op, op]; acc = [acc, acc]
            end if
            n = n + 1
            rule(n) = r; phase(n) = 0; op(n) = o; at(n) = a; acc(n) = 0
        end subroutine
    end subroutine

    subroutine d_leaf(p, d, at, value)
        ! RETURN: nothing; 'value' the factor at 'at' that is no sign and no
        !         '(' -- a '{name}' or an integer literal (d%faulty_f where
        !         faulty).
        type(Parser), intent(inout)  :: p
        type(Derived), intent(inout) :: d
        integer, intent(in)          :: at
        integer(int64), intent(out)  :: value
        type(string), allocatable    :: path(:)
        character(:), allocatable    :: name, raw
        character                    :: c
        integer                      :: next, node, kind, why, e
        real(real64)                 :: f_value
        value = 0
        c     = d%text(at + 1:at + 1)
        if( c == "{" ) then
            if( .not. name_at(p, d%text, at, .true., d_base(d, at), d%at, name, path, next) ) then
                d%i = next
                d%faulty_f = .true.
                return
            end if
            d%i  = next
            node = lookup(p, path)
            if( node == 0 ) then
                call d_fault(p, d, at, no_key(p, name, path))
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

    ! ========================================== what a parse keeps, by number
    integer function new_scope(p, outer, kind, object, key) result(s)
        ! RETURN: the number of a new scope inside 'outer'.
        type(Parser), intent(inout)        :: p
        integer, intent(in)                :: outer, kind, object
        character(*), intent(in), optional :: key
        type(Scope), allocatable           :: grown(:)
        if( p%scope_n == size(p%scope) ) then
            allocate(grown(2 * p%scope_n))
            grown(1:p%scope_n) = p%scope
            call move_alloc(grown, p%scope)
        end if
        p%scope_n = p%scope_n + 1
        s = p%scope_n
        p%scope(s)%kind = kind; p%scope(s)%outer = outer; p%scope(s)%object = object
        p%scope(s)%key  = ""
        if( present(key) ) p%scope(s)%key = key
    end function

    integer function child_path(p, owner, name) result(k)
        ! RETURN: the path of the member 'name' of the object at the path 'owner'.
        type(Parser), intent(inout)   :: p
        integer, intent(in)           :: owner
        character(*), intent(in)      :: name
        type(PathRecord), allocatable :: grown(:)
        integer                       :: h, i
        h = owner * 31 + 7
        do i = 1, len(name)
            h = iand(h * 33 + iachar(name(i:i)), 16777215)
        end do
        h = iand(h, size(p%bucket) - 1)
        k = p%bucket(h)
        do while( k /= 0 )
            if( p%path(k)%owner == owner ) then
                if( same_text(p%path(k)%name, name) ) return
            end if
            k = p%path(k)%next
        end do
        if( p%path_n == size(p%path) ) then
            allocate(grown(2 * p%path_n))
            grown(1:p%path_n) = p%path
            call move_alloc(grown, p%path)
        end if
        p%path_n = p%path_n + 1
        k = p%path_n
        p%path(k)%owner = owner
        p%path(k)%name  = name
        p%path(k)%next  = p%bucket(h)
        p%bucket(h)     = k
    end function

    integer function new_around(p, outer, word, applies) result(a)
        ! RETURN: the number of the sections 'outer' and, innermost, one for the
        !         variant 'word'.
        type(Parser), intent(inout)     :: p
        integer, intent(in)             :: outer
        character(*), intent(in)        :: word
        logical, intent(in)             :: applies
        type(AroundRecord), allocatable :: grown(:)
        if( p%around_n == size(p%around) ) then
            allocate(grown(2 * p%around_n))
            grown(1:p%around_n) = p%around
            call move_alloc(grown, p%around)
        end if
        p%around_n = p%around_n + 1
        a = p%around_n
        p%around(a)%outer = outer; p%around(a)%word = word; p%around(a)%applies = applies
        p%around(a)%depth = 1
        if( outer /= 0 ) p%around(a)%depth = p%around(outer)%depth + 1
    end function

    integer function new_section(p, owner_path, body, body_path, depth, around, record_f) result(s)
        ! RETURN: the number of the section so described.
        type(Parser), intent(inout)      :: p
        integer, intent(in)              :: owner_path, body, body_path, depth, around
        logical, intent(in)              :: record_f
        type(SectionRecord), allocatable :: grown(:)
        if( p%section_n == size(p%section) ) then
            allocate(grown(2 * p%section_n))
            grown(1:p%section_n) = p%section
            call move_alloc(grown, p%section)
        end if
        p%section_n = p%section_n + 1
        s = p%section_n
        p%section(s) = SectionRecord(owner_path, body, body_path, depth, around, record_f)
    end function

    integer function new_level(p) result(k)
        ! RETURN: the number of a new level, no section stands at it.
        type(Parser), intent(inout) :: p
        integer, allocatable        :: grown(:)
        if( p%level_n == size(p%level) ) then
            allocate(grown(2 * p%level_n))
            grown(1:p%level_n) = p%level
            call move_alloc(grown, p%level)
        end if
        p%level_n = p%level_n + 1
        k = p%level_n
        p%level(k) = 0
    end function

    integer function of_level(p, level, word) result(s)
        ! RETURN: the section for 'word' that stands at 'level'; 0, none.
        type(Parser), intent(in) :: p
        integer, intent(in)      :: level
        character(*), intent(in) :: word
        s = p%level(level)
        do while( s /= 0 )
            if( same_text(p%level_section(s)%word, word) ) return
            s = p%level_section(s)%next
        end do
    end function

    subroutine add_level_section(p, level, word, body_path, base)
        ! RETURN: nothing; the section for 'word', whose body begins at the
        !         cursor, stands at 'level'.
        type(Parser), intent(inout)     :: p
        integer, intent(in)             :: level, body_path
        character(*), intent(in)        :: word, base
        type(LevelSection), allocatable :: grown(:)
        if( p%level_section_n == size(p%level_section) ) then
            allocate(grown(2 * p%level_section_n))
            grown(1:p%level_section_n) = p%level_section
            call move_alloc(grown, p%level_section)
        end if
        p%level_section_n = p%level_section_n + 1
        p%level_section(p%level_section_n) = LevelSection(p%level(level), p%i_line, p%i_col, body_path, word, base)
        p%level(level) = p%level_section_n
    end subroutine

    subroutine go_to(p, line, column)
        ! RETURN: nothing; the cursor stands at 'column' (0-based) of 'line'.
        type(Parser), intent(inout) :: p
        integer, intent(in)         :: line, column
        if( line /= p%i_line ) then
            p%i_line = line - 1
            call skip_line(p)
        end if
        p%i_col = column
    end subroutine

    integer function value_begin(p, in_list_f, k, at) result(step)
        ! RETURN: STEP_READ, 'k' the position of the value here -- a scalar
        !         -- or 0, nothing usable stands here (fault recorded);
        !         STEP_OBJECT, STEP_LIST or STEP_JOINED, a '{', '[' or '~[' opens one,
        !         stepped over: the caller pushes its frame. 'at' is where the
        !         value begins; 'in_list_f': an empty value is a fault.
        type(Parser), intent(inout)  :: p
        logical, intent(in)          :: in_list_f
        integer, intent(out)         :: k
        type(Position), intent(out)  :: at
        character(:), allocatable    :: value
        character                    :: c
        logical                      :: ok_f
        call skip_space(p)
        at   = here(p)
        c    = peek(p, 0)
        k    = 0
        step = STEP_READ
        if( c == "{" ) then
            call skip(p, 1)
            step = STEP_OBJECT
        else if( c == "[" ) then
            call skip(p, 1)
            step = STEP_LIST
        else if( c == "~" .and. peek(p, 1) == "[" ) then
            call skip(p, 2)
            step = STEP_JOINED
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
        else if( c == "!" .and. peek(p, 1) == "{" ) then
            k = parse_derived(p, at)
        else if( c == "!" .and. peek(p, 1) == '"' ) then
            k = refused_quoted_expression(p, at)
        else if( c == "$" .and. peek(p, 1) == "{" ) then
            call add_fault(p, FAULT_REFUSED, at, "substitutions '${...}' do not exist here: a specification " &
                                                 // "refers to nothing outside its file")
            call skip_entry(p, "}]")
        else
            k = parse_bare(p, at, in_list_f)
        end if
    end function

    ! =========================================================== the stack
    ! AN ARGUMENT WRITTEN 'x + 0' IS A COPY: 'x' lies in an array that the call may
    ! move, and a dummy bound to it would name what is gone.
    subroutine push_frame(p, kind, node, scope_at, path)
        ! RETURN: nothing; the frame 'p%stack(p%stack_n)' stands on top.
        type(Parser), intent(inout) :: p
        integer, intent(in)         :: kind, node, scope_at, path
        type(Frame), allocatable    :: grown(:)
        integer                     :: i
        if( p%stack_n == size(p%stack) ) then
            allocate(grown(2 * p%stack_n))
            do i = 1, p%stack_n
                grown(i) = p%stack(i)
            end do
            call move_alloc(grown, p%stack)
        end if
        p%stack_n = p%stack_n + 1
        p%stack(p%stack_n)       = Frame()
        p%stack(p%stack_n)%kind  = kind
        p%stack(p%stack_n)%node  = node
        p%stack(p%stack_n)%scope = scope_at
        p%stack(p%stack_n)%path  = path
    end subroutine

    subroutine push_body(p, node, terminator, outer, path)
        ! RETURN: nothing; on top a frame of the entries up to 'terminator' ('}',
        !         or NONE, the text's end) into the object 'node', whose sections
        !         are its own, inside the scope 'outer'.
        type(Parser), intent(inout) :: p
        integer, intent(in)         :: node, outer, path
        character, intent(in)       :: terminator
        integer                     :: s, k
        s = new_scope(p, outer, SCOPE_OBJECT, node)
        k = new_level(p)
        call push_frame(p, FRAME_BODY, node, s, path)
        p%stack(p%stack_n)%terminator = terminator
        p%stack(p%stack_n)%owner      = node
        p%stack(p%stack_n)%owner_path = path
        p%stack(p%stack_n)%level      = k
    end subroutine

    subroutine push_section_body(p, node, outer, path, owner, section)
        ! RETURN: nothing; on top a frame of the entries of the body of 'section'
        !         into the object 'node', the sections there 'owner's.
        type(Parser), intent(inout) :: p
        integer, intent(in)         :: node, outer, path, owner, section
        call push_body(p, node, "}", outer, path)
        p%stack(p%stack_n)%owner      = owner
        p%stack(p%stack_n)%owner_path = p%section(section)%owner_path
        p%stack(p%stack_n)%section    = section
    end subroutine

    subroutine push_entry(p, object, scope_at, path, owner, owner_path, section, level)
        ! RETURN: nothing; on top a frame of one entry -- a key's, a section, or
        !         the declaration -- into 'object'.
        type(Parser), intent(inout) :: p
        integer, intent(in)         :: object, scope_at, path, owner, owner_path, section, level
        call push_frame(p, FRAME_ENTRY, object, scope_at, path)
        p%stack(p%stack_n)%owner      = owner
        p%stack(p%stack_n)%owner_path = owner_path
        p%stack(p%stack_n)%section    = section
        p%stack(p%stack_n)%level      = level
    end subroutine

    subroutine end_frame(p, done)
        ! RETURN: nothing; the top frame has ended, 'done' is the node it read
        !         (0: none).
        type(Parser), intent(inout) :: p
        integer, intent(in)         :: done
        p%stack_n = p%stack_n - 1
        p%done    = done
    end subroutine

    subroutine read_value(p, in_list_f, scope_at, path, item)
        ! RETURN: nothing; the value here is 'p%done' -- 0, nothing usable -- or a
        !         frame that reads it stands on top. It is the member at 'path';
        !         with 'item' >= 0, that item of the list there.
        type(Parser), intent(inout) :: p
        logical, intent(in)         :: in_list_f
        integer, intent(in)         :: scope_at, path, item
        integer                     :: step, k, at_path
        type(Position)              :: at
        p%scope_at = scope_at
        step       = value_begin(p, in_list_f, k, at)
        if( step == STEP_READ ) then
            p%done = k
            return
        end if
        at_path = path
        if( item >= 0 ) at_path = child_path(p, path, "i" // str(item))
        select case( step )
        case( STEP_OBJECT )
            k = new_node(p, OBJECT_NODE, here(p))
            call push_body(p, k, "}", scope_at, at_path)
        case( STEP_LIST )
            k = new_node(p, LIST_NODE, at)
            call push_frame(p, FRAME_LIST, k, scope_at, at_path)
        case( STEP_JOINED )
            k = new_node(p, LIST_NODE, at)
            call push_frame(p, FRAME_JOINED, k, scope_at, at_path)
        end select
    end subroutine

    integer function parse_document(p, outer) result(root)
        ! RETURN: the position of the document -- the object of every entry up to
        !         the text's end -- read inside the scope 'outer'; every key of its
        !         sections is checked.
        type(Parser), intent(inout) :: p
        integer, intent(in)         :: outer
        integer                     :: k
        k = new_node(p, OBJECT_NODE, here(p))
        call push_body(p, k, NONE, outer, 0)
        do while( p%stack_n > 0 )
            select case( p%stack(p%stack_n)%kind )
            case( FRAME_BODY );    call body_step(p, p%stack_n + 0)
            case( FRAME_ENTRY );   call entry_step(p, p%stack_n + 0)
            case( FRAME_LIST );    call list_step(p, p%stack_n + 0)
            case( FRAME_JOINED );  call joined_step(p, p%stack_n + 0)
            case( FRAME_SECTION ); call section_step(p, p%stack_n + 0)
            case( FRAME_ROW );     call row_step(p, p%stack_n + 0)
            case( FRAME_ROWS );    call rows_step(p, p%stack_n + 0)
            end select
        end do
        root = p%done
        call check_adapted(p)
    end function

    ! ========================================================= body and lists
    subroutine body_step(p, i)
        ! RETURN: nothing; the body of frame 'i' has read on: an entry waits on
        !         top, or the body has ended.
        type(Parser), intent(inout) :: p
        integer, intent(in)         :: i
        character                   :: c
        integer                     :: into
        if( p%stack(i)%phase == AT_READ ) then
            if( p%stack(i)%section /= 0 ) call section_entry_end(p, i)
            call after_entry(p, p%stack(i)%line)
        end if
        do
            call skip_blank(p)
            if( step_foreign(p) ) cycle
            if( at_end(p) ) then
                if( p%stack(i)%terminator /= NONE ) &
                    call add_fault(p, FAULT_SYNTAX, here(p), "unterminated object: '" // p%stack(i)%terminator // "' missing")
                call end_frame(p, p%stack(i)%node)
                return
            end if
            c = peek(p, 0)
            if( c /= "}" ) exit
            if( p%stack(i)%terminator == "}" ) then
                call skip(p, 1)
                call end_frame(p, p%stack(i)%node)
                return
            end if
            call add_fault(p, FAULT_SYNTAX, here(p), "unmatched '}'")
            call skip(p, 1)
        end do
        p%stack(i)%line   = p%i_line
        p%stack(i)%column = p%i_col
        p%stack(i)%phase  = AT_READ
        into = p%stack(i)%node
        if( p%stack(i)%section /= 0 ) then
            into = p%section(p%stack(i)%section)%body
            call section_entry_begin(p, i, c /= '"', 0, p%stack(i)%rows /= 0)
        end if
        call push_entry(p, into, p%stack(i)%scope + 0, p%stack(i)%path + 0, p%stack(i)%owner + 0, &
                        p%stack(i)%owner_path + 0, p%stack(i)%section + 0, p%stack(i)%level + 0)
        p%stack(i + 1)%rows = p%stack(i)%rows
    end subroutine

    subroutine section_entry_begin(p, i, bare_in, cell, row_f)
        ! RETURN: nothing; the key of the section's entry at the cursor is noted,
        !         to be checked against what the object states ('check_adapted').
        !         ONE MISTAKE, ONE FAULT: a key stated twice in the section, a path
        !         ('a.b') or 'given' -- refused as written -- is not checked.
        !         'cell': the entry is that cell, 0 for none; 'row_f': it is a row
        !         of a table.
        type(Parser), intent(inout)  :: p
        integer, intent(in)          :: i, cell
        logical, intent(in)          :: bare_in, row_f
        type(StatedKey), allocatable :: grown(:)
        character(:), allocatable    :: key
        integer                      :: body, behind, head_col, said_n, fault_n, rows_n, cell_n, k
        logical                      :: ok_f, object_f, bare_f
        body = p%section(p%stack(i)%section)%body
        p%stack(i)%entry_n = size(p%document%node(body)%child)
        if( p%mute > 0 ) return
        head_col = -1
        if( cell /= 0 ) then
            key      = p%cell(cell)%key
            ok_f     = .true.
            object_f = peek(p, 0) == "{"
            bare_f   = .not. p%cell(cell)%quoted_f
        else
            bare_f  = bare_in
            said_n  = p%said_n
            p%mute  = 1
            ok_f    = parse_key(p, key)
            ! A key that a foreign character parts from no binder is none: the entry
            ! says that alone (H-83).
            behind  = blank_end(p%text, p%i_col)
            p%i_col = gap_end(p%text, p%i_col)
            if( p%i_col /= behind .and. peek(p, 0) /= ":" .and. peek(p, 0) /= "{" ) ok_f = .false.
            if( .not. row_f .and. peek(p, 0) == "[" ) head_col = p%i_col
            if( peek(p, 0) == ":" ) p%i_col = gap_end(p%text, p%i_col + 1)
            object_f = row_f .or. peek(p, 0) == "{"
            p%mute   = 0
            p%said_n = said_n
            call go_to(p, p%stack(i)%line, p%stack(i)%column)
        end if
        if( .not. ok_f ) return
        if( p%document%get(body, key) /= 0 ) return
        if( bare_f .and. (index(key, ".") > 0 .or. same_text(key, "given")) ) return
        if( head_col >= 0 ) then
            ! The columns of a table behind the key are passed over, without a word.
            said_n = p%said_n; fault_n = p%fault_n; rows_n = p%rows_n; cell_n = p%cell_n
            p%i_col = head_col
            k = parse_head(p, "")
            if( peek(p, 0) == ":" ) p%i_col = gap_end(p%text, p%i_col + 1)
            object_f = peek(p, 0) == "{"
            p%said_n = said_n; p%fault_n = fault_n; p%rows_n = rows_n; p%cell_n = cell_n
            call go_to(p, p%stack(i)%line, p%stack(i)%column)
        end if
        if( p%stated_n == size(p%stated) ) then
            allocate(grown(2 * p%stated_n))
            grown(1:p%stated_n) = p%stated
            call move_alloc(grown, p%stated)
        end if
        p%stated_n = p%stated_n + 1
        p%stated(p%stated_n) = StatedKey(p%section(p%stack(i)%section)%owner_path, key, object_f, here(p))
    end subroutine

    subroutine section_entry_end(p, i)
        ! RETURN: nothing; a value that the section's entry stated is PICKED for
        !         its key, where the section applies and no deeper one picks it.
        type(Parser), intent(inout) :: p
        integer, intent(in)         :: i
        type(SectionRecord)         :: s
        integer                     :: n, node, m
        s = p%section(p%stack(i)%section)
        n = size(p%document%node(s%body)%child)
        if( .not. s%record_f .or. n <= p%stack(i)%entry_n ) return
        node = p%document%node(s%body)%child(n)
        if( p%document%node(node)%kind == OBJECT_NODE ) return
        m = child_path(p, s%owner_path, "k" // p%document%node(node)%key)
        if( p%path(m)%pick_f .and. p%path(m)%pick_depth >= s%depth ) return
        p%path(m)%pick_f      = .true.
        p%path(m)%pick_line   = p%stack(i)%line
        p%path(m)%pick_col    = p%stack(i)%column
        p%path(m)%pick_body   = s%body_path
        p%path(m)%pick_depth  = s%depth
        p%path(m)%pick_around = s%around
        p%path(m)%pick_cell   = merge(p%stack(i)%cell, 0, p%stack(i)%kind == FRAME_ROW)
    end subroutine

    subroutine check_adapted(p)
        ! RETURN: nothing. A VARIANT ADAPTS WHAT STANDS (ruled 2026-12-21, README
        !         H-73): every key a section states must be stated by its object
        !         generally, an object as an object and a value as a value; a fault
        !         each, else -- the same in every reading.
        type(Parser), intent(inout) :: p
        integer, allocatable        :: order(:)
        integer                     :: q, k, m
        logical                     :: under_f, later_f
        type(StatedKey)             :: s
        allocate(order(p%stated_n))
        do q = 1, p%stated_n                   ! in the order of the text: near it already
            k = q
            do while( k > 1 )
                m       = order(k - 1)
                later_f = p%stated(m)%at%line > p%stated(q)%at%line .or. (p%stated(m)%at%line == p%stated(q)%at%line &
                          .and. p%stated(m)%at%column > p%stated(q)%at%column)
                if( .not. later_f ) exit
                order(k) = m
                k        = k - 1
            end do
            order(k) = q
        end do
        do q = 1, p%stated_n
            s       = p%stated(order(q))
            m       = child_path(p, s%owner_path, "k" // s%key)
            under_f = .false.                  ! no second fault below one refused
            if( s%owner_path /= 0 ) under_f = p%path(s%owner_path)%refused_f
            if( .not. under_f ) then
                if( p%path(m)%general == STATES_NOTHING ) then
                    call add_fault(p, FAULT_SYNTAX, s%at, "'" // s%key // "': the object states no '" // s%key &
                                                          // "'; a variant adapts what stands")
                else if( p%path(m)%general == STATES_OBJECT .and. .not. s%object_f ) then
                    call add_fault(p, FAULT_SYNTAX, s%at, "'" // s%key // "' is an object; a variant adapts its members: '" &
                                                          // s%key // " { ... }'")
                else if( p%path(m)%general == STATES_VALUE .and. s%object_f ) then
                    call add_fault(p, FAULT_SYNTAX, s%at, "'" // s%key &
                                                          // "' is a value, not an object; a variant replaces it as a value")
                end if
            end if
            if( s%object_f .and. (under_f .or. p%path(m)%general /= STATES_OBJECT) ) p%path(m)%refused_f = .true.
        end do
    end subroutine

    subroutine after_entry(p, line_before)
        ! RETURN: nothing; what follows an entry on its line is checked --
        !         the entry began on 'line_before'.
        type(Parser), intent(inout) :: p
        integer, intent(in)         :: line_before
        character(:), allocatable   :: found
        logical                     :: foreign_f
        if( (p%i_col == 0 .and. p%i_line > line_before) .or. at_end(p) ) return
        ! A '}' BEHIND A VALUE is no separator's business: it closes this
        ! object, or the body says "unmatched '}'" itself.
        foreign_f = step_foreign(p)
        found = rest_of_line_free(p, "}")
        if( len(found) > 0 ) then
            if( .not. foreign_f ) call separator_fault(p, "a value", found)
            call skip_entry(p, "}")
        end if
        if( p%mute == 0 ) p%foreign_line = 0
    end subroutine

    logical function list_goes_on(p, i) result(on_f)
        ! RETURN: .true., an item of the list of frame 'i' begins at the cursor;
        !         .false., the list has ended -- faulty, where it never closes.
        type(Parser), intent(inout) :: p
        integer, intent(in)         :: i
        on_f = .false.
        do
            call skip_blank(p)
            if( step_foreign(p) ) then
                if( p%stack(i)%kind == FRAME_JOINED ) p%stack(i)%faulty_f = .true.
                cycle
            end if
            if( at_end(p) ) then
                call add_fault(p, FAULT_SYNTAX, here(p), "unterminated list: ']' missing")
                p%stack(i)%faulty_f = .true.
                return
            end if
            select case( peek(p, 0) )
            case( "]" )
                call skip(p, 1)
                return
            case( "," )
                call skip(p, 1)
            case( "}" )
                ! A BRACE CLOSES THE OBJECT AROUND THE LIST: the ']' forgotten.
                call add_fault(p, FAULT_SYNTAX, here(p), "unterminated list: ']' missing before '}'")
                p%stack(i)%faulty_f = .true.
                return
            case default
                on_f = .true.
                return
            end select
        end do
    end function

    logical function item_ends(p) result(ok_f)
        ! RETURN: .true., what follows an item on its line may; .false., not: ONE
        !         FAULT, the junk stepped over to the next ',', closer or line end
        !         (python hwucon, 2026-12-20).
        type(Parser), intent(inout) :: p
        character(:), allocatable   :: found
        ok_f = .true.
        if( at_end(p) ) return
        if( step_foreign(p) ) then
            ok_f  = .false.
            found = rest_of_line_free(p, "]")
            if( len(found) > 0 .and. found /= "}" ) call skip_unquoted(p)
            return
        end if
        found = rest_of_line_free(p, "]")
        if( len(found) == 0 .or. found == "}" ) return
        call separator_fault(p, "an item", found)
        p%i_col = blank_end(p%text, p%i_col)
        call skip_unquoted(p)
        ok_f = .false.
    end function

    logical function item_added(p, i) result(ok_f)
        ! RETURN: .true., the item read, 'p%done', entered the list of frame 'i';
        !         .false., there was none, or what follows it may not (fault
        !         recorded). NOTHING CONSUMED: what was refused is stepped over.
        type(Parser), intent(inout) :: p
        integer, intent(in)         :: i
        integer                     :: list
        ok_f = .false.
        if( p%done == 0 ) then
            if( p%i_line == p%stack(i)%line .and. p%i_col == p%stack(i)%column ) call skip(p, 1)
            return
        end if
        list = p%stack(i)%node
        p%document%node(list)%child = [p%document%node(list)%child, p%done]
        ok_f = item_ends(p)
    end function

    subroutine next_item(p, i)
        ! RETURN: nothing; the item at the cursor is begun: a frame waits on top,
        !         or 'p%done' is the item.
        type(Parser), intent(inout) :: p
        integer, intent(in)         :: i
        p%stack(i)%line   = p%i_line
        p%stack(i)%column = p%i_col
        p%stack(i)%phase  = AT_READ
        call read_value(p, .true., p%stack(i)%scope + 0, p%stack(i)%path + 0, size(p%document%node(p%stack(i)%node)%child))
    end subroutine

    subroutine list_step(p, i)
        ! RETURN: nothing; the list of frame 'i' has read on: an item waits, or the
        !         list has ended.
        type(Parser), intent(inout) :: p
        integer, intent(in)         :: i
        logical                     :: ok_f
        if( p%stack(i)%phase == AT_READ ) ok_f = item_added(p, i)
        if( list_goes_on(p, i) ) then
            call next_item(p, i)
        else
            call end_frame(p, p%stack(i)%node)
        end if
    end subroutine

    subroutine joined_step(p, i)
        ! RETURN: nothing; the LIST RELATION '~[ ... ]' of frame 'i' has read on
        !         (ruled 2026-12-21): its items in the order written, every '{name}'
        !         replaced by the items of the LIST the key 'name' holds above. It
        !         joins, and nothing else. It is no value where it is faulty.
        type(Parser), intent(inout) :: p
        integer, intent(in)         :: i
        character(:), allocatable   :: name
        type(string), allocatable   :: path(:)
        type(Position)              :: at
        integer                     :: list, node, next
        logical                     :: ok_f
        list = p%stack(i)%node
        if( p%stack(i)%phase == AT_READ ) then
            p%stack(i)%phase = AT_BEGIN
            if( .not. item_added(p, i) ) p%stack(i)%faulty_f = .true.
        end if
        do
            if( .not. list_goes_on(p, i) ) then
                call end_frame(p, merge(0, list, p%stack(i)%faulty_f))
                return
            end if
            if( peek(p, 0) /= "{" ) exit
            at         = here(p)
            p%scope_at = p%stack(i)%scope
            ok_f       = name_at(p, p%text // "", p%i_col + 0, .true., place(p, 0), at, name, path, next)
            p%i_col    = next
            if( ok_f ) then
                node = lookup(p, path)
                if( node == 0 ) then
                    call add_fault(p, FAULT_SYNTAX, at, no_key(p, name, path))
                    ok_f = .false.
                else if( p%document%node(node)%kind /= LIST_NODE ) then
                    call add_fault(p, FAULT_SYNTAX, at, "'{" // name // "}' holds " // kind_text(p%document%node(node)) &
                                                        // "; a list relation joins lists only")
                    ok_f = .false.
                else
                    p%document%node(list)%child = [p%document%node(list)%child, p%document%node(node)%child]
                end if
            end if
            if( .not. ok_f ) p%stack(i)%faulty_f = .true.
            if( .not. item_ends(p) ) p%stack(i)%faulty_f = .true.
        end do
        call next_item(p, i)
    end subroutine

    ! ============================================================== the entry
    subroutine entry_step(p, i)
        ! RETURN: nothing; the entry of frame 'i' has gone on, or ended.
        type(Parser), intent(inout) :: p
        integer, intent(in)         :: i
        select case( p%stack(i)%phase )
        case( AT_BEGIN )
            call entry_begin(p, i)
            return
        case( AT_DISCARDED )
            call overridden(p, i)
            return
        case( AT_PICKED )
            p%mute      = p%mute - 1
            p%self_f    = .false.
            p%around_at = p%stack(i)%around
            call go_to(p, p%stack(i)%after_line, p%stack(i)%after_col)
        case( AT_GIVEN_VALUE )
            call add_fault(p, FAULT_SYNTAX, p%stack(i)%key_position, "'given' holds the keys that templates and " &
                           // "expressions name; it is written 'given { ... }'")
        case( AT_SECTION_OBJECT )
            if( p%stack(i)%standing /= p%stack(i)%into ) call enter(p, i, p%stack(i)%into + 0)
        case( AT_VALUE )
            if( p%done /= 0 ) then             ! else the value parser has recovered already
                if( p%stack(i)%general_f ) p%path(p%stack(i)%member)%general = &
                    merge(STATES_OBJECT, STATES_VALUE, p%document%node(p%done)%kind == OBJECT_NODE)
                call enter(p, i, p%done + 0)
            end if
        end select
        call end_frame(p, 0)
    end subroutine

    subroutine enter(p, i, node)
        ! RETURN: nothing; 'node' is the value of the member of the entry of frame
        !         'i' -- or refused, where one stands already: the first stands.
        type(Parser), intent(inout) :: p
        integer, intent(in)         :: i, node
        integer                     :: object
        if( p%stack(i)%standing /= 0 ) then
            call add_fault(p, FAULT_SYNTAX, p%stack(i)%key_position, "duplicate key '" // p%stack(i)%key &
                                                                     // "'; the first stands, this one is refused")
            return
        end if
        object = p%stack(i)%node
        p%document%node(node)%key          = p%stack(i)%name(p%stack(i)%name_n)%s
        p%document%node(node)%key_position = p%stack(i)%key_position
        p%document%node(object)%child      = [p%document%node(object)%child, node]
    end subroutine

    logical function entry_binder(p, key, key_col) result(ok_f)
        ! RETURN: .true., the key 'key', which began at 'key_col', is bound: the
        !         cursor stands before its value, or at the brace that binds
        !         without a sign; .false., it is not (fault recorded, the parse
        !         recovered).
        type(Parser), intent(inout) :: p
        character(*), intent(in)    :: key
        integer, intent(in)         :: key_col
        type(Position)              :: at
        character(:), allocatable   :: written
        character                   :: c
        integer                     :: j, stop_at
        logical                     :: foreign_f
        ok_f = .false.
        c  = peek(p, 0)
        at = here(p)
        if( c == ":" ) then
            call skip(p, 1)
            foreign_f = step_foreign(p)
            j = blank_end(p%text, p%i_col)
            if( value_missing_f(p%text, p%i_col) ) then
                ! A BINDER WITH NO VALUE (intend/61 o-10): nothing is written 'null'.
                if( .not. foreign_f ) &
                    call add_fault(p, FAULT_SYNTAX, here(p), "a value is missing after ':'; nothing is written 'null'")
                if( j < len(p%text) ) then
                    if( index(",}]", p%text(j + 1:j + 1)) > 0 ) then
                        p%i_col = j
                        return
                    end if
                end if
                call skip_entry(p, "}")
                return
            end if
            call skip_space(p)
            ok_f = .true.
        else if( c == "{" ) then
            ok_f = .true.
        else if( c == "+" .and. peek(p, 1) == "=" ) then
            call add_fault(p, FAULT_REFUSED, at, "'+=' does not exist here")
            call skip_entry(p, "}")
        else if( c == "=" ) then
            ! ONLY ':' BINDS (intend/61 o-10, ruled 2026-12-19).
            call add_fault(p, FAULT_REFUSED, at, "'=' does not exist here: a key is bound with ':'")
            call skip_entry(p, "}")
        else if( key_stop_f(c) .and. index(",}]#", c) == 0 ) then
            written = p%text(key_col + 1:)
            stop_at = scan(written, ":{=")
            if( stop_at > 0 ) written = written(:stop_at - 1)
            written = written(blank_end(written, 0) + 1:)
            stop_at = verify(written, " " // TAB, back=.true.)
            call add_fault(p, FAULT_SYNTAX, at, "'" // c // "' cannot stand in a bare key: a key with it carries " &
                                               // 'quotes: "' // written(:stop_at) // '"')
            call skip_entry(p, "}")
        else
            call add_fault(p, FAULT_SYNTAX, at, "expected ':' or '{' after key '" // key // "'")
            call skip_entry(p, "}")
        end if
    end function

    subroutine entry_begin(p, i)
        ! RETURN: nothing; the entry at the cursor is begun: the frame 'i' has
        !         ended -- a fault recorded, the parse recovered -- or it waits for
        !         what it needs read, in the phase that takes it.
        type(Parser), intent(inout) :: p
        integer, intent(in)         :: i
        type(Position)              :: key_position
        character(:), allocatable   :: key, shown_path, closed
        type(string), allocatable   :: path(:)
        integer                     :: begin_line, begin_col, k, m, s, node, section, inner, around, entry_scope, entry_path, level
        integer                     :: cell, rows, head
        logical                     :: quoted_f, given_f, apply_f, brace_f, stands_f, object_f
        cell = p%stack(i)%cell
        rows = p%stack(i)%rows
        head = 0
        if( peek(p, 0) == "@" .and. cell == 0 ) then
            if( rows /= 0 ) then
                call refused_section(p, rows)
                call end_frame(p, 0)
                return
            end if
            p%stack(i)%phase = AT_DONE
            call push_frame(p, FRAME_SECTION, 0, p%stack(i)%scope + 0, p%stack(i)%path + 0)
            p%stack(i + 1)%owner      = p%stack(i)%owner
            p%stack(i + 1)%owner_path = p%stack(i)%owner_path
            p%stack(i + 1)%level      = p%stack(i)%level
            return
        end if
        quoted_f     = peek(p, 0) == '"'
        begin_line   = p%i_line
        begin_col    = p%i_col
        key_position = here(p)
        section      = p%stack(i)%section
        if( cell /= 0 ) then
            ! A CELL: its key stands in the table's head, its value here.
            key      = p%cell(cell)%key
            quoted_f = p%cell(cell)%quoted_f
        else if( .not. parse_key(p, key) ) then
            call skip_entry(p, "}")
            call end_frame(p, 0)
            return
        end if
        if( .not. quoted_f .and. same_text(key, "include") ) then
            ! 'include' BARE IS REFUSED, IN QUOTES IT IS A KEY (2026-12-20).
            call add_fault(p, FAULT_REFUSED, key_position, "'include' is not supported: a specification " &
                           // "refers to nothing outside its file; a key of that name carries quotes: " &
                           // '"include"')
            call skip_entry(p, "}")
            call end_frame(p, 0)
            return
        end if
        ! Blanks only: a comment between a key and its binder leaves the key
        ! without one.
        if( cell == 0 ) then
            p%i_col = blank_end(p%text, p%i_col)
            if( step_foreign(p) ) then
                ! A FOREIGN CHARACTER IS NAMED AND STEPPED OVER: where the binder
                ! stands behind it, the entry is read on (README H-83).
                if( peek(p, 0) /= ":" .and. peek(p, 0) /= "{" .and. &
                    .not. (peek(p, 0) == "[" .and. (quoted_f .or. .not. same_text(key, "given"))) ) then
                    call skip_entry(p, "}")
                    call end_frame(p, 0)
                    return
                end if
            end if
        end if
        if( .not. quoted_f .and. same_text(key, "variants") ) then
            call declaration(p, key_position, p%stack(i)%path == 0 .and. section == 0 .and. p%around_at == 0 .and. p%discard == 0)
            call end_frame(p, 0)
            return
        end if
        ! A FOLDED TABLE (README H-85): the columns stand behind the key.
        if( rows /= 0 ) then
            if( peek(p, 0) /= ":" ) then
                if( quoted_f ) then
                    call add_fault(p, FAULT_SYNTAX, here(p), "a row of a table is written '" // '"' // key // '"' // ": [ ... ]'")
                else
                    call add_fault(p, FAULT_SYNTAX, here(p), "a row of a table is written '" // key // ": [ ... ]'")
                end if
                call skip_block(p, "}")
                call end_frame(p, 0)
                return
            end if
        else if( cell == 0 .and. peek(p, 0) == "[" .and. (quoted_f .or. .not. same_text(key, "given")) ) then
            head = parse_head(p, key)
            if( head == 0 ) then
                call skip_entry(p, "}")
                call end_frame(p, 0)
                return
            end if
        end if
        if( cell == 0 ) then
            if( .not. entry_binder(p, key, begin_col) ) then
                call end_frame(p, 0)
                return
            end if
        end if
        if( rows /= 0 .and. peek(p, 0) /= "[" ) then
            call add_fault(p, FAULT_SYNTAX, here(p), "a row of a table is written '[ ... ]', a cell per column")
            call skip_block(p, "}")
            call end_frame(p, 0)
            return
        end if

        ! A DOT IN A BARE KEY IS A PATH, as in HOCON (intend/61 o-10); a key in
        ! quotes is one key, dots and all.
        if( quoted_f .or. index(key, ".") == 0 ) then
            path = [string(key)]
        else
            path = split_dots(key)
        end if
        do m = 1, size(path)
            if( len(path(m)%s) > 0 ) cycle
            call add_fault(p, FAULT_SYNTAX, key_position, "'" // key // "' is no path: a name is missing beside a dot")
            call skip_entry(p, "}")
            call end_frame(p, 0)
            return
        end do
        if( section /= 0 .and. (size(path) > 1 .or. (.not. quoted_f .and. same_text(key, "given"))) ) then
            ! A SECTION ADAPTS ITS OBJECT MEMBER BY MEMBER, an object in it the
            ! members of the object of that name: written as the object is.
            if( size(path) == 1 ) then
                call add_fault(p, FAULT_SYNTAX, key_position, "'given' stands in no variant section")
            else
                shown_path = join(path, " { ")
                closed     = repeat(" }", size(path) - 2)
                call add_fault(p, FAULT_SYNTAX, key_position, "a variant section states keys as its object does, not '" &
                                                              // key // "': '" // shown_path // ": ... }'" // closed)
            end if
            call skip_entry(p, "}")
            call end_frame(p, 0)
            return
        end if
        p%stack(i)%key          = key
        p%stack(i)%key_position = key_position
        p%stack(i)%name         = path
        p%stack(i)%name_n       = size(path)
        p%stack(i)%general_f    = section == 0 .and. p%mute == 0
        apply_f     = p%apply_f .and. p%discard == 0 .and. section == 0
        entry_scope = p%stack(i)%scope
        entry_path  = p%stack(i)%path
        do m = 1, size(path)
            given_f = .not. quoted_f .and. same_text(path(m)%s, "given")
            if( given_f ) then
                k = child_path(p, p%stack(i)%path + 0, "g")
            else
                k = child_path(p, p%stack(i)%path + 0, "k" // path(m)%s)
                if( p%stack(i)%general_f .and. m < size(path) ) p%path(k)%general = STATES_OBJECT
                if( apply_f .and. p%path(k)%pick_f ) then
                    ! A SECTION THAT APPLIES OVERRIDES IT: the statement is read into
                    ! nothing -- its faults remain faults.
                    call go_to(p, begin_line, begin_col)
                    p%discard = p%discard + 1
                    node      = new_node(p, OBJECT_NODE, key_position)
                    level     = new_level(p)
                    p%stack(i)%member = k
                    p%stack(i)%name_n = m
                    p%stack(i)%into   = node
                    p%stack(i)%phase  = AT_DISCARDED
                    call push_entry(p, node, entry_scope, entry_path, node, entry_path, 0, level)
                    p%stack(i + 1)%cell = cell
                    p%stack(i + 1)%rows = rows
                    return
                end if
            end if
            p%stack(i)%member = k
            if( m == size(path) ) exit
            node = member_object(p, p%stack(i)%node + 0, path(m)%s, quoted_f, key, key_position)
            if( node == 0 ) then
                call skip_entry(p, "}")
                call end_frame(p, 0)
                return
            end if
            s = new_scope(p, p%stack(i)%scope + 0, SCOPE_OBJECT, node)
            p%stack(i)%node  = node
            p%stack(i)%scope = s
            p%stack(i)%path  = k
        end do
        m    = size(path)
        node = p%stack(i)%node
        brace_f = peek(p, 0) == "{"
        if( given_f ) then
            ! THE AUTHOR'S OWN KEYS (intend/61 o-7): seen by the templates and
            ! expressions below, part of no result.
            if( .not. brace_f ) then
                p%stack(i)%phase = AT_GIVEN_VALUE
                call read_value(p, .false., p%stack(i)%scope + 0, 0, -1)
                return
            end if
            k = private_of(p, node, key_position)
            call skip(p, 1)
            p%stack(i)%phase = AT_DONE
            call push_body(p, k, "}", p%stack(i)%scope + 0, p%stack(i)%member + 0)
            return
        end if
        if( section /= 0 ) then
            k = general_value(p, i, path(m)%s)
            p%self_f = .false.
            s = new_scope(p, p%stack(i)%scope + 0, SCOPE_GENERAL, k, path(m)%s)
            p%stack(i)%scope = s
        end if
        k = p%document%get(node, path(m)%s)
        p%stack(i)%standing = k
        stands_f = .false.
        if( k /= 0 ) stands_f = p%document%node(k)%kind == OBJECT_NODE
        ! AN OBJECT, HOWEVER IT IS WRITTEN: '{ }', a table of named rows, a row.
        object_f = brace_f .or. rows /= 0
        if( rows /= 0 .and. p%discard == 0 ) then
            if( p%path(p%stack(i)%member)%row_of == rows ) then
                ! ONE MISTAKE, ONE FAULT: a row stated twice is refused whole.
                call add_fault(p, FAULT_SYNTAX, key_position, "duplicate key '" // key &
                               // "'; the first stands, this one is refused")
                call skip_block(p, "}")
                call end_frame(p, 0)
                return
            end if
            p%path(p%stack(i)%member)%row_of = rows
        end if
        if( section /= 0 .and. object_f ) then
            ! AN OBJECT IN A SECTION ADAPTS THE MEMBERS of the general object of
            ! its name (ruled 2026-12-21): read as a section of that object.
            call skip(p, 1)
            if( .not. stands_f ) k = new_node(p, OBJECT_NODE, key_position)
            p%stack(i)%into  = k
            p%stack(i)%phase = AT_SECTION_OBJECT
            inner  = child_path(p, p%section(section)%owner_path + 0, "k" // path(m)%s)
            around = p%section(section)%around
            inner  = new_section(p, inner, k, p%stack(i)%member + 0, p%section(section)%depth + 0, around, &
                                 merge(.true., .false., p%section(section)%record_f))
            if( rows /= 0 ) then
                call push_row(p, rows, k, p%stack(i)%scope + 0, p%stack(i)%member + 0, inner)
            else
                call push_section_body(p, k, p%stack(i)%scope + 0, p%stack(i)%member + 0, 0, inner)
                p%stack(i + 1)%rows = head
            end if
            return
        end if
        if( p%stack(i)%general_f ) &
            p%path(p%stack(i)%member)%general = merge(STATES_OBJECT, STATES_VALUE, object_f .or. stands_f)
        if( object_f .and. stands_f ) then
            ! FURTHER MEMBERS OF AN OBJECT THAT STANDS: described, not merged.
            call skip(p, 1)
            p%stack(i)%phase = AT_DONE
            if( rows /= 0 ) then
                call push_row(p, rows, k, p%stack(i)%scope + 0, p%stack(i)%member + 0, 0)
            else
                call push_body(p, k, "}", p%stack(i)%scope + 0, p%stack(i)%member + 0)
                p%stack(i + 1)%rows = head
            end if
            return
        end if
        p%stack(i)%phase = AT_VALUE
        if( head /= 0 .and. .not. object_f ) then
            ! THE ROWS STAND IN A LIST, an object each.
            k = new_node(p, LIST_NODE, here(p))
            call skip(p, 1)
            call push_frame(p, FRAME_ROWS, k, p%stack(i)%scope + 0, p%stack(i)%member + 0)
            p%stack(i + 1)%rows = head
        else if( head /= 0 .or. rows /= 0 ) then
            call skip(p, 1)
            k = new_node(p, OBJECT_NODE, here(p))
            if( rows /= 0 ) then
                call push_row(p, rows, k, p%stack(i)%scope + 0, p%stack(i)%member + 0, 0)
            else
                call push_body(p, k, "}", p%stack(i)%scope + 0, p%stack(i)%member + 0)
                p%stack(i + 1)%rows = head
            end if
        else
            call read_value(p, cell /= 0, p%stack(i)%scope + 0, p%stack(i)%member + 0, -1)
        end if
    end subroutine

    ! =========================================================== folded tables
    subroutine skip_block(p, closer_set)
        ! RETURN: nothing; what is left of a faulty entry is stepped over as
        !         'skip_entry' does -- and the '{ }' and '[ ]' it opens, over as
        !         many lines as they take, texts and comments passed over.
        type(Parser), intent(inout) :: p
        character(*), intent(in)    :: closer_set
        integer   :: k, n, depth
        character :: c
        depth = 0
        do while( .not. at_end(p) )
            n = len(p%text); k = p%i_col
            do while( k < n )
                c = p%text(k + 1:k + 1)
                if( c == '"' ) then
                    k = k + 1
                    do while( k < n )
                        if( p%text(k + 1:k + 1) == '"' ) exit
                        if( p%text(k + 1:k + 1) == achar(92) ) then
                            k = k + 2
                        else
                            k = k + 1
                        end if
                    end do
                    k = k + 1
                    cycle
                end if
                if( c == "#" ) exit
                if( c == "/" .and. k + 1 < n ) then
                    if( p%text(k + 2:k + 2) == "/" ) exit
                end if
                if( c == "{" .or. c == "[" ) then
                    depth = depth + 1
                else if( c == "}" .or. c == "]" ) then
                    if( depth == 0 .and. index(closer_set, c) > 0 ) then
                        p%i_col = k
                        return
                    end if
                    depth = depth - 1
                else if( c == "," .and. depth <= 0 ) then
                    p%i_col = k
                    return
                end if
                k = k + 1
            end do
            call skip_line(p)
            if( depth <= 0 ) return
        end do
    end subroutine

    subroutine refused_section(p, rows)
        ! RETURN: nothing; a variant section stands inside the folded table 'rows':
        !         a fault that names the form that adapts it, and the section is
        !         stepped over (README H-86).
        type(Parser), intent(inout) :: p
        integer, intent(in)         :: rows
        character(:), allocatable   :: named
        character                   :: c
        integer                     :: k
        k = p%i_col + 1
        do while( k < len(p%text) )
            c = p%text(k + 1:k + 1)
            if( .not. ((c >= "A" .and. c <= "Z") .or. (c >= "0" .and. c <= "9") .or. c == "_" .or. c == ".") ) exit
            k = k + 1
        end do
        named = p%text(p%i_col + 1:k)
        if( p%rows(rows)%list_f ) then
            call add_fault(p, FAULT_SYNTAX, here(p), "a table holds rows only; a variant adapts the list of rows from " &
                           // "outside, as a whole: '" // named // " { <table> [ ... ]: [ ... ] }'")
        else
            call add_fault(p, FAULT_SYNTAX, here(p), "a table holds rows only; a variant adapts a cell from outside: '" &
                           // named // " { <table> { <row> { <column>: ... } } }'")
        end if
        call skip_block(p, "}]")
    end subroutine

    logical function row_begins(p, bare_f) result(ok_f)
        ! RETURN: .true., what begins at the cursor is the table's next row and no
        !         cell: 'key: [' -- or a bare '[' where 'bare_f' says that no cell
        !         is due: behind a fault, behind the last column; .false., else.
        !         The cursor stays.
        type(Parser), intent(inout) :: p
        logical, intent(in)         :: bare_f
        character(:), allocatable   :: key
        character                   :: c
        integer                     :: line, column, mute, said_n, k
        logical                     :: key_f
        c    = peek(p, 0)
        ok_f = .false.
        if( c == "[" ) then
            ok_f = bare_f
            return
        end if
        if( c == NONE .or. c == NL .or. index("]}@$!~{", c) > 0 ) return
        line = p%i_line; column = p%i_col; mute = p%mute; said_n = p%said_n
        p%mute   = mute + 1
        key_f    = parse_key(p, key)
        p%mute   = mute
        p%said_n = said_n
        k = blank_end(p%text, p%i_col)
        if( key_f .and. k < len(p%text) ) then
            if( p%text(k + 1:k + 1) == ":" ) then
                k = blank_end(p%text, k + 1)
                if( k < len(p%text) ) ok_f = p%text(k + 1:k + 1) == "["
            end if
        end if
        call go_to(p, line, column)
    end function

    pure logical function path_begins(longer, shorter) result(ok_f)
        ! RETURN: .true., the path of 'shorter' is the beginning of the path of
        !         'longer', or the whole of it; .false., else.
        type(CellRecord), intent(in) :: longer, shorter
        integer                      :: i
        ok_f = .false.
        if( size(shorter%path) > size(longer%path) ) return
        do i = 1, size(shorter%path)
            if( .not. same_text(shorter%path(i)%s, longer%path(i)%s) ) return
        end do
        ok_f = .true.
    end function

    function column_refused(cell, column) result(why)
        ! RETURN: why the key of 'cell' is no column beside those of 'column' that
        !         are one; '', it is one.
        type(CellRecord), intent(in) :: cell, column(:)
        character(:), allocatable    :: why
        integer                      :: i, other
        why = ""
        if( .not. cell%quoted_f ) then
            if( same_text(cell%path(1)%s, "given") .or. same_text(cell%path(1)%s, "variants") &
                .or. same_text(cell%path(1)%s, "include") ) then
                why = "'" // cell%key // "' is no column; a key of that name carries quotes: " // '"' // cell%key // '"'
                return
            end if
        end if
        do i = 1, size(cell%path)
            if( len(cell%path(i)%s) > 0 ) cycle
            why = "'" // cell%key // "' is no path: a name is missing beside a dot"
            return
        end do
        do i = 1, size(column)
            if( column(i)%none_f ) cycle
            if( size(column(i)%path) /= size(cell%path) ) cycle
            if( .not. path_begins(column(i), cell) ) cycle
            why = "column '" // cell%key // "' stands twice"
            return
        end do
        ! THE FIRST COLUMN THAT LEADS THROUGH ITS PATH -- or, where none does, the
        ! one whose path is the shortest beginning of it.
        other = 0
        do i = 1, size(column)
            if( column(i)%none_f ) cycle
            if( .not. path_begins(column(i), cell) ) cycle
            other = i
            exit
        end do
        if( other == 0 ) then
            do i = 1, size(column)
                if( column(i)%none_f ) cycle
                if( .not. path_begins(cell, column(i)) ) cycle
                if( other == 0 ) then
                    other = i
                else if( size(column(i)%path) < size(column(other)%path) ) then
                    other = i
                end if
            end do
        end if
        if( other /= 0 ) why = "column '" // cell%key // "' and column '" // column(other)%key // "' state the same member"
    end function

    subroutine after_cell(p, what, brace_f)
        ! RETURN: nothing; the cursor stands past what follows a cell -- or a
        !         column, a row: 'what' -- on its line: a fault where something
        !         stands there that is no ',', comment or ']', the junk stepped
        !         over. 'brace_f': a '}' may stand there, it is its owner's.
        type(Parser), intent(inout) :: p
        character(*), intent(in)    :: what
        logical, intent(in)         :: brace_f
        character(:), allocatable   :: found
        logical                     :: free_f
        found = rest_of_line_free(p, "]")
        if( step_foreign(p) ) then
            found  = rest_of_line_free(p, "]")
            free_f = len(found) == 0
            if( .not. free_f .and. brace_f ) free_f = found == "}"
            if( .not. free_f ) call skip_unquoted(p)
            return
        end if
        free_f = len(found) == 0
        if( .not. free_f .and. brace_f ) free_f = found == "}"
        if( free_f ) return
        call separator_fault(p, what, found)
        p%i_col = blank_end(p%text, p%i_col)
        call skip_unquoted(p)
    end subroutine

    integer function parse_head(p, key) result(rows)
        ! RETURN: the rows of the folded table 'key', its columns read, the cursor
        !         on the '{' or ':' that opens its rows; 0, no table stands here
        !         (fault recorded). A column is a key, written as a key. A COLUMN
        !         THAT IS NONE is a fault, and the rows are read all the same: one
        !         mistake, one fault. Its faults are said only where rows follow:
        !         '[ 1, 2 ]' behind a key is a list whose ':' was forgotten.
        type(Parser), intent(inout)   :: p
        character(*), intent(in)      :: key
        type(CellRecord), allocatable :: column(:), grown(:)
        type(RowsRecord), allocatable :: more(:)
        type(CellRecord)              :: cell
        character(:), allocatable     :: name, why
        type(Position)                :: at
        character                     :: opener
        integer                       :: fault_n, said_n, n, k, m
        logical                       :: quoted_f
        rows    = 0
        fault_n = p%fault_n
        said_n  = p%said_n
        n       = 0
        allocate(column(8))
        call skip(p, 1)
        do
            call skip_blank(p)
            if( step_foreign(p) ) cycle
            if( at_end(p) ) then
                p%fault_n = fault_n
                call add_fault(p, FAULT_SYNTAX, here(p), "unterminated columns of '" // key // "': ']' missing")
                return
            end if
            if( peek(p, 0) == "]" ) then
                call skip(p, 1)
                exit
            end if
            if( n == size(column) ) then
                allocate(grown(2 * n))
                do m = 1, n
                    grown(m) = column(m)
                end do
                call move_alloc(grown, column)
            end if
            at       = here(p)
            quoted_f = peek(p, 0) == '"'
            cell     = CellRecord()
            n        = n + 1
            if( .not. parse_key(p, name) ) then
                cell%none_f = .true.
                column(n)   = cell
                call skip_entry(p, "]")
                cycle
            end if
            call after_cell(p, "a column", .false.)
            cell%key      = name
            cell%quoted_f = quoted_f
            if( quoted_f ) then
                cell%path = [string(name)]
            else
                cell%path = split_dots(name)
            end if
            why = column_refused(cell, column(1:n - 1))
            if( len(why) > 0 ) then
                call add_fault(p, FAULT_SYNTAX, at, why)
                cell%none_f = .true.
            end if
            column(n) = cell
        end do
        k       = blank_end(p%text, p%i_col)
        p%i_col = k
        if( k < len(p%text) ) then
            if( p%text(k + 1:k + 1) == ":" ) then
                k = blank_end(p%text, k + 1)
            else if( p%text(k + 1:k + 1) == "[" ) then
                k = len(p%text)
            end if
        end if
        opener = NONE
        if( k < len(p%text) ) opener = p%text(k + 1:k + 1)
        if( opener /= "{" .and. opener /= "[" ) then
            p%fault_n = fault_n
            call add_fault(p, FAULT_SYNTAX, here(p), "behind the columns of '" // key // "' stand its rows, '{' or ': ['; " &
                           // "a list is written '" // key // ": [ ... ]'")
            return
        end if
        if( n == 0 ) call add_fault(p, FAULT_SYNTAX, here(p), "a table has a column")
        if( p%cell_n + n > size(p%cell) ) then
            allocate(grown(2 * (p%cell_n + n)))
            do m = 1, p%cell_n
                grown(m) = p%cell(m)
            end do
            call move_alloc(grown, p%cell)
        end if
        if( p%rows_n == size(p%rows) ) then
            allocate(more(2 * p%rows_n))
            more(1:p%rows_n) = p%rows(1:p%rows_n)
            call move_alloc(more, p%rows)
        end if
        p%rows_n = p%rows_n + 1
        rows     = p%rows_n
        p%rows(rows)%first   = p%cell_n
        p%rows(rows)%n       = n
        p%rows(rows)%fault_f = p%said_n > said_n
        p%rows(rows)%list_f  = opener == "["
        do m = 1, n
            p%cell(p%cell_n + m) = column(m)
        end do
        p%cell_n = p%cell_n + n
    end function

    subroutine push_row(p, rows, node, outer, path, section)
        ! RETURN: nothing; on top a frame of the cells up to ']' -- the cursor
        !         stands behind the '[' -- as the members of 'node' that the columns
        !         of 'rows' name. A CELL IS READ AS AN ENTRY, its column as the key:
        !         only so does a variant reach it (README H-86). 'section': the one
        !         the row is read in, 0 for none.
        type(Parser), intent(inout) :: p
        integer, intent(in)         :: rows, node, outer, path, section
        type(Position)              :: at
        integer                     :: s, k
        s  = new_scope(p, outer, SCOPE_OBJECT, node)
        k  = new_level(p)
        at = here(p)
        at%column = at%column - 1
        call push_frame(p, FRAME_ROW, node, s, path)
        p%stack(p%stack_n)%rows         = rows
        p%stack(p%stack_n)%key_position = at
        p%stack(p%stack_n)%owner        = node
        p%stack(p%stack_n)%owner_path   = path
        if( section /= 0 ) then
            p%stack(p%stack_n)%owner      = 0
            p%stack(p%stack_n)%owner_path = p%section(section)%owner_path
        end if
        p%stack(p%stack_n)%section = section
        p%stack(p%stack_n)%level   = k
        p%stack(p%stack_n)%fault_f = p%rows(rows)%fault_f
        p%stack(p%stack_n)%line    = p%i_line
    end subroutine

    subroutine row_ended(p, i)
        ! RETURN: nothing; the row of frame 'i' has ended: the cells it lacks are a
        !         fault, where its count is held against it.
        type(Parser), intent(inout) :: p
        integer, intent(in)         :: i
        character(:), allocatable   :: lacking
        integer                     :: rows, m
        rows = p%stack(i)%rows
        if( p%stack(i)%cell_n < p%rows(rows)%n .and. .not. p%stack(i)%fault_f ) then
            lacking = ""
            do m = p%stack(i)%cell_n + 1, p%rows(rows)%n
                if( len(lacking) > 0 ) lacking = lacking // ", "
                lacking = lacking // "'" // p%cell(p%rows(rows)%first + m)%key // "'"
            end do
            call add_fault(p, FAULT_SYNTAX, p%stack(i)%key_position, "the row lacks " // lacking &
                           // "; a cell that holds nothing is written 'null'")
        end if
        call end_frame(p, p%stack(i)%node)
    end subroutine

    subroutine row_step(p, i)
        ! RETURN: nothing; the row of frame 'i' has read on: a cell waits on top, or
        !         the row has ended.
        type(Parser), intent(inout) :: p
        integer, intent(in)         :: i
        integer                     :: rows, cell, into
        logical                     :: lost_f, after_f
        rows    = p%stack(i)%rows
        after_f = .false.
        if( p%stack(i)%phase == AT_READ ) then
            if( p%stack(i)%silent_f ) then
                ! What stands in no column is read into nothing, without a word.
                p%fault_n = p%stack(i)%fault_keep
                p%said_n  = p%stack(i)%said_keep
            else if( p%stack(i)%section /= 0 ) then
                call section_entry_end(p, i)
            end if
            after_f = .true.
        else
            call skip_blank(p)
            if( step_foreign(p) ) return
            if( peek(p, 0) == "]" ) then
                call skip(p, 1)
                call row_ended(p, i)
                return
            end if
            lost_f = .false.
            if( p%i_line > p%stack(i)%line ) &
                lost_f = row_begins(p, p%stack(i)%fault_f .or. p%stack(i)%cell_n >= p%rows(rows)%n)
            if( at_end(p) .or. peek(p, 0) == "}" .or. lost_f ) then
                ! THE NEXT ROW, or what holds the table, begins: the ']' is missing
                ! -- said once, and never where a fault ate it.
                if( .not. (lost_f .and. p%stack(i)%fault_f .and. .not. p%rows(rows)%fault_f) ) &
                    call add_fault(p, FAULT_SYNTAX, p%stack(i)%key_position, "unterminated row: ']' missing")
                if( lost_f ) p%i_col = 0
                p%stack(i)%fault_f = .true.
                call row_ended(p, i)
                return
            end if
            p%stack(i)%said_n     = p%said_n
            p%stack(i)%after_line = p%i_line
            p%stack(i)%after_col  = p%i_col
            p%stack(i)%line       = p%i_line
            p%stack(i)%column     = p%i_col
            cell = 0
            if( p%stack(i)%cell_n < p%rows(rows)%n ) then
                cell = p%rows(rows)%first + p%stack(i)%cell_n + 1
                if( p%cell(cell)%none_f ) cell = 0
            end if
            p%stack(i)%cell     = cell
            p%stack(i)%silent_f = .false.
            if( peek(p, 0) == "@" ) then
                call refused_section(p, rows)
                after_f = .true.
            else if( cell == 0 ) then
                if( p%stack(i)%cell_n >= p%rows(rows)%n .and. .not. p%stack(i)%fault_f ) &
                    call add_fault(p, FAULT_SYNTAX, here(p), "the row has more cells than the table columns (" &
                                   // str(p%rows(rows)%n) // ")")
                p%stack(i)%silent_f   = .true.
                p%stack(i)%fault_keep = p%fault_n
                p%stack(i)%said_keep  = p%said_n
                p%stack(i)%phase      = AT_READ
                call read_value(p, .true., p%stack(i)%scope + 0, 0, -1)
                return
            else
                into = p%stack(i)%node
                if( p%stack(i)%section /= 0 ) then
                    into = p%section(p%stack(i)%section)%body
                    call section_entry_begin(p, i, .false., cell, .false.)
                end if
                p%stack(i)%phase = AT_READ
                call push_entry(p, into, p%stack(i)%scope + 0, p%stack(i)%path + 0, p%stack(i)%owner + 0, &
                                p%stack(i)%owner_path + 0, p%stack(i)%section + 0, p%stack(i)%level + 0)
                p%stack(i + 1)%cell = cell
                return
            end if
        end if
        if( after_f ) then
            p%stack(i)%phase  = AT_BEGIN
            p%stack(i)%cell_n = p%stack(i)%cell_n + 1
            if( p%i_line == p%stack(i)%after_line .and. p%i_col == p%stack(i)%after_col ) then
                call skip(p, 1)
            else if( p%said_n == p%stack(i)%said_n .and. .not. at_end(p) ) then
                call after_cell(p, "a cell", .true.)
            end if
            if( p%said_n > p%stack(i)%said_n ) p%stack(i)%fault_f = .true.
        end if
    end subroutine

    subroutine rows_step(p, i)
        ! RETURN: nothing; the rows of a table that stand in a list, frame 'i', have
        !         read on: a row waits on top, or the list has ended.
        type(Parser), intent(inout) :: p
        integer, intent(in)         :: i
        character(:), allocatable   :: found
        character                   :: c
        integer                     :: list, path, k
        list = p%stack(i)%node
        if( p%stack(i)%phase == AT_READ ) then
            p%document%node(list)%child = [p%document%node(list)%child, p%done]
            p%stack(i)%phase = AT_BEGIN
            if( .not. at_end(p) .and. .not. (p%i_col == 0 .and. p%i_line > p%stack(i)%line) ) then
                found = rest_of_line_free(p, "]")
                if( len(found) > 0 .and. found /= "}" ) then
                    if( foreign_code(p%text, blank_end(p%text, p%i_col)) == 0 ) then
                        call separator_fault(p, "a row", found)
                        p%i_col = blank_end(p%text, p%i_col)
                        call skip_unquoted(p)
                    end if
                end if
            end if
        end if
        call skip_blank(p)
        if( step_foreign(p) ) return
        if( at_end(p) ) then
            call add_fault(p, FAULT_SYNTAX, here(p), "unterminated table: ']' missing")
            call end_frame(p, list)
            return
        end if
        c = peek(p, 0)
        if( c == "}" ) then
            call add_fault(p, FAULT_SYNTAX, here(p), "unterminated table: ']' missing before '}'")
            call end_frame(p, list)
        else if( c == "]" ) then
            call skip(p, 1)
            call end_frame(p, list)
        else if( c == "@" ) then
            call refused_section(p, p%stack(i)%rows + 0)
        else if( c /= "[" ) then
            call add_fault(p, FAULT_SYNTAX, here(p), "a row of a table is written '[ ... ]', a cell per column")
            call skip_block(p, "]")
        else
            call skip(p, 1)
            p%stack(i)%line  = p%i_line
            p%stack(i)%phase = AT_READ
            path = child_path(p, p%stack(i)%path + 0, "i" // str(size(p%document%node(list)%child)))
            k    = new_node(p, OBJECT_NODE, here(p))
            call push_row(p, p%stack(i)%rows + 0, k, p%stack(i)%scope + 0, path, 0)
        end if
    end subroutine

    integer function general_value(p, i, name) result(k)
        ! RETURN: the node of the value that '{name}' names in the section's entry
        !         for 'name' (ruled 2026-12-21): what the object states generally
        !         ABOVE the section (H-23) -- or, where the entry is read in the
        !         general key's place, the value standing there; 0, none.
        type(Parser), intent(in) :: p
        integer, intent(in)      :: i
        character(*), intent(in) :: name
        integer                  :: s
        if( p%self_f ) then
            if( same_text(p%self_key, name) ) then
                k = p%self_node
                return
            end if
        end if
        k = p%stack(i)%owner
        if( k == 0 ) then
            ! An object in a section: its general object is the value the
            ! enclosing entry names, the innermost in scope.
            s = p%stack(i)%scope
            do while( s /= 0 )
                if( p%scope(s)%kind == SCOPE_GENERAL ) exit
                s = p%scope(s)%outer
            end do
            if( s /= 0 ) k = p%scope(s)%object
            if( k == 0 ) return
        end if
        if( p%document%node(k)%kind /= OBJECT_NODE ) then
            k = 0
            return
        end if
        k = p%document%get(k, name)
    end function

    subroutine overridden(p, i)
        ! RETURN: nothing; the general statement of the entry of frame 'i' is read
        !         into nothing, and, where it states its key the first time, THE
        !         ENTRY OF THE DEEPEST SECTION THAT APPLIES IS READ HERE, with the
        !         scope of this place: every relation below sees the variant's value
        !         (README H-73). Its faults were said where the section stands; here
        !         it is read without a word, '{name}' standing for the general value.
        type(Parser), intent(inout) :: p
        integer, intent(in)         :: i
        type(PathRecord)            :: r
        integer                     :: held, m, section, level, node
        p%discard = p%discard - 1
        r = p%path(p%stack(i)%member)
        if( r%applied_f ) then
            call end_frame(p, 0)
            return
        end if
        p%path(p%stack(i)%member)%applied_f = .true.
        ! THE GENERAL VALUE: the statement just read into nothing holds it, perhaps
        ! down a path.
        held = p%stack(i)%into
        do m = 1, p%stack(i)%name_n
            if( p%document%node(held)%kind /= OBJECT_NODE ) then
                held = 0
            else
                held = p%document%get(held, p%stack(i)%name(m)%s)
            end if
            if( held == 0 ) exit
        end do
        p%stack(i)%after_line = p%i_line
        p%stack(i)%after_col  = p%i_col
        p%stack(i)%around     = p%around_at
        p%stack(i)%phase      = AT_PICKED
        call go_to(p, r%pick_line, r%pick_col)
        p%around_at = r%pick_around
        p%self_f    = .true.
        p%self_key  = p%stack(i)%name(p%stack(i)%name_n)%s
        p%self_node = held
        p%mute      = p%mute + 1
        node    = p%stack(i)%node
        section = new_section(p, p%stack(i)%path + 0, node, r%pick_body, r%pick_depth, r%pick_around, .false.)
        level   = new_level(p)
        call push_entry(p, node, p%stack(i)%scope + 0, r%pick_body, node, p%stack(i)%path + 0, section, level)
        p%stack(i + 1)%cell = r%pick_cell
    end subroutine

    ! ======================================= the variant sections, the declaration
    pure function namespace_of(name) result(text)
        ! RETURN: what stands before the last dot of the variant's name; all of it,
        !         where it has none.
        character(*), intent(in)  :: name
        character(:), allocatable :: text
        integer                   :: k
        k = index(name, ".", back=.true.)
        if( k == 0 ) then
            text = name
        else
            text = name(:k - 1)
        end if
    end function

    pure integer function variant_name_length(text, i) result(n)
        ! RETURN: the number of letters, digits and '_' that stand from the 0-based
        !         'i' on.
        character(*), intent(in) :: text
        integer, intent(in)      :: i
        n = 0
        if( i >= len(text) ) return
        n = verify(text(i + 1:), "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_") - 1
        if( n < 0 ) n = len(text) - i
    end function

    pure integer function variant_path_length(text, i) result(n)
        ! RETURN: the length of the names parted by dots that stand from the 0-based
        !         'i' on -- of 'OS.WINDOWS' in 'OS.WINDOWS {'; 0 where none does.
        character(*), intent(in) :: text
        integer, intent(in)      :: i
        integer                  :: more
        n = variant_name_length(text, i)
        if( n == 0 ) return
        do
            if( i + n >= len(text) ) return
            if( text(i + n + 1:i + n + 1) /= "." ) return
            more = variant_name_length(text, i + n + 1)
            if( more == 0 ) return
            n = n + 1 + more
        end do
    end function

    pure function at_list(names, namespace) result(text)
        ! RETURN: the variants among 'names' -- no namespace alone; with
        !         'namespace', of that one --, '@' before each, ', ' between them.
        type(string), intent(in)           :: names(:)
        character(*), intent(in), optional :: namespace
        character(:), allocatable          :: text
        integer                            :: k
        text = ""
        do k = 1, size(names)
            if( index(names(k)%s, ".") == 0 ) cycle
            if( present(namespace) ) then
                if( .not. same_text(namespace_of(names(k)%s), namespace) ) cycle
            end if
            if( len(text) > 0 ) text = text // ", "
            text = text // "@" // names(k)%s
        end do
    end function

    pure logical function among_f(names, name)
        ! RETURN: .true., 'name' is one of 'names'.
        type(string), intent(in) :: names(:)
        character(*), intent(in) :: name
        integer                  :: k
        among_f = .true.
        do k = 1, size(names)
            if( same_text(names(k)%s, name) ) return
        end do
        among_f = .false.
    end function

    subroutine section_word(p, word)
        ! RETURN: nothing; 'word' is the variant named at the cursor, which stands
        !         behind its '@', '' where none is; it is stepped over, and the blanks
        !         behind it.
        type(Parser), intent(inout)            :: p
        character(:), allocatable, intent(out) :: word
        integer                                :: n
        n    = variant_path_length(p%text, p%i_col)
        word = p%text(min(p%i_col + 1, len(p%text) + 1):p%i_col + n)
        p%i_col = blank_end(p%text, p%i_col + n)
    end subroutine

    function section_wrong(p, word, level) result(text)
        ! RETURN: what is wrong with a section for the variant 'word' at this place;
        !         '', nothing.
        type(Parser), intent(in)  :: p
        character(*), intent(in)  :: word
        integer, intent(in)       :: level
        character(:), allocatable :: text, namespace, full, outer
        integer                   :: k, s
        text = ""
        if( len(word) == 0 ) then
            text = "'@' alone names no variant: a section is '@<NAMESPACE>.<VARIANT> { ... }'"
            return
        end if
        namespace = namespace_of(word)
        if( same_text(namespace, word) ) then
            full = ""
            do k = 1, size(p%declared)
                s = len(p%declared(k)%s) - len(word)
                if( s < 1 ) cycle
                if( p%declared(k)%s(s:) /= "." // word ) cycle
                if( len(full) > 0 ) full = full // " or "
                full = full // "'@" // p%declared(k)%s // "'"
            end do
            if( len(full) == 0 ) full = "'@<NAMESPACE>." // word // "'"
            text = "'@" // word // "' names no variant: a section names a variant with its namespace, " // full
            return
        end if
        if( .not. among_f(p%declared, word) ) then
            full = at_list(p%declared, namespace)
            if( len(full) > 0 ) then
                text = "'@" // word // "' is not declared; '" // namespace // "' has " // full
            else
                text = "'@" // word // "' is not declared: 'variants [ ... ]' above declares no namespace '" // namespace // "'"
            end if
            return
        end if
        s = p%level(level)
        do while( s /= 0 )
            if( p%level_section(s)%next == 0 ) exit
            s = p%level_section(s)%next
        end do
        if( s /= 0 ) then
            if( .not. same_text(namespace_of(p%level_section(s)%word), namespace) ) then
                text = "'@" // word // "' stands beside '@" // p%level_section(s)%word &
                       // "': the sections of one level select within one namespace"
                return
            end if
        end if
        if( of_level(p, level, word) /= 0 ) then
            text = "'@" // word // "' stands twice at this level"
            return
        end if
        k = p%around_at
        do while( k /= 0 )
            outer = p%around(k)%word
            if( same_text(root_of(outer), root_of(word)) ) then
                if( .not. starts_with(word, outer // ".") ) text = "'@" // word // "' inside '@" // outer // "' can never apply"
                return
            end if
            k = p%around(k)%outer
        end do
    contains
        pure function root_of(name) result(first)
            ! RETURN: what stands before the first dot of 'name'.
            character(*), intent(in)  :: name
            character(:), allocatable :: first
            integer                   :: dot
            dot = index(name, ".")
            if( dot == 0 ) dot = len(name) + 1
            first = name(:dot - 1)
        end function
    end function

    function relation_wrong(p, word, level, base) result(text)
        ! RETURN: what is wrong with the relation of a section for 'word' to 'base';
        !         '', nothing.
        type(Parser), intent(in)  :: p
        character(*), intent(in)  :: word, base
        integer, intent(in)       :: level
        character(:), allocatable :: text
        text = ""
        if( len(base) == 0 ) then
            text = "'@" // word // " :' relates to a section: '@" // word // " : @<NAMESPACE>.<VARIANT> { ... }'"
        else if( .not. same_text(namespace_of(base), namespace_of(word)) ) then
            text = "'@" // base // "' lies in another namespace than '@" // word &
                   // "': a variant relates to one of its own namespace"
        else if( of_level(p, level, base) == 0 ) then
            text = "'@" // word // " : @" // base // "': no section '@" // base &
                   // "' stands above at this level; a variant relates to one stated before it"
        end if
    end function

    subroutine section_begin(p, i)
        ! RETURN: nothing; the head of the variant section '@NAMESPACE.NAME { ... }'
        !         at the cursor is read: the frame 'i' has ended (fault recorded), or
        !         waits to read its bodies. It applies where its variant is read for
        !         and every section around it applies; every section is read for its
        !         faults in every reading (README H-70 .. H-74).
        type(Parser), intent(inout) :: p
        integer, intent(in)         :: i
        character(:), allocatable   :: word, base, wrong
        type(Position)              :: base_at
        integer                     :: level, member
        logical                     :: base_f, applies, foreign_f
        level = p%stack(i)%level
        p%stack(i)%key_position = here(p)
        call skip(p, 1)
        foreign_f = step_foreign(p)
        call section_word(p, word)
        if( step_foreign(p) ) foreign_f = .true.
        ! A VARIANT RELATION (ruled 2026-12-21): '@OS.MACOS : @OS.BSD { ... }' -- here
        ! MACOS reads as BSD does, and as its own entries say.
        base   = ""
        base_f = peek(p, 0) == ":"
        if( base_f ) then
            p%i_col = blank_end(p%text, p%i_col + 1)
            if( step_foreign(p) ) foreign_f = .true.
            base_at = here(p)
            if( peek(p, 0) == "@" ) then
                call skip(p, 1)
                call section_word(p, base)
            end if
            if( step_foreign(p) ) foreign_f = .true.
        end if
        if( peek(p, 0) /= "{" ) then
            if( len(word) == 0 ) word = "<NAMESPACE>.<VARIANT>"
            if( .not. foreign_f ) &
                call add_fault(p, FAULT_SYNTAX, here(p), "a variant section is written '@" // word // " { ... }'")
            call skip_entry(p, "}")
            call end_frame(p, 0)
            return
        end if
        call skip(p, 1)
        p%stack(i)%after_line = p%i_line
        p%stack(i)%after_col  = p%i_col
        member = child_path(p, p%stack(i)%path + 0, "@" // word)
        p%stack(i)%member = member
        applies = .false.
        wrong   = section_wrong(p, word, level)
        if( len(wrong) > 0 ) then
            call add_fault(p, FAULT_SYNTAX, p%stack(i)%key_position, wrong)
        else
            if( base_f ) then
                wrong = relation_wrong(p, word, level, base)
                if( len(wrong) > 0 ) then
                    call add_fault(p, FAULT_SYNTAX, base_at, wrong)
                    base = ""
                end if
            end if
            ! THE SECTIONS IT RELATES TO apply here as well, beneath it, in the
            ! reading that picks.
            if( len(base) > 0 ) p%stack(i)%base = of_level(p, level, base)
            call add_level_section(p, level, word, member, base)
            if( .not. among_f(p%seen, word) ) call push(p%seen, word)
            applies = p%discard == 0 .and. among_f(p%name, word)
            if( p%around_at /= 0 ) applies = applies .and. p%around(p%around_at)%applies
            if( applies ) then
                if( .not. among_f(p%triggered, word) ) call push(p%triggered, word)
            end if
        end if
        if( .not. applies .or. p%apply_f ) p%stack(i)%base = 0
        p%around_at = new_around(p, p%around_at + 0, word, applies)
        p%stack(i)%phase = AT_BASE
    end subroutine

    subroutine section_step(p, i)
        ! RETURN: nothing; the section of frame 'i' has gone on: a body waits on top
        !         -- of one it relates to, read again in silence, picking, each a step
        !         shallower than the one that names it; then its own -- or it has
        !         ended.
        type(Parser), intent(inout) :: p
        integer, intent(in)         :: i
        type(LevelSection)          :: s
        integer                     :: a, body, into, depth, section
        if( p%stack(i)%phase == AT_BEGIN ) then
            call section_begin(p, i)
            return
        end if
        a = p%around_at
        if( p%stack(i)%phase == AT_BODY ) then
            p%around_at = p%around(a)%outer
            call end_frame(p, 0)
            return
        end if
        if( p%stack(i)%base_k > 0 ) p%mute = p%mute - 1
        body  = new_node(p, OBJECT_NODE, p%stack(i)%key_position)
        depth = 1000 * p%around(a)%depth
        if( p%stack(i)%base /= 0 ) then
            s = p%level_section(p%stack(i)%base)
            p%stack(i)%base = 0
            if( len(s%base) > 0 ) p%stack(i)%base = of_level(p, p%stack(i)%level + 0, s%base)
            p%stack(i)%base_k = p%stack(i)%base_k + 1
            into    = new_node(p, OBJECT_NODE, p%stack(i)%key_position)
            section = new_section(p, p%stack(i)%owner_path + 0, into, s%body_path, depth - p%stack(i)%base_k, a, .true.)
            call go_to(p, s%line, s%column)
            p%mute = p%mute + 1
            call push_section_body(p, body, p%stack(i)%scope + 0, s%body_path, p%stack(i)%owner + 0, section)
            return
        end if
        call go_to(p, p%stack(i)%after_line, p%stack(i)%after_col)
        p%stack(i)%phase = AT_BODY
        section = new_section(p, p%stack(i)%owner_path + 0, body, p%stack(i)%member + 0, depth, a, &
                              p%around(a)%applies .and. .not. p%apply_f)
        call push_section_body(p, body, p%stack(i)%scope + 0, p%stack(i)%member + 0, p%stack(i)%owner + 0, section)
    end subroutine

    subroutine declaration(p, key_position, top_f)
        ! RETURN: nothing; 'variants [ ... ]' is read at the cursor (behind the key)
        !         -- a tree of names, '@' before each namespace -- into the declared
        !         variants where it is the text's one declaration at its outermost
        !         level ('top_f'); read for its faults alone, else (README H-70).
        type(Parser), intent(inout) :: p
        type(Position), intent(in)  :: key_position
        logical, intent(in)         :: top_f
        ! THE LISTS OPEN: what the innermost declares members of -- a path, '' the
        ! outermost; '-', the name was refused, and so is what its '[' holds.
        type(string), allocatable   :: open_list(:)
        character(:), allocatable   :: word, last, bare
        type(Position)              :: at, bare_at
        character                   :: c
        integer                     :: n, behind
        logical                     :: keep_f, last_f, at_f, foreign_f
        if( peek(p, 0) == ":" ) then
            p%i_col   = blank_end(p%text, p%i_col + 1)
            foreign_f = step_foreign(p)
        end if
        if( peek(p, 0) /= "[" ) then
            call add_fault(p, FAULT_SYNTAX, key_position, "'variants' declares the variants of a text: " &
                                                          // "'variants [ @OS [ WINDOWS, LINUX ] ]'")
            call skip_entry(p, "}")
            return
        end if
        keep_f = top_f .and. .not. p%declared_f
        if( .not. top_f ) then
            call add_fault(p, FAULT_SYNTAX, key_position, "'variants' is declared at the outermost level of a text")
        else if( p%declared_f ) then
            call add_fault(p, FAULT_SYNTAX, key_position, "'variants' is declared once in a text")
        end if
        if( keep_f ) p%declared_f = .true.
        call skip(p, 1)
        open_list = [string("")]
        last_f = .false.                       ! a name was just read ...
        last   = "-"                           ! ... which declares this path
        bare   = ""                            ! a namespace whose '[' has not come yet
        do
            call skip_blank(p)
            if( step_foreign(p) ) cycle
            c  = peek(p, 0)
            at = here(p)
            if( len(bare) > 0 .and. c /= NONE .and. c /= "[" ) &
                call add_fault(p, FAULT_SYNTAX, bare_at, "'@" // bare // "' declares no variant: '@" // bare // " [ <NAME>, ... ]'")
            bare = ""
            if( c == NONE ) then
                call add_fault(p, FAULT_SYNTAX, at, "unterminated declaration: ']' missing")
                return
            else if( c == "]" ) then
                call skip(p, 1)
                open_list = open_list(:size(open_list) - 1)
                if( size(open_list) == 0 ) return
                last_f = .false.
                cycle
            else if( c == "[" ) then
                call skip(p, 1)
                if( .not. last_f ) then
                    call add_fault(p, FAULT_SYNTAX, at, "'[' follows a name: '<NAME> [ ... ]'")
                    last = "-"
                end if
                call push(open_list, last)
                last_f = .false.
                cycle
            end if
            at_f = c == "@"
            if( at_f ) then
                call skip(p, 1)
                foreign_f = step_foreign(p)
            end if
            n = variant_name_length(p%text, p%i_col)
            if( n == 0 ) then
                call add_fault(p, FAULT_SYNTAX, at, what_it_is(strip(character_at(p%text, p%i_col))) // " cannot stand in " &
                                                    // "'variants [ ... ]'")
                call skip(p, max(1, len(character_at(p%text, p%i_col))))
                last_f = .false.
                cycle
            end if
            word = p%text(p%i_col + 1:p%i_col + n)
            call skip(p, n)
            last_f = .true.
            last   = declared_name(p, open_list(size(open_list))%s, word, at_f, keep_f, at)
            if( .not. same_text(last, "-") .and. size(open_list) == 1 ) then
                bare    = word
                bare_at = at
            end if
            behind  = p%i_col
            p%i_col = blank_end(p%text, p%i_col)
            c       = peek(p, 0)
            if( c == NONE .or. c == NL .or. index(",[]", c) > 0 .or. comment_at(p%text, p%i_col) &
                .or. foreign_code(p%text, p%i_col) /= 0 ) then
                p%i_col = behind
                cycle
            end if
            call add_fault(p, FAULT_SYNTAX, at, "after a name stands ',', '[', ']' or the line's end, not " &
                                                // what_it_is(character_at(p%text, p%i_col)))
            call skip_unquoted(p)
        end do
    end subroutine

    function declared_name(p, of, word, at_f, keep_f, at) result(path)
        ! RETURN: the path that 'word' declares as a member of 'of'; '-', it is
        !         written wrongly (fault recorded) or stands in a list already
        !         refused.
        type(Parser), intent(inout) :: p
        character(*), intent(in)    :: of, word
        logical, intent(in)         :: at_f, keep_f
        type(Position), intent(in)  :: at
        character(:), allocatable   :: path
        path = "-"
        if( same_text(of, "-") ) return
        if( scan(word, "abcdefghijklmnopqrstuvwxyz") > 0 ) then
            call add_fault(p, FAULT_SYNTAX, at, "'" // word // "': a variant is written in capitals, digits and '_'")
        else if( len(of) == 0 .and. .not. at_f ) then
            call add_fault(p, FAULT_SYNTAX, at, "'" // word // "': a namespace is written '@" // word // "'")
        else if( len(of) > 0 .and. at_f ) then
            call add_fault(p, FAULT_SYNTAX, at, "'@" // word // "': a member is written without '@'")
        else
            path = word
            if( len(of) > 0 ) path = of // "." // word
            if( .not. keep_f ) return
            if( among_f(p%own, path) ) then
                call add_fault(p, FAULT_SYNTAX, at, "'@" // path // "' is declared twice")
                return
            end if
            call push(p%own, path)
            ! A NAME A TABLE HANDED IN DECLARES TOO is the same name: the
            ! declarations meet, they do not collide.
            if( .not. among_f(p%declared, path) ) call push(p%declared, path)
        end if
    end function

    logical function value_missing_f(text, i)
        ! RETURN: .true., nothing but blanks, a comment, or a ',', '}' or ']'
        !         follows the 0-based 'i' of 'text': a binder stands without
        !         its value; .false. else.
        character(*), intent(in) :: text
        integer, intent(in)      :: i
        integer                  :: k
        k = blank_end(text, i)
        value_missing_f = .true.
        if( k >= len(text) ) return
        if( index(",}]", text(k + 1:k + 1)) > 0 .or. comment_at(text, k) ) return
        value_missing_f = .false.
    end function

    pure function split_dots(key) result(path)
        ! RETURN: the names of 'key', cut at every dot.
        character(*), intent(in)  :: key
        type(string), allocatable :: path(:)
        integer                   :: from, k
        allocate(path(0))
        from = 1
        do k = 1, len(key)
            if( key(k:k) /= "." ) cycle
            call push(path, key(from:k - 1))
            from = k + 1
        end do
        call push(path, key(from:))
    end function

    integer function private_of(p, object, at) result(k)
        ! RETURN: the position of the 'given { }' block of the object
        !         'object' -- made where none stands.
        type(Parser), intent(inout) :: p
        integer, intent(in)         :: object
        type(Position), intent(in)  :: at
        k = p%document%node(object)%private_keys
        if( k /= 0 ) return
        k = new_node(p, OBJECT_NODE, at)
        p%document%node(object)%private_keys = k
    end function

    integer function member_object(p, object, name, quoted_f, key, key_position) result(k)
        ! RETURN: the position of the object the member 'name' of 'object'
        !         holds -- made, and empty, where none stands yet; 0, it
        !         stands and holds no object: the path 'key' cannot describe
        !         a member of it (fault recorded).
        type(Parser), intent(inout) :: p
        integer, intent(in)         :: object
        character(*), intent(in)    :: name, key
        logical, intent(in)         :: quoted_f
        type(Position), intent(in)  :: key_position
        if( name == "given" .and. len(name) == 5 .and. .not. quoted_f ) then
            k = private_of(p, object, key_position)
            return
        end if
        k = p%document%get(object, name)
        if( k == 0 ) then
            k = new_node(p, OBJECT_NODE, key_position)
            p%document%node(k)%key          = name
            p%document%node(k)%key_position = key_position
            p%document%node(object)%child   = [p%document%node(object)%child, k]
        else if( p%document%node(k)%kind /= OBJECT_NODE ) then
            call add_fault(p, FAULT_SYNTAX, key_position, "'" // name // "' holds " // kind_text(p%document%node(k)) &
                                                          // "; '" // key // "' cannot describe a member of it")
            k = 0
        end if
    end function

    function rest_of_line_free(p, closer) result(found)
        ! RETURN: '', what follows a value on its line is a ',', the line's
        !         end, a comment, or 'closer'; else the character standing
        !         there. A BLANK NEVER SEPARATES (intend/61 o-10, ruled
        !         2026-12-19).
        type(Parser), intent(in)  :: p
        character, intent(in)     :: closer
        character(:), allocatable :: found
        integer                   :: k
        found = ""
        k = blank_end(p%text, p%i_col)
        if( k >= len(p%text) ) return
        if( index("#,", p%text(k + 1:k + 1)) > 0 .or. comment_at(p%text, k) ) return
        if( p%text(k + 1:k + 1) == closer ) return
        found = character_at(p%text, k)
    end function

    subroutine separator_fault(p, what, found)
        ! RETURN: nothing; "after <what> stands ',' or the line's end, not
        !         ..." recorded where the stray text begins.
        type(Parser), intent(inout) :: p
        character(*), intent(in)    :: what, found
        type(Position)              :: at
        at = place(p, blank_end(p%text, p%i_col))
        call add_fault(p, FAULT_SYNTAX, at, "after " // what // " stands ',' or the line's end, not " // what_it_is(found))
    end subroutine

    subroutine nothing_read(document)
        ! RETURN: nothing; 'document' is the empty one -- its root an object
        !         without an entry: what a reading leaves that did not reach
        !         the text's end.
        type(HwuconDocument), intent(out) :: document
        allocate(document%node(1), document%variants(0))
        document%node_n       = 1
        document%root         = 1
        document%node(1)%kind = OBJECT_NODE
        allocate(document%node(1)%child(0))
    end subroutine

    subroutine one_fault(fault_list, kind, file, at, message)
        ! RETURN: nothing; 'fault_list' holds the one fault that is described.
        type(ParseFault), allocatable, intent(out) :: fault_list(:)
        integer, intent(in)                        :: kind
        character(*), intent(in)                   :: file, message
        type(Position), intent(in)                 :: at
        allocate(fault_list(1))
        fault_list(1)%kind     = kind
        fault_list(1)%file     = file
        fault_list(1)%position = at
        fault_list(1)%message  = message
    end subroutine

    subroutine decoded(source, text, what, at)
        ! RETURN: nothing; 'text' is the bytes 'source' as UTF-8, read as their
        !         byte order mark says -- UTF-16 of either order behind its
        !         mark, else UTF-8, its mark dropped --, and 'what' is ''.
        !         Else 'what' names what they are not, 'UTF-8' or 'UTF-16', and
        !         'at' is the place of the first byte that does not fit.
        character(*), intent(in)               :: source
        character(:), allocatable, intent(out) :: text, what
        type(Position), intent(out)            :: at
        integer, parameter :: LEAST(4) = [0, 128, 2048, 65536]
        character(:), allocatable :: out
        integer :: i, n, k, m, code, lead, length, low, step
        logical :: wide_f, big_f, cr_f, bad_f
        n      = len(source)
        i      = 1
        wide_f = .false.; big_f = .false.; cr_f = .false.
        if( n >= 2 ) then
            wide_f = (iachar(source(1:1)) == 255 .and. iachar(source(2:2)) == 254) &
                     .or. (iachar(source(1:1)) == 254 .and. iachar(source(2:2)) == 255)
            big_f  = wide_f .and. iachar(source(1:1)) == 254
        end if
        if( wide_f ) then
            i = 3
        else if( n >= 3 ) then
            if( source(1:3) == achar(239) // achar(187) // achar(191) ) i = 4
        end if
        allocate(character(2 * n + 4) :: out)
        m    = 0
        at   = Position(1, 1)
        what = ""
        do while( i <= n )
            bad_f = .false.
            if( wide_f ) then
                step = 2
                if( i + 1 > n ) then
                    bad_f = .true.
                else
                    code = unit_at(i)
                    if( code >= 55296 .and. code <= 57343 ) then
                        bad_f = code > 56319 .or. i + 3 > n
                        if( .not. bad_f ) then
                            low   = unit_at(i + 2)
                            bad_f = low < 56320 .or. low > 57343
                            code  = 65536 + (code - 55296) * 1024 + (low - 56320)
                            step  = 4
                        end if
                    end if
                end if
            else
                lead = iachar(source(i:i))
                if(      lead < 128 )            then; length = 1; code = lead
                else if( iand(lead, 224) == 192 ) then; length = 2; code = iand(lead, 31)
                else if( iand(lead, 240) == 224 ) then; length = 3; code = iand(lead, 15)
                else if( iand(lead, 248) == 240 ) then; length = 4; code = iand(lead, 7)
                else;                                   length = 1; bad_f = .true.
                end if
                step = length
                if( .not. bad_f .and. i + length - 1 > n ) bad_f = .true.
                if( .not. bad_f ) then
                    do k = 1, length - 1
                        if( iand(iachar(source(i + k:i + k)), 192) /= 128 ) bad_f = .true.
                        code = code * 64 + iand(iachar(source(i + k:i + k)), 63)
                    end do
                    if( code < LEAST(length) .or. code > 1114111 .or. (code >= 55296 .and. code <= 57343) ) bad_f = .true.
                end if
            end if
            if( bad_f ) then
                what = merge("UTF-16", "UTF-8 ", wide_f)
                what = trim(what)
                text = ""
                return
            end if
            if( wide_f ) then
                call put(code)
            else
                out(m + 1:m + step) = source(i:i + step - 1)
                m = m + step
            end if
            if( code == 10 .and. cr_f ) then
                continue
            else if( code == 10 .or. code == 13 ) then
                at = Position(at%line + 1, 1)
            else
                at%column = at%column + 1
            end if
            cr_f = code == 13
            i    = i + step
        end do
        text = out(1:m)
    contains
        integer function unit_at(k) result(u)
            ! RETURN: the unit of UTF-16 at the byte 'k' of the source.
            integer, intent(in) :: k
            if( big_f ) then
                u = iachar(source(k:k)) * 256 + iachar(source(k + 1:k + 1))
            else
                u = iachar(source(k + 1:k + 1)) * 256 + iachar(source(k:k))
            end if
        end function

        subroutine put(c)
            ! RETURN: nothing; the code point stands at the text's end in UTF-8.
            integer, intent(in) :: c
            if( c < 128 ) then
                out(m + 1:m + 1) = achar(c); m = m + 1
            else if( c < 2048 ) then
                out(m + 1:m + 2) = achar(192 + c / 64) // achar(128 + iand(c, 63)); m = m + 2
            else if( c < 65536 ) then
                out(m + 1:m + 3) = achar(224 + c / 4096) // achar(128 + iand(c / 64, 63)) // achar(128 + iand(c, 63)); m = m + 3
            else
                out(m + 1:m + 4) = achar(240 + c / 262144) // achar(128 + iand(c / 4096, 63)) &
                                   // achar(128 + iand(c / 64, 63)) // achar(128 + iand(c, 63)); m = m + 4
            end if
        end subroutine
    end subroutine

    subroutine source_lines(text, line_list)
        ! RETURN: nothing; 'line_list' is the lines of 'text', numbered from 1:
        !         EVERY LINE END IS ONE (ruled 2026-12-20) -- CR LF, CR, LF.
        character(*), intent(in)                   :: text
        type(SourceLine), allocatable, intent(out) :: line_list(:)
        integer :: i, n, begin, k
        n = 1
        do i = 1, len(text)
            if( text(i:i) == achar(10) ) then
                n = n + 1
            else if( text(i:i) == achar(13) ) then
                if( i == len(text) ) then
                    n = n + 1
                else if( text(i + 1:i + 1) /= achar(10) ) then
                    n = n + 1
                end if
            end if
        end do
        allocate(line_list(n))
        k = 1; begin = 1; i = 1
        do while( i <= len(text) )
            if( text(i:i) == achar(10) .or. text(i:i) == achar(13) ) then
                line_list(k)%text = text(begin:i - 1)
                line_list(k)%line = k
                if( text(i:i) == achar(13) .and. i < len(text) ) then
                    if( text(i + 1:i + 1) == achar(10) ) i = i + 1
                end if
                k = k + 1; begin = i + 1
            end if
            i = i + 1
        end do
        line_list(k)%text = text(begin:)
        line_list(k)%line = k
    end subroutine

    subroutine parse_text(source, file, document, fault_list, reading)
        ! RETURN: nothing; 'document' holds the tree -- 'document%root' the
        !         object of every entry of the outermost level, possibly none
        !         -- and 'fault_list' every fault found, none on a clean
        !         parse. 'file' names the file in the faults; nothing is opened
        !         by it. 'reading', where present, says what the text is read
        !         for, and its 'triggered' and 'seen' are filled in.
        !         THE DOCUMENT IS EMPTY where the reading did not reach the
        !         text's end: the bytes are no text; 'reading' names no
        !         variant, two of one namespace, or one that neither the text
        !         nor a symbol table handed in declares (one fault of the kind
        !         FAULT_READING, at no place); or the room for faults is full.
        !         A text that declares nothing reads as it stands, whatever is
        !         named.
        !
        ! 'source' IS THE BYTES OF A TEXT FILE (README H-67, H-84): UTF-8, with
        ! or without its mark, or UTF-16 behind its mark; a line ends by LF, CR
        ! LF or CR.
        !
        ! THE ROOM FOR FAULTS, 'reading%fault_max' (intend/67 o-17): the reading
        ! gives the first N faults and no document where the text has that
        ! many. FORTRAN READS TO THE END AND THEN CUTS: a table's faults are
        ! taken back where its text is read a second time.
        character(*), intent(in)                    :: source
        character(*), intent(in)                    :: file
        type(HwuconDocument), intent(out)            :: document
        type(ParseFault), allocatable, intent(out)  :: fault_list(:)
        type(HwuconReading), intent(inout), optional :: reading
        type(HwuconReading)           :: none_named
        type(SourceLine), allocatable :: line_list(:)
        type(ParseFault), allocatable :: found(:)
        character(:), allocatable     :: text, what, error
        type(Position)                :: at
        integer                       :: room
        call decoded(source, text, what, at)
        if( len(what) > 0 ) then
            call nothing_read(document)
            call one_fault(fault_list, FAULT_SYNTAX, file, at, "no " // what // " stands here")
            return
        end if
        call source_lines(text, line_list)
        room = 0
        if( present(reading) ) then
            call parse_lines(line_list, file, reading, document, found, error)
            room = reading%fault_max
        else
            call parse_lines(line_list, file, none_named, document, found, error)
        end if
        if( len(error) > 0 ) then
            call nothing_read(document)
            call one_fault(fault_list, FAULT_READING, file, Position(0, 0), error)
        else if( room > 0 .and. size(found) >= room ) then
            call nothing_read(document)
            fault_list = found(1:room)
        else
            call move_alloc(found, fault_list)
        end if
    end subroutine

    subroutine parse_unit(unit, file, document, fault_list, reading)
        ! RETURN: nothing; as 'parse' of a text: of the bytes the unit holds
        !         from where it stands to its end; it stays open. Open it
        !         'access = "stream", form = "unformatted"'.
        integer, intent(in)                         :: unit
        character(*), intent(in)                    :: file
        type(HwuconDocument), intent(out)            :: document
        type(ParseFault), allocatable, intent(out)  :: fault_list(:)
        type(HwuconReading), intent(inout), optional :: reading
        character(:), allocatable :: text, grown
        character                 :: byte
        integer                   :: n, status
        allocate(character(4096) :: text)
        n = 0
        do
            read(unit, iostat = status) byte
            if( status /= 0 ) exit
            if( n == len(text) ) then
                allocate(character(2 * n) :: grown)
                grown(1:n) = text
                call move_alloc(grown, text)
            end if
            n = n + 1
            text(n:n) = byte
        end do
        call parse_text(text(1:n), file, document, fault_list, reading)
    end subroutine

    subroutine parse_lines(line_list, file, reading, document, fault_list, error)
        ! RETURN: nothing; the lines read for 'reading', whose 'triggered' and
        !         'seen' are filled in; 'error' is ''. Else 'error' says why
        !         the text cannot be read so: 'reading' names no variant, two
        !         of one namespace, or one that neither the text nor a symbol
        !         table handed in declares.
        type(SourceLine), intent(in)               :: line_list(:)
        character(*), intent(in)                   :: file
        type(HwuconReading), intent(inout)          :: reading
        type(HwuconDocument), intent(out)           :: document
        type(ParseFault), allocatable, intent(out) :: fault_list(:)
        character(:), allocatable, intent(out)     :: error
        type(Parser)                               :: p
        integer                                    :: i
        logical                                    :: picked_f
        allocate(fault_list(0), document%variants(0))
        if( allocated(reading%triggered) ) deallocate(reading%triggered)
        if( allocated(reading%seen) )      deallocate(reading%seen)
        allocate(reading%triggered(0), reading%seen(0), p%name(0), p%seen(0), p%triggered(0))
        if( allocated(reading%variants) ) then
            do i = 1, size(reading%variants)
                if( .not. among_f(p%name, reading%variants(i)%s) ) call push(p%name, reading%variants(i)%s)
            end do
        end if
        call sort_strings(p%name)
        error = names_wrong(p%name)
        if( len(error) > 0 ) return

        p%line_list = line_list
        p%line_n    = size(line_list)
        p%file      = file
        allocate(p%stack(16), p%scope(16), p%path(64), p%around(16), p%section(16), p%level_section(16), p%level(16), p%stated(16))
        allocate(p%cell(16), p%rows(8))
        call read_once(p, reading)
        if( size(p%declared) > 0 ) then
            do i = 1, size(p%name)
                if( among_f(p%declared, p%name(i)%s) ) cycle
                error = "'" // p%name(i)%s // "' is not declared by the text or a symbol table handed in; declared: " &
                        // at_list(p%declared)
                return
            end do
        end if
        reading%triggered = p%triggered
        reading%seen      = p%seen
        call sort_strings(reading%triggered)
        call sort_strings(reading%seen)
        ! TWO READINGS (README H-73): the first finds where the sections that apply
        ! stand; where none does, it is the answer. The second puts each section's
        ! entry where the general one stands, so that every relation below it reads
        ! the variant's value. A VARIANT ADAPTS WHAT STANDS: an entry picked for a key
        ! that its object does not state as a value is a fault, and applies nowhere.
        picked_f = .false.
        do i = 1, p%path_n
            p%path(i)%pick_f = p%path(i)%pick_f .and. p%path(i)%general == STATES_VALUE
            picked_f         = picked_f .or. p%path(i)%pick_f
        end do
        if( picked_f ) then
            p%apply_f = .true.
            call read_once(p, reading)
        end if
        document          = p%document
        document%variants = p%declared
        fault_list        = p%fault(1:p%fault_n)
    end subroutine

    subroutine read_once(p, reading)
        ! RETURN: nothing; the text is read from its beginning into 'p%document'. Of
        !         an earlier reading the paths, and their picks, are left.
        type(Parser), intent(inout)    :: p
        type(HwuconReading), intent(in) :: reading
        integer                        :: i, k, m, outer
        if( allocated(p%document%node) ) deallocate(p%document%node)
        if( allocated(p%fault) )         deallocate(p%fault)
        if( allocated(p%declared) )      deallocate(p%declared)
        if( allocated(p%own) )           deallocate(p%own)
        allocate(p%document%node(16), p%fault(8), p%declared(0), p%own(0))
        p%document%node_n = 0; p%fault_n = 0; p%stated_n = 0; p%stack_n = 0
        p%declared_f = .false.; p%discard = 0; p%mute = 0; p%foreign_line = 0; p%around_at = 0; p%self_f = .false.
        do i = 1, p%path_n
            p%path(i)%general   = STATES_NOTHING
            p%path(i)%applied_f = .false.
            p%path(i)%refused_f = .false.
            p%path(i)%row_of    = 0
        end do
        p%i_line = 0
        call skip_line(p)
        outer = 0
        if( allocated(reading%given) ) then
            do i = 1, size(reading%given)
                if( .not. allocated(reading%given(i)%variants) ) cycle
                do k = 1, size(reading%given(i)%variants)
                    if( .not. among_f(p%declared, reading%given(i)%variants(k)%s) ) &
                        call push(p%declared, reading%given(i)%variants(k)%s)
                end do
            end do
            do i = size(reading%given), 1, -1
                if( reading%given(i)%root == 0 ) cycle
                m = taken_in(p%document, reading%given(i))
                if( size(p%document%node(m)%child) == 0 .and. p%document%node(m)%private_keys == 0 ) cycle   ! variants alone
                outer = new_scope(p, outer, SCOPE_HANDED, m)
            end do
        end if
        p%document%root = parse_document(p, outer)
    end subroutine

    integer function taken_in(document, table) result(root)
        ! RETURN: the position in 'document' of the root of 'table', all of whose
        !         nodes are copied into it.
        type(HwuconDocument), intent(inout) :: document
        type(HwuconDocument), intent(in)    :: table
        type(HwuconNode), allocatable       :: grown(:)
        integer                            :: n, i
        n = document%node_n
        allocate(grown(2 * (n + table%node_n) + 16))
        grown(1:n) = document%node(1:n)
        do i = 1, table%node_n
            grown(n + i) = table%node(i)
            grown(n + i)%child = grown(n + i)%child + n
            if( grown(n + i)%private_keys /= 0 ) grown(n + i)%private_keys = grown(n + i)%private_keys + n
        end do
        call move_alloc(grown, document%node)
        document%node_n = n + table%node_n
        root            = n + table%root
    end function

    function names_wrong(name) result(text)
        ! RETURN: '', every one of the sorted names is a variant with its namespace,
        !         no two of one namespace; what is wrong, else.
        type(string), intent(in)  :: name(:)
        character(:), allocatable :: text, namespace
        integer                   :: i, k
        text = ""
        do i = 1, size(name)
            namespace = namespace_of(name(i)%s)
            if( same_text(namespace, name(i)%s) .or. variant_path_length(name(i)%s, 0) /= len(name(i)%s) ) then
                text = "'" // name(i)%s // "' names no variant: a variant is '<NAMESPACE>.<NAME>', without '@'"
                return
            end if
            do k = 1, i - 1
                if( .not. same_text(namespace_of(name(k)%s), namespace) ) cycle
                text = "'" // name(k)%s // "' and '" // name(i)%s // "' lie in one namespace, '" // namespace &
                       // "': a reading selects one variant of a namespace"
                return
            end do
        end do
    end function

    logical function givens(document, table) result(ok_f)
        ! RETURN: .true., 'table' is the SYMBOL TABLE of the text 'document' was read
        !         from (README H-75): its root the keys of the outermost 'given { }'
        !         block, 'variants' those the text declares; .false., the text states
        !         neither.
        type(HwuconDocument), intent(in)  :: document
        type(HwuconDocument), intent(out) :: table
        type(Parser)                     :: p
        integer                          :: own
        own  = document%node(document%root)%private_keys
        ok_f = own /= 0 .or. size(document%variants) > 0
        if( .not. ok_f ) return
        p%document = document
        if( own == 0 ) own = new_node(p, OBJECT_NODE, document%node(document%root)%position)
        table      = p%document
        table%root = own
    end function

    ! A SYMBOL TABLE OF PLAIN VALUES: 'call table%add(key, value)' on a document that
    ! is new, every node at 1:1.
    integer function added(self, key, value_kind) result(k)
        ! RETURN: the position of a new scalar, the entry 'key' of the table's root.
        class(HwuconDocument), intent(inout) :: self
        character(*), intent(in)            :: key
        integer, intent(in)                 :: value_kind
        type(HwuconNode)                    :: node
        if( self%root == 0 ) then
            allocate(node%child(0))
            node%kind   = OBJECT_NODE
            self%node   = [node]
            self%node_n = 1
            self%root   = 1
            if( .not. allocated(self%variants) ) allocate(self%variants(0))
        end if
        node = HwuconNode()
        allocate(node%child(0))
        node%key        = key
        node%value_kind = value_kind
        self%node       = [self%node(1:self%node_n), node]
        self%node_n     = self%node_n + 1
        k = self%node_n
        self%node(self%root)%child = [self%node(self%root)%child, k]
    end function

    subroutine add_str(self, key, value)
        ! RETURN: nothing; 'key' holds the string 'value'.
        class(HwuconDocument), intent(inout) :: self
        character(*), intent(in)            :: key, value
        integer                             :: k
        k = added(self, key, VALUE_STR)
        self%node(k)%s = value
    end subroutine

    subroutine add_int(self, key, value)
        ! RETURN: nothing; 'key' holds the integer 'value'.
        class(HwuconDocument), intent(inout) :: self
        character(*), intent(in)            :: key
        integer(int64), intent(in)          :: value
        integer                             :: k
        k = added(self, key, VALUE_INT)
        self%node(k)%i = value
    end subroutine

    subroutine add_float(self, key, value)
        ! RETURN: nothing; 'key' holds the float 'value'.
        class(HwuconDocument), intent(inout) :: self
        character(*), intent(in)            :: key
        real(real64), intent(in)            :: value
        integer                             :: k
        k = added(self, key, VALUE_FLOAT)
        self%node(k)%f = value
    end subroutine

    subroutine add_bool(self, key, value)
        ! RETURN: nothing; 'key' holds the boolean 'value'.
        class(HwuconDocument), intent(inout) :: self
        character(*), intent(in)            :: key
        logical, intent(in)                 :: value
        integer                             :: k
        k = added(self, key, VALUE_BOOL)
        self%node(k)%b = value
    end subroutine

    subroutine add_null(self, key)
        ! RETURN: nothing; 'key' holds null.
        class(HwuconDocument), intent(inout) :: self
        character(*), intent(in)            :: key
        integer                             :: k
        k = added(self, key, VALUE_NULL)
    end subroutine

end module hwucon
