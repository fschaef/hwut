! @hwut {
!     title:      "HWUCON parser: values"
!     build      { framework: "make", target: "%.exe" }
!     choices {
!         escapes   { requirements: ["test_writing_support.fortran.hwucon_values"] }
!         operators { requirements: ["test_writing_support.fortran.hwucon_values"] }
!         range     { requirements: ["test_writing_support.fortran.hwucon_values"] }
!         numbers   { requirements: ["test_writing_support.fortran.hwucon_values"] }
!         quoting   { requirements: ["test_writing_support.fortran.hwucon_values"] }
!         scalars   { requirements: ["test_writing_support.fortran.hwucon_values"] }
!         triple    { requirements: ["test_writing_support.fortran.hwucon_values"] }
!     }
!     interactive: true
! }
!
! SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
! _____________________________________________________________________________
!
! PURPOSE: The Fortran port of 'python/TEST/test-values.py', choice for
!          choice, held against its GOOD files by '.link'. A value prints as
!          Python's '%r (type)' prints it. The texts are Fortran literals: no
!          escape is resolved in them, so a backslash stands for itself.
! _____________________________________________________________________________
module test_values_choices
    use, intrinsic :: iso_fortran_env, only: int64
    use hwut_text
    use hwut_runner
    use hwucon
    use deterministic_random
    implicit none

    character(*), parameter :: Q3 = '"""'

