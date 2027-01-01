! _____________________________________________________________________________
! THE SHOP'S TWO FILES, FOR 'shop.f90' AND 'fixture.f90' -- no test: where they
! stand, and how they are read and written.
!
!     TMP/stock.txt      'item quantity', one line per item
!     TMP/journal.txt    'item change source', one line per movement
!     TMP/frame.log      what the fixture found around the shop's tests
! _____________________________________________________________________________
module shop_stock
    use, intrinsic :: iso_c_binding, only: c_char, c_int, c_null_char
    use hwut_text
    implicit none
    private
    public :: here, exists_f, make_directory, written, appended, rows_read

    interface
        integer(c_int) function c_mkdir(path, mode) bind(c, name="mkdir")
            import :: c_char, c_int
            character(kind=c_char), intent(in) :: path(*)
            integer(c_int), value              :: mode
        end function
    end interface

contains

    function here(name) result(path)
        ! RETURN: the path of 'name' in the directory this program stands in.
        character(*), intent(in)  :: name
        character(:), allocatable :: path
        character(4096)           :: self
        call get_command_argument(0, self)
        path = self(1:index(self, "/", back = .true.)) // name
    end function

    logical function exists_f(path)
        ! RETURN: .true., a file 'path' stands; .false., else.
        character(*), intent(in) :: path
        inquire(file = path, exist = exists_f)
    end function

    subroutine make_directory(path)
        ! RETURN: nothing; the directory 'path' stands -- made where it did
        !         not. Fortran has no word for it: POSIX's 'mkdir' is called.
        character(*), intent(in) :: path
        integer(c_int)           :: ignored
        ignored = c_mkdir(path // c_null_char, int(o'777', c_int))
    end subroutine

    subroutine written(path, line)
        ! RETURN: nothing; the file 'path' holds the lines 'line', and nothing
        !         else -- it is empty where there are none.
        character(*), intent(in) :: path
        type(string), intent(in) :: line(:)
        integer                  :: unit, i
        open(newunit = unit, file = path, status = "replace", action = "write")
        do i = 1, size(line)
            write(unit, '(a)') line(i)%s
        end do
        close(unit)
    end subroutine

    subroutine appended(path, line)
        ! RETURN: nothing; 'line' is the last line of the file 'path'.
        character(*), intent(in) :: path, line
        integer                  :: unit
        open(newunit = unit, file = path, position = "append", action = "write")
        write(unit, '(a)') line
        close(unit)
    end subroutine

    subroutine rows_read(path, item, n)
        ! RETURN: nothing; 'item(i)' and 'n(i)' are the first two words of line
        !         'i' of the file 'path': a quantity in the stock, a change in
        !         the journal.
        character(*), intent(in)               :: path
        type(string), allocatable, intent(out) :: item(:)
        integer, allocatable, intent(out)      :: n(:)
        character(256)                         :: word
        integer                                :: unit, status, value
        allocate(item(0), n(0))
        open(newunit = unit, file = path, status = "old", action = "read")
        do
            read(unit, *, iostat = status) word, value
            if( status /= 0 ) exit
            call push(item, trim(word))
            n = [n, value]
        end do
        close(unit)
    end subroutine

end module shop_stock
