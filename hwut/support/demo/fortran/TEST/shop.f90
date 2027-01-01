! @hwut {
!     title:     "Demo: a shop's stock -- what the directory's hwut.conf arranges"
!     build     { framework: "make", target: "%.exe" }
!     tolerance { stderr_ignored: true }
!     choices {
!         sell   { requirements: ["$p.region.unordered_table", "$p.compare.stderr_ignored", "$p.conf.collision"] }
!         report { requirements: ["$p.conf.output_file", "$p.region.keyed_table_separator", "$p.conf.dependency",
!                              "$p.conf.frame_scripts", "$p.conf.test_scripts", "$p.compare.stderr_ignored"]
!                  output:   ["<stdout>", "stock.csv"] }
!     }
! }
!
! _____________________________________________________________________________
! SUBJECT  the stock of a small shop, kept in two text files in 'TMP/': a
!          delivery comes in, three clerks sell at once, and the stock is
!          reported.
!              stock.txt     'item quantity', one line per item
!              journal.txt   'item change source', one line per movement
! REQUIREMENT  Every movement of the stock is journalled, so that the stock
!              always ADDS UP: opening quantity plus the journal's movements.
!
! THE DIRECTORY ARRANGES WHAT NO SINGLE TEST CAN -- in 'hwut.conf' beside
! this file, read it first. hwut, when it enters this directory:
!
!     on_entry        'make ... && ./fixture.exe open': the helpers built, a
!                     fresh stock and journal
!     on_before_test  './fixture.exe check before $HWUT_TEST $HWUT_CHOICE',
!     on_after_test   './fixture.exe check after ...': around every test run,
!                     whether the stock adds up, into 'TMP/frame.log'
!     on_exit         './fixture.exe close'
!     apps            'delivery.json' is a test, though it carries no header:
!                     'admit' takes it out of the files hwut ignores by
!                     default ('*.json'); 'execute' says how it is run --
!                     'shop.exe deliver delivery.json'.
!     collision       'delivery.json' and 'shop.f90 sell' both read the
!                     stock, change it and write it back. Run at the same
!                     time, one would overwrite what the other wrote. The
!                     clerks' mutex holds within one process and does not
!                     help here: NOTHING BUT 'collision' keeps the two
!                     apart. hwut never runs them at once.
!     dependency      'shop.f90 report' runs after both, whatever their
!                     verdict: it reports what they left.
!
! STDERR  Every movement of the stock is logged on stderr, as a server would; the
! header says 'stderr_ignored: true': the words there are on purpose.
!
! CHOICES
!
! sell     three clerks sell at once, each in an OpenMP thread; OpenMP's
!          mutex, 'critical', lets one at a time at the stock. The sales are
!          printed as '##! table unordered sep={;}': rows of 'item;qty', in
!          any order -- 'apple;1' stands four times.
! report   the stock, as '##! table key=0 sep={;}', and the same rows written
!          to 'stock.csv' ('output' names it; its GOOD is the Python
!          demonstration's, by '.link'). Then the frame log: what
!          'on_before_test' and 'on_after_test' found around the delivery and
!          the sale ('##! potpourri'), and before this report.
! deliver  (no choice -- 'execute' of 'delivery.json' calls it) books a
!          delivery note: every line on the stock and into the journal.
!          Fortran reads no JSON: the note is scanned here, as far as a
!          delivery note goes.
! _____________________________________________________________________________
module shop_cases
    use, intrinsic :: iso_fortran_env, only: error_unit
    use shop_stock
    use hwut_text
    implicit none
    private
    public :: deliver, sell, report

contains

    subroutine stock_read(item, qty)
        ! RETURN: nothing; 'item' holds every item in stock, sorted, 'qty' its
        !         quantity. Exits 1 where there is no stock: 'on_entry' writes
        !         it.
        type(string), allocatable, intent(out) :: item(:)
        integer, allocatable, intent(out)      :: qty(:)
        type(string), allocatable              :: found(:)
        integer, allocatable                   :: n(:)
        integer                                :: i
        if( .not. exists_f(here("TMP/stock.txt")) ) then
            write(error_unit, '(a)') "shop.f90: no " // here("TMP/stock.txt") // " -- 'on_entry' writes it; " &
                                     // "by hand: 'hwut.execute fixture open'"
            stop 1, quiet = .true.
        end if
        call rows_read(here("TMP/stock.txt"), found, n)
        item = found
        call sort_strings(item)
        qty = [(n(text_index(found, item(i)%s)), i = 1, size(item))]
    end subroutine

    subroutine move(item, delta, source)
        ! RETURN: nothing; the stock of 'item' is changed by 'delta', the
        !         movement journalled as from 'source' and logged on stderr.
        !         Exits 1 where the shop has no such item; nothing is changed
        !         then.
        !
        ! READ, CHANGE, WRITE BACK: who calls it sees to it that nobody else
        ! does so meanwhile -- the clerks by 'critical', two test runs by
        ! 'collision'.
        character(*), intent(in)  :: item, source
        integer, intent(in)       :: delta
        type(string), allocatable :: name(:), row(:)
        integer, allocatable      :: qty(:)
        character(:), allocatable :: movement
        integer                   :: i, k
        call stock_read(name, qty)
        k = text_index(name, item)
        if( k == 0 ) then
            write(error_unit, '(a)') "shop.f90: the shop has no '" // item // "'"
            stop 1, quiet = .true.
        end if
        qty(k) = qty(k) + delta
        allocate(row(size(name)))
        do i = 1, size(name)
            row(i)%s = name(i)%s // " " // str(qty(i))
        end do
        call written(here("TMP/stock.txt"), row)
        movement = item // " " // trim(merge("+", " ", delta >= 0)) // str(delta) // " " // source
        call appended(here("TMP/journal.txt"), movement)
        write(error_unit, '(a)') "moved: " // movement
    end subroutine

    ! _________________________________________________________________________
    ! deliver -- the delivery note
    !
    subroutine tokens_of(text, token)
        ! RETURN: nothing; 'token' holds the JSON tokens of 'text' in order:
        !         a string without its quotes (no escapes: a delivery note
        !         has none), a number, or one of '{}[]:,'.
        character(*), intent(in)               :: text
        type(string), allocatable, intent(out) :: token(:)
        integer                                :: i, j
        allocate(token(0))
        i = 1
        do while( i <= len(text) )
            select case( text(i:i) )
            case( '"' )
                j = index(text(i + 1:), '"') + i
                call push(token, text(i + 1:j - 1))
                i = j + 1
            case( "{", "}", "[", "]", ":", "," )
                call push(token, text(i:i))
                i = i + 1
            case( "-", "0":"9" )
                j = i
                do while( j < len(text) )
                    if( verify(text(j + 1:j + 1), "0123456789") /= 0 ) exit
                    j = j + 1
                end do
                call push(token, text(i:j))
                i = j + 1
            case default
                i = i + 1
            end select
        end do
    end subroutine

    subroutine deliver(path)
        ! RETURN: nothing; the delivery note in 'path' is booked and printed.
        character(*), intent(in)  :: path
        type(string), allocatable :: token(:), item(:)
        integer, allocatable      :: qty(:)
        character(:), allocatable :: note, supplier, text
        character(4096)           :: buffer
        integer                   :: unit, status, i, value
        text = ""
        open(newunit = unit, file = path, status = "old", action = "read")
        do
            read(unit, '(a)', iostat = status) buffer
            if( status /= 0 ) exit
            text = text // trim(buffer) // NL
        end do
        close(unit)
        call tokens_of(text, token)
        allocate(item(0), qty(0))
        do i = 1, size(token) - 2
            if( token(i + 1)%s /= ":" ) cycle
            select case( token(i)%s )
            case( "note" );     note     = token(i + 2)%s
            case( "supplier" ); supplier = token(i + 2)%s
            case( "item" );     call push(item, token(i + 2)%s)
            case( "qty" )
                read(token(i + 2)%s, *) value
                qty = [qty, value]
            end select
        end do
        do i = 1, size(item)
            call move(item(i)%s, qty(i), note)
        end do
        call say("delivery note " // note // " from " // supplier // ":")
        do i = 1, size(item)
            call say("    " // item(i)%s // repeat(" ", max(0, 6 - len(item(i)%s))) // " +" // str(qty(i)))
        end do
    end subroutine

    ! _________________________________________________________________________
    ! sell -- three clerks at once
    !
    subroutine sell()
        ! RETURN: nothing; three clerks sold at once; every sale is printed.
        character(5), parameter :: CLERK(3)    = ["anna ", "ben  ", "chloe"]
        character(5), parameter :: GOODS(3, 3) = reshape(["apple", "apple", "pear ", &
                                                          "apple", "plum ", "     ", &
                                                          "apple", "     ", "     "], [3, 3])
        type(string)              :: sale(6)
        type(string), allocatable :: item(:)
        integer, allocatable      :: qty(:)
        integer                   :: sale_n, k, j
        call stock_read(item, qty)           ! exits here where there is no shop
        sale_n = 0
        !$omp parallel do num_threads(3) private(j) schedule(static, 1)
        do k = 1, 3
            do j = 1, 3
                if( GOODS(j, k) == "" ) exit
                !$omp critical (stock)
                call move(trim(GOODS(j, k)), -1, trim(CLERK(k)))
                sale_n = sale_n + 1
                sale(sale_n)%s = trim(GOODS(j, k)) // ";1"
                !$omp end critical (stock)
            end do
        end do
        !$omp end parallel do
        call say("sales, item;qty -- in the order the clerks booked them:")
        call say("##! table unordered sep={;}")
        do k = 1, sale_n
            call say(sale(k)%s)
        end do
        call say("####")
    end subroutine

    ! _________________________________________________________________________
    ! report -- the stock and the frame
    !
    subroutine report()
        ! RETURN: nothing; prints the stock and the frame log; writes
        !         'stock.csv'.
        type(string), allocatable :: item(:), line_list(:), row(:)
        integer, allocatable      :: qty(:)
        character(4096)           :: buffer
        integer                   :: unit, status, i, n
        call stock_read(item, qty)
        allocate(row(0))
        call push(row, "item;qty")
        do i = 1, size(item)
            call push(row, item(i)%s // ";" // str(qty(i)))
        end do
        call written(here("stock.csv"), row)
        call say("stock, item;qty (also written to stock.csv):")
        call say("##! table key=0 sep={;}")
        do n = minval(qty), maxval(qty)      ! the smallest quantity first
            do i = 1, size(item)
                if( qty(i) == n ) call say(item(i)%s // ";" // str(qty(i)))
            end do
        end do
        call say("####")
        allocate(line_list(0))
        open(newunit = unit, file = here("TMP/frame.log"), status = "old", action = "read")
        do
            read(unit, '(a)', iostat = status) buffer
            if( status /= 0 ) exit
            call push(line_list, trim(buffer))
        end do
        close(unit)
        call say("the frame, around the delivery and the sale:")
        call say("##! potpourri")
        do i = 1, size(line_list)
            if( index(line_list(i)%s, "shop.f90 report") == 0 ) call say(line_list(i)%s)
        end do
        call say("####")
        do i = 1, size(line_list)
            if( index(line_list(i)%s, "shop.f90 report") /= 0 ) call say(line_list(i)%s)
        end do
    end subroutine

end module shop_cases

program shop
    use shop_cases
    use hwut_text, only: say
    implicit none
    character(4096) :: command, path

    call get_command_argument(1, command)
    call get_command_argument(2, path)
    select case( trim(command) )
    case( "deliver" ); call deliver(trim(path))
    case( "sell" );    call sell()
    case( "report" );  call report()
    case default
        call say("choices: sell, report")
        stop 1, quiet = .true.
    end select
    call say("<hwut-end>")
end program shop