contains

    subroutine banner(label)
        character(*), intent(in) :: label
        call say("")
        call say("--- " // label // " ---")
    end subroutine

    function lines(text, line_offset, column_offset) result(line_list)
        ! RETURN: 'text' split at every newline (an ending one gives a last,
        !         empty line, as Python's 'split'), offsets applied uniformly.
        character(*), intent(in)      :: text
        integer, intent(in), optional :: line_offset, column_offset
        type(SourceLine), allocatable :: line_list(:)
        type(string), allocatable     :: piece(:)
        integer                       :: i
        piece = split_lines(text)
        allocate(line_list(size(piece)))
        do i = 1, size(piece)
            line_list(i)%text = piece(i)%s
            line_list(i)%line = i
            if( present(line_offset) ) line_list(i)%line = i + line_offset
            if( present(column_offset) ) line_list(i)%column_offset = column_offset
        end do
    end function

    recursive subroutine show(document, k, indent)
        ! RETURN: nothing; the annotated tree from the node at position 'k'
        !         was printed, positions included.
        type(HwuconDocument), intent(in) :: document
        integer, intent(in)             :: k, indent
        character(:), allocatable       :: pad
        integer                         :: i, c
        pad = repeat(" ", 4 * indent)
        associate( node => document%node(k) )
            select case( node%kind )
            case( OBJECT_NODE )
                call say(pad // "{ at " // node%position%str())
                do i = 1, size(node%child)
                    c = node%child(i)
                    call say(pad // "  key '" // document%node(c)%key // "' at " &
                             // document%node(c)%key_position%str() // " ->")
                    call show(document, c, indent + 1)
                end do
                call say(pad // "}")
            case( LIST_NODE )
                call say(pad // "[ at " // node%position%str())
                do i = 1, size(node%child)
                    call show(document, node%child(i), indent + 1)
                end do
                call say(pad // "]")
            case default
                call say(pad // node%value_repr() // " (" // node%type_name() // ") at " // node%position%str())
            end select
        end associate
    end subroutine

    subroutine run(label, text, line_offset, column_offset)
        ! RETURN: nothing; 'text' was parsed, its tree and faults printed.
        character(*), intent(in)      :: label, text
        integer, intent(in), optional :: line_offset, column_offset
        type(HwuconDocument)          :: document
        type(ParseFault), allocatable :: fault(:)
        integer                       :: i
        call banner(label)
        call parse(lines(text, line_offset, column_offset), "f.hocon", document, fault)
        call show(document, document%root, 0)
        do i = 1, size(fault)
            call say("FAULT " // fault(i)%str())
        end do
    end subroutine

    subroutine run_scalars()
        call run("scalars", &
            'a: bare' // NL // &
            'b: "quoted \"x\" and \n"' // NL // &
            'c: 42' // NL // &
            'd: -3.14' // NL // &
            'e: 1e-6' // NL // &
            'f: true' // NL // &
            'g: no' // NL // &
            'h: make %.exe' // NL // &
            'i: "colon-bound"' // NL // &
            'j: null' // NL // &
            'k: nihil' // NL // 'm: True' // NL // 'n: NULL' // NL // &
            'l: ' // NL)
    end subroutine

    subroutine run_numbers()
        call run("decimal, with sign and exponent", &
            'a: 42' // NL // &
            'b: -0.12' // NL // &
            'c: +7e212' // NL // &
            'd: 6.02e23' // NL // &
            'e: .5' // NL)
        call run("the visual helper enters no value", &
            'a: 1_000' // NL // &
            'b: 7_000.5_5' // NL)
        call run("hexadecimal, binary, octal", &
            'a: 0xDEAD_BEEF' // NL // &
            'b: 0b0111_11_01' // NL // &
            'c: 0o3124' // NL // &
            'd: 0XFF' // NL // &
            'e: -0b1010' // NL)
        call run("roman", &
            'a: 0rIV' // NL // &
            'b: 0rMCMLXXXIV' // NL // &
            'c: -0rX' // NL // 'd: 0rMMMCMXCIX' // NL)
        call run("a sign standing apart from its digits", &
            'a: - 0.12' // NL // &
            'b: + 7' // NL // &
            'c: - 0xFF' // NL // &
            'd: - -1.5e3' // NL)
        call run("what spells no number is a string, and carries quotes", &
            'a: 1.2.3' // NL // &
            'b: 0x' // NL // &
            'c: 0b012' // NL // &
            'd: 1__0' // NL // &
            'e: 0rIIII' // NL // &
            'f: 0rVX' // NL // 'g: 0rMMMM' // NL)
        call run("no arithmetic: this language computes nothing", &
            'a: 5 - 1' // NL)
    end subroutine

    subroutine run_quoting()
        call run("quoted: blanks, comment markers and binders are content", &
            'a: "make %.exe"' // NL // &
            'b: "not # a comment"' // NL // &
            'c: "x = y"' // NL // &
            'd: "yes"' // NL)
        call run("unquoted: refused, and shown in the quotes it wants", &
            'a: make' // NL // &
            'b: strip.pype' // NL // &
            'c: [one, two]' // NL // &
            'd: 1' // NL)
    end subroutine

    subroutine run_triple()
        call run("several lines: indentation and blank ends go", &
            'doc: """' // NL // &
            '    First line.' // NL // &
            NL // &
            '      indented more' // NL // &
            '    last line' // NL // &
            '    """' // NL // &
            'after: 1' // NL)
        call run("on one line; beside another entry; in a list", &
            'a: """one line""", b: 2' // NL // &
            'c: ["""x""", "y"]' // NL)
        call run("as written: a quote, a backslash-n, a comment marker", &
            'a: """says "no" \n # not a comment"""' // NL)
        call run("never closed: a fault, at its beginning", &
            'a: 1' // NL // &
            'b: """open' // NL // &
            'c: 2' // NL)
    end subroutine

    subroutine run_range()
        type(HwuconDocument)          :: document
        type(ParseFault), allocatable :: fault(:)
        integer                       :: i, k
        call run("decimal: the ends of 64-bit signed, and one beyond each", &
            'a: 9223372036854775807' // NL // &
            'b: -9223372036854775808' // NL // &
            'c: - 9223372036854775808' // NL // &
            'd: 9223372036854775808' // NL // &
            'e: -9223372036854775809' // NL)
        call run("hexadecimal, binary, octal: a 64-bit pattern, two's complement", &
            'a: 0xFFFF_FFFF_FFFF_FFFF' // NL // &
            'b: 0x8000_0000_0000_0000' // NL // &
            'c: 0x7FFF_FFFF_FFFF_FFFF' // NL // &
            'd: - 0xFFFF_FFFF_FFFF_FFFF' // NL // &
            'e: 0b1111111111111111111111111111111111111111111111111111111111111111' // NL // &
            'f: 0o1777777777777777777777' // NL // &
            'g: 0x1_0000_0000_0000_0000' // NL // &
            'h: 0o2000000000000000000000' // NL // &
            'i: -0x8000_0000_0000_0000' // NL)
        call run("float: beyond a double is a fault, never inf", &
            'a: 1.7976931348623157e308' // NL // &
            'b: 1e999' // NL // &
            'c: -1e999' // NL // &
            'd: 1e-999' // NL)
        call banner("the unsigned reading")
        call parse(lines('a: -1' // NL // &
                    'b: 0x8000_0000_0000_0000' // NL // &
                    'c: 42' // NL // &
                    'd: 0' // NL // &
                    'e: 9223372036854775807' // NL // &
                    'f: 1.5' // NL // &
                    'g: true' // NL // &
                    'h: "7"' // NL), "f.hocon", document, fault)
        do i = 1, size(document%node(document%root)%child)
            k = document%node(document%root)%child(i)
            if( document%node(k)%value_kind == VALUE_INT ) then
                call say("    " // document%node(k)%key // "  " // document%node(k)%value_repr() // " -> " &
                         // as_unsigned64(document%node(k)%i))
            else
                call say("    " // document%node(k)%key // "  " // document%node(k)%value_repr() // " -> None")
            end if
        end do
    end subroutine

    subroutine run_escapes()
        call run("the four escapes", &
            'a: "tab\there"' // NL // &
            'b: "line\nbreak"' // NL // &
            'c: "say \"so\""' // NL // &
            'd: "back\\slash"' // NL // &
            'e: "C:\\temp"' // NL)
        call run("no escape: a fault at the backslash, the string refused", &
            'a: "C:\data"' // NL // &
            'b: "x\qy"' // NL // &
            'c: "\u00e9"' // NL // &
            'd: "two \a and \b"' // NL // &
            'e: "survives"' // NL)
        call run("in a key", &
            '"a\qb": 1' // NL // &
            'c: 2' // NL)
    end subroutine

    subroutine run_operators()
        call run("operator signs are no key", &
            'a: 5 - 1' // NL // &
            'b: 5 - = 1' // NL // &
            'c: 2 * 3' // NL // &
            '+: 1' // NL // &
            '--: 1' // NL // &
            'd: 4' // NL)
        call run("a delimiter where a key stands", &
            ': 1' // NL // &
            '= 2' // NL // &
            'e: 5' // NL)
        call run("a key may hold such signs among others", &
            'a-b: 1' // NL // &
            '"x+": 2' // NL // &
            '"-": 3' // NL)
    end subroutine

end module test_values_choices

program test_values
    ! THE CHOICES ARE MODULE PROCEDURES: a procedure pointer to an internal
    ! one would need a trampoline, and with it an executable stack.
    use hwut_runner
    use test_values_choices
    implicit none
    type(HwutRunner) :: runner
    runner = HwutRunner("HWUCON parser: values;", [ &
                 HwutChoice("scalars", run_scalars), HwutChoice("numbers", run_numbers), &
                 HwutChoice("quoting", run_quoting), &
                 HwutChoice("triple", run_triple), &
                 HwutChoice("range", run_range), HwutChoice("escapes", run_escapes), &
                 HwutChoice("operators", run_operators)])
    call runner%run()
end program test_values
