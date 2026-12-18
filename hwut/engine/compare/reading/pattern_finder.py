"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
________________________________________________________________________________
PURPOSE: Transform a line of text --> LineElement objects.

A 'PatternFinder' finds patterns in lines of texts and represents the text line
by a list of 'LineElement'-s (classes derived from 'LineElement').  The
understanding of a line as a sequence of 'LineElement'-s is the key for
tolerant comparison.

 * EQUIVALENCE PATTERN: lets two strings be considered equivalent, even if
                        they are literally not the same.

                        Those may also defined by the user.

 * NUMERIC PATTERN: a number is always lexed as one and compared by
                    VALUE; the ratio only widens how far two may differ
                    (0: exactly equal values, '1.0' == '1').

 * ANALOGY: pattern allows for different strings to appear, as long as it is
            always the same strings and their counterpart.

 * SLASH: no pattern of its own (C-18). File names printed under
          different operating systems are an author's 'eq_pattern':
          "[\\\\/]+" makes any run of slashes and backslashes one.

 * SEPERATOR: not under consideration for comparison, but sperates elements
              of the line.

 * VISIBLE_NOTHING: is completely ignored during equivalence considerations.

 Additionally, there are further configuration options:

 * .strip_whitespace_f:
    cuts the whitespace at the begin/end of each line.

 * .numeric_tolerance_ratio:
    defines the precision for NUMERIC; it never switches numbers off.

 * .regions_f: False -- '##!' and '####' are ordinary content.
 * .ignored_line_begin_marker, .ignored_line_end_marker:
    define a marker at the for the begin/end of a line. If such a marker appears
    the line is ignored. Both are None where '.ignored_line_f' is False:
    then no line is ignored for its markers.

