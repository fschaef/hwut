! @hwut {
!     title:      "HWUCON parser: access"
!     build      { framework: "make", target: "%.exe" }
!     choices {
!         positions { requirements: ["test_writing_support.fortran.hwucon_access"] }
!         sources   { requirements: ["test_writing_support.fortran.hwucon_access"] }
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

    subroutine run(label, text)
        ! RETURN: nothing; 'text' was parsed, its tree and faults printed.
        character(*), intent(in)      :: label, text
        type(HwuconDocument)          :: document
        type(ParseFault), allocatable :: fault(:)
        integer                       :: i
        call banner(label)
        call parse(text, "f.hocon", document, fault)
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
        integer                       :: i
        reading%variants = named(names)
        if( present(given) ) reading%given = given
        call banner(label // joined(reading%variants, "no variant"))
        call parse(text, "f.hocon", document, fault, reading)
        if( present(triggered) ) triggered = reading%triggered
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
        type(string), allocatable     :: set(:)
        integer                       :: i
        call run("the shared text", shared_text())
        call plain%add("test", "test-a.py")
        call plain%add("choice", "fast")
        set = split_lines(NL // "OS.WINDOWS")
        do i = 1, size(set)
            reading%variants = named(set(i)%s)
            call parse(shared_text(), "shared.conf", document, fault, reading)
            if( .not. givens(document, table) ) call say("no givens")
            call banner("its givens, read for " // joined(reading%variants, "no variant"))
            call show(table, table%root, 0)
            call say("variants declared: " // joined(table%variants, "none"))
            call run_for("handed in, with {test, choice}, read for ", using_text(), set(i)%s, [table, plain])
        end do
        call run("nothing handed in", using_text())
        call banner("a text without givens")
        call parse("a: 1" // NL, "f.hocon", document, fault)
        if( givens(document, table) ) then
            call say("a table")
        else
            call say("None")
        end if
    end subroutine

    recursive function tree_text(document, k, indent) result(text)
        ! RETURN: the annotated tree from the node at position 'k', as 'show'
        !         prints it, every line ended by NL.
        type(HwuconDocument), intent(in) :: document
        integer, intent(in)             :: k, indent
        character(:), allocatable       :: text, pad
        integer                         :: i, c
        pad = repeat(" ", 4 * indent)
        associate( node => document%node(k) )
            select case( node%kind )
            case( OBJECT_NODE )
                text = pad // "{ at " // node%position%str() // NL
                do i = 1, size(node%child)
                    c = node%child(i)
                    text = text // pad // "  key '" // document%node(c)%key // "' at " &
                           // document%node(c)%key_position%str() // " ->" // NL // tree_text(document, c, indent + 1)
                end do
                text = text // pad // "}" // NL
            case( LIST_NODE )
                text = pad // "[ at " // node%position%str() // NL
                do i = 1, size(node%child)
                    text = text // tree_text(document, node%child(i), indent + 1)
                end do
                text = text // pad // "]" // NL
            case default
                text = pad // node%value_repr() // " (" // node%type_name() // ") at " // node%position%str() // NL
            end select
        end associate
    end function

    function shown(source, stream_f) result(text)
        ! RETURN: what reading 'source' gives -- the tree and the faults, as
        !         'run' prints them; 'stream_f': read from a unit the bytes
        !         were written to.
        character(*), intent(in)      :: source
        logical, intent(in)           :: stream_f
        character(:), allocatable     :: text
        type(HwuconDocument)          :: document
        type(ParseFault), allocatable :: fault(:)
        integer                       :: i, unit
        if( stream_f ) then
            open(newunit = unit, status = "scratch", access = "stream", form = "unformatted")
            write(unit) source
            rewind(unit)
            call parse(unit, "f.hocon", document, fault)
            close(unit)
        else
            call parse(source, "f.hocon", document, fault)
        end if
        text = tree_text(document, document%root, 0)
        do i = 1, size(fault)
            text = text // "FAULT " // fault(i)%str() // NL
        end do
    end function

    function utf16(text, big_f) result(bytes)
        ! RETURN: the UTF-8 'text' as UTF-16 of the byte order 'big_f' says,
        !         behind its mark.
        character(*), intent(in)  :: text
        logical, intent(in)       :: big_f
        character(:), allocatable :: bytes
        integer                   :: i, k, lead, length, code
        bytes = two(65279)
        i = 1
        do while( i <= len(text) )
            lead = iachar(text(i:i))
            if(      lead < 128 ) then; length = 1; code = lead
            else if( lead < 224 ) then; length = 2; code = iand(lead, 31)
            else if( lead < 240 ) then; length = 3; code = iand(lead, 15)
            else;                       length = 4; code = iand(lead, 7)
            end if
            do k = 1, length - 1
                code = code * 64 + iand(iachar(text(i + k:i + k)), 63)
            end do
            i = i + length
            if( code < 65536 ) then
                bytes = bytes // two(code)
            else
                bytes = bytes // two(55296 + (code - 65536) / 1024) // two(56320 + iand(code - 65536, 1023))
            end if
        end do
    contains
        function two(unit) result(pair)
            ! RETURN: the two bytes of a unit, in the order asked for.
            integer, intent(in) :: unit
            character(2)        :: pair
            if( big_f ) then
                pair = achar(unit / 256) // achar(iand(unit, 255))
            else
                pair = achar(iand(unit, 255)) // achar(unit / 256)
            end if
        end function
    end function

    subroutine run_sources()
        ! RETURN: nothing; one text in eighteen forms reads alike, and bytes
        !         that are no text are one fault. A STRING OF FORTRAN IS BYTES:
        !         "a string" and "UTF-8" are one and the same.
        character(*), parameter :: TEXT = 'name: "probe"' // NL // &
            'city: "K' // char(195) // char(182) // 'ln ' &
            // char(240) // char(159) // char(152) // char(128) // '"' // NL // &
            'port = 7' // NL // &
            'last: [1, 2]' // NL
        character(6), parameter  :: END_NAME(3)  = [character(6) :: "LF", "CR LF", "CR"]
        character(16), parameter :: FORM_NAME(6) = [character(16) :: "a string", "UTF-8", "UTF-8 with mark", "UTF-16 LE", &
                                                    "UTF-16 BE", "a stream"]
        character(:), allocatable     :: first, answer, ended
        type(HwuconDocument)          :: document
        type(ParseFault), allocatable :: fault(:)
        integer                       :: e, f, i, k
        call banner("the text, lines ended by LF, a string")
        first = shown(TEXT, .false.)
        call say(first(:len(first) - 1))
        call banner("the same text in every form")
        do e = 1, 3
            select case( e )
            case( 1 );    ended = TEXT
            case( 2 );    ended = replace_all(TEXT, NL, achar(13) // NL)
            case default; ended = replace_all(TEXT, NL, achar(13))
            end select
            do f = 1, 6
                select case( f )
                case( 1, 2 ); answer = shown(ended, .false.)
                case( 3 );    answer = shown(char(239) // char(187) // char(191) // ended, .false.)
                case( 4 );    answer = shown(utf16(ended, .false.), .false.)
                case( 5 );    answer = shown(utf16(ended, .true.), .false.)
                case default; answer = shown(ended, .true.)
                end select
                if( answer == first ) then
                    call say(END_NAME(e) // " " // FORM_NAME(f) // " as the first")
                else
                    call say(END_NAME(e) // " " // FORM_NAME(f) // " DIFFERS:" // NL // answer)
                end if
            end do
        end do
        call banner("bytes that are no text")
        do i = 1, 2
            if( i == 1 ) then
                call parse("a: 1" // NL // 'b: "' // char(255) // '"' // NL, "f.hocon", document, fault)
            else
                call parse(utf16("a: 1" // NL // "b", .false.) // char(0) // char(216) // "c" // char(0), &
                           "f.hocon", document, fault)
            end if
            do k = 1, size(fault)
                call say("FAULT " // fault(k)%str())
            end do
            call say("entries: " // str(size(document%node(document%root)%child)))
        end do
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
                 HwutChoice("symbol-tables", run_symbol_tables), &
                 HwutChoice("sources", run_sources)])
    call runner%run()
end program test_access
