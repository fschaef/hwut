#! /usr/bin/env python3
#
# @hwut {
#     title:    "Demo: a garage's space counter -- a space, a stream and races, generated"
#     interactive: true
#     choices {
#         space       { requirements: ["$p.conf.space_from_hwucon", "$p.conf.space_iterator", "$p.conf.hwut_runner"]
#                       tolerance { constraints: ["mismatches == 0"] } }
#         borders     { requirements: ["$p.conf.table_from_hwucon", "$p.conf.relation_from_hwucon", "$p.conf.hwut_runner"]
#                       tolerance { constraints: ["mismatches == 0"] } }
#         sizes       { requirements: ["$p.conf.variants_from_hwucon", "$p.conf.table_from_hwucon", "$p.conf.hwut_runner"]
#                       tolerance { constraints: ["mismatches == 0"] } }
#         random      { requirements: ["$p.pype.deterministic_stream", "$p.conf.relation_from_hwucon", "$p.conf.hwut_runner"]
#                       tolerance { constraints: ["mismatches == 0"] } }
#         race-naive  { requirements: ["$p.pype.deterministic_timeline", "$p.conf.space_iterator", "$p.conf.hwut_runner"]
#                       tolerance { constraints: ["overbooked > 0"] } }
#         race-atomic { requirements: ["$p.pype.deterministic_timeline", "$p.conf.space_iterator", "$p.conf.hwut_runner"]
#                       tolerance { constraints: ["overbooked == 0"] } }
#     }
# }
#
"""
______________________________________________________________________________
SUBJECT  the counter of free spaces at a garage's gates: which cars it
         admits, which it refuses, and how many stand inside.
REQUIREMENT  The garage admits a car only while a space is free, lets a car
             out only while one stands inside, and never holds more cars
             than it has spaces -- also when two gates admit at once.

No choice writes its cases out by hand. Each GENERATES them, with one of
hwut's helpers for writing tests (hwut/support/test_writing/python):

space        'garage-space.conf' states the tested space -- capacities,
             cars arriving, cars leaving -- in HWUCON, read by
             'hwucon'. A reviewer edits the space without reading
             Python. 'space_iterator.do' walks every combination: 3 x 5 x
             4 = 60 cases. Each is printed as one cell of a matrix, and
             checked against the model: admitted = min(arriving,
             capacity), out = min(leaving, admitted).

borders      'garage-cases.conf' holds CHOSEN cases as a folded table of
             HWUCON: a case a row, with what is expected of it. A row
             says what it means -- "one too many" is 'size + 1' cars, a
             relation, not a number that happens to fit.

sizes        the same table, the text read once for '@GARAGE.SMALL' and
             once for '@GARAGE.LARGE': a variant sets 'size', and every
             row follows.

random       'DeterministicStream(4711)' draws 1000 cars arriving and
             leaving at a garage of 5 -- seed, capacity and '200 cars a
             space' stand in 'garage-cases.conf'. The draw is the same on every
             machine and in every language hwut supports -- the stream is
             a linear congruential generator, not Python's 'random' -- so
             the GOOD is exact, and a failing run can be replayed by its
             seed.

race-naive   two gates, one free space. A gate CHECKS whether a space is
             free, and later ADMITS its car. 'deterministic_timeline'
             runs the two gates as Triggers on timelines drawn as
             strings -- '1 1 ' fires at tick 0 and tick 2 -- so every
             interleaving is played exactly, not hoped for with sleeps.
             'space_iterator' generates all six interleavings of two
             two-step gates in four ticks. Where both gates check before
             either admits, both admit: the garage is overbooked. The law
             is 'overbooked > 0': the GOOD is the accepted violation
             report.

race-atomic  the same six interleavings, the gate checking and admitting
             in ONE step under the counter's lock. 'overbooked == 0'.

THE FRONT END is hwut's HwutRunner: the choice map below is the whole
command line. The header says
'interactive: true': hwut starts the application ONCE and asks for the
choices one after another in that one process -- an accelerator only: a
choice's output equals what it prints when run alone.
______________________________________________________________________________
"""
import os
import sys

import hwut.support.test_writing.python.space_iterator as space_iterator
import hwut.support.test_writing.python.hwucon as hwucon
from hwut.support.test_writing.python.deterministic_random   import DeterministicStream
from hwut.support.test_writing.python.deterministic_timeline import Trigger, TriggerDispatcher
from hwut.support.test_writing.python.hwut_runner            import HwutRunner

HERE = os.path.dirname(os.path.abspath(__file__))


