! @hwut {
!     title:      "HWUCON parser: folded tables"
!     build      { framework: "make", target: "%.exe" }
!     choices {
!         reads      { requirements: ["test_writing_support.fortran.hwucon_tables"] }
!         "variants" { requirements: ["test_writing_support.fortran.hwucon_tables"] }
!         faults     { requirements: ["test_writing_support.fortran.hwucon_tables"] }
!     }
!     interactive: true
! }
!
! SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
! _____________________________________________________________________________
!
! PURPOSE: FOLDED TABLES, the one subject of this page (ruled 2026-12-25:
!          tests are grouped by subject, in every language): the Fortran port of
!          'python/TEST/test-tables.py', choice for choice, held against its
!          GOOD files by '.link'.
!          The texts are Fortran literals: no escape is resolved in them.
! _____________________________________________________________________________
module test_tables_choices
    use hwut_text
    use hwut_runner
    use hwucon
    implicit none

contains

    function table_text() result(text)
        character(:), allocatable :: text
        text = ""
        text = text // 'variants [ @OS [ LINUX, WINDOWS ], @T [ TCP ] ]' // NL
        text = text // 'given { root: "/opt", one: 1, base: [ "-g" ] }' // NL
        text = text // 'address [ street, house_number, zip, country ] {' // NL
        text = text // '    "Heinz": [ "Normalstreet", 5,    89123, "West Carolina" ]' // NL
        text = text // '    "Otto":  [ "Otherstreet",  4711, 64021, "East Cologne"  ]' // NL
        text = text // '}' // NL
        text = text // 'person [ name, parents ]: [' // NL
        text = text // '    [ "Gerald", "Erwin&Marry"  ]' // NL
        text = text // '    [ "Claire", "Klaus&Martha" ]' // NL
        text = text // ']' // NL
        text = text // 'line [ a, b ]: { r: [ 1, 2 ], s: [ 3, 4 ] }' // NL
        text = text // 'wide [ a      # the first' // NL
        text = text // '       b ] {' // NL
        text = text // '    r: [ 1,    # one' // NL
        text = text // '         "' // &
                      char(195) // &
                      char(188) // &
                      '" ]   // two' // NL
        text = text // '}' // NL
        text = text // 'kind [ dir, log, n, m, flags, sub, none ] {' // NL
        text = text // '    r: [ "rig", $"{root}/{dir}/log", 0x10, !{ {n} + {one} }, ~[ {base}, "-c" ], ' // &
                      '{ x: 1, y: [ 2 ] }, null ]' // NL
        text = text // '}' // NL
        text = text // 'name [ "a.b", c.d, c.e, "given" ] {' // NL
        text = text // '    x.y:   [ 1, 2, 3, 4 ]' // NL
        text = text // '    "x.y": [ 5, 6, 7, 8 ]' // NL
        text = text // '}' // NL
        text = text // 'more [ a ] { r: [ 1 ] }' // NL
        text = text // 'more [ b ] { r: [ 2 ] }' // NL
        text = text // 'more { r { c: 3 }, s: 4 }' // NL
        text = text // 'empty [ a ] { }' // NL
        text = text // 'none [ a ]: [ ]' // NL
        text = text // 'deep { y.z [ a ] { r: [ 1 ] } }' // NL
        text = text // 'tool [ exe, call ] {' // NL
        text = text // '    cc: [ "gcc", $"{exe} -c" ]' // NL
        text = text // '    ld: [ "ld",  $"{exe} -o" ]' // NL
        text = text // '}' // NL
        text = text // 'box {' // NL
        text = text // '    @OS.WINDOWS { early { cc { exe: "cl" } } }' // NL
        text = text // '    early [ exe, call ] {' // NL
        text = text // '        cc: [ "gcc", $"{exe} -c" ]' // NL
        text = text // '    }' // NL
        text = text // '}' // NL
        text = text // 'both [ exe, n ] {' // NL
        text = text // '    cc: [ "gcc", 1 ]' // NL
        text = text // '    ld: [ "ld",  2 ]' // NL
        text = text // '}' // NL
        text = text // 'nest [ exe, n ] { cc: [ "gcc", 1 ] }' // NL
        text = text // 'rows [ a, b ]: [ [ 1, 2 ], [ 3, 4 ] ]' // NL
        text = text // 'cell [ a, sub ] {' // NL
        text = text // '    r: [ 1, { x: 1' // NL
        text = text // '              @OS.WINDOWS { x: 2 } } ]' // NL
        text = text // '}' // NL
        text = text // '@OS.WINDOWS {' // NL
        text = text // '    tool { cc { exe: $"{exe}.exe" } }' // NL
        text = text // '    both [ exe ] {' // NL
        text = text // '        cc: [ "cl" ]' // NL
        text = text // '        ld: [ $"{exe}.exe" ]' // NL
        text = text // '    }' // NL
        text = text // '    nest { cc { exe: "cl", n: 2 } }' // NL
        text = text // '    @T.TCP { nest { cc { n: 3 } } }' // NL
        text = text // '    rows [ a, b ]: [ [ 5, 6 ] ]' // NL
        text = text // '}' // NL
        text = text // 'end: true' // NL
    end function

    function table_fault_text() result(text)
        character(:), allocatable :: text
        text = ""
        text = text // 'variants [ @OS [ LINUX, WINDOWS ] ]' // NL
        text = text // '# a column twice' // NL
        text = text // 't01 [ a, a ] {' // NL
        text = text // '  r: [ 1, 2 ]' // NL
        text = text // '  s: [ 3, 4 ]' // NL
        text = text // '}' // NL
        text = text // 'ok01: true' // NL
        text = text // '# two columns, one member' // NL
        text = text // 't02 [ a, a.b ] {' // NL
        text = text // '  r: [ 1, 2 ]' // NL
        text = text // '}' // NL
        text = text // 'ok02: true' // NL
        text = text // '# the same, the longer first' // NL
        text = text // 't03 [ a.b.c, a.b ] {' // NL
        text = text // '  r: [ 1, 2 ]' // NL
        text = text // '}' // NL
        text = text // 'ok03: true' // NL
        text = text // '# a column that is no path' // NL
        text = text // 't04 [ a..b, c ] {' // NL
        text = text // '  r: [ 1, 2 ]' // NL
        text = text // '}' // NL
        text = text // 'ok04: true' // NL
        text = text // '# a word of the language' // NL
        text = text // 't05 [ given, b ] {' // NL
        text = text // '  r: [ 1, 2 ]' // NL
        text = text // '}' // NL
        text = text // 'ok05: true' // NL
        text = text // '# junk behind a column' // NL
        text = text // 't06 [ a "b", c ] {' // NL
        text = text // '  r: [ 1, 2 ]' // NL
        text = text // '}' // NL
        text = text // 'ok06: true' // NL
        text = text // '# no column' // NL
        text = text // 't07 [ ] {' // NL
        text = text // '  r: [ ]' // NL
        text = text // '}' // NL
        text = text // 'ok07: true' // NL
        text = text // '# a cell missing' // NL
        text = text // 't08 [ a, b, c ] {' // NL
        text = text // '  r: [ 1 ]' // NL
        text = text // '  s: [ 2, 3, 4 ]' // NL
        text = text // '}' // NL
        text = text // 'ok08: true' // NL
        text = text // '# cells too many' // NL
        text = text // 't09 [ a ] {' // NL
        text = text // '  r: [ 1, 2, 3 ]' // NL
        text = text // '  s: [ 4 ]' // NL
        text = text // '}' // NL
        text = text // 'ok09: true' // NL
        text = text // '# a cell that is no value' // NL
        text = text // 't10 [ a, b ] {' // NL
        text = text // '  r: [ yes, 1 ]' // NL
        text = text // '  s: [ 2, "x ]' // NL
        text = text // '  u: [ 3, 4 ]' // NL
        text = text // '}' // NL
        text = text // 'ok10: true' // NL
        text = text // '# a blank separates no cells' // NL
        text = text // 't11 [ a, b ] {' // NL
        text = text // '  r: [ 1 2, 3 ]' // NL
        text = text // '}' // NL
        text = text // 'ok11: true' // NL
        text = text // '# a cell with a key' // NL
        text = text // 't12 [ a, b ] {' // NL
        text = text // '  r: [ 1, b: 2 ]' // NL
        text = text // '}' // NL
        text = text // 'ok12: true' // NL
        text = text // '# a cell names one behind it' // NL
        text = text // 't13 [ a, b ] {' // NL
        text = text // '  r: [ $"{b}", "x" ]' // NL
        text = text // '}' // NL
        text = text // 'ok13: true' // NL
        text = text // '# a row does not end' // NL
        text = text // 't14 [ a, b ] {' // NL
        text = text // '  r: [ 1, 2' // NL
        text = text // '  s: [ 3, 4 ]' // NL
        text = text // '}' // NL
        text = text // 'ok14: true' // NL
        text = text // '# a row of a list does not end' // NL
        text = text // 't15 [ a ]: [' // NL
        text = text // '  [ 1' // NL
        text = text // '  [ 2 ]' // NL
        text = text // ']' // NL
        text = text // 'ok15: true' // NL
        text = text // '# a row before the brace' // NL
        text = text // 't16 [ a ] { r: [ 1 }' // NL
        text = text // 'ok16: true' // NL
        text = text // '# a row twice' // NL
        text = text // 't17 [ a ] {' // NL
        text = text // '  r: [ 1 ]' // NL
        text = text // '  r: [ 2 ]' // NL
        text = text // '}' // NL
        text = text // 'ok17: true' // NL
        text = text // '# a row written as an object' // NL
        text = text // 't18 [ a ] {' // NL
        text = text // '  r { a: 1 }' // NL
        text = text // '  s: { a: 1' // NL
        text = text // '  }' // NL
        text = text // '  u: [ 1 ]' // NL
        text = text // '}' // NL
        text = text // 'ok18: true' // NL
        text = text // '# a row that is a value' // NL
        text = text // 't19 [ a ] {' // NL
        text = text // '  r: 1' // NL
        text = text // '  s: [ 2 ]' // NL
        text = text // '}' // NL
        text = text // 'ok19: true' // NL
        text = text // '# the same in a list' // NL
        text = text // 't20 [ a ]: [' // NL
        text = text // '  { a: 1 }' // NL
        text = text // '  1' // NL
        text = text // '  [ 2 ]' // NL
        text = text // ']' // NL
        text = text // 'ok20: true' // NL
        text = text // '# junk behind a row' // NL
        text = text // 't21 [ a ]: [' // NL
        text = text // '  [ 1 ] 5' // NL
        text = text // '  [ 2 ]' // NL
        text = text // ']' // NL
        text = text // 'ok21: true' // NL
        text = text // '# a section between the rows' // NL
        text = text // 't22 [ a ] {' // NL
        text = text // '  r: [ 1 ]' // NL
        text = text // '  @OS.WINDOWS { r {' // NL
        text = text // '    a: 2 } }' // NL
        text = text // '  s: [ 3 ]' // NL
        text = text // '}' // NL
        text = text // 'ok22: true' // NL
        text = text // '# a section in a row' // NL
        text = text // 't23 [ a ] {' // NL
        text = text // '  r: [ @OS.WINDOWS { a: 1 } ]' // NL
        text = text // '}' // NL
        text = text // 'ok23: true' // NL
        text = text // '# a section in a list of rows' // NL
        text = text // 't24 [ a ]: [' // NL
        text = text // '  @OS.WINDOWS { a: 1 }' // NL
        text = text // '  [ 1 ]' // NL
        text = text // ']' // NL
        text = text // 'ok24: true' // NL
        text = text // '# a value stands under the name' // NL
        text = text // 't25: 1' // NL
        text = text // 't25 [ a ] {' // NL
        text = text // '  r: [ 1 ]' // NL
        text = text // '}' // NL
        text = text // 'ok25: true' // NL
        text = text // '# the '':'' of a list forgotten' // NL
        text = text // 't26 [ "a", "b" ]' // NL
        text = text // 'ok26: true' // NL
        text = text // '# the '':'' before rows forgotten' // NL
        text = text // 't27 [ a ] [ [ 1 ] ]' // NL
        text = text // 'ok27: true' // NL
        text = text // '# a no-break space' // NL
        text = text // 't28' // &
                      char(194) // &
                      char(160) // &
                      '[ a,' // &
                      char(194) // &
                      char(160) // &
                      'b ] {' // NL
        text = text // '  r: [ 1,' // &
                      char(194) // &
                      char(160) // &
                      '2 ]' // NL
        text = text // '}' // NL
        text = text // 'ok28: true' // NL
        text = text // '# what the table does not state' // NL
        text = text // 'o29 {' // NL
        text = text // '  t29 [ a ] { r: [ 1 ] }' // NL
        text = text // '  @OS.WINDOWS { t29 { r { b: 1 }, s { a: 1 } } }' // NL
        text = text // '}' // NL
        text = text // 'ok29: true' // NL
        text = text // '# a cell is a value, and stays one' // NL
        text = text // 'o30 {' // NL
        text = text // '  t30 [ a ] { r: [ 1 ] }' // NL
        text = text // '  @OS.WINDOWS { t30 { r { a { x: 1 } } } }' // NL
        text = text // '}' // NL
        text = text // 'ok30: true' // NL
        text = text // '# ''given'' is no table' // NL
        text = text // 'given [ a ]' // NL
        text = text // 'ok31: true' // NL
    end function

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

    subroutine run_for(label, text, names)
        ! RETURN: nothing; as 'run', 'text' read for the variants 'names', which
        !         are parted by commas.
        character(*), intent(in)      :: label, text, names
        type(HwuconReading)           :: reading
        type(HwuconDocument)          :: document
        type(ParseFault), allocatable :: fault(:)
        type(string), allocatable     :: name(:)
        character(:), allocatable     :: error
        integer                       :: i
        name = split_lines(replace_all(names, ",", NL))
        if( len(names) == 0 ) then
            reading%variants = name(1:0)
            call banner(label // "no variant")
        else
            reading%variants = name
            call banner(label // replace_all(names, ",", ", "))
        end if
        call parse_for(lines(text), "f.hocon", reading, document, fault, error)
        if( len(error) > 0 ) then
            call say("ValueError: " // error)
            return
        end if
        call show(document, document%root, 0)
        do i = 1, size(fault)
            call say("FAULT " // fault(i)%str())
        end do
    end subroutine

    subroutine run_reads()
        ! RETURN: nothing; every form of a folded table, read for no variant.
        call run_for("read for ", table_text(), "")
    end subroutine

    subroutine run_variants()
        ! RETURN: nothing; the same text read for one variant and for two.
        call run_for("read for ", table_text(), "OS.WINDOWS")
        call run_for("read for ", table_text(), "OS.WINDOWS,T.TCP")
    end subroutine

    subroutine run_faults()
        ! RETURN: nothing; the faults of folded tables, read for no variant and
        !         for one.
        call run_for("faults, read for ", table_fault_text(), "")
        call run_for("faults, read for ", table_fault_text(), "OS.WINDOWS")
        call run("the columns do not end", 't [ a, b')
    end subroutine

end module test_tables_choices

program test_tables
    ! THE CHOICES ARE MODULE PROCEDURES: a procedure pointer to an internal
    ! one would need a trampoline, and with it an executable stack.
    use hwut_runner
    use test_tables_choices
    implicit none
    type(HwutRunner) :: runner
    runner = HwutRunner("HWUCON parser: folded tables;", [ &
                 HwutChoice("reads", run_reads), HwutChoice("variants", run_variants), &
                 HwutChoice("faults", run_faults)])
    call runner%run()
end program test_tables