The 'PatternFinder' serves as lexical analyzer for 'chunk_pipe.py'.
________________________________________________________________________________
"""
import regex as re
from functools import lru_cache
from itertools import count
from typing import Iterable, Tuple, FrozenSet

from ...configuration.compare import ConfigurationPatternFinder
from .line_element import (E_ToleranceId,
                                                   TolerancePattern,
                                                   LineElement,
                                                   LineElementString,
                                                   LineElementPath,
                                                   LineElementVisibleNothing)

class PatternFinder:
    """Maintains a master regex to identify all tolerance patterns in one pass.
    Optimized for high-frequency matching using LRU caching for overlapping patterns.
    """
    def __init__(self, config: ConfigurationPatternFinder):
        """Setup the tolerance pattern table and compile the master regex.
        """
        # Local counter for equivalence pattern IDs
        equiv_id_gen = count(0)
        # Mapping group names (G0, G1...) back to the metadata needed for LineElements
        self._group_map = {}
        re_parts = []

        self._analogy_extractor_re = None
        self._whitespace_re        = re.compile(r"\s+")
        if config.analogy_f:
            b = re.escape(config.analogy_begin_marker)
            e = re.escape(config.analogy_end_marker)

            # Extractor: Capture content BETWEEN markers
            # Pattern: marker_begin + (captured_content) + marker_end
            self._analogy_extractor_re = re.compile(f"{b}(.*?){e}")

        def _register(tol_id, re_str):
            if not re_str: return
            group_name = f"G{len(self._group_map)}"
            p_idx = next(equiv_id_gen) if tol_id == E_ToleranceId.EQUIVALENCE_PATTERN else None

            # Create metadata object (still used for 'table' and group mapping)
            tp = TolerancePattern(tol_id, re.compile(re_str), p_idx)
            self._group_map[group_name] = tp

            # Add to the master regex parts
            re_parts.append(f"(?P<{group_name}>{re_str})")

        # 1. Base String (Metadata only)
        self._group_map["BASE"] = TolerancePattern(E_ToleranceId.STRING, None, None)

        # 1. Register patterns
        for pattern in config.visible_nothing_pattern_list:
            _register(E_ToleranceId.VISIBLE_NOTHING, pattern)

        # THE EXACT TEXT '((=01234))' (B-14, ruled 2026-12-08/13): what
        # stands between '((=' and '))' is compared character by
        # character -- no number, no blank, no analogy is read in it. A
        # postcode, a formatter's '%05d', a version keep their spelling.
        # The markers are the analogy's, so it stands where analogies
        # are switched on; on both sides, as an analogy does.
        if config.analogy_f:
            b = re.escape(config.analogy_begin_marker)
            e = re.escape(config.analogy_end_marker)
            _register(E_ToleranceId.STRING, f"{b}=(?:.|\\n)*?{e}")

        # A PATH '((://GOOD/demo.py))' (ruled 2026-12-17, C-28): the
        # application marks it; its separators, '/' or '\\', are one
        # (LineElementPath). On one line; where analogies are on, as the
        # exact text is.
        self._path_group = None
        self._path_marker_n = (0, 0)
        if config.analogy_f:
            _register(E_ToleranceId.STRING, f"{b}://[^\\n]*?{e}")
            self._path_group = f"G{len(self._group_map) - 1}"
            self._path_marker_n = (len(config.analogy_begin_marker),
                                   len(config.analogy_end_marker))

        # CONSTRAINT BINDING '((name: number|"string"))' -- registered
        # BEFORE the analogy pattern: both use the same markers and regex
        # alternation prefers the earlier alternative, so the more specific
        # binding shape wins ('engine/constraints.py').
        # THE SIGN IS THE NUMBER'S (C-12), either sign: '((w: +4.2))'
        # binds 4.2 (D-35; it fell through to an analogy before).
        self._constraint_binding_re = None
        if config.constraint_f:
            b = re.escape(config.analogy_begin_marker)
            e = re.escape(config.analogy_end_marker)
            #  A UNIT MAY FOLLOW THE NUMBER (RQ-7): '((t: 2.5 ms))'.
            from ....auxiliary.units import UNIT_WORD_SRC
            #  '0x14', '0o17', '0b101' ARE INTEGERS (book D-93).
            from ..engine.constraints import PREFIXED_INTEGER_SRC
            binding_re_str = (
                b + r"\s*[A-Za-z_]\w*\s*:\s*"
                    r"(?:(?:" + PREFIXED_INTEGER_SRC + r"|"
                    r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?)"
                    r"(?:[ \t]*" + UNIT_WORD_SRC + r")?"
                    r"|\"[^\"]*\")\s*" + e)
            self._constraint_binding_re = re.compile(binding_re_str)
            _register(E_ToleranceId.CONSTRAINT_BINDING, binding_re_str)

        if config.analogy_f:
            b, e = re.escape(config.analogy_begin_marker), re.escape(config.analogy_end_marker)
            _register(E_ToleranceId.ANALOGY, f"{b}(?:.|\\n)+?{e}")

        # THE AUTHOR'S PATTERNS BEFORE NUMBERS AND BLANKS (C-14): the
        # alternation takes the earliest alternative at a position, and an
        # 'eq_pattern' is the most specific word there is -- so
        # '[0-9]+ module\(s\): .*' is taken whole, not cut at its number.
        for pattern in config.equivalent_pattern_list:
            _register(E_ToleranceId.EQUIVALENCE_PATTERN, pattern)

        # A NUMBER IS ALWAYS A NUMBER (C-11). The ratio sets how
        # far two numbers may differ -- 0 is 'by value, exactly', so
        # '1.0' is '1' -- and it never decides WHETHER a number is one.
        #
        # (?<!\w) -- at front: look behind: no 'word character directly before'
        # (?<=\d)[-+] | (?<!\w)[-+]?
        #          -- THE SIGN IS THE NUMBER'S (C-12), either sign, also
        #             right after a digit: output prints VALUES, not
        #             arithmetic -- '1+2' is 1 and +2, '2026-09-15' is
        #             2026, -09, -15. After a LETTER it is not a sign
        #             ('a-1', 'x86-64' keeps 'x86-' as text).
        # (?>...)  -- ATOMIC: the number is taken whole or not at all. Without
        #             it, '4.5s' backtracked to NUMERIC '4' + STRING '.5s' --
        #             half a number. Glued to a word, it is no number, as
        #             'x86' is none.
        # \.(?:\d+|(?=[eE]))
        #          -- A DOT IS THE NUMBER'S ONLY WHERE DIGITS OR AN EXPONENT
        #             FOLLOW (C-17). 'A=1.' ends a sentence: the number is
        #             '1' and the dot is the sentence's. MEASURED: '1.' was
        #             read as ONE number, so against 'A=1.01.' the dot
        #             after '1.01' stood alone and was marked a deviation.
        # (?!\w|\.\w)
        #          -- at back:  look ahead: no 'word character directly
        #             after', nor a dot and one ('1.x' stays text, as before)
        # (?<!\w\.)
        #          -- at front, THE SAME BOUNDARY AS AT THE BACK (B-54,
        #             2026-12-11, compare C-26): no word character
        #             and a dot directly before. MEASURED: in '10.0.1.10'
        #             the reader took '1.10' after '10.0.' -- the end
        #             refused '10.0' there, the start did not -- so
        #             '10.0.1.10' equalled '10.0.1.1'. Now a dotted run
        #             holds no number; 'version 1.10' still does.
        _register(E_ToleranceId.NUMERIC,
                  r"(?>(?:(?<=\d)[-+]|(?<!\w)(?<!\w\.)[-+]?)(?:\d+(?:\.(?:\d+|(?=[eE][-+]?\d)))?|\.\d+)(?:[eE][-+]?\d+)?)(?!\w|\.\w)")

        if config.whitespace_f:
            _register(E_ToleranceId.SEPERATOR, r"\s+")

        #  NO 'SLASH' SWITCH (C-18): '/' and '\' are equivalent where
        #  an author says so, with an 'eq_pattern' -- the regex [\\/]+ -- like
        #  every other equivalence.

        # Pre-filter equivalence patterns for the secondary overlap check
        self._equiv_patterns = tuple(
            (tp.pattern_index, tp.pattern)
            for tp in self._group_map.values()
            if tp.id == E_ToleranceId.EQUIVALENCE_PATTERN and tp.pattern is not None
        )

        # Configuration state
        self.strip_whitespace_f         = config.strip_whitespace_f
        self.whitespace_f               = config.whitespace_f
        self.numeric_tolerance_ratio    = config.numeric_tolerance_ratio
        #  COMMENT LINES OFF ('tolerance { comment = false }'): no marker
        #  stands, and no line is ignored for carrying one -- 'None' is
        #  the one spelling every reader of the markers honours.
        if config.ignored_line_f:
            self.ignored_line_begin_marker = config.ignored_line_begin_marker
            self.ignored_line_end_marker   = config.ignored_line_end_marker
        else:
            self.ignored_line_begin_marker = None
            self.ignored_line_end_marker   = None
        #  REGION FRAMING is a lexical feature like the rest, and like
        #  the rest its switch travels with the finder (C-4): the one
        #  reader of it is 'line_scanner.classify'.
        self.regions_f            = config.regions_f

        # Master Regex Compilation
        # <= One master regular expression where particular
        #    expressions are identified by group name: "(?P<{group_name}>{re_str})"
        master_str = "|".join(re_parts) if re_parts else r"$.^"
        self.master_re = re.compile(master_str)

        self.table = tuple(self._group_map.values()) if hasattr(self, '_group_map') else tuple(self._group_map.values())

    @lru_cache(maxsize=2048)
    def _get_matching_pattern_indices(self, matched_text: str, primary_idx: int) -> FrozenSet[int]:
        """
        Finds all equivalence pattern indices that match the text.
        The master regex only tells us ONE group that matched. This method
        checks the others and caches the result.
        """
        indices = {primary_idx}
        for p_idx, p_re in self._equiv_patterns:
            if p_idx != primary_idx and p_re.fullmatch(matched_text):
                indices.add(p_idx)
        return frozenset(indices)

    def do(self, string: str) -> Tuple[LineElement, ...]:
        """RETURNS: sequence of 'LineElement' objects.

        Identifies tolerance patterns in 'string' and returns a sequence of
        'LineElement' objects. A 'LineElement' object carries information about the
        tolerance type (white space, number, analogy, ...) as well as the
        position and the content of the string that matches.
        """
        if self.strip_whitespace_f:
            string = string.strip()

        if self.is_irrelevant(string):
            return (LineElementVisibleNothing(string.rstrip()),)

        result = []
        last_idx = 0

        for m in self.master_re.finditer(string):
            start, end = m.span()

            # Add text between matches
            if start > last_idx:
                result.append(LineElementString(string[last_idx:start]))

            group_name = m.lastgroup
            tolerance = self._group_map[group_name]

            pattern_indices = None
            if tolerance.id == E_ToleranceId.EQUIVALENCE_PATTERN:
                # Use the cached overlap checker
                pattern_indices = self._get_matching_pattern_indices(m.group(), tolerance.pattern_index)

            if group_name == self._path_group:
                match_obj = LineElementPath(m.group(), *self._path_marker_n)
            else:
                match_obj = LineElement.from_match(
                    tolerance.id,
                    m.group(),
                    self.numeric_tolerance_ratio,
                    pattern_i_set=pattern_indices
                )

            if match_obj:
                result.append(match_obj)

            last_idx = end

        # Add remaining text
        if last_idx < len(string):
            result.append(LineElementString(string[last_idx:]))

        return tuple(result)

    def uniform(self, line):
        if self.strip_whitespace_f: line = line.strip()
        if self.whitespace_f:       line = self._whitespace_re.sub(" ", line)
        return line

    def is_irrelevant(self, line):
        """RETURN: True, if the line does not contain content subject to comparison.
        """
        if not line: return True
        if line.isspace(): return True
        if self.ignored_line_begin_marker is None: return False
        # startswith/endswith support single string or tuple of strings
        if line.startswith(self.ignored_line_begin_marker): return True
        if line.endswith(self.ignored_line_end_marker): return True
        return False

    def has_analogy(self, line: str) -> bool:
        """RETURNS: True, if line contains an analogy.
                    False, else.
        """
        if self._analogy_extractor_re is None: return False
        return bool(self._analogy_extractor_re.search(line))

    def has_constraint_binding(self, line: str) -> bool:
        """RETURNS: True, if line contains a constraint binding
                          '((name: number|"string"))'.
                    False, else.
        Used by scopes that do NOT tolerance-lex their lines (e.g. tables)
        to enforce the order-free guard of 'engine/constraints.py'.
        """
        if self._constraint_binding_re is None: return False
        return bool(self._constraint_binding_re.search(line))

    def extract_analogy_strings(self, line: str) -> Iterable[str]:
        """RETURNS: List of analogy strings INCLUDING their markers.
        Example: "A ((quick)) brown ((fox))" -> ['((quick))', '((fox))']

        THE canonical analogy-db key form is the full marker-wrapped string
        -- identical to the '_string' of an ANALOGY LineElement. Every commit
        into the sequential global db must use this form; a second (bare)
        vocabulary would silently escape consistency checking (see
        'semantics.commit_analogies').
        """
        if self._analogy_extractor_re is None: return []
        # group(0): the FULL match, markers included (canonical key form)
        return [m.group(0)
                for m in self._analogy_extractor_re.finditer(line)]

