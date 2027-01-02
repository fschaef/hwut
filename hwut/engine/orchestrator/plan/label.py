"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE LABEL EXPRESSION -- what '--label' (and 'hwut.report.list -l')
         state about the sets a run belongs to (disc-8).

    expr := term (('AND' | 'OR') term)*
    term := 'NOT' term | '(' expr ')' | 'all' | <label> | 'rq/' <feature>

'AND' binds tighter than 'OR'. A ',' is sugar for 'OR', so the short
form '--label mine,yours' and the spoken form '--label "mine OR
yours"' are ONE grammar, parsed in one place. Keywords are UPPER CASE
and RESERVED; 'all' denotes the UNIVERSE of runs and is a keyword,
never an assigned label.

'x/<name>' IS AN EXCLUSIVE LABEL (intend/70, ruled 2026-12-23): a case that
carries one runs only where the expression NAMES it -- each of them, where
it carries several --, or where the wish names its file literally. 'all',
another label and 'NOT x/<name>' name none. Besides, it is a label as every
other: created, assigned, removed by the label faces. 'x/' and 'rq/' are the
only prefixes; no other label holds a '/'. The former standard label 'meta'
is refused, naming 'x/meta'.

No globs on label names, no counts, no arithmetic. A grammar that
grows is a language nobody documents.

'rq/<id>' AND 'rq/<glob>' ARE THE LABELS THAT TIE TO A FEATURE (intend/
three-worlds, ruled 2026-10-31; spec/47 2.2): the runs linked to the id,
or to every id of 'HWUT_ROOT/requirement_db.csv' the glob matches -- '*' and
'?' as fnmatch, '*' crossing '.' and ':', so 'rq/play.ship.*' is
everything below 'play.ship', details included; '[' is a letter like any
other. An id or a glob that selects no row is refused, with the nearest
ids. An id with a blank, '*' or '?' is quoted, and is then the id itself:
'rq/"SR 4*"'. 'rq/+G' names a definition and is refused: a link names
implementations. The label is ONE token.
It is LIVE: the links decide at the time of use, nothing is stored. It
names no other label, so it is a leaf of the label graph and no circle
runs through it. The prefix is reserved: no customer label holds a '/'.
THE ENGINE ANSWERS IT, not this module: the runs of the ids asked go into
'CLabelView.label_set_of' as 'extra'.

