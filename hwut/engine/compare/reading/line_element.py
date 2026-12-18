"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
________________________________________________________________________________
PURPOSE: LineElements -- carrying information of patterns found in text lines.

The 'PatternFinder' identifies patterns in text and writes their meaning or
content into dedicated objects, namely 'LineElements'.

A 'LineElement' stands for a specific kind of tolerance to be applied. For
example 'LineElementNumber' applies numeric precision constraints. Other
line elements only require that the string matches some regular expressions.

LineElement provide:

   .compare(other)  --> if line element is equivalent to 'other'.

   .edit_distance_relative(other) --> a value between 0 to 1 indicating
                                     the amount of edit operations to
                                     transform 'self' to 'other'.
________________________________________________________________________________
"""
import hwut.engine.compare.core.edit_operations.string as     edit_distance_string
from ..contract.enums import E_Verdict, E_ToleranceId
from ..contract.semantics import is_plainly_equivalent_verdict

import regex       as re
from   dataclasses import dataclass
import sys  # REQUIRED for sys.intern optimization => store same strings once

@dataclass
class TolerancePattern:
    id:            int
    pattern:       re.Pattern | None
    pattern_index: int | None

class LineElement:
    """Base class for all 'LineElement' classes. It contains:

     .tolerance_id:  identifies the line element type, i.e. the type of
                     tolerance which is to be applied.

     ._string:   reference to a string in the sys.intern() string pool
                => same strings are kept as same objects.
    """
    # OPTIMIZATION: __slots__ saves massive memory by removing __dict__ overhead
    __slots__ = ('tolerance_id', '_string')

    # @typechecked -- likely to be too expensive, called mio-s of times!
    def __init__(self, tolerance_id: E_ToleranceId, content):
        self.tolerance_id = tolerance_id

        # OPTIMIZATION: Snapshot + Interning (The "Pool" Approach)
        # We slice ONCE here. Accessing ._string later is now O(1).
        # sys.intern() deduplicates memory, so 1000 "foo" objects share 1 address.
        self._string = sys.intern(content)

    def __lt__(self, other):
        return id(self) < id(other) # quick tiebreaker

    @staticmethod
    # @typechecked likely to be too expensive: called mios of times
    def from_match(tolerance_id: E_ToleranceId, content: str, numeric_tolerance_ratio: float, pattern_i_set=None):
        """RETURNS: A 'LineElement' object based on the provided match data
                    inside this object.
        """
        # LineElementString objects are the 'waste' of pattern finding.
        # They are not generated from tokens.
        ## assert tolerance_id != E_ToleranceId.STRING

        match tolerance_id:
            case E_ToleranceId.VISIBLE_NOTHING:
                return LineElementVisibleNothing(content)
            case E_ToleranceId.EQUIVALENCE_PATTERN:
                return LineElementEquivalencePattern(content, pattern_i_set)
            case E_ToleranceId.NUMERIC:
                return LineElementNumber(content, numeric_tolerance_ratio)
            case E_ToleranceId.ANALOGY:
                return LineElementAnalogy(content)
            case E_ToleranceId.SEPERATOR:
                return LineElementSeparator(content)
            case E_ToleranceId.CONSTRAINT_BINDING:
                return LineElementConstraintBinding(content)
            case E_ToleranceId.STRING:
                #  THE EXACT TEXT '((=...))' (B-14): taken whole as text,
                #  so nothing in it is read as a number or a blank.
                return LineElementString(content)
            case _:
                raise AssertionError("")

    def compare(self, nominal):
        """RETURNS: [0] MISFIT,     if 'other' is of another class.
                        DIFFERENT,  if 'other' is of same kind, but content differs.
                        EQUIVALENT, if 'other' is equivalent to 'self'.
                    [1] analogy required for the EQUIVALENT to hold,
                        if it is equivalent.
        """
        raise NotImplementedError

    def edit_distance_relative(self, nominal):
        """RETURNS: ratio of edit distance / max. possible edit distance.
        """
        # VISIBLE_NOTHING *must* be removed before the comparison of two sequences!
        ## assert self.tolerance_id    != E_ToleranceId.VISIBLE_NOTHING
        ## assert nominal.tolerance_id != E_ToleranceId.VISIBLE_NOTHING

        # Use cached string for fast length check
        max_length = max(len(self._string), len(nominal._string))
        if max_length == 0:
            return 0
        else:
            # Use cached string to avoid re-slicing
            return float(edit_distance_string.do(self._string, nominal._string)) / max_length

    def is_equivalent(self, nominal, analogy_db):
        """RETURNS: True, if self is equivalent to 'nominal' under the given
                          analogy_db;
                    False, else.
        """
        verdict_id, _ = self.compare(nominal)
        # LineElementAnalogy implements 'is_equivalent()' completely self
        # NOT: 'if analogy_db and not analogy_db.is_consistent(analogy): return False'
        return is_plainly_equivalent_verdict(verdict_id)

    def _is_equivalent(self, nominal):
        raise NotImplementedError

    def __hash__(self):
        # NOTE: This function is only overwritten if it is safe to assume
        #       that two equivalent 'LineElement' objects have the same hash value!
        return hash(self.tolerance_id)

    def __repr__(self):
        return "%s '%s'" % (self.tolerance_id.name, self._string)

    def __pretty__(self):
        """RETURNS: Representation of object state formatted by 'hwut.engine.pretty.do()'.
        """
        return "LineElement:%s(\"%s\")" % (self.tolerance_id.name, self._string), []

class LineElementSeparator(LineElement):
    __slots__ = ()

    def __init__(self, content):
        LineElement.__init__(self, E_ToleranceId.SEPERATOR, content)

    def compare(self, nominal):
        """RETURNS: [0] MISFIT,     if 'other' is of another class.
                        DIFFERENT,  if 'other' is of same kind, but content differs.
                        EQUIVALENT, if 'other' is equivalent to 'self'.
                    [1] None, since no analogy required for the EQUIVALENT to hold,
        """
        if nominal.tolerance_id == E_ToleranceId.VISIBLE_NOTHING:
            return E_Verdict.EQUIVALENT_NOMINAL_VISIBLE_NOTHING, None
        elif self.tolerance_id != nominal.tolerance_id:
            return E_Verdict.MISFIT, None
        else:
            return E_Verdict.EQUIVALENT, None

    def __hash__(self):
        return hash(self._string) ^ hash(E_ToleranceId.SEPERATOR)

class LineElementString(LineElement):
    __slots__ = ()

    def __init__(self, content):
        LineElement.__init__(self, E_ToleranceId.STRING, content)

    def compare(self, nominal):
        """RETURNS: [0] MISFIT,     if 'other' is of another class.
                        DIFFERENT,  if 'other' is of same kind, but content differs.
                        EQUIVALENT, if 'other' is equivalent to 'self'.
                    [1] analogy required for the EQUIVALENT to hold,
                        if it is equivalent.
        """
        # VISIBLE_NOTHING *must* be removed before the comparison of two sequences!
        # LineElementAnalogy implements 'compare()' completely self
        # LineElementVisibleNothing implements 'compare()'
        # NOT: 'if analogy_db and not analogy_db.is_consistent(analogy): return False'
        if nominal.tolerance_id == E_ToleranceId.VISIBLE_NOTHING:
            return E_Verdict.EQUIVALENT_NOMINAL_VISIBLE_NOTHING, None
        elif self.tolerance_id != nominal.tolerance_id:
            return E_Verdict.MISFIT, None

        if self._string == nominal._string: return E_Verdict.EQUIVALENT, None
        else:                               return E_Verdict.DIFFERENT, None

    def __hash__(self):
        return hash(self._string) ^ hash(self.tolerance_id)

class LineElementPath(LineElementString):
    """A PATH '((://GOOD/demo.py))' (ruled 2026-12-17, compare C-28): the
    test application says that what stands between '((://' and '))' is a
    path. Its text is held in ONE spelling -- every run of '/' and '\\'
    one '/' -- so the comparison, the anchors and the hashes, which all
    read '_string', see 'GOOD\\demo.py' and 'GOOD/demo.py' as the same
    path, and nothing else in the line is touched.
    """
    __slots__ = ()

    def __init__(self, content, begin_n, end_n):
        """
        RETURN: None. 'content' is the whole marked text, markers included;
                'begin_n', 'end_n' the lengths of the analogy's markers.
        """
        head  = content[:begin_n + 3]                 # '((://'
        tail  = content[len(content) - end_n:]        # '))'
        inner = content[begin_n + 3:len(content) - end_n]
        LineElementString.__init__(self, head + _SEPARATOR_RUN_RE.sub("/", inner)
                                        + tail)


_SEPARATOR_RUN_RE = re.compile(r"[\\/]+")


class LineElementAnalogy(LineElement):
    __slots__ = ()

    def __init__(self, content):
        LineElement.__init__(self, E_ToleranceId.ANALOGY, content)

    def compare(self, nominal):
        """RETURNS: [0] MISFIT,     if 'other' is of another class.
                        DIFFERENT,  if 'other' is of same kind, but content differs.
                        EQUIVALENT, if 'other' is equivalent to 'self'.
                    [1] analogy required for the EQUIVALENT to hold,
                        if it is equivalent.
        """
        # VISIBLE_NOTHING *must* be removed before the comparison of two sequences!
        if nominal.tolerance_id == E_ToleranceId.VISIBLE_NOTHING:
            return E_Verdict.EQUIVALENT_NOMINAL_VISIBLE_NOTHING, None
        elif self.tolerance_id != nominal.tolerance_id:
            return E_Verdict.MISFIT, None
        else:
            # 'LineElementAnalogy' implements its own 'self.compare()'
            return E_Verdict.EQUIVALENT, (self._string, nominal._string)

    def is_equivalent(self, nominal, analogy_db):
        if self.tolerance_id != nominal.tolerance_id:
            return False
        elif self._string == nominal._string:
            return True
        else:
            # IMPORTANT: analogy_db MUST be defined here!
            #            this is the somewhat 'global' analogy_db
            return analogy_db.is_consistent((self._string, nominal._string))

    def edit_distance_relative(self, nominal):
        return 0 # Analogies are never wrong

    # NOTE: '__hash__' cannot be overwritten here.
    #       Equivalence is derived later as a function of consistency.

def number_of(raw):
    """
    RETURN: int, the integer 'raw' spells -- decimal ('20', '-3') or
                 prefixed as Python writes it ('0x14', '0o17', '0b101'),
                 if it spells one;
            float, the number 'raw' spells ('2.5', '1e-9'), else.

    'raw' is what the binding pattern took as the numeral; it always
    spells one of the two.
    """
    sign, digits = ("-", raw[1:]) if raw[:1] == "-" else ("", raw.lstrip("+"))
    if digits[:2].lower() in ("0x", "0o", "0b"):
        return int(sign + digits, 0)
    try:               return int(raw)
    except ValueError: return float(raw)


class LineElementConstraintBinding(LineElement):
    """A CONSTRAINT BINDING '(( <name> : <number>|<quoted-string> ))' -- the
    variable '<name>' enters the constraint space with the given value (see
    'engine/constraints.py').

    EQUIVALENCE is decided by the NAME alone: the value is free -- whether
    it is ACCEPTABLE is the constraint space's judgment (check-on-entry),
    not a textual one. A name mismatch is DIFFERENT; a kind mismatch is
    MISFIT.
    """
    __slots__ = ('name', 'value')

    _PARSE_RE = None              # built on first use: the unit's words

    #  A REGISTER, AN ADDRESS, A MASK (book D-93): '0x14', '0o17', '0b101'
    #  bind the integer Python reads in a law. MEASURED before: the
    #  numeral took '0', the unit word 'x14', and the text "0 x14" was
    #  bound -- 'register % 4 == 0' broken by a value never printed.

    @classmethod
    def _parse_re(cls):
        """RETURN: compiled regex: group 1 the name, group 2 the number
                   or the quoted string, group 3 the unit (RQ-7) or None."""
        if cls._PARSE_RE is None:
            from ....auxiliary.units import UNIT_WORD_SRC
            from ..engine.constraints import PREFIXED_INTEGER_SRC
            cls._PARSE_RE = re.compile(
                r'([A-Za-z_]\w*)\s*:\s*'
                r'(' + PREFIXED_INTEGER_SRC + r'|'
                r'[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?|"[^"]*")'
                r'(?:[ \t]*(' + UNIT_WORD_SRC + r'))?')
        return cls._PARSE_RE

    def __init__(self, content):
        LineElement.__init__(self, E_ToleranceId.CONSTRAINT_BINDING, content)
        m = self._parse_re().search(content)
        assert m is not None  # the master regex guaranteed the shape
        self.name = m.group(1)
        raw, unit = m.group(2), m.group(3)
        if raw.startswith('"'):
            self.value = raw[1:-1]
            return
        number = number_of(raw)
        if unit is None:
            self.value = number
            return
        #  A QUANTITY (RQ-7): compared through pint, units converted. A
        #  word pint does not know is REFUSED WHERE THE BINDING IS READ
        #  (book D-93): the value is an 'UnreadableValue', and the
        #  constraint space says why, naming the word. MEASURED before:
        #  the text "12 socks" was bound, and the law it then broke was
        #  named with no reason.
        from ..engine.constraints import UnreadableValue
        written = content[m.start(2):m.end(3)]     # as the line wrote it
        try:
            from ....auxiliary.units import quantity_of
            self.value = quantity_of("%s %s" % (number, unit))
        except ModuleNotFoundError:
            self.value = UnreadableValue(written,
                             "a quantity needs pint, which is not installed")
        except Exception:                             # noqa: BLE001
            self.value = UnreadableValue(written,
                             "'%s' is no unit pint knows (hwut.pype --units "
                             "lists them)" % unit)

    def compare(self, nominal):
        """RETURNS: [0] MISFIT,     if 'other' is of another class.
                        DIFFERENT,  if 'other' binds another variable NAME.
                        EQUIVALENT, if 'other' binds the same variable NAME
                                    (the VALUE is free -- the constraint
                                    space judges it, not the text).
                    [1] None, no analogy required.
        """
        if nominal.tolerance_id == E_ToleranceId.VISIBLE_NOTHING:
            return E_Verdict.EQUIVALENT_NOMINAL_VISIBLE_NOTHING, None
        elif self.tolerance_id != nominal.tolerance_id:
            return E_Verdict.MISFIT, None
        elif self.name == nominal.name:
            return E_Verdict.EQUIVALENT, None
        else:
            return E_Verdict.DIFFERENT, None

    def edit_distance_relative(self, nominal):
        if (nominal.tolerance_id == self.tolerance_id
                and nominal.name == self.name):
            return 0
        return LineElement.edit_distance_relative(self, nominal)

    def __pretty__(self):
        """RETURNS: Representation of object state formatted by 'hwut.engine.pretty.do()'.
        """
        return "LineElement:%s(\"%s:%s\")" % (self.tolerance_id.name,
                                              self.name, self.value), []

    # NOTE: '__hash__' cannot be overwritten here; equivalence is decided by
    #       the NAME alone while '_string' carries the value too.

class LineElementNumber(LineElement):
    __slots__ = ('number', 'epsilon')

    def __init__(self, content, numeric_tolerance_ratio=None):
        assert numeric_tolerance_ratio is None or 0.0 <= numeric_tolerance_ratio <= 1.0
        LineElement.__init__(self, E_ToleranceId.NUMERIC, content)
        self.number  = float(self._string)
        # tolerance band radius when this element serves as pole (nominal);
        # a radius carries no sign.
        self.epsilon = abs(self.number) * numeric_tolerance_ratio if numeric_tolerance_ratio else 0.0

    def edit_distance_relative(self, nominal):
        """RETURN: cost, a float in [0, 1]: 0 inside the nominal's tolerance
                   band, 1 for a completely different number, in between else.

        The band belongs to the nominal, the 'pole': dead-zone radius is
        'nominal.epsilon'. The scale is the pair's larger magnitude. For
        opposite signs '|s-n|' can reach twice the scale; the price of a
        substitution is capped at 1 ('completely different').
        """
        if self.number == nominal.number: return 0 # quick pass
        # diff - tolerance (aux): distance is 0 if within the pole's dead-zone.
        error = max(abs(self.number - nominal.number) - nominal.epsilon, 0.0)
        if error == 0.0: return 0.0 # quick pass
        mag = max(abs(self.number), abs(nominal.number))
        # NOTE: 'mag' cannot be zero, because self.val != nominal.val
        #       => check mag != 0 only as a guard rail against numeric weird events
        return min(1.0, error / mag) if mag != 0 else 1.0

    def compare(self, nominal):
        """RETURNS: [0] MISFIT,     if 'other' is of another class.
                        DIFFERENT,  if 'other' is of same kind, but content differs.
                        EQUIVALENT, if 'other' is equivalent to 'self'.
                    [1] None, no analogy required
        """
        if nominal.tolerance_id == E_ToleranceId.VISIBLE_NOTHING:
            return E_Verdict.EQUIVALENT_NOMINAL_VISIBLE_NOTHING, None
        elif self.tolerance_id != nominal.tolerance_id:
            return E_Verdict.MISFIT, None
        elif abs(self.number - nominal.number) <= nominal.epsilon:
            return E_Verdict.EQUIVALENT, None
        else:
            return E_Verdict.DIFFERENT, None

    def __pretty__(self):
        """RETURNS: Representation of object state formatted by 'hwut.engine.pretty.do()'.
        """
        return "LineElement:%s(\"%s,tol=%s\")" % (self.tolerance_id.name, self.number, self.epsilon), []

    # NOTE: '__hash__' cannot be overwritten here; see '_compare()'.
    #       Equivalence is based on deviation. Equivalency can ONLY
    #       be investigated by relating to LineElement-objects.

class LineElementVisibleNothing(LineElement):
    __slots__ = ()

    def __init__(self, content):
        LineElement.__init__(self, E_ToleranceId.VISIBLE_NOTHING, content)

    def edit_distance_relative(self, nominal):
        return 0

    def compare(self, nominal):
        """RETURNS: [0] MISFIT,     if 'other' is of another class.
                        DIFFERENT,  if 'other' is of same kind, but content differs.
                        EQUIVALENT, if 'other' is equivalent to 'self'.
                    [1] None, anyways
        """
        if nominal.tolerance_id == E_ToleranceId.VISIBLE_NOTHING:
            return E_Verdict.EQUIVALENT, None
        else:
            return E_Verdict.EQUIVALENT_SUBJECT_VISIBLE_NOTHING, None

    def __pretty__(self):
        """RETURNS: Representation of object state formatted by 'hwut.engine.pretty.do()'.
        """
        return "LineElement:%s(\"%s\")" % (self.tolerance_id.name, self._string), []

class LineElementEquivalencePattern(LineElement):
    __slots__ = ('pattern_index_set',)

    def __init__(self, content, pattern_index_set):
        LineElement.__init__(self, E_ToleranceId.EQUIVALENCE_PATTERN, content)
        # Indices of patterns which are matched.
        self.pattern_index_set = set(pattern_index_set)

    def compare(self, nominal):
        """RETURNS: [0] MISFIT,     if 'other' is of another class.
                        DIFFERENT,  if 'other' is of same kind, but content differs.
                        EQUIVALENT, if 'other' is equivalent to 'self'.
                    [1] analogy required for the EQUIVALENT to hold,
                        if it is equivalent.
        """
        # VISIBLE_NOTHING *must* be removed before the comparison of two sequences!
        # LineElementAnalogy implements 'compare()'
        # LineElementVisibleNothing implements 'compare()'
        # LineElementString implements 'compare()'
        # LineElementSeparator
        # NOT: 'if analogy_db and not analogy_db.is_consistent(analogy): return False'
        if nominal.tolerance_id == E_ToleranceId.VISIBLE_NOTHING:
            return E_Verdict.EQUIVALENT_NOMINAL_VISIBLE_NOTHING, None
        elif self.tolerance_id != nominal.tolerance_id:
            return E_Verdict.MISFIT, None
        elif not nominal.pattern_index_set.isdisjoint(self.pattern_index_set):
            return E_Verdict.EQUIVALENT, None
        else:
            return E_Verdict.DIFFERENT, None

    def edit_distance_relative(self, nominal):
        if not nominal.pattern_index_set.isdisjoint(self.pattern_index_set):
            return 0
        else:
            return LineElement.edit_distance_relative(self, nominal)

    # NOTE: '__hash__' cannot be overwritten here; see '_compare()'.
    #       Equivalence is based on intersection. Equivalency can ONLY
    #       be investigated by relating two LineElement-objects.

    def __repr__(self):
        tolerance_str   = self.tolerance_id.name
        pattern_ids_str = list(sorted(self.pattern_index_set))
        content_str     = self._string
        return "%s %s '%s'" % (tolerance_str, pattern_ids_str, content_str)

def structural_hash(line_element_list: list[LineElement]) -> int:
    """RETURNS: hash representing the structural 'skeleton' of a line.

    Two lines with the same structural hash are CANDIDATES for equivalence.
    Two lines with different structural hashes are DEFINITELY NOT equivalent.

    Logic:
      - Fixed elements (String): Hash includes Type + Content.
      - Variable elements (Separator, Number, Analogy, Patterns): Hash includes ONLY Type.
    """
    if not line_element_list:
        return 0

    current_hash = 0

    for element in line_element_list:
        # 1. Start with the Type ID (Skeleton)
        # We rotate/mix bits to ensure order matters (tuple-like hashing)
        # 0x9e3779b9 is a standard mixing constant (phi)
        current_hash ^= hash(element.tolerance_id) + 0x9e3779b9 + (current_hash << 6) + (current_hash >> 2)

        # 2. Add Content ONLY if it is rigid (Strings / Separators)
        if element.tolerance_id is E_ToleranceId.STRING:
            # Mix in the string content
            content_hash = hash(element._string)
            current_hash ^= content_hash + 0x9e3779b9 + (current_hash << 6) + (current_hash >> 2)

    return current_hash
