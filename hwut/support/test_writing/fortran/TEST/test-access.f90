! @hwut {
!     title:      "HWUCON parser: access"
!     build      { framework: "make", target: "%.exe" }
!     choices {
!         positions { requirements: ["test_writing_support.fortran.hwucon_access"] }
!         symbol-tables     { requirements: ["test_writing_support.fortran.hwucon_access"] }
!     }
!     interactive: true
! }
!
! SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
! _____________________________________________________________________________
!
! PURPOSE: The Fortran port of 'python/TEST/test-access.py', choice for
!          choice, held against its GOOD files by '.link'. A value prints as
!          Python's '%r (type)' prints it. The texts are Fortran literals: no
!          escape is resolved in them, so a backslash stands for itself.
! _____________________________________________________________________________
module test_access_choices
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

    subroutine run_positions()
        character(*), parameter :: TEXT = 'hwut {' // NL // &
            '    title: "T"' // NL // &
            '}'
        call run("plain: as its own file", TEXT)
        call run("offset: same text, region begins at line 40, 3 columns stripped", TEXT, 39, 3)
    end subroutine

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

end module test_access_choices

program test_access
    ! THE CHOICES ARE MODULE PROCEDURES: a procedure pointer to an internal
    ! one would need a trampoline, and with it an executable stack.
    use hwut_runner
    use test_access_choices
    implicit none
    type(HwutRunner) :: runner
    runner = HwutRunner("HWUCON parser: access;", [ &
                 HwutChoice("positions", run_positions), &
                 HwutChoice("symbol-tables", run_symbol_tables)])
    call runner%run()
end program test_access