class Garage:
    """The unit under test: a counter of the spaces a garage has."""

    def __init__(self, capacity):
        """RETURN: None. An empty garage of 'capacity' spaces."""
        self.capacity = capacity
        self.occupied = 0

    def free(self):
        """RETURN: int, the number of spaces free now -- negative where
                   the garage is overbooked."""
        return self.capacity - self.occupied

    def arrive(self):
        """
        RETURN: True, a car was admitted, if a space was free;
                False, else (the car is refused).
        """
        if self.free() <= 0: return False
        self.occupied += 1
        return True

    def leave(self):
        """
        RETURN: True, a car drove out, if one stood inside;
                False, else.
        """
        if self.occupied == 0: return False
        self.occupied -= 1
        return True


# _____________________________________________________________________________
# space -- the tested space from HWUCON, walked by space_iterator
#
def read_space(path):
    """
    RETURN: list of (str, list), the dimensions of the space in 'path', in
            the order written: (name, values).
    Every fault the HWUCON reader found is printed with '!!' first.
    """
    with open(path, "rb") as fh:
        document, fault_list = hwucon.parse(fh, os.path.basename(path))
    for fault in fault_list:
        print("!! %s" % fault)
    space = document.get("space").node
    return [(e.key, [item.value for item in e.node.item_list])
            for e in space.entry_list]


def space():
    """RETURN: None. Prints every case of the space as a matrix cell."""
    dimension_list = read_space(os.path.join(HERE, "garage-space.conf"))
    name_list  = [name for name, _ in dimension_list]
    value_list = [values for _, values in dimension_list]
    print("space: %s" % "  x  ".join("%s %s" % (n, v) for n, v in dimension_list))
    print("cell: cars inside / cars refused at the gate ('!!' differs from the model)")
    mismatch_n = 0
    row_db = {}
    for capacity, arriving, leaving in space_iterator.do(value_list):
        garage   = Garage(capacity)
        refused  = [garage.arrive() for _ in range(arriving)].count(False)
        for _ in range(leaving): garage.leave()
        admitted = min(arriving, capacity)
        expected = (admitted - min(leaving, admitted), arriving - admitted)
        got      = (garage.occupied, refused)
        mark     = "  " if got == expected else "!!"
        mismatch_n += got != expected
        row_db.setdefault((capacity, arriving), []).append("%d/%d%s" % (got + (mark,)))
    for capacity in value_list[0]:
        print("capacity %d   %s" % (capacity, "  ".join("leave %-3d" % l for l in value_list[2]).rstrip()))
        for arriving in value_list[1]:
            print(("  arrive %d   %s" % (arriving, "  ".join("%-9s" % c for c in row_db[(capacity, arriving)]))).rstrip())
    print("cases %d, differing from the model ((mismatches: %d))" % (len(row_db) * len(value_list[2]), mismatch_n))


# _____________________________________________________________________________
# borders, sizes -- chosen cases from a table of HWUCON, read for a variant
#
def read_cases(variant_set):
    """
    RETURN: the document of 'garage-cases.conf', read for the variants
            'variant_set' names (none: the text as it stands).
    Every fault the HWUCON reader found is printed with '!!' first.
    """
    path = os.path.join(HERE, "garage-cases.conf")
    with open(path, "rb") as fh:
        document, fault_list = hwucon.parse(fh, os.path.basename(path), variant_set)
    for fault in fault_list:
        print("!! %s" % fault)
    return document


def border_cases(variant_set):
    """
    RETURN: int, the number of rows of the table 'borders' that differ from
            what the garage did. Prints the garage's size as the text read
            for 'variant_set' has it, and a line per row.
    """
    document = read_cases(variant_set)
    size     = document.get("size").node.value
    print("garage of %d" % size)
    mismatch_n = 0
    for row in document.get("borders").node.entry_list:
        arriving, leaving, inside, refused = (row.node.get(key).node.value
                                              for key in ("arriving", "leaving", "inside", "refused"))
        garage = Garage(size)
        got_refused = [garage.arrive() for _ in range(arriving)].count(False)
        for _ in range(leaving): garage.leave()
        differs = (garage.occupied, got_refused) != (inside, refused)
        mismatch_n += differs
        print("  %-21s arrive %2d, leave %2d: inside %2d, refused %2d%s"
              % (row.key, arriving, leaving, garage.occupied, got_refused,
                 "  !! expected %d, %d" % (inside, refused) if differs else ""))
    return mismatch_n


def borders():
    """RETURN: None. Prints every row of the table 'borders', the text read as it stands."""
    mismatch_n = border_cases(set())
    print("rows differing from the table ((mismatches: %d))" % mismatch_n)


def sizes():
    """RETURN: None. Prints the table 'borders' for a small and for a large garage."""
    mismatch_n = 0
    for variant in ("GARAGE.SMALL", "GARAGE.LARGE"):
        print("read for %s" % variant)
        mismatch_n += border_cases({variant})
    print("rows differing from the table ((mismatches: %d))" % mismatch_n)


