! @hwut {
!     title:    "Demo: a garage's space counter -- a space, a stream and races, generated"
!     build    { framework: "make", target: "%.exe" }
!     interactive: true
!     execute: "%( dev.execute ./%.exe )"
!     choices {
!         space       { requirements: ["$p.conf.space_from_hwucon", "$p.conf.space_iterator", "$p.conf.hwut_runner"]
!                       tolerance { constraints: ["mismatches == 0"] } }
!         borders     { requirements: ["$p.conf.table_from_hwucon", "$p.conf.relation_from_hwucon", "$p.conf.hwut_runner"]
!                       tolerance { constraints: ["mismatches == 0"] } }
!         sizes       { requirements: ["$p.conf.variants_from_hwucon", "$p.conf.table_from_hwucon", "$p.conf.hwut_runner"]
!                       tolerance { constraints: ["mismatches == 0"] } }
!         random      { requirements: ["$p.pype.deterministic_stream", "$p.conf.relation_from_hwucon", "$p.conf.hwut_runner"]
!                       tolerance { constraints: ["mismatches == 0"] } }
!         race-naive  { requirements: ["$p.pype.deterministic_timeline", "$p.conf.space_iterator", "$p.conf.hwut_runner"]
!                       tolerance { constraints: ["overbooked > 0"] } }
!         race-atomic { requirements: ["$p.pype.deterministic_timeline", "$p.conf.space_iterator", "$p.conf.hwut_runner"]
!                       tolerance { constraints: ["overbooked == 0"] } }
!     }
! }
!
! _____________________________________________________________________________
! SUBJECT  the counter of free spaces at a garage's gates: which cars it
!          admits, which it refuses, and how many stand inside.
! REQUIREMENT  The garage admits a car only while a space is free, lets a car
!              out only while one stands inside, and never holds more cars
!              than it has spaces -- also when two gates admit at once.
!
! No choice writes its cases out by hand. Each GENERATES them, with one of
! hwut's modules for writing tests in Fortran (the port named in the
! Makefile):
!
! space        'garage-space.conf' states the tested space, read by
!              'hwucon'; 'space_iterator' writes down every combination:
!              3 x 5 x 4 = 60 cases, each one cell of a matrix, checked
!              against the model: admitted = min(arriving, capacity), out =
!              min(leaving, admitted).
! borders      'garage-cases.conf' holds CHOSEN cases as a folded table of
!              HWUCON: a case a row, with what is expected of it. A row
!              says what it means -- "one too many" is 'size + 1' cars, a
!              relation, not a number that happens to fit.
!
! sizes        the same table, the text read once for '@GARAGE.SMALL' and
!              once for '@GARAGE.LARGE': a variant sets 'size', and every
!              row follows.
!
! random       'DeterministicStream(4711)' draws 1000 cars arriving and
!              leaving at a garage of 5. The draw is the same on every
!              machine and in every language hwut supports, so the GOOD is
!              exact -- the Python demonstration's, by '.link'.
! race-naive   two gates, one free space. A gate CHECKS whether a space is
!              free, and later ADMITS its car. 'deterministic_timeline' runs
!              the two gates as Triggers on timelines drawn as strings; all
!              six interleavings of two two-step gates in four ticks, from
!              'space_iterator'. Where both check before either admits, both
!              admit: overbooked. The law is 'overbooked > 0'.
! race-atomic  the same six interleavings, checking and admitting in ONE
!              step. 'overbooked == 0'.
!
! THE FRONT END is the port's HwutRunner: the choice list below is the whole
! command line. 'interactive: true': hwut starts the
! application ONCE and asks for the choices one after another.
!
! A GATE IS A TRIGGER: 'type, extends(Trigger) :: Gate' overrides 'fire'. What
! Python's gate shares by reference -- the garage, the log -- a Fortran gate
! holds as a pointer, and the log is a module variable.
! _____________________________________________________________________________
module garage_cases
    use, intrinsic :: iso_fortran_env, only: int64
    use hwut_text
    use hwucon
    use space_iterator
    use deterministic_random
    use deterministic_timeline
    implicit none
    private
    public :: space, borders, sizes, random_stream, race_naive, race_atomic

    ! The unit under test: a counter of the spaces a garage has.
    type :: Garage
        integer :: capacity = 0
        integer :: occupied = 0
    contains
        procedure :: free   => garage_free
        procedure :: arrive => garage_arrive
        procedure :: leave  => garage_leave
    end type

    ! A gate on a timeline: its first tick checks, its second admits.
    type, extends(Trigger) :: Gate
        type(Garage), pointer :: garage   => null()
        logical               :: atomic_f = .false.
        integer               :: step     = 0
        logical               :: saw_free = .false.
    contains
        procedure :: fire => gate_fire
    end type

    ! The values of one dimension of the space.
    type :: IntList
        integer, allocatable :: i(:)
    end type

    type(string), allocatable :: event_list(:)          ! what the gates did

