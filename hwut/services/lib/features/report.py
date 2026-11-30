"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE 'hwut.features.report' COMMAND LINE -- print what the tree
         claims to do, and which test runs prove it.

    hwut.features.report [<query> | +<G>]... [--strict]
                         [--count <condition>] [--columns <query>]
                         [--test-to-feature] [--feature-to-test] [--code]
                         [--cov-dir=<dir>] [--html=<file>] [--ods=<file>]
                         [--json=<file>] [--cov-html=<dir>]
                         [--directory=<path>]

WHAT IS READ, in the 'HWUT_ROOT/' that begins the features:

    HWUT_ROOT/FEATURES/                  the features, one file each
    HWUT_ROOT/FEATURES/GENERIC_FEATURES/ the generic features
    HWUT_ROOT/FEATURES/PUBLISHED.csv     the published ids, where it stands
    HWUT_ROOT/FEATURES/ATTRIBUTES.conf   the axes of the declared state
    HWUT_ROOT/FEATURES/MATRIX.csv        the values deviating from defaults
    HWUT_ROOT/RETIRED_FEATURES/          the retired
    a test's '@hwut { }' block           features = ["<id>", "$p.<id>"]

    Where no FEATURES/ stands, nothing is reported => hwut.features.init.

THE PAGE -- COLLAPSED: a feature deriving from a generic feature is ONE
line, its generic behind; below it only what it says itself, its
overrides and its own features:

    AGGREGATE <path> -- <title>   <n> implemented, <n> open; <n> ok, ...
        state      IMPLEMENTED ok | ... | OPEN untested
        doc        <the rest of its text>
        [IMPLEMENTED ok]   <id> -- <title>
            published   <its published id>
            [PASS] <path>/TEST/<test> [<choice>]
        (+) <id> -- <title>  +<G>      implemented 5/6    ok 4/5
            override [IMPLEMENTED ok]   <id> -- <title>
            own      [OPEN untested]    <id> -- <title>
    RETIRED         the retired ids

    A CLOSED AGGREGATE -- a '(+)' line -- shows two counts over the
    implementation ids below it, details and generic members included:
    'implemented a/b', a of b implemented; 'ok c/a', of the implemented
    c with every linked run passing. '--strict' prints its folded state
    in their place ('OPEN fail'). '--count <condition>' (a filter of
    'hwut.features.find --help', 'review==approved') adds 'count
    <condition> n/b' under every closed aggregate.

    DECLARED VALUES stand under a feature's state, one line per axis of
    ATTRIBUTES.conf whose value deviates from its default ('review
    approved'); ', text changed since' behind it where the feature's text
    file changed after its row of MATRIX.csv, by git's dates -- a NOTE
    says where git cannot tell. A declaration never overrides a computed
    state: both stand.

    A feature with children or details is an AGGREGATE line; it folds ITS
    OWN RUNS AND ITS CHILDREN'S: IMPLEMENTED where no child
    is OPEN, else OPEN; its verdict the worst below it -- fail, then
    untested, then ok. A leaf -- no children, no details, or a detail --
    is IMPLEMENTED where a run links it. RETIRED has no verdict. The
    counts are those of the features with no children. The whole tree
    below the top is read whichever directory the face is called in;
    every path is written from there.

<query>: THE SUBTREE OF EACH FEATURE IT FINDS, EXPANDED -- generic
members included ('hwut.features.find --help' says the query) -- the
features above it as headers, folded and counted over what is kept;
several queries are a union; no RETIRED, no OUTSIDE THE RELATION. Under
an overridden member, its 'promise' (the generic text) stands beside its
own. A plain id the tree does not hold is refused by name, with 'did you
mean'; a retired one likewise. A query that finds nothing: EMPTY.

+<G>: THE MATRIX OF A GENERIC FEATURE, members x deriving features: a
row per member of G (leaves and details), a column per feature deriving
from G ('#<n>', named below the table), the member's state in the cell:
'ok', 'fail', 'untested', or 'open'; '*' marks an override. The columns
fold into blocks as wide as the page ('COLUMNS', else the terminal),
the members repeated per block; '--columns <query>' keeps the deriving
features the query finds.

--test-to-feature: THE LINKS AS A TABLE, one per TEST directory whose
runs link a feature, in place of the tree -- a row per test run, a
column per feature linked there, the run's verdict where it links:

    <path>/TEST                    #1    #2
    test-pair.sh [plain]           PASS  .
    test-pair.sh [gap]             FAIL  FAIL
    test-pair.sh [odd]             .     .     <- NONSENSE?
      #1 a.line_pairing   IMPLEMENTED fail
      #2 a.missing_side   IMPLEMENTED fail

    A feature below the features a directory's runs link that NO run
    links is a column too, marked 'no test run': the gap as a shape.
    '--directory=<path>' prints the tables of the TEST directories at
    and below that path only.

--feature-to-test: PER FEATURE, THE RUNS THAT LINK IT, a line per leaf
and per feature with runs of its own; '(no run)' where none links it.

--code: WHERE A FEATURE'S RUNS WENT IN THE CODE, from the output of a
'hwut.cov.run' -- '--cov-dir=<dir>', else the nearest 'hwut.coverage/'
from the directory upward. Under each feature that has a linked run:

    code only    <source>: <lines>     executed by this feature's runs
                                       and by NO OTHER measured run
    code shared  <n> line(s) in <m> file(s)
                                       executed by its runs and others'
    code         <n> of <m> linked run(s) not measured

    A hint where to look, not a proof where the feature is implemented.

--html=<file>, --ods=<file>: THE FEATURE DOCUMENT, for somebody else to
open -- one self-contained HTML page, or an OpenDocument spreadsheet:
tabs Matrix, Tree, Features, Tests. The file is written, one line says
so, and the tree is not printed; both may be asked at once. With
'--code' or '--cov-dir=<dir>' the 'Features' tab carries the code; with
'--cov-html=<dir>' each source links to its coverage page.

--json=<file>: ONE OBJECT for scripts and CI -- hwut's version, the
root, the axes, every feature sorted by id (definition, title, state,
verdict, override, published id, attributes, runs), the links outside.
The same tree gives the same bytes.

OUTSIDE THE RELATION, named below the tree:

    a link that names no implementation id -- the nearest one named, and
        the new id where the migration's old->new table knows the old
    a link that names a definition ('+g.m'): links name implementations
    a link whose '$<name>' no 'hwut.conf' above names
    NONSENSE?  a test run that links to no feature, in a TEST directory
        whose other runs link one. No failure -- its verdict stands.
    what the tree and the links disagree on otherwise (a feature without
        description, a generic feature nobody derives from, a file of
        the past)

    A link to a RETIRED feature is none of these: it counts as no link.
    The test runs never depend on their links; this face does.

The verdicts are those of 'GOOD/book.csv': nothing is run.

EXIT STATUS
    0    TEST directories stand, the page was printed, every link names a
         feature
    1    the page was printed, and links stand outside the relation
    2    the command line cannot be read, no root bounds the tree, no
         readable FEATURES/ stands at its top, or a query cannot be meant
    3    no TEST directory stands below the top, or the queries find
         nothing
______________________________________________________________________________
"""
import os
import re
import sys
from   dataclasses import dataclass

from ..._exit import E_ExitCode
from ..face import Refused, Empty, answered, write_refusal
from   hwut.engine.orchestrator.exploration.tree_explorer \
                                 import RootConfMissing
from   hwut.engine.orchestrator.exploration.feature_tree \
                                 import OVERRIDE, INHERITED, WRITTEN, DETAIL
from   hwut.engine.orchestrator.exploration.feature_view \
                                 import (view_of, view_kept, ViewRefused,
                                         old_table_of, IMPLEMENTED, OPEN,
                                         OK, FAIL, UNTESTED)
from   ..cmdline import did_you_mean

FACE  = "hwut.features.report"
USAGE = ("usage: hwut.features.report [<query> | +<G>]... "
         "[--strict] [--count <condition>] [--columns <query>] "
         "[--test-to-feature] [--feature-to-test] [--code] "
         "[--cov-dir=<dir>] [--html=<file>] [--ods=<file>] "
         "[--json=<file>] [--cov-html=<dir>] [--directory=<path>] "
         "[--help]")

_INDENT = "    "
_WIDTH  = 78


@dataclass(frozen=True)
class Request:
    """WHAT WAS ASKED of 'hwut.features.report': the directory the tree is
    read from; 'id_tuple' the ids whose subtrees cut the page, expanded,
    empty: all, collapsed; 'generic_tuple' the generic features whose
    matrices are asked; 'test_to_feature_f' the links as tables per TEST
    directory, 'feature_to_test_f' the runs per feature, either in place
    of the tree; 'code_f' the code each feature's runs went through, read
    from 'cov_dir' or the nearest coverage output; 'html_path' and
    'ods_path' the files the feature document is written to; 'id_tuple'
    holds QUERIES (feature_query), each hit cutting the page; 'strict_f'
    the folded verdict on a closed aggregate in place of its counts;
    'count_condition' a condition every closed aggregate counts;
    'json_path' the file the JSON is written to; 'column_query' the
    deriving features a '+G' matrix shows."""
    directory:         str        = "."
    test_to_feature_f: bool       = False
    code_f:            bool       = False
    cov_dir:           str | None = None
    html_path:         str | None = None
    ods_path:          str | None = None
    cov_html:          str | None = None
    id_tuple:          tuple      = ()
    generic_tuple:     tuple      = ()
    feature_to_test_f: bool       = False
    strict_f:          bool       = False
    count_condition:   str | None = None
    json_path:         str | None = None
    column_query:      str | None = None


@dataclass(frozen=True)
class Result:
    """WHAT HAPPENED: the page's lines, how many leaves stand in each
    state -- (state, n): IMPLEMENTED, OPEN, OK, FAIL, UNTESTED -- and how
    many links stand outside the relation."""
    line_tuple:  tuple = ()
    count_tuple: tuple = ()
    outside_n:   int   = 0


def run_text(path, test, choice):
    """RETURN: str, a test run as the page addresses it:
    '<path>/<test>' or '<path>/<test> [<choice>]'."""
    where = test if path == "." else "%s/%s" % (path, test)
    return where if choice is None else "%s [%s]" % (where, choice)


def _headed(head, tail, depth):
    """RETURN: str, 'head' at 'depth' and 'tail' flush right at the
    page's width; one blank between them at least."""
    left = _INDENT * depth + head
    return "%s %s" % (left, tail.rjust(max(_WIDTH - len(left) - 1,
                                           len(tail))))


def _statement_line_list(depth, doc=None, key_tuple=(), document_tuple=()):
    """RETURN: list[str], the sentences that stand for an aggregate: its
    'doc' (each of its lines), the 'keys' it states itself, and 'see' for
    each document it names."""
    line_list = []
    for label, text in (("doc", doc),
                        ("keys", ", ".join(key_tuple))):
        if not text: continue
        for i, line in enumerate(text.split("\n")):
            line_list.append(("%s%-10s %s" % (_INDENT * depth,
                                              label if i == 0 else "",
                                              line)).rstrip())
    line_list += ["%ssee        %s" % (_INDENT * depth, document)
                  for document in document_tuple]
    return line_list


def span_text(range_tuple):
    """RETURN: str, half-open line ranges as a reader counts them:
    'first..last', a single line alone, ', ' between."""
    return ", ".join("%i..%i" % (begin, end - 1) if end - begin > 1
                     else "%i" % begin for begin, end in range_tuple)


def _code_line_list(code, depth):
    """RETURN: list[str], where one feature's runs went in the code
    ('feature_code.CFeatureCode', or None where nothing is to say):
    'code only' per source, 'code shared' as a count, and the linked
    runs the coverage output does not hold."""
    if code is None: return []
    lead      = _INDENT * depth
    line_list = ["%scode only    %s: %s" % (lead, source, span_text(spans))
                 for source, spans, _ in code.only_tuple]
    if code.shared_line_n:
        line_list.append("%scode shared  %i line(s) in %i file(s)"
                         % (lead, code.shared_line_n, code.shared_file_n))
    if code.measured_n and not code.only_tuple and not code.shared_line_n:
        line_list.append("%scode         none outside the TEST directories"
                         % lead)
    if code.unmeasured_n:
        line_list.append("%scode         %i of %i linked run(s) not measured"
                         % (lead, code.unmeasured_n,
                            code.unmeasured_n + code.measured_n))
    return line_list


def matrix_line_list(view, path):
    """RETURN: list[str], the links of one TEST directory as a table: a
    row per test run, a column per feature its runs link ('#<n>', n
    counting the features in the order the directory first links them),
    the run's verdict where it links and '.' where it does not;
    '<- NONSENSE?' behind a run that links to none; then the features by
    column, id and state -- 'outside the relation' or 'retired' where
    the feature has none. Empty where no run of the directory links one."""
    test_directory = view.relation.test_directory_db[path]
    if not test_directory.linking_f(): return []
    column_list = []
    for _, _, feature_id in test_directory.link_tuple:
        if feature_id not in column_list: column_list.append(feature_id)
    #  THE GAP AS A SHAPE (spec/46 stage 2, 4.5): a feature below the
    #  features linked here that no run links is a column, 'no test run'.
    tree, run_db, gap_list = view.features, view.relation.run_db(), []
    for feature_id in list(column_list):
        for each in tree.subtree_tuple(feature_id)[1:]:
            if each not in run_db and each not in column_list \
               and each not in gap_list and not tree.children_of(each):
                gap_list.append(each)
    linked_n = len(column_list)
    column_list += gap_list
    head_list = ["#%i" % (column + 1) for column in range(len(column_list))]
    cell_db   = {}               # (test, choice) -> {column: verdict}
    for test, choice, feature_id in test_directory.link_tuple:
        cell_db.setdefault((test, choice), {})[
            column_list.index(feature_id)] = \
            test_directory.verdict_db[(test, choice)]
    shown     = view.run_path(_CRunAt(path))
    name_list = [run_text(".", test, choice)
                 for test, choice in test_directory.run_tuple]
    width_0   = max([len(name) for name in name_list] + [len(shown)])
    width     = max([len(head) for head in head_list]
                    + [len(verdict) for row in cell_db.values()
                       for verdict in row.values()] + [1])

    def row(first, cell_list, tail=""):
        """RETURN: str, one table row, cells left-aligned in columns."""
        return ("%-*s  %s%s" % (width_0, first,
                                "  ".join("%-*s" % (width, cell)
                                          for cell in cell_list),
                                tail)).rstrip()

    line_list = [row(shown, head_list)]
    for name, key in zip(name_list, test_directory.run_tuple):
        linked = cell_db.get(key, {})
        line_list.append(row(name, [linked.get(column, ".")
                                    for column in range(len(column_list))],
                             "" if linked else "  <- NONSENSE?"))
    retired    = view.features.retired_set
    name_width = max(len(each) for each in column_list)
    head_width = max(len(head) for head in head_list)
    for i, (head, feature_id) in enumerate(zip(head_list, column_list)):
        node  = view.node_of(feature_id)
        state = "no test run" if i >= linked_n \
                else view_state_text(node.state) if node is not None \
                else "retired" if feature_id in retired else "outside the relation"
        line_list.append("  %-*s %-*s  %s" % (head_width, head, name_width,
                                              feature_id, state))
    return line_list


@dataclass(frozen=True)
class _CRunAt:
    """A place for 'CView.run_path': a TEST directory as the relation
    addresses it."""
    path: str


#  THE CODE OF THE FEATURES, where '--code' asked for it: read once by
#  'do' and looked up by each feature's lines.
relation_code_db = None


def _view_count_text(count_db):
    """RETURN: str, '<n> implemented, <n> open; <n> ok, <n> fail, <n>
    untested' -- the implementation axis, then the verdict axis."""
    return "%i implemented, %i open; %i ok, %i fail, %i untested" % (
        count_db[IMPLEMENTED], count_db[OPEN], count_db[OK], count_db[FAIL],
        count_db[UNTESTED])


def view_state_text(state):
    """RETURN: str, a claim's state on its two axes as the page writes it:
    '<IMPLEMENTED|OPEN> <ok|fail|untested>'; 'RETIRED' alone."""
    if state.verdict is None:
        return state.implementation
    return "%s %s" % (state.implementation, state.verdict)


def _title_text(node):
    """RETURN: str, ' -- <title>' of the node's text, '' where it has
    none."""
    title = node.entry.title() if node.entry is not None else ""
    return " -- %s" % title if title else ""


def _node_detail_line_list(view, node, depth, width=11):
    """RETURN: list[str], what stands under a feature at 'depth': its
    published id, the promise of an override (expanded pages), its own
    linked runs, the code its runs reached."""
    lead      = _INDENT * depth
    line_list = []
    if node.published:
        line_list.append("%s%-*s %s" % (lead, width, "published",
                                        node.published))
    line_list += _declared_line_list(view, node, lead, width)
    line_list += ["%s[%s] %s" % (lead, run.verdict,
                                 run_text(view.run_path(run), run.test,
                                          run.choice))
                  for run in node.run_tuple]
    line_list += _code_line_list((relation_code_db or {}).get(node.id),
                                 depth)
    return line_list


#  WHAT A PAGE IS ASKED BEYOND THE TREE: set by '_view_do', read by the
#  lines of each feature.
declared_changed_set = frozenset()
page_option = {"strict_f": False, "count": None}


def _declared_line_list(view, node, lead, width):
    """RETURN: list[str], one line per axis whose value for 'node'
    deviates from its default (spec/46 stage 2, 4.2): '<axis>  <value>',
    ', text changed since' behind where the text changed after its row."""
    from hwut.engine.orchestrator.exploration.feature_attribute \
        import value_of
    tree = view.features
    if not tree.axis_db or tree.matrix is None \
       or node.id not in tree.matrix.row_db:
        return []
    line_list = []
    for axis in tree.axis_db.values():
        value = value_of(tree, node.id, axis)
        if value == axis.default: continue
        line_list.append("%s%-*s %s%s" % (lead, width, axis.name, value,
                                          ", text changed since"
                                          if node.id in declared_changed_set
                                          else ""))
    return line_list


def instance_count(node):
    """RETURN: [0] int, the implementation ids below 'node', details and
    generic members included; [1] int, of them implemented; [2] int, of
    the implemented, those whose every linked run passes."""
    below, implemented, ok = 0, 0, 0
    stack = list(node.child_tuple)
    while stack:
        each = stack.pop()
        below += 1
        if each.state.implementation == IMPLEMENTED:
            implemented += 1
            if each.state.verdict == OK: ok += 1
        stack.extend(each.child_tuple)
    return below, implemented, ok


def _closed_tail(node):
    """RETURN: str, what a closed aggregate shows behind its line: the two
    counts 'implemented a/b    ok c/a' (spec/46 stage 2, 4.3); '--strict'
    the folded verdict, 'OPEN fail'."""
    if page_option["strict_f"]:
        return view_state_text(node.state)
    below, implemented, ok = instance_count(node)
    return "implemented %i/%i    ok %i/%i" % (implemented, below, ok,
                                              implemented)


def _counted_line_list(node, depth):
    """RETURN: list[str], '--count <condition>': 'count  <condition> n/b',
    how many of the b features below the closed aggregate answer it."""
    condition = page_option["count"]
    if condition is None: return []
    text, hit_set = condition
    below, n = 0, 0
    stack = list(node.child_tuple)
    while stack:
        each = stack.pop()
        below += 1
        n += each.id in hit_set
        stack.extend(each.child_tuple)
    return ["%s%-10s %s %i/%i" % (_INDENT * depth, "count", text, n, below)]


def _promise_line_list(node, depth, expand_f):
    """RETURN: list[str], 'promise <title>' under an override on an
    expanded page; empty else."""
    if not expand_f or node.entry is None or node.entry.kind != OVERRIDE:
        return []
    promise = node.entry.promise.strip().splitlines()
    return ["%s%-11s %s" % (_INDENT * depth, "promise",
                            promise[0] if promise else "")]


def _leaf_line_list(view, node, depth, mark="", expand_f=False):
    """RETURN: list[str], one feature with no children: 'mark' ('override
    ', 'own '), its state, id and title, then its details."""
    return ["%s%s%-18s %s%s" % (_INDENT * depth, mark,
                                "[%s]" % view_state_text(node.state),
                                node.id, _title_text(node))] \
           + _promise_line_list(node, depth + 1, expand_f) \
           + _node_detail_line_list(view, node, depth + 1)


def _deriving_f(node):
    """RETURN: True, 'node' is a directory that derives from a generic
    feature: collapsed, it is one line."""
    return node.entry is not None and bool(node.entry.generic_tuple)


def _node_line_list(view, node, depth, expand_f, mark=""):
    """RETURN: list[str], 'node' and everything below it shown: collapsed
    ('expand_f' False) a deriving feature as one line with what it says
    itself below; expanded every member."""
    if not node.child_tuple:
        return _leaf_line_list(view, node, depth, mark, expand_f)
    if _deriving_f(node) and not expand_f:
        return _collapsed_line_list(view, node, depth, mark)
    entry = node.entry
    line_list = [_headed("%sAGGREGATE %s%s" % (mark, node.tree_path,
                                               _title_text(node)),
                         _view_count_text(node.count_db), depth)]
    line_list.append("%s%-10s %s" % (_INDENT * (depth + 1), "state",
                                     view_state_text(node.state)))
    if entry is not None and entry.generic_tuple:
        line_list.append("%s%-10s %s" % (_INDENT * (depth + 1), "derives",
                                         ", ".join("+" + g for g in
                                                   entry.generic_tuple)))
    line_list += _statement_line_list(depth + 1,
                                      None if entry is None
                                      else entry.body())
    line_list += _promise_line_list(node, depth + 1, expand_f)
    line_list += _node_detail_line_list(view, node, depth + 1, 10)
    for each in node.child_tuple:
        line_list += _node_line_list(view, each, depth + 1, expand_f)
    return line_list


def _collapsed_line_list(view, node, depth, mark=""):
    """RETURN: list[str], a deriving feature collapsed : '(+)
    <id> -- <title>  +<G>' with its counts, then what it says itself --
    its overrides marked 'override', its own features marked 'own'; the
    inherited members are counted, not shown."""
    generic = ", ".join("+" + g for g in node.entry.generic_tuple)
    line_list = [_headed("%s(+) %s%s  %s" % (mark, node.id,
                                             _title_text(node), generic),
                         _closed_tail(node), depth)]
    line_list += ["%s%-10s %s" % (_INDENT * (depth + 1), "state",
                                  view_state_text(node.state))]
    line_list += _counted_line_list(node, depth + 1)
    line_list += _node_detail_line_list(view, node, depth + 1, 10)
    for each in node.child_tuple:
        kind = each.entry.kind if each.entry is not None else ""
        if kind == OVERRIDE:
            line_list += _node_line_list(view, each, depth + 1, False,
                                         "override ")
        elif kind == WRITTEN:
            line_list += _node_line_list(view, each, depth + 1, False,
                                         "own ")
        elif kind == INHERITED and _has_own(each):
            line_list += _node_line_list(view, each, depth + 1, False)
    return line_list


def _has_own(node):
    """RETURN: True, below the inherited 'node' an override or an own
    feature stands -- it is shown, collapsed."""
    for each in node.child_tuple:
        kind = each.entry.kind if each.entry is not None else ""
        if kind in (OVERRIDE, WRITTEN) or _has_own(each): return True
    return False


def _view_retired_line_list(view):
    """RETURN: list[str], the RETIRED block: every retired id; empty
    where none is."""
    if not view.retired_tuple: return []
    line_list = ["", _headed("RETIRED", "%i retired"
                             % len(view.retired_tuple), 0)]
    for each in view.retired_tuple:
        line_list.append("%s[RETIRED]  %s" % (_INDENT, each))
    return line_list


def _view_outside_line_list(view):
    """RETURN: list[str], what stands outside the relation: the links
    outside, the runs that link nothing beside runs that do, and what
    the detector finds otherwise."""
    from hwut.engine.orchestrator.exploration.feature_detector \
        import detect, OUTSIDE
    relation = view.relation
    outside, unlinked = [], []
    for path, test, choice, link, why in view.outside_tuple:
        outside.append("%s   '%s': %s" % (run_text(view.run_path(
            _CRunAt(path)), test, choice), link, why))
    for path in sorted(relation.test_directory_db):
        each = relation.test_directory_db[path]
        if each.linking_f():
            unlinked += [run_text(view.run_path(_CRunAt(path)), test,
                                  choice)
                         for test, choice in each.unlinked_tuple]
    finding = [each.text[len("NOTE  "):] if each.text.startswith("NOTE  ")
               else each.text[len("NOTE: "):]
               for each in detect(view) if each.kind != OUTSIDE]
    line_list = []
    for head, entry_list in (
            ("test run, links outside the relation", outside),
            ("NONSENSE? test run, links to no feature => hwut.help",
             unlinked),
            ("feature tree, notes", finding)):
        if not entry_list: continue
        line_list.append("%s%s" % (_INDENT, head))
        line_list += ["%s%s" % (_INDENT * 2, entry) for entry in entry_list]
    if line_list:
        line_list = ["", "OUTSIDE THE RELATION"] + line_list
    return line_list


_CELL_DB = {OK: "ok", FAIL: "fail", UNTESTED: "untested"}


def page_width():
    """RETURN: int, the columns a page may fill: 'COLUMNS' where it says
    a number, the terminal's width else, 80 where neither is known."""
    import shutil
    return max(shutil.get_terminal_size((80, 24)).columns, 20)


def generic_matrix_line_list(view, generic, column_set=None, width_n=None):
    """RETURN: list[str], the matrix of 'generic' (spec/46 7.3): a row per
    member -- its path below a deriving feature, leaves and details -- a
    column per feature deriving from it ('#<n>', named below), the
    member's state in the cell ('*' an override); a line saying so where
    nothing derives from it. IT FITS THE PAGE (spec/46 stage 2, 4.4): the
    columns fold into blocks of as many as 'width_n' (the page's width)
    holds, the member names repeated per block; 'column_set' keeps the
    deriving features named, or standing below one named (None: all)."""
    tree = view.features
    column_list = [each for each in tree.deriving_tuple(generic)
                   if view.node_of(each) is not None
                   and (column_set is None or each in column_set
                        or column_set & set(tree.ancestor_tuple(each)))]
    if not column_list:
        return ["+%s: no feature derives from it%s"
                % (generic, " among the columns asked"
                   if column_set is not None
                   and tree.deriving_tuple(generic) else "")]
    def member_f(feature_id):
        entry = tree.entry_db[feature_id]
        if entry.kind == DETAIL:
            entry = tree.entry_db[entry.parent]
        return entry.kind in (INHERITED, OVERRIDE)

    row_list = []
    for column in column_list:
        for each in tree.subtree_tuple(column)[1:]:
            if tree.children_of(each) or not member_f(each): continue
            member = each[len(column) + 1:]
            if member not in row_list: row_list.append(member)
    head_list = ["#%i" % (n + 1) for n in range(len(column_list))]

    def cell(column, member):
        node = view.node_of(column + "." + member) \
               or view.node_of(column + ":" + member)
        if node is None: return "-"
        text = "open" if node.state.implementation == OPEN \
               else _CELL_DB.get(node.state.verdict, node.state.verdict)
        return text + ("*" if node.entry is not None
                       and node.entry.kind == OVERRIDE else "")

    cell_db = {(c, m): cell(c, m) for c in column_list for m in row_list}
    width_0 = max([len(m) for m in row_list] + [len(generic) + 1])
    width   = max([len(h) for h in head_list]
                  + [len(v) for v in cell_db.values()])
    width_n   = width_n or page_width()
    per_block = max(1, (width_n - width_0 - 2 + 2) // (width + 2))
    line_list = []
    for begin in range(0, len(column_list), per_block):
        block = range(begin, min(begin + per_block, len(column_list)))
        if line_list: line_list.append("")
        line_list.append(("%-*s  %s" % (width_0, "+" + generic,
                                        "  ".join("%-*s" % (width,
                                                            head_list[i])
                                                  for i in block))).rstrip())
        for member in row_list:
            line_list.append(("%-*s  %s" % (width_0, member, "  ".join(
                "%-*s" % (width, cell_db[(column_list[i], member)])
                for i in block))).rstrip())
    head_width = max(len(h) for h in head_list)
    for head, column in zip(head_list, column_list):
        node = view.node_of(column)
        line_list.append("  %-*s %s   %s" % (head_width, head, column,
                                             view_state_text(node.state)))
    return line_list


def feature_to_test_line_list(view):
    """RETURN: list[str], per leaf and per feature with runs of its own,
    its id and state, then the runs that link it; '(no run)' where none
    does."""
    line_list = []
    for node in view.node_list():
        if node.child_tuple and not node.run_tuple: continue
        line_list.append("%s   [%s]" % (node.id, view_state_text(node.state)))
        if not node.run_tuple:
            line_list.append("%s(no run)" % _INDENT)
        line_list += ["%s[%s] %s" % (_INDENT, run.verdict,
                                     run_text(view.run_path(run), run.test,
                                              run.choice))
                      for run in node.run_tuple]
    return line_list


def _view_do(view, request, root, expand_f):
    """RETURN: Result, the page of 'view' (see 'do')."""
    global relation_code_db
    count_db    = view.count_db()
    count_tuple = tuple((state, count_db[state])
                        for state in (IMPLEMENTED, OPEN, OK, FAIL,
                                      UNTESTED))
    outside_n   = len(view.outside_tuple)
    global declared_changed_set
    from hwut.engine.orchestrator.exploration.feature_history \
        import text_changed_of
    declared_changed_set, history_note = text_changed_of(view.features)
    if request.json_path:
        return Result(tuple(_json_written(view, request, root)),
                      count_tuple, outside_n)
    if request.html_path or request.ods_path:
        return Result(tuple(_document_written(view.relation, request, root,
                                              view)), count_tuple, outside_n)
    note_list   = [history_note] if history_note else []
    page_option["strict_f"] = request.strict_f
    page_option["count"]    = None if request.count_condition is None \
        else (request.count_condition,
              frozenset(_hits(view, "**[%s]" % request.count_condition)))
    relation_code_db = None
    if request.code_f or request.cov_dir:
        relation_code_db, note = _code_db(view, root, request.cov_dir)
        if note: note_list.append(note)
    if request.generic_tuple:
        line_list = []
        column_set = None if request.column_query is None \
                     else frozenset(_hits(view, request.column_query))
        for generic in request.generic_tuple:
            if line_list: line_list.append("")
            line_list += generic_matrix_line_list(view, generic, column_set)
    elif request.test_to_feature_f:
        line_list = []
        #  '--directory=<path>': THAT DIRECTORY'S TABLES ONLY (4.5).
        for path in sorted(
                each for each in view.relation.test_directory_db
                if not os.path.relpath(os.path.join(view.top, each),
                                       view.asked).startswith("..")):
            found = matrix_line_list(view, path)
            if found: line_list += found + [""]
        if line_list: line_list.pop()
        else:         line_list = ["no test run links a feature"]
    elif request.feature_to_test_f:
        line_list = feature_to_test_line_list(view)
    else:
        line_list = []
        for each in view.root_tuple:
            line_list += _node_line_list(view, each, 0, expand_f)
        line_list += _view_retired_line_list(view)
    #  A CUT SHOWS THE FEATURES ASKED FOR: what stands outside the
    #  relation is the whole tree's matter, not theirs.
    cut_f = bool(request.id_tuple or request.generic_tuple)
    line_list = note_list + line_list \
                + ([] if cut_f else _view_outside_line_list(view))
    relation_code_db = None
    page_option.update(strict_f=False, count=None)
    return Result(tuple(line_list), count_tuple, 0 if cut_f else outside_n)


def _hits(view, text):
    """
    RETURN: tuple of str, the ids the query 'text' finds in the view's
            tree, states from the view
    RAISES: Refused, the query cannot be meant or does not fit the tree.
    """
    from hwut.engine.orchestrator.exploration.feature_query \
        import parse_query, hit_tuple, QueryError
    state_db = {each.id: each.state for each in view.node_list()}
    try:
        return hit_tuple(parse_query(text), view.features, state_db.get)
    except QueryError as error:
        raise Refused("REFUSED: %s" % error) from error


def json_text(view, root):
    """RETURN: str, the JSON of the view (spec/46 stage 2, 4.8): one
    object -- hwut's version, the root, the axes, every feature sorted by
    id with its state, verdict, attributes and runs, the retired, the
    links outside. The same tree gives the same bytes."""
    import json
    from hwut.engine.orchestrator.exploration.feature_attribute \
        import value_of
    from ..system_report import version_text
    tree = view.features
    feature_list = []
    for node in sorted(view.node_list(), key=lambda n: n.id):
        entry = node.entry
        feature_list.append({
            "id":         node.id,
            "definition": entry.definition
                          if entry is not None
                          and entry.definition.startswith("+") else None,
            "title":      entry.title() if entry is not None else "",
            "state":      node.state.implementation.lower(),
            "verdict":    node.state.verdict,
            "override":   entry is not None and entry.kind == OVERRIDE,
            "published":  node.published or None,
            "attributes": {axis.name: value_of(tree, node.id, axis)
                           for axis in tree.axis_db.values()},
            "runs":       [{"directory": view.run_path(run),
                            "test":      run.test,
                            "choice":    run.choice,
                            "verdict":   run.verdict}
                           for run in node.run_tuple]})
    feature_list += [{"id": each, "definition": None, "title": "",
                      "state": "retired", "verdict": None,
                      "override": False, "published": None,
                      "attributes": {}, "runs": []}
                     for each in view.retired_tuple]
    feature_list.sort(key=lambda each: each["id"])
    document = {
        "hwut":     version_text(),
        "root":     os.path.relpath(view.top, root).replace(os.sep, "/"),
        "axes":     {axis.name: {"kind": axis.kind, "default": axis.default}
                     for axis in tree.axis_db.values()},
        "features": feature_list,
        "outside":  [{"run": run_text(view.run_path(_CRunAt(path)), test,
                                      choice),
                      "link": link, "reason": why}
                     for path, test, choice, link, why
                     in view.outside_tuple]}
    return json.dumps(document, indent=2, sort_keys=False,
                      ensure_ascii=False) + "\n"


def _json_written(view, request, root):
    """RETURN: list[str], "'<file>' written -- <n> feature(s)". RAISES
    Refused where the file cannot be written."""
    text = json_text(view, root)
    try:
        with open(request.json_path, "w", encoding="utf-8") as handle:
            handle.write(text)
    except OSError as error:
        raise Refused("REFUSED: '%s' cannot be written (%s)"
                      % (request.json_path, error.strerror)) from error
    return ["'%s' written -- %i feature(s)"
            % (request.json_path,
               len(view.node_list()) + len(view.retired_tuple))]


def do(request):
    """
    RETURN: Result, the page of the tree 'request.directory' stands in,
            the counts of its features by state, the number of links
            outside the relation.

    RAISES: Refused, where the directory does not stand, no root conf is
            above it, no readable FEATURES/ stands at its top, or an id or
            a generic feature of the request names nothing; Empty, where
            no TEST directory stands below the top.

    IT NEVER PRINTS (E-101).
    """
    directory = request.directory or "."
    if not os.path.isdir(directory):
        raise Refused("REFUSED: the directory '%s' does not exist"
                      % directory)
    root = os.path.abspath(directory)
    try:
        view = view_of(root, os.getcwd())
    except (RootConfMissing, ViewRefused) as error:
        raise Refused("REFUSED: %s" % error) from error
    if not view.relation.test_directory_db:
        raise Empty("EMPTY: no TEST directory below '%s'" % directory)
    tree = view.features
    for generic in request.generic_tuple:
        if generic not in tree.generic_db:
            raise Refused("REFUSED: '+%s' is no generic feature%s"
                          % (generic, did_you_mean(generic,
                                                   sorted(tree.generic_db))))
    if request.id_tuple:
        old_db, hit_set = old_table_of(tree), set()
        for text in request.id_tuple:
            if tree.retired_f(text):
                raise Refused("REFUSED: '%s' is a RETIRED feature: it "
                              "stands in RETIRED_FEATURES/" % text)
            if text in old_db and text not in tree.entry_db:
                raise Refused("REFUSED: '%s' is no implementation id -- "
                              "renamed '%s'" % (text, old_db[text]))
            hit_set |= set(_hits(view, text))
        if not hit_set:
            raise Empty("EMPTY: %s finds no feature"
                        % " ".join("'%s'" % each
                                   for each in request.id_tuple))
        view = view_kept(view, hit_set)
    return _view_do(view, request, root, bool(request.id_tuple))


def _document_written(relation, request, root, view):
    """
    RETURN: list[str], one line per file of the feature document
            written: "'<file>' written -- <n> feature(s), <m> test(s)";
            before them the NOTE that says why no code is in it, where
            code was asked and no coverage output could be read

    RAISES: Refused, where a file cannot be written, or '--cov-html'
            names no directory.
    """
    from ._document import document_of_view, html_text, ods_bytes
    line_list, code_db = [], None
    if request.code_f or request.cov_dir or request.cov_html:
        code_db, note = _code_db(view, root, request.cov_dir)
        if note: line_list.append(note)
    if request.cov_html and not os.path.isdir(request.cov_html):
        raise Refused("REFUSED: '%s' is no directory -- '--cov-html' names "
                      "where 'hwut.cov.conv.to_html' wrote its pages"
                      % request.cov_html)
    for path, content in ((request.html_path, html_text),
                          (request.ods_path,  ods_bytes)):
        if not path: continue
        #  THE WAY TO THE PAGES IS FROM WHERE THE DOCUMENT STANDS.
        page_base = None if not request.cov_html else os.path.relpath(
            os.path.abspath(request.cov_html),
            os.path.dirname(os.path.abspath(path))).replace(os.sep, "/") + "/"
        root_base = os.path.relpath(
            root, os.path.dirname(os.path.abspath(path))).replace(os.sep, "/")
        document = document_of_view(view, code_db, page_base,
                                    "" if root_base == "." else root_base + "/")
        found    = content(document)
        try:
            with open(path, "wb") as handle:
                handle.write(found if isinstance(found, bytes)
                             else found.encode("utf-8"))
        except OSError as error:
            raise Refused("REFUSED: '%s' cannot be written (%s)"
                          % (path, error.strerror)) from error
        line_list.append("'%s' written -- %i feature(s), %i test(s)"
                         % (path, len(document.feature_tuple),
                            len(document.test_tuple)))
    return line_list


def _code_db(view, root, cov_dir):
    """
    RETURN: [0] dict, the code of the features
                ('feature_code.code_db_of', feature id -> CFeatureCode);
                None where no coverage output is found or it cannot be
                read
            [1] str, the NOTE that says why none is shown; None where
                one is
    """
    from ....engine.coverage.api import OutputRefused
    from ....engine.orchestrator.exploration.feature_code import code_db_of
    from ..report.details import coverage_directory_of
    output_directory = coverage_directory_of(root, cov_dir)
    if output_directory is None or not os.path.isdir(output_directory):
        return None, ("NOTE: no coverage output found -- 'hwut.cov.run' "
                      "writes one, '--cov-dir=<dir>' names one; no code "
                      "shown")
    try:
        relation = view.relation
        top_rel  = os.path.relpath(view.top, root)
        run_db   = {node.id: tuple(
                        type(run)(run.test, run.choice, run.verdict,
                                  os.path.normpath(os.path.join(
                                      top_rel, run.path)).replace(os.sep,
                                                                  "/"))
                        for run in node.run_tuple)
                    for node in view.node_list() if node.run_tuple}
        found = code_db_of(_relation_from(relation, top_rel), root,
                           output_directory, run_db)
    except OutputRefused as refusal:
        return None, "NOTE: %s; no code shown" % refusal
    if found is None:
        return None, ("NOTE: '%s' names no root it measured; no code shown"
                      % os.path.relpath(output_directory))
    return found, None


def _relation_from(relation, top_rel):
    """RETURN: CRelation, 'relation' (asked at the top) with its TEST
    directories addressed from the directory asked ('top_rel' the way
    from there to the top)."""
    from dataclasses import replace
    return replace(relation, test_directory_db={
        os.path.normpath(os.path.join(top_rel, path)).replace(os.sep, "/"):
        each for path, each in relation.test_directory_db.items()})


def printed(result, write):
    """RETURN: E_ExitCode, OK; FAULT where links stand outside the
    relation (spec/46 4.3). The page's lines, as 'do' answered them."""
    for line in result.line_tuple: write(line)
    return E_ExitCode.FAULT if result.outside_n else E_ExitCode.OK


def main(argv=None, write=None):
    """
    RETURN: E_ExitCode -- OK where TEST directories stand (the page
            printed) and every link names a feature, FAULT where links
            stand outside the relation, EMPTY where no TEST directory
            stands, REFUSED where the command line cannot be read or no
            root bounds the tree.
    """
    if write is None: write = print
    if argv  is None: argv  = sys.argv[1:]
    directory = "."
    test_to_feature_f, feature_to_test_f = False, False
    code_f, cov_dir           = False, None
    html_path, ods_path       = None, None
    cov_html                  = None
    id_list, generic_list     = [], []
    strict_f, count_condition = False, None
    json_path, column_query   = None, None
    argv = list(argv)
    #  '--count <condition>', '--columns <query>': the word behind.
    for option in ("--count", "--columns"):
        while option in argv:
            i = argv.index(option)
            if i + 1 >= len(argv):
                write("REFUSED: '%s' takes a %s behind it" % (
                    option, "condition" if option == "--count" else "query"))
                write(USAGE)
                return E_ExitCode.REFUSED
            argv[i:i + 2] = ["%s=%s" % (option, argv[i + 1])]
    for word in argv:
        if word == "--help":
            from ..._core import man_page
            write(man_page(FACE,
                           __doc__.split("PURPOSE:", 1)[1]
                           .rsplit("_" * 10, 1)[0].rstrip(),
                           usage=USAGE))
            return E_ExitCode.OK
        elif word.startswith("--directory="):
            directory = word[len("--directory="):]
        elif word == "--test-to-feature":
            test_to_feature_f = True
        elif word == "--feature-to-test":
            feature_to_test_f = True
        elif word == "--matrix":
            write_refusal(write, "REFUSED: '--matrix' is "
                          "'--test-to-feature' now", USAGE)
            return E_ExitCode.REFUSED
        elif word == "--code":
            code_f = True
        elif word == "--strict":
            strict_f = True
        elif word.startswith("--count="):
            count_condition = word[len("--count="):]
        elif word.startswith("--columns="):
            column_query = word[len("--columns="):]
        elif word.startswith("--json=") and word[len("--json="):]:
            json_path = word[len("--json="):]
        elif word.startswith("--cov-dir="):
            cov_dir = word[len("--cov-dir="):]
        elif word.startswith("--html=") and word[len("--html="):]:
            html_path = word[len("--html="):]
        elif word.startswith("--ods=") and word[len("--ods="):]:
            ods_path = word[len("--ods="):]
        elif word.startswith("--cov-html=") and word[len("--cov-html="):]:
            cov_html = word[len("--cov-html="):]
        elif re.fullmatch(r"\+[A-Za-z0-9_]+", word):
            if word[1:] not in generic_list: generic_list.append(word[1:])
        elif not word.startswith("-"):
            if word not in id_list: id_list.append(word)
        else:
            write("REFUSED: '%s' does not take '%s'" % (FACE, word))
            write(USAGE)
            return E_ExitCode.REFUSED
    if cov_html and not (html_path or ods_path):
        write("REFUSED: '--cov-html' links the feature document to the "
              "coverage pages; name the document with '--html=<file>' or "
              "'--ods=<file>'")
        write(USAGE)
        return E_ExitCode.REFUSED
    view_n = sum(bool(each) for each in (test_to_feature_f,
                                         feature_to_test_f, generic_list))
    if view_n > 1 or (id_list and (test_to_feature_f or generic_list)):
        write("REFUSED: one view at a time -- a query, '+<G>', "
              "'--test-to-feature' or '--feature-to-test' (which a query "
              "may cut)")
        write(USAGE)
        return E_ExitCode.REFUSED
    if column_query is not None and not generic_list:
        write("REFUSED: '--columns' names the columns of a '+<G>' matrix")
        write(USAGE)
        return E_ExitCode.REFUSED
    return answered(do, Request(directory, test_to_feature_f, code_f,
                                cov_dir, html_path, ods_path, cov_html,
                                tuple(id_list), tuple(generic_list),
                                feature_to_test_f, strict_f,
                                count_condition, json_path, column_query),
                    write, printed, USAGE)


if __name__ == "__main__":
    #  A TERMINAL SIGNAL IS AN ENDING, NOT A CRASH (E-55).
    from ..._exit import guarded
    sys.exit(guarded(FACE, main, sys.argv[1:]))
