! @hwut {
!     title:      "HWUCON parser: faults"
!     build      { framework: "make", target: "%.exe" }
!     choices {
!         faults    { requirements: ["test_writing_support.fortran.hwucon_faults"] }
!         fuzz      { requirements: ["test_writing_support.fortran.hwucon_faults"] }
!         room      { requirements: ["test_writing_support.fortran.hwucon_faults"] }
!         refused   { requirements: ["test_writing_support.fortran.hwucon_faults"] }
!         unclosed  { requirements: ["test_writing_support.fortran.hwucon_faults"] }
!     }
!     interactive: true
! }
!
! SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
! _____________________________________________________________________________
!
! PURPOSE: The Fortran port of 'python/TEST/test-faults.py', choice for
!          choice, held against its GOOD files by '.link'. A value prints as
!          Python's '%r (type)' prints it; the fuzz draws the same edits from
!          the same seed ('deterministic_random'). Fortran raises nothing and
!          has no signal to end a parse with: 'exception' and 'hang' are 0,
!          and a parse that does not end is stopped by hwut's limit on the
!          page -- the parser holds no bound of its own.
!          The texts are Fortran literals: no escape is resolved in them, so
!          a backslash stands for itself.
! _____________________________________________________________________________
module test_faults_choices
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

    subroutine run_refused()
        call run("refused, each by name", &
            'include "other.conf"' // NL // &
            '"include": "a.conf"' // NL // &
            'a: ${outside.value}' // NL // &
            'b += appended' // NL // &
            'd: survives' // NL)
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
        character(:), allocatable     :: text
        character(12)                 :: label
        integer                       :: n, k, clean, with_faults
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
        do n = 1, FUZZ_INPUT_N
            k    = stream%select(size(seed))
            text = mutated(stream, seed(k)%s, alphabet)
            call parse(text, "f.hocon", document, fault)
            if( size(fault) > 0 ) then
                with_faults = with_faults + 1
            else
                clean = clean + 1
            end if
        end do
        call banner(str(FUZZ_INPUT_N) // " mutated headers")
        label = "clean";       call say("    " // label // " " // str(clean))
        label = "with faults"; call say("    " // label // " " // str(with_faults))
        label = "hang";        call say("    " // label // " " // str(0))      ! see PURPOSE
        label = "exception";   call say("    " // label // " " // str(0))      ! Fortran raises nothing
    end subroutine

    subroutine run_room()
        ! RETURN: nothing; the room for faults is the caller's to give: with
        !         none given every fault is collected; with N the reading stops
        !         at the N-th, and there is no document.
        character(*), parameter :: TEXT = "a: 1" // NL // "b = 2" // NL // "c: yes" // NL // "d: [1, ${x}]" // NL // "e: 5" // NL
        integer, parameter      :: ROOM(5) = [0, 1, 2, 3, 9]
        type(HwuconReading)           :: reading
        type(HwuconDocument)          :: document
        type(ParseFault), allocatable :: fault(:)
        integer                       :: i, k
        do i = 1, size(ROOM)
            if( ROOM(i) == 0 ) then
                call banner("room for every fault")
            else
                call banner("room for " // str(ROOM(i)))
            end if
            reading%fault_max = ROOM(i)
            call parse(TEXT, "f.hocon", document, fault, reading)
            do k = 1, size(fault)
                call say("FAULT " // fault(k)%str())
            end do
            call say("entries: " // str(size(document%node(document%root)%child)))
        end do
    end subroutine

end module test_faults_choices

program test_faults
    ! THE CHOICES ARE MODULE PROCEDURES: a procedure pointer to an internal
    ! one would need a trampoline, and with it an executable stack.
    use hwut_runner
    use test_faults_choices
    implicit none
    type(HwutRunner) :: runner
    runner = HwutRunner("HWUCON parser: faults;", [ &
                 HwutChoice("refused", run_refused), &
                 HwutChoice("unclosed", run_unclosed), HwutChoice("fuzz", run_fuzz), &
                 HwutChoice("faults", run_faults), &
                 HwutChoice("room", run_room)])
    call runner%run()
end program test_faults