contains

    integer function garage_free(self)
        ! RETURN: the number of spaces free now -- negative where the garage
        !         is overbooked.
        class(Garage), intent(in) :: self
        garage_free = self%capacity - self%occupied
    end function

    logical function garage_arrive(self)
        ! RETURN: .true., a car was admitted, if a space was free;
        !         .false., else (the car is refused).
        class(Garage), intent(inout) :: self
        garage_arrive = self%free() > 0
        if( garage_arrive ) self%occupied = self%occupied + 1
    end function

    logical function garage_leave(self)
        ! RETURN: .true., a car drove out, if one stood inside;
        !         .false., else.
        class(Garage), intent(inout) :: self
        garage_leave = self%occupied > 0
        if( garage_leave ) self%occupied = self%occupied - 1
    end function

    function here() result(directory)
        ! RETURN: the directory this program stands in, with a '/' at its
        !         end; '' where it was called without one.
        character(:), allocatable :: directory
        character(4096)           :: path
        call get_command_argument(0, path)
        directory = path(1:index(path, "/", back = .true.))
    end function

    function left(text, width) result(line)
        ! RETURN: 'text' with blanks after it to 'width' -- Python's '%-<w>s'.
        character(*), intent(in)  :: text
        integer, intent(in)       :: width
        character(:), allocatable :: line
        line = text // repeat(" ", max(0, width - len(text)))
    end function

    function right(text, width) result(line)
        ! RETURN: 'text' with blanks before it to 'width' -- Python's '%<w>s'.
        character(*), intent(in)  :: text
        integer, intent(in)       :: width
        character(:), allocatable :: line
        line = repeat(" ", max(0, width - len(text))) // text
    end function

    function list_repr(value) result(text)
        ! RETURN: the integers as Python prints a list of them, '[1, 2]'.
        integer, intent(in)       :: value(:)
        character(:), allocatable :: text
        integer                   :: i
        text = "["
        do i = 1, size(value)
            if( i > 1 ) text = text // ", "
            text = text // str(value(i))
        end do
        text = text // "]"
    end function

    ! _________________________________________________________________________
    ! space -- the tested space from HWUCON, written down by space_iterator
    !
    subroutine read_space(path, name, value)
        ! RETURN: nothing; 'name(d)' is the d-th dimension of the space in
        !         'path', in the order written, 'value(d)%i' its values. Every
        !         fault the HWUCON reader found is printed with '!!' first.
        character(*), intent(in)                   :: path
        type(string), allocatable, intent(out)     :: name(:)
        type(IntList), allocatable, intent(out)    :: value(:)
        type(HwuconDocument)          :: document
        type(ParseFault), allocatable :: fault(:)
        integer                       :: unit, k, d, i, entry, item
        open(newunit = unit, file = path, status = "old", action = "read", access = "stream", form = "unformatted")
        call parse(unit, path(index(path, "/", back = .true.) + 1:), document, fault)
        close(unit)
        do i = 1, size(fault)
            call say("!! " // fault(i)%str())
        end do
        k = document%get(document%root, "space")
        allocate(name(size(document%node(k)%child)), value(size(document%node(k)%child)))
        do d = 1, size(document%node(k)%child)
            entry = document%node(k)%child(d)
            name(d)%s = document%node(entry)%key
            allocate(value(d)%i(size(document%node(entry)%child)))
            do i = 1, size(document%node(entry)%child)
                item = document%node(entry)%child(i)
                value(d)%i(i) = int(document%node(item)%i)
            end do
        end do
    end subroutine

    subroutine space()
        ! RETURN: nothing; prints every case of the space as a matrix cell.
        type(string), allocatable  :: name(:), cell(:, :)
        type(IntList), allocatable :: value(:)
        integer, allocatable       :: point(:, :)
        type(Garage)               :: g
        character(:), allocatable  :: line, mark
        integer :: p, capacity, arriving, leaving, refused, admitted, i, c, a, mismatch_n
        integer :: expected(2), got(2)
        call read_space(here() // "garage-space.conf", name, value)
        line = "space: "
        do i = 1, size(name)
            if( i > 1 ) line = line // "  x  "
            line = line // name(i)%s // " " // list_repr(value(i)%i)
        end do
        call say(line)
        call say("cell: cars inside / cars refused at the gate ('!!' differs from the model)")
        mismatch_n = 0
        ! One row per (capacity, arriving), one cell per leaving: the
        ! rightmost dimension changes fastest.
        allocate(cell(size(value(1)%i) * size(value(2)%i), size(value(3)%i)))
        point = product_points([size(value(1)%i), size(value(2)%i), size(value(3)%i)])
        do p = 1, size(point, 2)
            capacity = value(1)%i(point(1, p))
            arriving = value(2)%i(point(2, p))
            leaving  = value(3)%i(point(3, p))
            g = Garage(capacity, 0)
            refused = 0
            do i = 1, arriving
                if( .not. g%arrive() ) refused = refused + 1
            end do
            do i = 1, leaving
                if( g%leave() ) continue
            end do
            admitted = min(arriving, capacity)
            expected = [admitted - min(leaving, admitted), arriving - admitted]
            got      = [g%occupied, refused]
            mark     = merge("  ", "!!", all(got == expected))
            if( any(got /= expected) ) mismatch_n = mismatch_n + 1
            cell((point(1, p) - 1) * size(value(2)%i) + point(2, p), point(3, p))%s &
                = str(got(1)) // "/" // str(got(2)) // mark
        end do
        do c = 1, size(value(1)%i)
            line = "capacity " // str(value(1)%i(c)) // "   "
            do i = 1, size(value(3)%i)
                if( i > 1 ) line = line // "  "
                line = line // "leave " // left(str(value(3)%i(i)), 3)
            end do
            call say(trim(line))
            do a = 1, size(value(2)%i)
                line = "  arrive " // str(value(2)%i(a)) // "   "
                do i = 1, size(value(3)%i)
                    if( i > 1 ) line = line // "  "
                    line = line // left(cell((c - 1) * size(value(2)%i) + a, i)%s, 9)
                end do
                call say(trim(line))
            end do
        end do
        call say("cases " // str(size(point, 2)) // ", differing from the model ((mismatches: " &
                 // str(mismatch_n) // "))")
    end subroutine

    ! _________________________________________________________________________
    ! borders, sizes -- chosen cases from a table of HWUCON, read for a variant
    !
    subroutine read_cases(variant, document)
        ! RETURN: nothing; 'document' is the document of 'garage-cases.conf',
        !         read for the variant 'variant' names ('': the text as it
        !         stands). Every fault the HWUCON reader found is printed
        !         with '!!' first.
        character(*), intent(in)          :: variant
        type(HwuconDocument), intent(out) :: document
        type(HwuconReading)               :: reading
        type(ParseFault), allocatable     :: fault(:)
        integer                           :: unit, i
        allocate(reading%variants(merge(0, 1, variant == "")))
        if( variant /= "" ) reading%variants(1)%s = variant
        open(newunit = unit, file = here() // "garage-cases.conf", status = "old", action = "read", &
             access = "stream", form = "unformatted")
        call parse(unit, "garage-cases.conf", document, fault, reading)
        close(unit)
        do i = 1, size(fault)
            call say("!! " // fault(i)%str())
        end do
    end subroutine

    integer function cases_value(document, object, key) result(value)
        ! RETURN: the value of the entry named 'key' in the object node
        !         'object' of 'document'.
        type(HwuconDocument), intent(in) :: document
        integer, intent(in)              :: object
        character(*), intent(in)         :: key
        value = int(document%node(document%get(object, key))%i)
    end function

    integer function border_cases(variant) result(mismatch_n)
        ! RETURN: the number of rows of the table 'borders' that differ from
        !         what the garage did. Prints the garage's size as the text
        !         read for 'variant' has it, and a line per row.
        character(*), intent(in)  :: variant
        type(HwuconDocument)      :: document
        type(Garage)              :: g
        character(:), allocatable :: line
        integer :: table, size_n, r, row, arriving, leaving, inside, refused, got_refused, i
        call read_cases(variant, document)
        size_n = cases_value(document, document%root, "size")
        call say("garage of " // str(size_n))
        mismatch_n = 0
        table = document%get(document%root, "borders")
        do r = 1, size(document%node(table)%child)
            row      = document%node(table)%child(r)
            arriving = cases_value(document, row, "arriving")
            leaving  = cases_value(document, row, "leaving")
            inside   = cases_value(document, row, "inside")
            refused  = cases_value(document, row, "refused")
            g = Garage(size_n, 0)
            got_refused = 0
            do i = 1, arriving
                if( .not. g%arrive() ) got_refused = got_refused + 1
            end do
            do i = 1, leaving
                if( g%leave() ) continue
            end do
            line = "  " // left(document%node(row)%key, 21) // " arrive " // right(str(arriving), 2) &
                   // ", leave " // right(str(leaving), 2) // ": inside " // right(str(g%occupied), 2) &
                   // ", refused " // right(str(got_refused), 2)
            if( g%occupied /= inside .or. got_refused /= refused ) then
                mismatch_n = mismatch_n + 1
                line = line // "  !! expected " // str(inside) // ", " // str(refused)
            end if
            call say(line)
        end do
    end function

    subroutine borders()
        ! RETURN: nothing; prints every row of the table 'borders', the text
        !         read as it stands.
        call say("rows differing from the table ((mismatches: " // str(border_cases("")) // "))")
    end subroutine

    subroutine sizes()
        ! RETURN: nothing; prints the table 'borders' for a small and for a
        !         large garage.
        integer :: mismatch_n
        call say("read for GARAGE.SMALL")
        mismatch_n = border_cases("GARAGE.SMALL")
        call say("read for GARAGE.LARGE")
        mismatch_n = mismatch_n + border_cases("GARAGE.LARGE")
        call say("rows differing from the table ((mismatches: " // str(mismatch_n) // "))")
    end subroutine

    ! _________________________________________________________________________
    ! random -- a deterministic stream of arrivals and departures
    !
    subroutine random_stream()
        ! RETURN: nothing; prints the summary of the drawn cars,
        !         model-checked. Seed, capacity and the number of cars stand
        !         in 'garage-cases.conf'.
        type(HwuconDocument)      :: document
        integer                   :: setup, seed, capacity, car_n
        type(DeterministicStream) :: stream
        type(Garage)              :: g
        integer                   :: model, arrive_n, refused_n, leave_n, empty_n, mismatch_n, i, n
        integer, allocatable      :: histogram(:)
        character(:), allocatable :: strip
        call read_cases("", document)
        setup    = document%get(document%root, "random")
        seed     = cases_value(document, setup, "seed")
        capacity = cases_value(document, setup, "capacity")
        car_n    = cases_value(document, setup, "cars")
        allocate(histogram(0:capacity))
        allocate(character(car_n) :: strip)
        stream = DeterministicStream(seed)
        g = Garage(capacity, 0)
        model = 0; arrive_n = 0; refused_n = 0; leave_n = 0; empty_n = 0; mismatch_n = 0
        histogram = 0
        do i = 1, car_n
            if( stream%coin(0.55d0) ) then
                arrive_n = arrive_n + 1
                if( .not. g%arrive() ) refused_n = refused_n + 1
                model = min(capacity, model + 1)
                strip(i:i) = "+"
            else
                leave_n = leave_n + 1
                if( .not. g%leave() ) empty_n = empty_n + 1
                model = max(0, model - 1)
                strip(i:i) = "-"
            end if
            if( g%occupied /= model ) mismatch_n = mismatch_n + 1
            histogram(g%occupied) = histogram(g%occupied) + 1
        end do
        call say("seed " // str(seed) // ", garage of " // str(capacity) // ", " // str(car_n) &
                 // " cars drawn: '+' arrives, '-' leaves")
        call say("first 60: " // strip(1:60))
        call say("arrivals " // str(arrive_n) // ", refused " // str(refused_n) // "; departures " &
                 // str(leave_n) // ", from an empty garage " // str(empty_n))
        call say("cars inside after each event:")
        do n = 0, capacity
            call say(trim("    " // str(n) // "  " // right(str(histogram(n)), 4) // "  " &
                          // repeat("#", histogram(n) / 10)))
        end do
        call say("steps differing from the model ((mismatches: " // str(mismatch_n) // "))")
    end subroutine

    ! _________________________________________________________________________
    ! race -- two gates on drawn timelines
    !
    subroutine gate_fire(self, pseudo_time, status)
        ! RETURN: nothing; the gate performed its next step at 'pseudo_time'
        !         and said so in 'event_list'; 'status' is left alone.
        class(Gate), intent(inout) :: self
        integer, intent(in)        :: pseudo_time
        integer, intent(inout)     :: status
        if( self%step == 0 .and. self%atomic_f ) then
            self%saw_free = self%garage%arrive()
            call push(event_list, self%name // merge(" checks+admits", " refuses      ", self%saw_free))
            event_list(size(event_list))%s = trim(event_list(size(event_list))%s)
        else if( self%step == 0 ) then
            self%saw_free = self%garage%free() > 0
            call push(event_list, self%name // " sees " // str(self%garage%free()) // " free")
        else if( self%atomic_f ) then
            call push(event_list, self%name // merge(" opens     ", " stays shut", self%saw_free))
            event_list(size(event_list))%s = trim(event_list(size(event_list))%s)
        else if( self%saw_free ) then
            self%garage%occupied = self%garage%occupied + 1          ! the naive admit
            call push(event_list, self%name // " admits")
        else
            call push(event_list, self%name // " refuses")
        end if
        self%step = self%step + 1
    end subroutine

    subroutine interleavings(timeline_a, timeline_b)
        ! RETURN: nothing; 'timeline_a(k)', 'timeline_b(k)' are the k-th pair
        !         of timelines in four ticks in which each of two gates fires
        !         twice, never at the same tick: gate A's and gate B's.
        type(string), allocatable, intent(out) :: timeline_a(:), timeline_b(:)
        integer, allocatable                   :: point(:, :)
        integer                                :: p, t(4)
        allocate(timeline_a(0), timeline_b(0))
        point = product_points([4, 4, 4, 4])
        do p = 1, size(point, 2)
            t = point(:, p) - 1                          ! ticks count from 0
            if( t(1) >= t(2) .or. t(3) >= t(4) ) cycle
            if( t(1) == t(3) .or. t(1) == t(4) .or. t(2) == t(3) .or. t(2) == t(4) ) cycle
            call push(timeline_a, drawn(t(1), t(2)))
            call push(timeline_b, drawn(t(3), t(4)))
        end do
    contains
        function drawn(x, y) result(line)
            ! RETURN: the timeline of four ticks firing at 'x' and 'y'.
            integer, intent(in) :: x, y
            character(4)        :: line
            line = "    "
            line(x + 1:x + 1) = "1"
            line(y + 1:y + 1) = "1"
        end function
    end subroutine

    subroutine race(atomic_f)
        ! RETURN: nothing; plays every interleaving of two gates at one
        !         space.
        logical, intent(in)          :: atomic_f
        type(string), allocatable    :: timeline_a(:), timeline_b(:)
        type(Garage), target         :: g
        type(Gate), target           :: a, b
        type(TriggerDispatcher)      :: dispatcher
        character(:), allocatable    :: mark
        integer                      :: k, overbooked_n
        call say("one free space, two gates, one car at each; timelines: a digit fires")
        call say("    gate A  gate B  what happens                                    inside")
        call interleavings(timeline_a, timeline_b)
        overbooked_n = 0
        do k = 1, size(timeline_a)
            g = Garage(1, 0)
            allocate(event_list(0))
            call a%init(timeline_a(k)%s, "A")
            call b%init(timeline_b(k)%s, "B")
            a%garage => g; a%atomic_f = atomic_f; a%step = 0; a%saw_free = .false.
            b%garage => g; b%atomic_f = atomic_f; b%step = 0; b%saw_free = .false.
            dispatcher = TriggerDispatcher([ref(a), ref(b)])
            call dispatcher%run()
            mark = merge("!!", "  ", g%occupied > g%capacity)
            if( g%occupied > g%capacity ) overbooked_n = overbooked_n + 1
            call say(trim('    "' // timeline_a(k)%s // '"  "' // timeline_b(k)%s // '"  ' &
                          // left(join(event_list, ", "), 46) // "  " // str(g%occupied) // " " // mark))
            deallocate(event_list)
        end do
        call say("interleavings overbooking the garage ((overbooked: " // str(overbooked_n) &
                 // ")) of " // str(size(timeline_a)))
    end subroutine

    subroutine race_naive()
        ! RETURN: nothing; the gates check, then admit, in two steps.
        call race(.false.)
    end subroutine

    subroutine race_atomic()
        ! RETURN: nothing; the gates check and admit in one step.
        call race(.true.)
    end subroutine

end module garage_cases

program garage_app      ! not 'garage': Fortran is blind to case, and 'Garage' is the type
    use hwut_runner
    use garage_cases
    implicit none
    type(HwutRunner) :: runner

    runner = HwutRunner("Demo: a garage's space counter -- a space, a stream and races, generated;", &
                        [HwutChoice("space",       space),         &
                         HwutChoice("borders",     borders),       &
                         HwutChoice("sizes",       sizes),         &
                         HwutChoice("random",      random_stream), &
                         HwutChoice("race-naive",  race_naive),    &
                         HwutChoice("race-atomic", race_atomic)])
    call runner%run()
end program garage_app
