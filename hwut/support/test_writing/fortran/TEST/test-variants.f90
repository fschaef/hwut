! @hwut {
!     title:      "HWUCON parser: variants"
!     build      { framework: "make", target: "%.exe" }
!     choices {
!         "variants"        { requirements: ["test_writing_support.fortran.hwucon_variants"] }
!         variant-faults    { requirements: ["test_writing_support.fortran.hwucon_variants"] }
!     }
!     interactive: true
! }
!
! SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
! _____________________________________________________________________________
!
! PURPOSE: The Fortran port of 'python/TEST/test-variants.py', choice for
!          choice, held against its GOOD files by '.link'. A value prints as
!          Python's '%r (type)' prints it. The texts are Fortran literals: no
!          escape is resolved in them, so a backslash stands for itself.
! _____________________________________________________________________________
module test_variants_choices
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

end module test_variants_choices

program test_variants
    ! THE CHOICES ARE MODULE PROCEDURES: a procedure pointer to an internal
    ! one would need a trampoline, and with it an executable stack.
    use hwut_runner
    use test_variants_choices
    implicit none
    type(HwutRunner) :: runner
    runner = HwutRunner("HWUCON parser: variants;", [ &
                 HwutChoice("variants", run_variants), HwutChoice("variant-faults", run_variant_faults)])
    call runner%run()
end program test_variants
