"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
________________________________________________________________________________
PURPOSE: Configuration of the compare module (exploration R-38..R-41, R-56;
         ruled 2026-12-01: one file per module in 'engine/configuration/',
         compare imports it from here).

Every configuration is a FROZEN DATACLASS WITH SLOTS (R-41, R-56). Two
things follow, and both are wanted:

    A DEFAULT STANDS IN THE DECLARATION. 'dataclasses.fields()' reads it
    without constructing anything, so a caller -- HWUT's relation table
    among them -- learns what compare does when nothing is stated, and
    compare restates it nowhere.

    A MISSPELT FIELD IS REFUSED. 'config.numeric_tolerence_ratio = 0.01'
    raises instead of quietly creating an attribute nothing reads, which
    left an author believing a tolerance was in force when it was not.

A configuration is never changed in place: 'changed(**member)' and
'finder_changed(**member)' hand back a new one.

'ConfigurationFace' is what HWUT may set, flat, one member per parameter of
its vocabulary, in compare's words (R-56); 'face_applied' writes such
members onto a configuration. HWUT's relation table points at the face's
members, and reads the defaults off the face's declaration.
________________________________________________________________________________
"""

import ast
import os
import keyword

from dataclasses import dataclass, field, replace

from ..compare.engine.constraint_namespace import (
                                            NOT_A_VARIABLE_SET)


@dataclass(frozen=True, slots=True)
class ConfigurationPatternFinder:
    """THE LEXER'S SWITCHES AND MARKERS. Each field's explanation is its
    'doc' metadata."""
    strip_whitespace_f:           bool  = field(default=True, metadata={"doc":
        "blanks at the begin and end of each line are cut"})
    ignored_line_f:               bool  = field(default=True, metadata={"doc":
        "a line between the ignored-line markers is ignored; False: no "
        "line is ignored for its markers"})
    regions_f:                    bool  = field(default=True, metadata={"doc":
        "'##! <handler>' and '####' frame regions; False: they are "
        "ORDINARY CONTENT, compared as they stand -- what a text that "
        "talks about framing needs (C-4)"})
    analogy_f:                    bool  = field(default=True, metadata={"doc":
        "the analogy markers frame an analogy; False: analogies off"})
    constraint_f:                 bool  = field(default=True, metadata={"doc":
        "'((name: value))' is a binding the constraints check; derived "
        "from whether any constraint stands ('with_constraint_db')"})
    whitespace_f:                 bool  = field(default=True, metadata={"doc":
        "a run of blanks compares equal to any other run; False: every "
        "blank counts"})
    numeric_tolerance_ratio:      float = field(default=0.0, metadata={"doc":
        "[0:1] how far a number may deviate, relative; 0.0: equal values, "
        "1.0: any number; it never switches numbers off"})
    equivalent_pattern_list:      list  = field(default_factory=list,
        metadata={"doc": "regular expressions whose matches compare equal "
                         "to one another"})
    visible_nothing_pattern_list: list  = field(default_factory=list,
        metadata={"doc": "regular expressions a match of which compares "
                         "equal to nothing"})
    ignored_line_begin_marker:    str   = field(default="##", metadata={"doc":
        "the marker that opens an ignored line"})
    ignored_line_end_marker:      str   = field(default="##", metadata={"doc":
        "the marker that closes an ignored line"})
    analogy_begin_marker:         str   = field(default="((", metadata={"doc":
        "the marker that opens an analogy"})
    analogy_end_marker:           str   = field(default="))", metadata={"doc":
        "the marker that closes an analogy"})


def _cross_check_default():
    """RETURN: bool, whether the environment asks for the cross check."""
    return os.environ.get("VUT_COMPARE_CROSS_CHECK", "") in ("1", "true",
                                                             "yes")


def _region_default():
    """RETURN: dict, the handler-scoped region defaults."""
    return {"potpourri": {"max_comparisons": 128}}


@dataclass(frozen=True, slots=True)
class ConfigurationDiffDisplayParameters:
    """THE LINE LEVEL'S NUMBERS (intend 19; compare C-16), measured by
    'core/edit_operations/TEST/benchmark-anchoring.py'. Each field's
    explanation is its 'doc' metadata."""
    search_budget: int   = field(default=20000, metadata={"doc":
        "expansions a section's search may spend, line and element level "
        "together, before phase two takes the section; counted, not "
        "timed, so the result is the same on every machine"})
    margin:        float = field(default=0.10, metadata={"doc":
        "how far the runner-up must stand above a pair for the pair to be "
        "'clearly the closest'"})
    lowest_n:      int   = field(default=4, metadata={"doc":
        "where no pair is clearly closest, the n cheapest pairs anchor"})
    context_k:     int   = field(default=1, metadata={"doc":
        "lines either side averaged into a pair's cost"})


@dataclass(frozen=True, slots=True)
class Configuration:
    """The compare module's configuration. Each field's explanation is its
    'doc' metadata; how the constraints work: 'engine/constraints.py'."""
    pattern_finder: ConfigurationPatternFinder = field(
        default_factory=ConfigurationPatternFinder, metadata={"doc":
        "the lexer's switches and markers"})
    constraint_expression_list: list = field(default_factory=list,
        metadata={"doc": "the constraints AS WRITTEN ('x < y + 2', "
                         "'abs(z) < epsilon')"})
    constraint_db:              dict = field(default_factory=dict,
        metadata={"doc": "variable name -> the constraints that must hold "
                         "for it, derived from the expressions "
                         "('with_constraint_db'); a binding '((name: "
                         "value))' enters 'name' and checks them"})
    constraint_module:          str  = field(default=None, metadata={"doc":
        "absolute path of the Python file whose public names the "
        "constraints may use beside the fixed ones; None: the fixed names "
        "alone"})
    region:                     dict = field(default_factory=_region_default,
        metadata={"doc": "handler-scoped: shebang name -> {param: value}; "
                         "a shebang parameter overrides the section, the "
                         "section the handler's default "
                         "('region/registry.py')"})
    diff_display_parameters: ConfigurationDiffDisplayParameters = field(
        default_factory=ConfigurationDiffDisplayParameters, metadata={"doc":
        "the line level's numbers for the diff display"})
    cross_check_f:              bool = field(
        default_factory=_cross_check_default, metadata={"doc":
        "DEBUG: every comparison also derives the verdict through the full "
        "association and asserts agreement; costly, buffers input whole; "
        "from VUT_COMPARE_CROSS_CHECK; never in production"})

    def changed(self, **member_db):
        """RETURN: Configuration, this one with the members 'member_db'
        names set to its values -- a new one; this stands unchanged."""
        return replace(self, **member_db)

    def finder_changed(self, **member_db):
        """RETURN: Configuration, this one with the pattern finder's
        members 'member_db' names set to its values."""
        return replace(self, pattern_finder=replace(self.pattern_finder,
                                                    **member_db))

    def with_constraint_db(self):
        """
        RETURN: Configuration, this one with 'constraint_db' derived from
                'constraint_expression_list', and 'pattern_finder.
                constraint_f' saying whether any constraint stands.

        Called after the expressions are set, and by anything that hands
        compare a list of expressions rather than a database.
        """
        #  A MODULE THAT DOES NOT LOAD is said where the laws are
        #  compiled ('constraints.configured_namespace'); the relation is
        #  taken over the fixed names meanwhile.
        from ..compare.engine.constraint_namespace import (FIXED_NAMESPACE,
                                                  ConstraintModuleError,
                                                  namespace_for)
        try:
            namespace = namespace_for(self.constraint_module)
        except ConstraintModuleError:
            namespace = FIXED_NAMESPACE
        db = related_variable_to_constraint_expression_db(
                                            self.constraint_expression_list,
                                            namespace.not_a_variable_set)
        return replace(self, constraint_db=db,
                       pattern_finder=replace(self.pattern_finder,
                                              constraint_f=bool(db)))


_FINDER = ConfigurationPatternFinder()


def _pair_of(flag, begin, end):
    """RETURN: tuple, the marker pair the finder's declaration states;
    '()' where the feature is off."""
    return (begin, end) if flag else ()


@dataclass(frozen=True, slots=True)
class ConfigurationFace:
    """WHAT HWUT MAY SET, flat (R-56): one member per parameter of its
    vocabulary. Every default is READ off the working declaration above,
    so it is stated once; each explanation is the field's 'doc'
    metadata."""
    numeric_tolerance_ratio:      float = field(
        default=_FINDER.numeric_tolerance_ratio, metadata={"doc":
        "[0:1] how far a number may deviate, relative; 0.0: equal values"})
    whitespace_f:                 bool  = field(
        default=_FINDER.whitespace_f, metadata={"doc":
        "a run of blanks compares equal to any other; False: every blank "
        "counts"})
    regions_f:                    bool  = field(
        default=_FINDER.regions_f, metadata={"doc":
        "'##! <handler>' and '####' frame regions; False: ordinary content "
        "(C-4)"})
    equivalent_pattern_list:      tuple = field(
        default=tuple(_FINDER.equivalent_pattern_list), metadata={"doc":
        "regular expressions whose matches compare equal to one another"})
    visible_nothing_pattern_list: tuple = field(
        default=tuple(_FINDER.visible_nothing_pattern_list), metadata={"doc":
        "regular expressions a match of which compares equal to nothing"})
    analogy_marker_pair:          tuple = field(
        default=_pair_of(_FINDER.analogy_f, _FINDER.analogy_begin_marker,
                         _FINDER.analogy_end_marker), metadata={"doc":
        "the marker pair around an analogy; (): analogies off"})
    comment_marker_pair:          tuple = field(
        default=_pair_of(_FINDER.ignored_line_f,
                         _FINDER.ignored_line_begin_marker,
                         _FINDER.ignored_line_end_marker), metadata={"doc":
        "the marker pair around an ignored line; (): ignored lines off"})
    constraint_expression_list:   tuple = field(default=(), metadata={"doc":
        "the constraints as written ('x < 5'); (): none"})
    constraint_module:            str | None = field(default=None,
        metadata={"doc": "the Python file whose public names the "
                         "constraints may use; None: the fixed names "
                         "alone"})


def face_applied(base, member_db):
    """
    RETURN: Configuration, 'base' with every member of 'member_db' (face
            member -> value) written in the working shape: a marker pair
            becomes a flag and two markers (the EMPTY pair a flag off,
            the markers left), the expressions are compiled into
            'constraint_db'. A member absent leaves 'base' as it stands.

    Raises ValueError for a marker pair of another length than 0 or 2.
    """
    finder_db, own_db = {}, {}
    for name in ("numeric_tolerance_ratio", "whitespace_f", "regions_f"):
        if name in member_db: finder_db[name] = member_db[name]
    for name in ("equivalent_pattern_list", "visible_nothing_pattern_list"):
        if name in member_db: finder_db[name] = list(member_db[name])
    for name, flag, begin, end in (
            ("analogy_marker_pair", "analogy_f", "analogy_begin_marker",
                                    "analogy_end_marker"),
            ("comment_marker_pair", "ignored_line_f",
                                    "ignored_line_begin_marker",
                                    "ignored_line_end_marker")):
        if name not in member_db: continue
        pair = tuple(member_db[name])
        if   len(pair) == 0: finder_db[flag] = False
        elif len(pair) == 2: finder_db.update({flag: True, begin: pair[0],
                                               end: pair[1]})
        else:
            raise ValueError("'%s' is a marker PAIR; %d stated"
                             % (name, len(pair)))
    if "constraint_module" in member_db:
        own_db["constraint_module"] = member_db["constraint_module"]
    if "constraint_expression_list" in member_db:
        own_db["constraint_expression_list"] = \
                                list(member_db["constraint_expression_list"])
    result = replace(base, pattern_finder=replace(base.pattern_finder,
                                                  **finder_db), **own_db)
    if own_db: result = result.with_constraint_db()
    return result


def related_variable_to_constraint_expression_db(expression_list,
                                                 not_a_variable_set=None):
    """
    RETURN: dict, variable name -> tuple of the constraint expressions
            that mention it -- a name of 'not_a_variable_set' (the
            configuration's namespace; None: the fixed one) is none.

    An expression is written as it stands -- "x < y + 2",
    "abs(sin(z) - x) < epsilon" -- and names whatever variables it names.
    The relation runs BOTH WAYS: one expression may constrain several
    variables, and one variable may carry several expressions. Every
    variable an expression mentions receives it, so a binding of any one
    of them brings the whole expression up for checking.

    A malformed expression contributes nothing here and is refused where
    it is compiled ('engine/happy_constraint.py'); this function does not
    raise a second time for the same fault.

    Deriving the relation is COMPARE's work and not its caller's: a
    database assembled outside could relate a variable to an expression
    that does not mention it, and nothing would notice.
    """
    result = {}
    for expression in expression_list:
        for name in sorted(_free_name_set(expression)):
            if keyword.iskeyword(name):        continue
            if name in (not_a_variable_set or NOT_A_VARIABLE_SET): continue
            result[name] = result.get(name, ()) + (expression,)
    return result


def _free_name_set(expression):
    """
    RETURN: set[str], every name the expression mentions.
            set(),    the expression does not parse.
    """
    #  A NUMERAL WITH ITS UNIT ('t < 50 ms', RQ-7) is read as the
    #  compiler reads it: as 'quantity("50 ms")'.
    from ..compare.engine.constraints import (ConstraintSpecError,
                                     with_quantity_literals)
    try:
        tree = ast.parse(with_quantity_literals(expression), mode="eval")
    except (SyntaxError, ConstraintSpecError):
        return set()
    return {node.id for node in ast.walk(tree)
            if isinstance(node, ast.Name)}
