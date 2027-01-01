! _____________________________________________________________________________
! THE SHOP'S FIXTURE -- no test, a helper the directory's 'hwut.conf' calls.
!
!     fixture.exe open           a fresh 'TMP/stock.txt', stocked as below,
!                                an empty 'TMP/journal.txt' and an empty
!                                'TMP/frame.log' ('on_entry', and
!                                'hwut.execute fixture open')
!     fixture.exe close          the three removed ('on_exit')
!     fixture.exe check <when> <app> [<choice>]
!                                'when' is 'before' or 'after': whether the
!                                stock adds up around the test run '<app>
!                                <choice>', appended to 'TMP/frame.log'
!                                ('on_before_test', 'on_after_test')
!
! 'hwut.conf' passes '<app>' and '<choice>' as '$HWUT_TEST $HWUT_CHOICE',
! which hwut sets for the run the check stands around; a test without choices
! has none. 'check' concerns the shop's tests alone. The stock ADDS UP where
! every item's quantity is its opening quantity plus every movement of the
! journal. 'check' needs no lock: hwut runs it inside the test run it stands
! around, and 'collision' keeps the shop's two writers apart.
! _____________________________________________________________________________
module shop_fixture
    use shop_stock
    use hwut_text
    implicit none
    private
    public :: open_shop, close_shop, check

    character(5), parameter :: OPENING_ITEM(3) = ["apple", "pear ", "plum "]
    integer, parameter      :: OPENING_QTY(3)  = [10, 5, 5]

contains

    subroutine removed(path)
        ! RETURN: nothing; no file 'path' stands any more.
        character(*), intent(in) :: path
        integer                  :: unit
        if( .not. exists_f(path) ) return
        open(newunit = unit, file = path)
        close(unit, status = "delete")
    end subroutine

    subroutine open_shop()
        ! RETURN: nothing; the opening stock, an empty journal and an empty log
        !         stand.
        type(string) :: row(size(OPENING_ITEM)), none(0)
        integer      :: i
        do i = 1, size(OPENING_ITEM)
            row(i)%s = trim(OPENING_ITEM(i)) // " " // str(OPENING_QTY(i))
        end do
        call make_directory(here("TMP"))
        call written(here("TMP/stock.txt"), row)
        call written(here("TMP/journal.txt"), none)
        call written(here("TMP/frame.log"), none)
    end subroutine

    subroutine close_shop()
        ! RETURN: nothing; stock, journal and log are removed.
        call removed(here("TMP/stock.txt"))
        call removed(here("TMP/journal.txt"))
        call removed(here("TMP/frame.log"))
    end subroutine

    integer function summed(path, name) result(total)
        ! RETURN: the sum of the numbers that the lines of item 'name' carry in
        !         the file 'path'; 0 where it has none.
        character(*), intent(in)  :: path, name
        type(string), allocatable :: item(:)
        integer, allocatable      :: n(:)
        integer                   :: i
        call rows_read(path, item, n)
        total = 0
        do i = 1, size(item)
            if( item(i)%s == name ) total = total + n(i)
        end do
    end function

    logical function adds_up()
        ! RETURN: .true., if every item's stock is its opening quantity plus
        !         its journal's movements; .false., else.
        integer :: i
        adds_up = .true.
        do i = 1, size(OPENING_ITEM)
            if( summed(here("TMP/stock.txt"), trim(OPENING_ITEM(i))) &
                /= OPENING_QTY(i) + summed(here("TMP/journal.txt"), trim(OPENING_ITEM(i))) ) adds_up = .false.
        end do
    end function

    subroutine check(when, test, choice)
        ! RETURN: nothing; one line was appended to the log for a run of a
        !         shop test -- none for any other test.
        character(*), intent(in)  :: when, test, choice
        character(:), allocatable :: run
        character(6)              :: when_padded
        character(15)             :: run_padded
        if( test /= "delivery.json" .and. test /= "shop.f90" ) return
        run = trim(test // " " // choice)
        when_padded = when
        run_padded  = run
        call appended(here("TMP/frame.log"), when_padded // " " // run_padded // run(min(len(run), 15) + 1:) // " " &
                      // trim(merge("stock adds up", "STOCK BROKEN ", adds_up())))
    end subroutine

end module shop_fixture

program fixture
    use, intrinsic :: iso_fortran_env, only: error_unit
    use shop_fixture
    implicit none
    character(64) :: command, when, test, choice

    call get_command_argument(1, command)
    call get_command_argument(2, when)
    call get_command_argument(3, test)
    call get_command_argument(4, choice)
    select case( trim(command) )
    case( "open" );  call open_shop()
    case( "close" ); call close_shop()
    case( "check" ); call check(trim(when), trim(test), trim(choice))
    case default
        write(error_unit, '(a)') "usage: fixture.exe open | close | check before|after <app> <choice>"
        stop 2, quiet = .true.
    end select
end program fixture