THIS MODULE PARSES AND EVALUATES; it does not read the labels file.
The file is 'HWUT_ROOT/labels.txt' and its reader and writer are the label
faces' ('services/lib/labels/_file.py'). What the engine needs of the
file's CONTENT arrives as a 'CLabelView', built there, handed down
here -- data flows into the engine, the engine imports nothing back.
______________________________________________________________________________
"""
import os
import re
from dataclasses import dataclass

from hwut.auxiliary.requirement_spelling import (refusal_text,
                                                  OLD_LABEL_PREFIX)


#  THE RESERVED WORDS. 'AND', 'OR', 'NOT' are the grammar's; 'all' is
#  the universe and never stands on a line.
KEYWORD_TUPLE  = ("AND", "OR", "NOT")
UNIVERSE_NAME  = "all"

#  THE EXCLUSIVE LABEL (intend/70): 'x' as in exclusive.
EXCLUSIVE_PREFIX = "x/"
#  ITS FORERUNNER, the one label that was exclusive: refused, naming the new.
OLD_EXCLUSIVE_LABEL = "meta"

#  What a customer label may look like. Case-sensitive throughout, so
#  'and' in lower case is a legal label without ambiguity.
LABEL_NAME_REGEX = re.compile(r"(?:x/)?[A-Za-z0-9_][A-Za-z0-9_.\-]*\Z")
LABEL_FORM_STR   = "a label is ASCII letters, digits, '_', '-', '.', an " \
                   "exclusive one 'x/' and such a name"

#  THE FEATURE LABEL: 'rq/' and one id or glob of 'HWUT_ROOT/requirement_db.csv'
#  (spec/47 2.2).
FEATURE_PREFIX       = "rq/"
#  ITS OLD SPELLING, refused naming the new one (intend/64 T-2, T-3).
OLD_FEATURE_PREFIX   = OLD_LABEL_PREFIX


def feature_label_f(name):
    """
    RETURN: bool, True where 'name' is a requirement label 'rq/<id>' --
            the runs of a requirement, answered from the feature relation,
            never assigned in 'HWUT_ROOT/labels.txt'.
    """
    return name.startswith(FEATURE_PREFIX)


def exclusive_set(label_set):
    """
    RETURN: frozenset[str], the exclusive labels ('x/<name>') among
            'label_set'.
    """
    return frozenset(name for name in label_set
                     if name.startswith(EXCLUSIVE_PREFIX))


def gone_reason(name):
    """
    RETURN: str, the refusal of the abolished label 'meta', naming what
                 takes its place;
            None, where 'name' is another word.
    """
    if name != OLD_EXCLUSIVE_LABEL: return None
    return "the label '%s' is gone => write '%s%s'" \
           % (name, EXCLUSIVE_PREFIX, name)


class LabelExprError(Exception):
    """An expression the grammar cannot mean: an unclosed bracket, a
    keyword where a label must stand, a word no label may be."""


def reserved_reason(name):
    """
    RETURN: str, why 'name' may not be a customer label, if it may
            not -- a sentence naming the remedy.
            None, where the name is free to be one.
    """
    if name in KEYWORD_TUPLE:
        return "'%s' is the grammar's own word" % name
    if name == UNIVERSE_NAME:
        return "'%s' is the universe of runs -- a keyword, never " \
               "assigned" % UNIVERSE_NAME
    if name == OLD_EXCLUSIVE_LABEL:
        return gone_reason(name)
    if name.startswith(OLD_FEATURE_PREFIX):
        return refusal_text(OLD_FEATURE_PREFIX, name)
    if feature_label_f(name):
        return "'%s' names a requirement: 'rq/' labels are the requirement " \
               "relation's, live, never assigned" % name
    if LABEL_NAME_REGEX.match(name) is None:
        return "%s -- '%s' is not" % (LABEL_FORM_STR, name)
    return None


def parse_expression(text):
    """
    RETURN: tuple, the expression as a tree of nested tuples --
            ('label', <n>), ('all',), ('not', t), ('and', t, t),
            ('or', t, t).

    Raises LabelExprError, naming the place, where the text cannot be
    meant: an unclosed bracket, a keyword where a term must stand, a
    dangling operator, a word no label may be. A ',' reads as 'OR'.
    """
    return parse_logic(_token_list(text), _label_atom, ("OR", ","))


def label_name_tuple(tree):
    """
    RETURN: tuple[str], every label the tree names, sorted, each once
            -- 'all' excluded, being a keyword.
    """
    found = set()
    _collect(tree, found)
    return tuple(sorted(found))


def evaluate_f(tree, label_set):
    """
    RETURN: bool, True where a run carrying exactly 'label_set'
            answers the expression.
    """
    kind = tree[0]
    if kind == "all":   return True
    if kind == "label": return tree[1] in label_set
    if kind == "not":   return not evaluate_f(tree[1], label_set)
    if kind == "and":   return evaluate_f(tree[1], label_set) \
                               and evaluate_f(tree[2], label_set)
    if kind == "or":    return evaluate_f(tree[1], label_set) \
                               or evaluate_f(tree[2], label_set)
    raise AssertionError("an expression tree holds no '%s'" % kind)


def asked_exclusive_set(tree, asked_f=True):
    """
    RETURN: frozenset[str], the exclusive labels the expression ASKS FOR:
            each it names, except under 'NOT' -- 'NOT x/board' asks for
            nothing exclusive (intend/70 o-2).
    """
    kind = tree[0]
    if kind == "label":
        return exclusive_set((tree[1],)) if asked_f else frozenset()
    if kind == "not": return asked_exclusive_set(tree[1], not asked_f)
    if kind in ("and", "or"):
        return asked_exclusive_set(tree[1], asked_f) \
             | asked_exclusive_set(tree[2], asked_f)
    return frozenset()


def selects_f(tree, label_set):
    """
    RETURN: bool, True where the wish '--label <tree>' takes a run carrying
            exactly 'label_set': the run answers the expression, and the
            expression asks for EVERY exclusive label the run carries.
    """
    return evaluate_f(tree, label_set) \
           and exclusive_set(label_set) <= asked_exclusive_set(tree)


@dataclass(frozen=True, slots=True)
class CLabelView:
    """What the engine sees of 'HWUT_ROOT/labels.txt': WHERE the file's
    ground is, WHAT it assigns, and WHICH labels stand. Built by the
    file's reader ('services/lib/labels/_file.py'), handed down, read
    only.

    'entry_db' maps '(<file>, <choice>)' -- the file path RELATIVE to
    'boundary', '/'-separated, no './' -- to a frozenset of labels.
    The choice-less entry '(<file>, None)' labels EVERY choice of the
    application; a choice's own entry ADDS to it (labels accumulate).
    'defined' holds every label that stands."""
    boundary: str            # absolute, the directory of the file
    entry_db: dict           # (file, choice|None) -> frozenset
    defined:  frozenset      # every label that stands
    #  THE DERIVED LABELS (D-56): '(label, tree)' in an order where every
    #  derived label a tree names comes BEFORE it -- the file's reader
    #  sorts them so and refuses a circle. Each holds for a run whose
    #  labels, assigned and derived so far, answer its tree.
    derived:  tuple = ()
    #  THE BUBBLES BELOW (RQ-9, E-200): one view per inner
    #  'HWUT_ROOT/setup.conf' below 'boundary', each over its OWN file. A run
    #  in a bubble is labelled by that bubble's file alone -- as it is
    #  when hwut is called inside it.
    inner_tuple: tuple = ()

    def view_of_path(self, absolute_path):
        """
        RETURN: CLabelView, the view of the bubble 'absolute_path' lies
                in -- the inner view whose boundary is the NEAREST above
                it; this view, where no inner one holds it.
        """
        found = self
        for view in self.inner_tuple:
            if (absolute_path + os.sep).startswith(view.boundary + os.sep) \
               and len(view.boundary) > len(found.boundary):
                found = view
        return found

    def silences_f(self):
        """
        RETURN: bool, True where any entry carries an EXCLUSIVE label
                -- the one condition under which a wish that asks no
                label does not simply take everything. A tree that
                labels nothing, or labels only its own concerns,
                imposes no silence, and a selection over it must
                behave byte for byte as one with no view at all.
        """
        return any(exclusive_set(label_set)
                   for label_set in self.entry_db.values()) \
               or bool(exclusive_set(label for label, _ in self.derived)) \
               or any(view.silences_f() for view in self.inner_tuple)

    def label_set_of(self, absolute_path, choice, extra=frozenset()):
        """
        RETURN: frozenset[str], the labels the file assigns to the run
                -- the application's own united with the choice's and
                with 'extra', the requirement labels ('rq/...') the run holds,
                every derived label they answer added; 'extra' alone
                where the path lies outside the boundary.
        """
        bubble = self.view_of_path(os.path.abspath(absolute_path))
        if bubble is not self:
            return bubble.label_set_of(absolute_path, choice, extra)
        relative = os.path.relpath(absolute_path, self.boundary)
        relative = relative.replace(os.sep, "/")
        if relative.startswith("../"): return frozenset(extra)
        #  NOTHING CROSSES A BOUNDARY (RQ-1): a run inside an inner
        #  'HWUT_ROOT/setup.conf' is not labelled by this file -- its own
        #  bubble's view answers above (RQ-9); one no view holds, none.
        here = os.path.dirname(os.path.abspath(absolute_path))
        while len(here) > len(self.boundary):
            if os.path.isfile(os.path.join(here, "HWUT_ROOT", "setup.conf")):
                return frozenset(extra)
            here = os.path.dirname(here)
        found = self.entry_db.get((relative, None), frozenset()) | extra
        if choice is not None:
            found = found | self.entry_db.get((relative, choice),
                                              frozenset())
        return derived_label_set(self.derived, found)


def selects_below_f(view, tree, directory, run_tuple=None):
    """
    RETURN: bool, True where the label expression 'tree' may select a
            run below the absolute 'directory' under 'view': one of
            'run_tuple' -- '(absolute file, choice)', the runs known to
            stand there -- or a run the labels file names below it
            answers it. Where 'run_tuple' is None and the file names no
            run below, the runs are not known, and an expression a run
            with no label answers ('NOT <label>') selects; where the file
            names runs below, they are the runs known. True too where
            'tree' names a
            requirement label: what such a label holds is not read here,
            and a platform is never let off on a guess.
            False, else.
    """
    if any(feature_label_f(name) for name in label_name_tuple(tree)):
        return True
    directory = os.path.abspath(directory)
    candidate_set = set()
    view_list = [view]
    while view_list:
        here = view_list.pop()
        view_list.extend(here.inner_tuple)
        for file_name, choice in here.entry_db:
            path = os.path.join(here.boundary, file_name)
            if path.startswith(directory + os.sep):
                candidate_set.add((path, choice))
    if run_tuple is None and not candidate_set \
       and evaluate_f(tree, derived_label_set(
                                view.view_of_path(directory).derived,
                                frozenset())):
        return True
    candidate_set.update(run_tuple or ())
    return any(selects_f(tree, view.label_set_of(path, choice))
               for path, choice in candidate_set)


def derived_label_set(derived, label_set):
    """
    RETURN: frozenset[str], 'label_set' together with every derived
            label whose tree it answers -- expanded in the order
            'derived' stands in, so a label derived from a derived label
            sees it (D-56).

    A name a tree mentions that nothing assigns or derives is simply
    absent here; the labels faces say it as 'missing in expression
    evaluation'.
    """
    if not derived: return label_set
    found = set(label_set)
    for label, tree in derived:
        if label not in found and evaluate_f(tree, found):
            found.add(label)
    return frozenset(found)


GLOB_MARK_TUPLE = ("*", "?", "[")


def literal_target_f(text):
    """
    RETURN: bool, True where the target names a run EXACTLY -- no
            glob mark in either member.

    THE LINE THE FRAMEWORK DRAWS TWICE: 'HWUT_ROOT/labels.txt' holds
    literal targets only for the same reason a literal target lifts
    the silence of an exclusive label (disc-8). A literal names ONE run
    and is spent as certainty; a glob names a set nobody has seen
    yet, and 'test-*.sh' is how a person writes 'this directory',
    not 'I have considered each of these runs'.
    """
    return not any(mark in text for mark in GLOB_MARK_TUPLE)


def swallowed_warning_tuple(met_set, visible_set, hiding_set):
    """
    RETURN: tuple[str], one warning per glob that MET runs and had
            every one of them silenced -- sorted, the glob named, the
            remedy named. 'hiding_set' holds '(glob, label)' per exclusive
            label that silenced a run the glob met.

    A selection may never QUIETLY answer nothing where a person
    stated a target: either it takes what was named, or it says why
    not and how ('--label x/board'). The status does not move -- a glob
    is a fact about the tree this morning, and a wish is allowed to
    select nothing (P-9).
    """
    #  '--label' STANDS ALONE (intend/three-worlds): the way to them is a
    #  literal target, one by one, or the label itself, all of them.
    return tuple("WARNING: the glob '%s' met only runs that an exclusive "
                 "label silences -- a literal target reaches one, "
                 "'--label %s' all of them"
                 % (text, _all_of(label for glob, label in hiding_set
                                  if glob == text))
                 for text in sorted(met_set - visible_set))


def _all_of(label_iterable):
    """RETURN: str, the word behind '--label' that names every label of
    'label_iterable': 'x/board'; '"x/board OR x/release"'."""
    name_list = sorted(set(label_iterable))
    return name_list[0] if len(name_list) == 1 \
           else '"%s"' % " OR ".join(name_list)


def empty_view(boundary):
    """
    RETURN: CLabelView assigning nothing -- what an ABSENT
            'HWUT_ROOT/labels.txt' means: no label exists, no silence
            imposed, the tree behaves as one that labels nothing.
    """
    return CLabelView(boundary = boundary,
                      entry_db = {},
                      defined  = frozenset())


def _token_list(text):
    """
    RETURN: list[str], the expression's tokens -- brackets and commas
            split off, the rest split on blanks. A requirement label
            'rq/"<id>"' is ONE token: inside its quotes no blank, bracket
            or comma splits.
    """
    token_list, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c.isspace():
            i += 1
        elif c in "(),":
            token_list.append(c)
            i += 1
        else:
            begin, quote = i, None
            feature_f = text.startswith(FEATURE_PREFIX, begin)
            while i < n:
                c = text[i]
                if quote:
                    if c == quote: quote = None
                elif c == '"' and feature_f:
                    quote = c
                elif c.isspace() or c in "(),":
                    break
                i += 1
            token_list.append(text[begin:i])
    return token_list


def parse_logic(token_list, atom, or_word_tuple=("OR",), noun="a label"):
    """
    RETURN: tuple, 'token_list' as a tree of nested tuples -- ('not', t),
            ('and', t, t), ('or', t, t) and what 'atom(token)' answers for
            each term that is no keyword and no bracket.

    THE ONE LOGIC GRAMMAR OF HWUT (intend/46 S-am): 'NOT' binds tightest,
    then 'AND', then 'OR' (and each word of 'or_word_tuple'); brackets
    group. Raises LabelExprError where the tokens cannot be meant; 'noun'
    names what must stand where a term is missing.
    """
    if not token_list:
        raise LabelExprError("the expression is empty")
    grammar = (atom, tuple(or_word_tuple), noun)
    tree, index = _parse_or(token_list, 0, grammar)
    if index != len(token_list):
        #  A LOWER-CASE OPERATOR IS READ AS A LABEL (F-14): said, with
        #  the spelling the grammar knows.
        lower = [t for t in token_list
                 if t.upper() in KEYWORD_TUPLE and t not in KEYWORD_TUPLE]
        raise LabelExprError("'%s' stands after a complete expression%s"
                             % (token_list[index],
                                "" if not lower else
                                " -- '%s' is read as a label: the "
                                "operators are upper case, 'NOT', 'AND', "
                                "'OR'" % lower[0]))
    return tree


def _parse_or(token_list, index, grammar):
    """
    RETURN: [0] tuple, the 'or'-level tree read from 'index' on.
            [1] int, where the reading stopped.
    """
    tree, index = _parse_and(token_list, index, grammar)
    while index < len(token_list) \
          and token_list[index] in grammar[1]:
        right, index = _parse_and(token_list, index + 1, grammar)
        tree = ("or", tree, right)
    return tree, index


def _parse_and(token_list, index, grammar):
    """
    RETURN: [0] tuple, the 'and'-level tree read from 'index' on.
            [1] int, where the reading stopped.
    """
    tree, index = _parse_term(token_list, index, grammar)
    while index < len(token_list) and token_list[index] == "AND":
        right, index = _parse_term(token_list, index + 1, grammar)
        tree = ("and", tree, right)
    return tree, index


def _parse_term(token_list, index, grammar):
    """
    RETURN: [0] tuple, one term read from 'index' on -- a negation, a
            bracketed expression, or what the grammar's atom makes of
            the token.
            [1] int, where the reading stopped.

    Raises LabelExprError where no term stands: the text ended, a
    keyword or a stray bracket holds the place.
    """
    atom, or_word_tuple, noun = grammar
    if index >= len(token_list):
        raise LabelExprError("the expression ends where %s must stand"
                             % noun)
    token = token_list[index]
    if token == "NOT":
        tree, index = _parse_term(token_list, index + 1, grammar)
        return ("not", tree), index
    if token == "(":
        tree, index = _parse_or(token_list, index + 1, grammar)
        if index >= len(token_list) or token_list[index] != ")":
            raise LabelExprError("a '(' stands without its ')'")
        return tree, index + 1
    if token in ("AND", ")") + or_word_tuple:
        raise LabelExprError("'%s' stands where %s must stand"
                             % (token, noun))
    return atom(token), index + 1


def _label_atom(token):
    """
    RETURN: tuple, one label term -- ('all',) or ('label', <name>).

    Raises LabelExprError where the word is no label, or a requirement label
    whose query names a definition alone.
    """
    if token == UNIVERSE_NAME:
        return ("all",)
    if feature_label_f(token):
        query = token[len(FEATURE_PREFIX):]
        quoted_f = len(query) >= 2 and query[0] == '"' and query[-1] == '"'
        if '"' in (query[1:-1] if quoted_f else query):
            raise LabelExprError("'%s': a quote stands open -- an id with "
                                 "a blank, '*' or '?' is quoted whole: "
                                 "rq/\"SR 4*\"" % token)
        bare = query[1:-1] if quoted_f else query
        if not bare:
            raise LabelExprError("'%s': no id behind 'rq/'" % token)
        if bare.startswith("+"):
            raise LabelExprError("'%s': a definition names no "
                                 "implementation -- a link names one, and "
                                 "so does 'rq/'" % token)
        return ("label", token)
    if token == ",":
        raise LabelExprError("',' stands where a label must stand")
    if token.startswith(OLD_FEATURE_PREFIX):
        raise LabelExprError(refusal_text(OLD_FEATURE_PREFIX, token))
    if token == OLD_EXCLUSIVE_LABEL:
        raise LabelExprError(gone_reason(token))
    if LABEL_NAME_REGEX.match(token) is None:
        raise LabelExprError("%s -- '%s' is not" % (LABEL_FORM_STR, token))
    return ("label", token)


def _collect(tree, found):
    """
    RETURN: None. Gathers the tree's label names into 'found'.
    """
    kind = tree[0]
    if   kind == "label":         found.add(tree[1])
    elif kind == "not":           _collect(tree[1], found)
    elif kind in ("and", "or"):
        _collect(tree[1], found)
        _collect(tree[2], found)
