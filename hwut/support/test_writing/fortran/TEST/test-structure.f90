! @hwut {
!     title:      "HWUCON parser: structure"
!     build      { framework: "make", target: "%.exe" }
!     choices {
!         comments  { requirements: ["test_writing_support.fortran.hwucon_structure"] }
!         named     { requirements: ["test_writing_support.fortran.hwucon_structure"] }
!         binding   { requirements: ["test_writing_support.fortran.hwucon_structure"] }
!         blanks    { requirements: ["test_writing_support.fortran.hwucon_structure"] }
!         paths     { requirements: ["test_writing_support.fortran.hwucon_structure"] }
!         oneline   { requirements: ["test_writing_support.fortran.hwucon_structure"] }
!         structure { requirements: ["test_writing_support.fortran.hwucon_structure"] }
!     }
!     interactive: true
! }
!
! SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
! _____________________________________________________________________________
!
! PURPOSE: The Fortran port of 'python/TEST/test-structure.py', choice for
!          choice, held against its GOOD files by '.link'. A value prints as
!          Python's '%r (type)' prints it. The texts are Fortran literals: no
!          escape is resolved in them, so a backslash stands for itself.
! _____________________________________________________________________________
module test_structure_choices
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

    function named(text) result(names)
        ! RETURN: the variants of 'text', parted by commas.
        character(*), intent(in)  :: text
        type(string), allocatable :: names(:)
        names = split_lines(replace_all(text, ",", NL))
        if( len(text) == 0 ) names = names(1:0)
    end function

end module test_structure_choices

program test_structure
    ! THE CHOICES ARE MODULE PROCEDURES: a procedure pointer to an internal
    ! one would need a trampoline, and with it an executable stack.
    use hwut_runner
    use test_structure_choices
    implicit none
    type(HwutRunner) :: runner
    runner = HwutRunner("HWUCON parser: structure;", [ &
                 HwutChoice("structure", run_structure), &
                 HwutChoice("oneline", run_oneline), HwutChoice("comments", run_comments), &
                 HwutChoice("paths", run_paths), &
                 HwutChoice("binding", run_binding), &
                 HwutChoice("blanks", run_blanks), &
                 HwutChoice("named", run_named)])
    call runner%run()
end program test_structure
