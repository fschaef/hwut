! @hwut {
!     title:      "HWUCON parser: annotated tree"
!     build      { framework: "make", target: "%.exe" }
!     choices {
!         comments  { requirements: ["test_writing_support.fortran.hwucon"] }
!         own-keys  { requirements: ["test_writing_support.fortran.hwucon"] }
!         named     { requirements: ["test_writing_support.fortran.hwucon"] }
!         binding   { requirements: ["test_writing_support.fortran.hwucon"] }
!         blanks    { requirements: ["test_writing_support.fortran.hwucon"] }
!         paths     { requirements: ["test_writing_support.fortran.hwucon"] }
!         derived   { requirements: ["test_writing_support.fortran.hwucon"] }
!         escapes   { requirements: ["test_writing_support.fortran.hwucon"] }
!         operators { requirements: ["test_writing_support.fortran.hwucon"] }
!         range     { requirements: ["test_writing_support.fortran.hwucon"] }
!         template  { requirements: ["test_writing_support.fortran.hwucon"] }
!         faults    { requirements: ["test_writing_support.fortran.hwucon"] }
!         fuzz      { requirements: ["test_writing_support.fortran.hwucon"] }
!         numbers   { requirements: ["test_writing_support.fortran.hwucon"] }
!         oneline   { requirements: ["test_writing_support.fortran.hwucon"] }
!         positions { requirements: ["test_writing_support.fortran.hwucon"] }
!         quoting   { requirements: ["test_writing_support.fortran.hwucon"] }
!         refused   { requirements: ["test_writing_support.fortran.hwucon"] }
!         scalars   { requirements: ["test_writing_support.fortran.hwucon"] }
!         structure { requirements: ["test_writing_support.fortran.hwucon"] }
!         triple    { requirements: ["test_writing_support.fortran.hwucon"] }
!         unclosed  { requirements: ["test_writing_support.fortran.hwucon"] }
!         relations         { requirements: ["test_writing_support.fortran.hwucon"] }
!         relation-faults   { requirements: ["test_writing_support.fortran.hwucon"] }
!         symbol-tables     { requirements: ["test_writing_support.fortran.hwucon"] }
!         "variants"        { requirements: ["test_writing_support.fortran.hwucon"] }
!         variant-faults    { requirements: ["test_writing_support.fortran.hwucon"] }
!     }
!     interactive: true
! }
!
! SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
! _____________________________________________________________________________
!
! PURPOSE: The Fortran port of 'python/TEST/test-hwucon.py', choice for
!          choice, held against its GOOD files by '.link'. A value prints as
!          Python's '%r (type)' prints it; the fuzz draws the same edits from
!          the same seed ('deterministic_random'), and a parse stopped by its
!          bound counts as a hang. Fortran raises nothing: 'exception' is 0.
!          The texts are Fortran literals: no escape is resolved in them, so
!          a backslash stands for itself.
! _____________________________________________________________________________
module test_hwucon_choices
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

    subroutine run_structure()
        call run("nesting and key-brace", &
            'outer {' // NL // &
            '    inner: { deep: 1 }' // NL // &
            '    braced { x: 2 }' // NL // &
            '}' // NL)
        call run("lists", &
            'commas:   [one, two, three]' // NL // &
            'newlines: [' // NL // &
            '    1' // NL // &
            '    2' // NL // &
            ']' // NL // &
            'objects:  [ { a: 1 }, { a: 2 } ]' // NL // &
            'empty:    []' // NL)
        call run("1000 nested objects and lists, 1000 brackets", &
            'given {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            'given {' // NL // &
            'l: [' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            '[' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            ']' // NL // &
            '}' // NL // &
            'given {' // NL // &
            'm: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '{ m: [' // NL // &
            '1' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            '] }' // NL // &
            ']' // NL // &
            '}' // NL // &
            'e: !{ (((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((' // &
            '((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((' // &
            '((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((' // &
            '((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((' // &
            '((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((' // &
            '((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((' // &
            '((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((' // &
            '((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((' // &
            '((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((' // &
            '((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((' // &
            '((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((' // &
            '((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((((' // &
            '(((((((((((((((((((((((((((((((((((((((((((((1))))))))))))))))))))))))))))))))))' // &
            '))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))' // &
            '))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))' // &
            '))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))' // &
            '))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))' // &
            '))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))' // &
            '))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))' // &
            '))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))' // &
            '))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))' // &
            '))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))' // &
            '))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))' // &
            '))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))' // &
            '))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))' // &
            ')))))) }' // NL // &
            'f: !{ ---------------------------------------------------------------------------' // &
            '--------------------------------------------------------------------------------' // &
            '--------------------------------------------------------------------------------' // &
            '--------------------------------------------------------------------------------' // &
            '--------------------------------------------------------------------------------' // &
            '--------------------------------------------------------------------------------' // &
            '--------------------------------------------------------------------------------' // &
            '--------------------------------------------------------------------------------' // &
            '--------------------------------------------------------------------------------' // &
            '--------------------------------------------------------------------------------' // &
            '--------------------------------------------------------------------------------' // &
            '--------------------------------------------------------------------------------' // &
            '---------------------------------------------1 }' // NL)
        call run("a fault 1000 levels deep: one fault, the rest read", &
            'given {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'o {' // NL // &
            'x: yes' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            '}' // NL // &
            'after: 1' // NL)
        call run("a byte order mark before the text", &
            '﻿bom: 1' // NL)
    end subroutine

    subroutine run_oneline()
        call run("two entries, one line, no comma", &
            'caps { timeout_sec: 30, network: false }' // NL)
        call run("a quoted value with blanks, beside a following key", &
            'a { build: "make %.exe", timeout_sec: 5 }' // NL)
        call run("three entries, one line", &
            'x { a: 1, b: "two", c: { d: 3 } }' // NL)
    end subroutine

    subroutine run_comments()
        call run("comments", &
            '# whole line' // NL // &
            'a: 1   # trailing' // NL // &
            '// slashes too' // NL // &
            'b: 2   // trailing slashes' // NL // &
            'c: bare value # comment cut' // NL)
    end subroutine

    subroutine run_refused()
        call run("refused, each by name", &
            'include "other.conf"' // NL // &
            '"include": "a.conf"' // NL // &
            'a: ${outside.value}' // NL // &
            'b += appended' // NL // &
            'd: survives' // NL)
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

    subroutine run_faults()
        call run("faults accumulate", &
            'a: 1' // NL // &
            'a: 2' // NL // &
            'b: "unterminated' // NL // &
            '}' // NL // &
            'c {' // NL // &
            '    d: 3' // NL)
        call run("a fault inside an object on one line: one fault each", &
            'a { c++: 1 }' // NL // &
            'b { c = 1 }' // NL // &
            'd { e: 1 f: 2 }' // NL // &
            'g { h: ${x} }' // NL // &
            'i { j { k: 1 x } }' // NL // &
            'l: [1, ${y}, 2]' // NL // &
            'm: 1 }' // NL // &
            'n: 2' // NL)
        call run("one mistake, one fault: an unquoted string is one", &
            'a: xx 1' // NL // &
            'b: [1 zz, 2]' // NL // &
            'c: [k: 1]' // NL // &
            'd: =1' // NL // &
            'e:1' // NL // &
            'f: [1, 2]' // NL // &
            'g: yes please' // NL // &
            'h: 99999999999999999999 x' // NL // &
            'i: [xx yy, 2]' // NL // &
            'j: 3' // NL)
    end subroutine

    subroutine run_unclosed()
        call run("a list closed by the object's brace", &
            '"@hwut" { title: "B", choices: [ }' // NL // &
            'after: 1' // NL)
        call run("a stray character in a list", &
            'a: [1, ; 2]' // NL)
    end subroutine

    subroutine run_positions()
        character(*), parameter :: TEXT = 'hwut {' // NL // &
            '    title: "T"' // NL // &
            '}'
        call run("plain: as its own file", TEXT)
        call run("offset: same text, region begins at line 40, 3 columns stripped", TEXT, 39, 3)
    end subroutine

    ! ------------------------------------------------------------------ fuzz
    function mutated(stream, original, alphabet) result(text)
        ! RETURN: 'original' edited by one to four random insertions,
        !         deletions and duplications of a short stretch -- drawn as
        !         Python draws them, one draw at a time.
        type(DeterministicStream), intent(inout) :: stream
        character(*), intent(in)                 :: original
        type(string), intent(in)                 :: alphabet(:)
        character(:), allocatable                :: text, piece
        integer                                  :: edit, edit_n, i, j, how, k
        text   = original
        edit_n = stream%next_int(1, 4)
        do edit = 1, edit_n
            i   = stream%next_int(0, len(text))
            how = stream%next_int(0, 2)
            select case( how )
            case( 0 )
                k     = stream%select(size(alphabet))
                piece = alphabet(k)%s
            case( 1 )
                text = text(:i) // text(i + 2:)
                cycle
            case default
                j     = stream%next_int(0, len(text))
                piece = text(j + 1:min(j + 5, len(text)))
            end select
            text = text(:i) // piece // text(i + 1:)
        end do
    end function

    subroutine run_fuzz()
        integer, parameter            :: FUZZ_INPUT_N = 3000
        type(string)                  :: seed(2), alphabet(26)
        type(DeterministicStream)     :: stream
        type(HwuconDocument)          :: document
        type(ParseFault), allocatable :: fault(:)
        character(:), allocatable     :: text, first_hang
        character(12)                 :: label
        integer                       :: n, k, clean, with_faults, hang
        logical                       :: hung
        seed(1)%s = '"@hwut" {' // NL // &
                    '    title:    "T"' // NL // &
                    '    choices:  ["a", "b"]' // NL // &
                    '    tolerance { eq_pattern: ["x.*"] }' // NL // &
                    '    n:        -1.5e3' // NL // &
                    '    f:        true' // NL // &
                    '}' // NL
        seed(2)%s = 'hwut {' // NL // &
                    '    target     { clean: "./c.sh" }' // NL // &
                    '    dependency { "a.py": ["b.py one"] }' // NL // &
                    '    ignore:     ["x"]   // comment' // NL // &
                    '    # comment' // NL // &
                    '}' // NL
        ! WHAT A TYPO IS MADE OF: the characters HWUCON gives meaning to, a few
        ! that it refuses by name, and some ordinary ones.
        alphabet = [string("{"), string("}"), string("["), string("]"), string('"'), string(","), &
                    string("="), string(":"), string("#"), string("/"), string("\"), string("$"), &
                    string(" "), string(NL), string(TAB), string("-"), string("+"), string("."), &
                    string("e"), string("E"), string("0"), string("a"), string(Q3), string("${"), &
                    string("//"), string("+=")]
        stream      = DeterministicStream(4711)
        clean       = 0
        with_faults = 0
        hang        = 0
        do n = 1, FUZZ_INPUT_N
            k    = stream%select(size(seed))
            text = mutated(stream, seed(k)%s, alphabet)
            call parse(lines(text), "f.hocon", document, fault, hung)
            if( hung ) then
                hang = hang + 1
                if( .not. allocated(first_hang) ) first_hang = text
            else if( size(fault) > 0 ) then
                with_faults = with_faults + 1
            else
                clean = clean + 1
            end if
        end do
        call banner(str(FUZZ_INPUT_N) // " mutated headers")
        label = "clean";       call say("    " // label // " " // str(clean))
        label = "with faults"; call say("    " // label // " " // str(with_faults))
        label = "hang";        call say("    " // label // " " // str(hang))
        label = "exception";   call say("    " // label // " " // str(0))      ! Fortran raises nothing
        if( allocated(first_hang) ) call say("FIRST HANG:" // NL // first_hang)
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

    subroutine run_template()
        call run("names filled in, from the enclosing object outwards", &
            'root: "/opt/gateway"' // NL // &
            'caps {' // NL // &
            '    log:  $"{root}/log"' // NL // &
            '    deep: $"{log}/deep"' // NL // &
            '}' // NL // &
            'plain: "{root} stays as written"' // NL // &
            'brace: $"{{root}} and }}"' // NL // &
            'esc:   $"\t{root}\n"' // NL // &
            'list:  [$"{root}/a", "{root}"]' // NL)
        call run("several lines: laid out first, then filled in", &
            'two: "x\ny"' // NL // &
            'doc: $"""' // NL // &
            '    head {two}' // NL // &
            '      tail {{ok}}' // NL // &
            '    """' // NL)
        call run("faults: each at its place", &
            'port: 8080' // NL // &
            'a: $"{a}"' // NL // &
            'b: $"{nowhere}"' // NL // &
            'c: $"port {port}"' // NL // &
            'd: $"lone } brace"' // NL // &
            'e: $"{ root }"' // NL // &
            'f: $"{open"' // NL // &
            'g: $"{}"' // NL // &
            'h: $"{-}"' // NL // &
            '$"k": 1' // NL // &
            'later: "L"' // NL // &
            'i: $"{caps}"' // NL // &
            'caps { x: 1 }' // NL // &
            'j: $"{caps}"' // NL)
    end subroutine

    subroutine run_derived()
        call run("computed from keys above", &
            'vga_base:  0x4000_1000' // NL // &
            'adr_hsync: !{ {vga_base} + 0x10 }' // NL // &
            'adr_vsync: !{ {vga_base} + 0x14 }' // NL // &
            'stride:    !{ {vga_base} + 4 * (2 + 1) }' // NL // &
            'seconds:   !{ 5 * 60 * 60 }' // NL // &
            'negative:  !{ -(1 + 2) * - 0rIII }' // NL // &
            'pattern:   !{ 0xFFFF_FFFF_FFFF_FFFF + 2 }' // NL // &
            'list:      [!{ 1 + 1 }, !{ {adr_vsync} - {adr_hsync} }]' // NL)
        call run("over several lines: a line end is a blank", &
            'base: 0x4000_0000' // NL // &
            'adr:  !{' // NL // &
            '          {base}' // NL // &
            '        + 4 * ( 2' // NL // &
            '              + 1 ) }' // NL // &
            'next: !{ {"adr"} + 1 }, last: 1' // NL)
        call run("the ends of 64-bit signed: reached, and left", &
            'max:  9223372036854775807' // NL // &
            'a: !{ {max} }' // NL // &
            'b: !{ {max} + 1 }' // NL // &
            'c: !{ - {max} - 1 }' // NL // &
            'd: !{ - {max} - 2 }' // NL // &
            'e: !{ {max} * 2 }' // NL // &
            'f: !{ - 0x8000_0000_0000_0000 }' // NL)
        call run("faults: each at its place", &
            'text: "x"' // NL // &
            'flag: true' // NL // &
            'a: !{ 10 / 2 }' // NL // &
            'b: !{ 1.5 + 1 }' // NL // &
            'c: !{ {text} + 1 }' // NL // &
            'd: !{ {flag} + 1 }' // NL // &
            'e: !{ {nowhere} }' // NL // &
            'f: !{}' // NL // &
            'g: !{ 1 + }' // NL // &
            'h: !{ (1 + 2 }' // NL // &
            'i: !{ 1 2 }' // NL // &
            'j: !{ 0x }' // NL // &
            'k: !"1 + 1"' // NL // &
            'l: !{ 1 + 1' // NL // &
            'l: 1' // NL)
    end subroutine

    subroutine run_ownkeys()
        call run("named below; no entry of the object", &
            'given {' // NL // &
            '    root: "/opt/rig"' // NL // &
            '    base: 0x4000_0000' // NL // &
            '    log:  $"{root}/log"' // NL // &
            '}' // NL // &
            'title: $"{root} probe"' // NL // &
            'hsync: !{ {base} + 0x10 }' // NL // &
            'caps { deep: $"{log}/deep" }' // NL)
        call run("an entry of the object stands before its given key", &
            'given { x: "given" }' // NL // &
            'x: "entry"' // NL // &
            'y: $"{x}"' // NL)
        call run("seen from inside the object only; stated above only", &
            'a: $"{later}"' // NL // &
            'given { later: "now" }' // NL // &
            'inner { given { own: "mine" } }' // NL // &
            'b: $"{own}"' // NL)
        call run("no braces: a fault; a second block describes further keys", &
            'given: 5' // NL // &
            'given { a: "1" }' // NL // &
            'given { b: "2" }' // NL // &
            'c: $"{a}"' // NL // &
            'd: $"{b}"' // NL)
    end subroutine

    subroutine run_named()
        call run("in quotes: template, text of several lines, expression", &
            '"shop.sh report": "red"' // NL // &
            '"base addr": 0x20' // NL // &
            'base: 0x10' // NL // &
            'a: $"{"shop.sh report"} failed"' // NL // &
            'b: !{ {"base addr"} + {base} }' // NL // &
            'c: $"""' // NL // &
            '    {"shop.sh report"} twice' // NL // &
            '    """' // NL)
        call run("a key is its text however written; an escape in the name", &
            'root: "/opt"' // NL // &
            '"say \"hi\"": "hello"' // NL // &
            'a: $"{"root"}/x"' // NL // &
            'b: $"{"say \"hi\""} there"' // NL)
        call run("by path", &
            'caps.log: "/var"' // NL // &
            'caps.deep.n: 3' // NL // &
            '"caps.log": "one key"' // NL // &
            'a: $"{caps.log}/x"' // NL // &
            'b: !{ {caps.deep.n} * 2 }' // NL // &
            'c: $"{"caps.log"}"' // NL)
        call run("faults", &
            'k: "v"' // NL // &
            'n: 3' // NL // &
            'a: $"{"nope"}"' // NL // &
            'b: $"{"n"}"' // NL // &
            'c: $"{"k" }"' // NL // &
            'd: $"{""}"' // NL // &
            'e: $"{"a\qb"}"' // NL // &
            'f: $"{k.x}"' // NL // &
            'g: $"{k..x}"' // NL // &
            'h: !{ {"k"} + 1 }' // NL // &
            'i: $"{"k}"' // NL // &
            'j: !{ {"k} + 1 }' // NL)
    end subroutine

    subroutine run_blanks()
        ! RETURN: nothing; the choice 'blanks' of the Python test.
        call run("a no-break space, in a key and in a value", &
            'k' // char(194) // char(160) // ': 1' // NL // &
            'k' // char(194) // char(160) // '2: 2' // NL // &
            char(194) // char(160) // 'k3: 3' // NL // &
            'caps' // char(194) // char(160) // '{' // NL // &
            '    log: 1' // NL // &
            '}' // NL // &
            'v1:' // char(194) // char(160) // '1' // NL // &
            'v2: 2' // char(194) // char(160) // NL // &
            'v3: tr' // char(194) // char(160) // 'ue' // NL // &
            'v4: [1,' // char(194) // char(160) // '2 ]' // NL // &
            'ok: 3' // NL)
        call run("the first and the last character of every range of the list", &
            'k1' // char(1) // ': 1' // NL // &
            'k2' // char(8) // ': 1' // NL // &
            'k3' // char(11) // ': 1' // NL // &
            'k4' // char(12) // ': 1' // NL // &
            'k5' // char(14) // ': 1' // NL // &
            'k6' // char(28) // ': 1' // NL // &
            'k7' // char(31) // ': 1' // NL // &
            'k8' // char(127) // ': 1' // NL // &
            'k9' // char(194) // char(159) // ': 1' // NL // &
            'k10' // char(194) // char(173) // ': 1' // NL // &
            'k11' // char(216) // char(156) // ': 1' // NL // &
            'k12' // char(225) // char(154) // char(128) // ': 1' // NL // &
            'k13' // char(226) // char(128) // char(128) // ': 1' // NL // &
            'k14' // char(226) // char(128) // char(139) // ': 1' // NL // &
            'k15' // char(226) // char(128) // char(142) // ': 1' // NL // &
            'k16' // char(226) // char(128) // char(143) // ': 1' // NL // &
            'k17' // char(226) // char(128) // char(168) // ': 1' // NL // &
            'k18' // char(226) // char(128) // char(175) // ': 1' // NL // &
            'k19' // char(226) // char(129) // char(159) // ': 1' // NL // &
            'k20' // char(226) // char(129) // char(160) // ': 1' // NL // &
            'k21' // char(226) // char(129) // char(166) // ': 1' // NL // &
            'k22' // char(226) // char(129) // char(169) // ': 1' // NL // &
            'k23' // char(227) // char(128) // char(128) // ': 1' // NL // &
            'k24' // char(239) // char(187) // char(191) // ': 1' // NL // &
            'ok: 3' // NL)
        call run("their neighbours: a blank, and letters of a key", &
            'k1' // char(9) // ': 1' // NL // &
            'k2' // char(194) // char(161) // ': 1' // NL // &
            'k3' // char(194) // char(172) // ': 1' // NL // &
            'k4' // char(194) // char(174) // ': 1' // NL // &
            'k5' // char(226) // char(128) // char(140) // ': 1' // NL // &
            'k6' // char(226) // char(128) // char(141) // ': 1' // NL // &
            'k7' // char(226) // char(128) // char(144) // ': 1' // NL // &
            'k8' // char(226) // char(128) // char(167) // ': 1' // NL // &
            'k9' // char(226) // char(128) // char(176) // ': 1' // NL // &
            'k10' // char(226) // char(129) // char(158) // ': 1' // NL // &
            'k11' // char(227) // char(128) // char(129) // ': 1' // NL)
        call run("no line end but LF, CR LF and CR", &
            'a: 1' // char(11) // NL // &
            'b: 1' // char(12) // NL // &
            'c: 1' // char(194) // char(133) // NL // &
            'd: 1' // char(226) // char(128) // char(168) // NL // &
            'e: 1' // char(226) // char(128) // char(169) // NL // &
            'f: 1' // NL // &
            'g: x' // NL)
        call run("quotes and comments keep it", &
            '# a' // char(194) // char(160) // 'comment' // NL // &
            '"k' // char(194) // char(160) // '": 1    #' // char(194) // char(160) // 'and one behind a value' // &
              NL // &
            'given { "n' // char(194) // char(160) // '": "v", s: "in' // char(194) // char(160) // 'side" }' // &
              NL // &
            't: $"{"n' // char(194) // char(160) // '"}"    //' // char(194) // char(160) // 'and another' // NL)
        call run("a name in braces is written as a key is", &
            'given { n: 1, s: "x", l: [1] }' // NL // &
            'a: !{ {n' // char(194) // char(160) // '} + 1 }' // NL // &
            'b: !{ 1 +' // char(194) // char(160) // '1 }' // NL // &
            'c: $"y{' // char(194) // char(160) // 's}"' // NL // &
            'd: ~[ {l' // char(194) // char(160) // '} ]' // NL // &
            'ok: 3' // NL)
        call run("variants", &
            'variants' // char(194) // char(160) // '[ @OS [ LINUX,' // char(194) // char(160) // 'BSD ] ]' // NL // &
            'a: 1' // NL // &
            '@' // char(194) // char(160) // 'OS.LINUX { a: 2 }' // NL // &
            '@OS.BSD' // char(194) // char(160) // ': @OS.LINUX { a: 3 }' // NL)
        call run("a column counts characters, not bytes", &
            '"' // char(195) // char(188) // ' ' // char(226) // char(130) // char(172) // ' ' // char(240) // &
              char(159) // char(152) // char(128) // '": 1, z: 1' // NL // &
            'b { "' // char(195) // char(188) // ' ' // char(226) // char(130) // char(172) // ' ' // char(240) // &
              char(159) // char(152) // char(128) // '": 1 } c' // NL // &
            'd: $"' // char(195) // char(188) // ' ' // char(226) // char(130) // char(172) // ' ' // char(240) // &
              char(159) // char(152) // char(128) // ' {nowhere}"' // NL // &
            'e: !{ {"' // char(195) // char(188) // ' ' // char(226) // char(130) // char(172) // ' ' // char(240) // &
              char(159) // char(152) // char(128) // '"} }' // NL // &
            'f: [{ "' // char(195) // char(188) // ' ' // char(226) // char(130) // char(172) // ' ' // char(240) // &
              char(159) // char(152) // char(128) // '": 1 }, "' // char(195) // char(188) // ' ' // char(226) // &
              char(130) // char(172) // ' ' // char(240) // char(159) // char(152) // char(128) // '", x]' // NL // &
            'k' // char(195) // char(188) // ' ' // char(226) // char(130) // char(172) // ' ' // char(240) // &
              char(159) // char(152) // char(128) // char(194) // char(160) // ': 1' // NL)
    end subroutine

    subroutine run_binding()
        call run("':' binds, a brace binds; '=' and '+=' are refused", &
            'a: 1' // NL // &
            'b = 2' // NL // &
            'c { x: 1 }' // NL // &
            'd: { y: 2 }' // NL // &
            'f += 1' // NL)
        call run("',' and the line's end separate, a blank never does", &
            'a: 1, b: 2' // NL // &
            'c: 3  d: 4' // NL // &
            'e { x: 1 } f: 2' // NL // &
            'l: [1, 2' // NL // &
            '    3]' // NL // &
            'm: [1 2]' // NL // &
            'n: true # comment' // NL // &
            'o: 1 // comment' // NL)
        call run("the retired words, a binder without value", &
            'a: yes' // NL // &
            'b: no' // NL // &
            'c: nil' // NL // &
            'd: none' // NL // &
            'e: nihil' // NL // &
            'f: null' // NL // &
            'g: [null, true, false]' // NL // &
            'h:' // NL // &
            'i: # comment' // NL // &
            'j { k: }' // NL)
        call run("a bare key: blanks inside belong to it; '+' wants quotes", &
            'a b c: "abc"' // NL // &
            'objective-c: 1' // NL // &
            'c++: 2' // NL // &
            '"c++": 3' // NL // &
            'k: $"{a b c}!"' // NL)
    end subroutine

    subroutine run_paths()
        call run("a dot parts a path; a key in quotes is one key", &
            'caps.timeout_sec: 30' // NL // &
            'caps.log: "/var"' // NL // &
            '"delivery.json": 1' // NL // &
            'a.b.c: true' // NL)
        call run("further members: by a path, by a second brace, mixed", &
            'caps { deep.x: 1 }' // NL // &
            'caps.deep.y: 2' // NL // &
            'caps { log: "/var" }' // NL // &
            'caps { deep { z: 3 } }' // NL)
        call run("a member stands once", &
            'a: 12' // NL // &
            'a: 13' // NL // &
            'b.x: 1' // NL // &
            'b.x: 2' // NL // &
            'b { x: 3 }' // NL // &
            'b: 4' // NL)
        call run("what stands above is seen from a later brace of the object", &
            'a { q: "Q" }' // NL // &
            'a { y: $"{q}" }' // NL // &
            'b.r: "R"' // NL // &
            'b.s: $"{r}"' // NL)
        call run("given: a second block and a path describe further keys", &
            'given { r: "R" }' // NL // &
            'given { s: "S" }' // NL // &
            'given.t: "T"' // NL // &
            'u: $"{r}{s}{t}"' // NL)
        call run("faults: no object there, a name missing, three quotes, empty", &
            'a: 12' // NL // &
            'a.z: 1' // NL // &
            'c..d: 1' // NL // &
            '.e: 1' // NL // &
            'f.: 1' // NL // &
            '"""k""": 1' // NL // &
            '"": 2' // NL // &
            'ok: 3' // NL)
    end subroutine

    function variant_text() result(text)
        ! RETURN: the text 'VARIANT_TEXT' of the Python test.
        character(:), allocatable :: text
        text = ""
        text = text // 'variants [' // NL
        text = text // '    @OS        [ WINDOWS [ 10 [ SERVER, DESKTOP ], 11 [ SERVER, DESKTOP ] ],' // NL
        text = text // '                 LINUX, MACOS, BSD, QNX ]' // NL
        text = text // '    @TRANSPORT [ TCP, UDP, CAN, MOST ]' // NL
        text = text // ']' // NL
        text = text // '# general first, the sections of an object at its end' // NL
        text = text // 'env { PYTHON:  "python3"' // NL
        text = text // '      path:    ["adm/tools"]' // NL
        text = text // '      command: $"{PYTHON} -m hwut"' // NL
        text = text // '      @OS.WINDOWS { PYTHON: "python"' // NL
        text = text // '                    @OS.WINDOWS.10 { @OS.WINDOWS.10.SERVER  { PYTHON: "py -3.9" }' // NL
        text = text // '                                     @OS.WINDOWS.10.DESKTOP { PYTHON: "py" } } }' // NL
        text = text // '      @OS.LINUX   { path: ["/usr/local/bin"] } }' // NL
        text = text // '# an object in a section adapts the members it names, no more' // NL
        text = text // 'greeting { x: "Hi", y: "world" }' // NL
        text = text // '@OS.WINDOWS { greeting { x: "Hallo" } }' // NL
        text = text // 'line: $"{greeting.x} {greeting.y}"' // NL
        text = text // '# a section above the key it overrides' // NL
        text = text // '@OS.BSD { tmp: "/var/tmp" }' // NL
        text = text // 'tmp: "/tmp"' // NL
        text = text // 'log: $"{tmp}/hwut.log"' // NL
        text = text // 'link { port: 5000, retries: 0' // NL
        text = text // '       @OS.BSD { @TRANSPORT.TCP { port: 7000 }' // NL
        text = text // '                 @TRANSPORT.UDP { port: 7001, retries: 3 } } }' // NL
        text = text // '# an object in a list; a given block' // NL
        text = text // 'step: [ { run: "make", @OS.WINDOWS { run: "nmake" } }, { run: "test" } ]' // NL
        text = text // 'given { root: "/opt"' // NL
        text = text // '        @OS.WINDOWS { root: "C:/hwut" } }' // NL
        text = text // 'bin: $"{root}/bin"' // NL
    end function

    function variant_fault_text() result(text)
        ! RETURN: the text 'VARIANT_FAULT_TEXT' of the Python test.
        character(:), allocatable :: text
        text = ""
        text = text // 'variants [ @OS [ WINDOWS [ 10, 11 ], LINUX ], @TRANSPORT [ TCP, UDP ] ]' // NL
        text = text // 'a: 1' // NL
        text = text // '@OS.WINDOWS.12 { a: 2 }' // NL
        text = text // '@WINDOWS { a: 2 }' // NL
        text = text // '@OS.WINDOWS a: 2' // NL
        text = text // 'b { x: 0, @TRANSPORT.TCP { x: 1 }' // NL
        text = text // '          @OS.WINDOWS    { x: 2 } }' // NL
        text = text // 'c { x: 0, @OS.LINUX { x: 1 }' // NL
        text = text // '          @OS.LINUX { x: 2 } }' // NL
        text = text // 'd { x: 0, @OS.LINUX { @OS.WINDOWS.10 { x: 1 } } }' // NL
        text = text // 'e { b { c: 0 }, @OS.WINDOWS { b.c: 1 }' // NL
        text = text // '                @OS.LINUX { given { p: 1 } } }' // NL
        text = text // '# a variant adapts what stands: no new key, an object as an object' // NL
        text = text // 'g { x: 1, h { y: 2 } }' // NL
        text = text // '@OS.LINUX { g { z: 3, x { q: 1 }, h: 5, h2 { y: 4 } } }' // NL
        text = text // 'variants [ @X [ Y ] ]' // NL
        text = text // 'f { variants [ @X [ Y ] ] }' // NL
        text = text // 'variants: 5' // NL
    end function

    function declaration_fault_text() result(text)
        ! RETURN: the text 'DECLARATION_FAULT_TEXT' of the Python test.
        character(:), allocatable :: text
        text = ""
        text = text // 'variants [ @os [ windows ], OS [ A ], @B, @C [ D, D, @E ] ]' // NL
    end function

    function relation_text() result(text)
        ! RETURN: the text 'RELATION_TEXT' of the Python test.
        character(:), allocatable :: text
        text = ""
        text = text // 'variants [ @OS [ WINDOWS, LINUX, BSD, MACOS ] ]' // NL
        text = text // 'base:  ["-Wall"]' // NL
        text = text // 'extra: ["-g", "-O0"]' // NL
        text = text // 'all:   ~[ {base}, "-O2", {extra} ]' // NL
        text = text // 'none:  ~[]' // NL
        text = text // 'tool {' // NL
        text = text // '    flags: ~[ {base}, "-c" ]' // NL
        text = text // '    exe:   "hwut"' // NL
        text = text // '    @OS.WINDOWS { flags: ~[ {flags}, "/utf-8" ], exe: $"{exe}.exe" }' // NL
        text = text // '    license: "free"' // NL
        text = text // '    shell:   "sh"' // NL
        text = text // '    retries: 1' // NL
        text = text // '    port:    !{ {retries} * 2 }' // NL
        text = text // '    @OS.BSD   { shell: "csh", retries: 3, port: !{ {port} + 1 } }' // NL
        text = text // '    @OS.LINUX : @OS.BSD { }' // NL
        text = text // '    @OS.MACOS : @OS.LINUX { license: "commercial" }' // NL
        text = text // '}' // NL
        text = text // 'env { PATH: "/bin" }' // NL
        text = text // '@OS.WINDOWS { env { PATH: $"{PATH};C:/rig" } }' // NL
    end function

    function relation_fault_text() result(text)
        ! RETURN: the text 'RELATION_FAULT_TEXT' of the Python test.
        character(:), allocatable :: text
        text = ""
        text = text // 'variants [ @OS [ WINDOWS, LINUX, BSD, MACOS, SOLARIS ], @CPU [ ARM ] ]' // NL
        text = text // 'n: 3' // NL
        text = text // 'a: ~[ {n} ]' // NL
        text = text // 'b: ~[ {nowhere} ]' // NL
        text = text // 'c: ~[ "x" "y" ]' // NL
        text = text // 'd: ~[ {d} ]' // NL
        text = text // 't { k: 1' // NL
        text = text // '    @OS.LINUX : @OS.BSD { k: 2 }' // NL
        text = text // '    @OS.BSD { k: 3 }' // NL
        text = text // '    @OS.WINDOWS : @CPU.ARM { k: 4 }' // NL
        text = text // '    @OS.MACOS : { k: 5 }' // NL
        text = text // '    @OS.SOLARIS { k: $"{k}", j: $"{j}" }' // NL
        text = text // '    j: "late" }' // NL
    end function

    function shared_text() result(text)
        ! RETURN: the text 'SHARED_TEXT' of the Python test.
        character(:), allocatable :: text
        text = ""
        text = text // 'variants [ @OS [ WINDOWS, LINUX ] ]' // NL
        text = text // 'given { root: "/opt/rig"' // NL
        text = text // '        base: 0x4000_0000' // NL
        text = text // '        @OS.WINDOWS { root: "C:/rig" } }' // NL
        text = text // 'title: "shared"' // NL
    end function

    function using_text() result(text)
        ! RETURN: the text 'USING_TEXT' of the Python test.
        character(:), allocatable :: text
        text = ""
        text = text // 'log:   $"{root}/log"' // NL
        text = text // 'hsync: !{ {base} + 0x10 }' // NL
        text = text // 'run:   $"{test} {choice}"' // NL
        text = text // 'given { base: 7 }' // NL
        text = text // 'own:   !{ {base} }' // NL
        text = text // 'shell: "sh"' // NL
        text = text // '@OS.WINDOWS { shell: "pwsh" }' // NL
        text = text // 'lost:  $"{nowhere}"' // NL
    end function

    function joined(names, none) result(text)
        ! RETURN: the names, ', ' between them; 'none' where there are none.
        type(string), intent(in)  :: names(:)
        character(*), intent(in)  :: none
        character(:), allocatable :: text
        text = none
        if( size(names) > 0 ) text = join(names, ", ")
    end function

    function named(text) result(names)
        ! RETURN: the variants of 'text', parted by commas.
        character(*), intent(in)  :: text
        type(string), allocatable :: names(:)
        names = split_lines(replace_all(text, ",", NL))
        if( len(text) == 0 ) names = names(1:0)
    end function

    subroutine run_for(label, text, names, given, triggered)
        ! RETURN: nothing; 'text' was read for the variants 'names' and with the
        !         tables 'given', and printed as 'run' prints it; 'triggered', the
        !         variants that did -- none where the reading was refused.
        character(*), intent(in)                         :: label, text, names
        type(HwuconDocument), intent(in), optional        :: given(:)
        type(string), allocatable, intent(out), optional :: triggered(:)
        type(HwuconReading)           :: reading
        type(HwuconDocument)          :: document
        type(ParseFault), allocatable :: fault(:)
        character(:), allocatable     :: error
        integer                       :: i
        reading%variants = named(names)
        if( present(given) ) reading%given = given
        call banner(label // joined(reading%variants, "no variant"))
        call parse_for(lines(text), "f.hocon", reading, document, fault, error)
        if( present(triggered) ) triggered = reading%triggered
        if( len(error) > 0 ) then
            call say("ValueError: " // error)
            return
        end if
        call show(document, document%root, 0)
        do i = 1, size(fault)
            call say("FAULT " // fault(i)%str())
        end do
    end subroutine

    subroutine run_variants()
        ! RETURN: nothing; one text read for no variant and three sets.
        type(string), allocatable :: triggered(:), set(:)
        integer                   :: i
        set = split_lines(NL // "OS.WINDOWS" // NL // "OS.WINDOWS,OS.WINDOWS.10,OS.WINDOWS.10.SERVER" // NL &
                          // "OS.BSD,TRANSPORT.UDP")
        do i = 1, size(set)
            call run_for("read for ", variant_text(), set(i)%s, triggered=triggered)
            call say("triggered: " // joined(triggered, "none"))
        end do
    end subroutine

    subroutine run_variant_faults()
        ! RETURN: nothing; the faults of sections and declarations, the sets refused.
        type(HwuconReading)           :: reading
        type(HwuconDocument)          :: document
        type(ParseFault), allocatable :: fault(:)
        character(:), allocatable     :: error
        call run_for("faults, read for ", variant_fault_text(), "")
        call run_for("faults, read for ", variant_fault_text(), "OS.LINUX")
        call run("faults of a declaration", declaration_fault_text())
        call run_for("handed in: ", variant_fault_text(), "OS.LINUX,OS.WINDOWS")
        call run_for("handed in: ", variant_fault_text(), "OS.WINDOWS.12")
        call run_for("handed in: ", variant_fault_text(), "WINDOWS")
        call banner("a text that declares nothing, read for OS.WINDOWS")
        reading%variants = named("OS.WINDOWS")
        call parse_for(lines("a: 1" // NL), "f.hocon", reading, document, fault, error)
        call show(document, document%root, 0)
        call say("faults: " // str(size(fault)) // "; triggered: " // joined(reading%triggered, "none"))
    end subroutine

    subroutine run_symbol_tables()
        ! RETURN: nothing; a text's givens extracted and handed to another parse.
        type(HwuconReading)           :: reading
        type(HwuconDocument)          :: document, table, plain
        type(ParseFault), allocatable :: fault(:)
        character(:), allocatable     :: error
        type(string), allocatable     :: set(:)
        integer                       :: i
        call run("the shared text", shared_text())
        call plain%add("test", "test-a.py")
        call plain%add("choice", "fast")
        set = split_lines(NL // "OS.WINDOWS")
        do i = 1, size(set)
            reading%variants = named(set(i)%s)
            call parse_for(lines(shared_text()), "shared.conf", reading, document, fault, error)
            if( .not. givens(document, table) ) call say("no givens")
            call banner("its givens, read for " // joined(reading%variants, "no variant"))
            call show(table, table%root, 0)
            call say("variants declared: " // joined(table%variants, "none"))
            call run_for("handed in, with {test, choice}, read for ", using_text(), set(i)%s, [table, plain])
        end do
        call run("nothing handed in", using_text())
        call banner("a text without givens")
        call parse(lines("a: 1" // NL), "f.hocon", document, fault)
        if( givens(document, table) ) then
            call say("a table")
        else
            call say("None")
        end if
    end subroutine

    subroutine run_relations()
        ! RETURN: nothing; list and variant relations, read for no variant and each
        !         one.
        call run_for("read for ", relation_text(), "")
        call run_for("read for ", relation_text(), "OS.WINDOWS")
        call run_for("read for ", relation_text(), "OS.BSD")
        call run_for("read for ", relation_text(), "OS.LINUX")
        call run_for("read for ", relation_text(), "OS.MACOS")
    end subroutine

    subroutine run_relation_faults()
        ! RETURN: nothing; the faults of relations, the same for every reading.
        call run_for("faults, read for ", relation_fault_text(), "")
        call run_for("faults, read for ", relation_fault_text(), "OS.LINUX")
        call run_for("faults, read for ", relation_fault_text(), "OS.WINDOWS")
        call run_for("faults, read for ", relation_fault_text(), "OS.SOLARIS")
    end subroutine

end module test_hwucon_choices

program test_hwucon
    ! THE CHOICES ARE MODULE PROCEDURES: a procedure pointer to an internal
    ! one would need a trampoline, and with it an executable stack.
    use hwut_runner
    use test_hwucon_choices
    implicit none
    type(HwutRunner) :: runner
    runner = HwutRunner("HWUCON parser: annotated tree;", [ &
                 HwutChoice("scalars", run_scalars), HwutChoice("numbers", run_numbers), &
                 HwutChoice("quoting", run_quoting), HwutChoice("structure", run_structure), &
                 HwutChoice("oneline", run_oneline), HwutChoice("comments", run_comments), &
                 HwutChoice("refused", run_refused), HwutChoice("triple", run_triple), &
                 HwutChoice("unclosed", run_unclosed), HwutChoice("fuzz", run_fuzz), &
                 HwutChoice("faults", run_faults), HwutChoice("positions", run_positions), &
                 HwutChoice("range", run_range), HwutChoice("escapes", run_escapes), &
                 HwutChoice("operators", run_operators), HwutChoice("template", run_template), &
                 HwutChoice("derived", run_derived), &
                 HwutChoice("own-keys", run_ownkeys), &
                 HwutChoice("paths", run_paths), &
                 HwutChoice("variants", run_variants), HwutChoice("variant-faults", run_variant_faults), &
                 HwutChoice("symbol-tables", run_symbol_tables), &
                 HwutChoice("relations", run_relations), HwutChoice("relation-faults", run_relation_faults), &
                 HwutChoice("binding", run_binding), &
                 HwutChoice("blanks", run_blanks), &
                 HwutChoice("named", run_named)])
    call runner%run()
end program test_hwucon