# _____________________________________________________________________________
# random -- a deterministic stream of arrivals and departures
#
def random_stream():
    """RETURN: None. Prints the summary of the drawn cars, model-checked.
    Seed, capacity and the number of cars stand in 'garage-cases.conf'."""
    setup    = read_cases(set()).get("random").node
    seed, capacity, car_n = (setup.get(key).node.value for key in ("seed", "capacity", "cars"))
    stream   = DeterministicStream(seed)
    garage   = Garage(capacity)
    model    = 0
    count_db = {"arrive": 0, "refused": 0, "leave": 0, "empty": 0}
    histogram = [0] * (capacity + 1)
    mismatch_n = 0
    strip = ""
    for i in range(car_n):
        if stream.coin(0.55):
            count_db["arrive"] += 1
            if not garage.arrive(): count_db["refused"] += 1
            model = min(capacity, model + 1)
            strip += "+"
        else:
            count_db["leave"] += 1
            if not garage.leave(): count_db["empty"] += 1
            model = max(0, model - 1)
            strip += "-"
        mismatch_n += garage.occupied != model
        histogram[garage.occupied] += 1
    print("seed %d, garage of %d, %d cars drawn: '+' arrives, '-' leaves" % (seed, capacity, car_n))
    print("first 60: %s" % strip[:60])
    print("arrivals %(arrive)d, refused %(refused)d; departures %(leave)d, from an empty garage %(empty)d" % count_db)
    print("cars inside after each event:")
    for n, count in enumerate(histogram):
        print("    %d  %4d  %s" % (n, count, "#" * (count // 10)))
    print("steps differing from the model ((mismatches: %d))" % mismatch_n)


# _____________________________________________________________________________
# race -- two gates on drawn timelines
#
class Gate(Trigger):
    """A gate on a timeline: its first tick checks, its second admits."""

    def __init__(self, name, timeline, garage, atomic, log):
        """RETURN: None."""
        Trigger.__init__(self, timeline, name)
        self.garage, self.atomic, self.log = garage, atomic, log
        self.step = 0
        self.saw_free = False

    async def fire(self, pseudo_time):
        """RETURN: None. Performs the gate's next step at 'pseudo_time'."""
        if self.step == 0 and self.atomic:
            self.saw_free = self.garage.arrive()
            self.log("%s checks+admits" % self.name if self.saw_free else "%s refuses" % self.name)
        elif self.step == 0:
            self.saw_free = self.garage.free() > 0
            self.log("%s sees %d free" % (self.name, self.garage.free()))
        elif self.atomic:
            self.log("%s opens" % self.name if self.saw_free else "%s stays shut" % self.name)
        elif self.saw_free:
            self.garage.occupied += 1                     # the naive admit
            self.log("%s admits" % self.name)
        else:
            self.log("%s refuses" % self.name)
        self.step += 1


def interleaving_list():
    """
    RETURN: list of (str, str), every pair of timelines in four ticks in
            which each of two gates fires twice, never at the same tick:
            gate A's and gate B's.
    """
    result = []
    for a1, a2, b1, b2 in space_iterator.do([range(4)] * 4):
        if a1 < a2 and b1 < b2 and len({a1, a2, b1, b2}) == 4:
            line = lambda x, y: "".join("1" if t in (x, y) else " " for t in range(4))
            result.append((line(a1, a2), line(b1, b2)))
    return result


async def race(atomic):
    """RETURN: None. Plays every interleaving of two gates at one space."""
    print("one free space, two gates, one car at each; timelines: a digit fires")
    print("    gate A  gate B  what happens                                    inside")
    overbooked_n = 0
    for timeline_a, timeline_b in interleaving_list():
        garage, event_list = Garage(1), []
        gate_list = [Gate("A", timeline_a, garage, atomic, event_list.append),
                     Gate("B", timeline_b, garage, atomic, event_list.append)]
        await TriggerDispatcher(gate_list).run()
        mark = "!!" if garage.occupied > garage.capacity else "  "
        overbooked_n += garage.occupied > garage.capacity
        print(("    \"%s\"  \"%s\"  %-46s  %d %s" % (timeline_a, timeline_b, ", ".join(event_list),
                                                  garage.occupied, mark)).rstrip())
    print("interleavings overbooking the garage ((overbooked: %d)) of %d"
          % (overbooked_n, len(interleaving_list())))


async def race_naive():
    """RETURN: None. The gates check, then admit, in two steps."""
    await race(atomic=False)


async def race_atomic():
    """RETURN: None. The gates check and admit in one step."""
    await race(atomic=True)


HwutRunner(sys.argv, "Demo: a garage's space counter -- a space, a stream and races, generated;",
           {"space":       space,
            "borders":     borders,
            "sizes":       sizes,
            "random":      random_stream,
            "race-naive":  race_naive,
            "race-atomic": race_atomic}).run()
