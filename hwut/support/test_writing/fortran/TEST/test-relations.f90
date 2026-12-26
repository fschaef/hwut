! @hwut {
!     title:      "HWUCON parser: relations"
!     build      { framework: "make", target: "%.exe" }
!     choices {
!         own-keys  { requirements: ["test_writing_support.fortran.hwucon_relations"] }
!         derived   { requirements: ["test_writing_support.fortran.hwucon_relations"] }
!         template  { requirements: ["test_writing_support.fortran.hwucon_relations"] }
!         relations         { requirements: ["test_writing_support.fortran.hwucon_relations"] }
!         relation-faults   { requirements: ["test_writing_support.fortran.hwucon_relations"] }
!     }
!     interactive: true
! }
!
! SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
! _____________________________________________________________________________
!
! PURPOSE: The Fortran port of 'python/TEST/test-relations.py', choice for
!          choice, held against its GOOD files by '.link'. A value prints as
!          Python's '%r (type)' prints it. The texts are Fortran literals: no
!          escape is resolved in them, so a backslash stands for itself.
! _____________________________________________________________________________
module test_relations_choices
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

end module test_relations_choices

program test_relations
    ! THE CHOICES ARE MODULE PROCEDURES: a procedure pointer to an internal
    ! one would need a trampoline, and with it an executable stack.
    use hwut_runner
    use test_relations_choices
    implicit none
    type(HwutRunner) :: runner
    runner = HwutRunner("HWUCON parser: relations;", [ &
                 HwutChoice("template", run_template), &
                 HwutChoice("derived", run_derived), &
                 HwutChoice("own-keys", run_ownkeys), &
                 HwutChoice("relations", run_relations), HwutChoice("relation-faults", run_relation_faults)])
    call runner%run()
end program test_relations
