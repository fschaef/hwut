"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: Print a resolved configuration IN THE SPECIFICATION LANGUAGE. What
         is printed can be read back: the shape an author writes is the
         shape he is shown.

    test-a.py {
        title = "Tolerances"
        choices {
            two {
                caps {
                    timeout_sec = 30.0            # app
                    network     = true            # default
                }
                tolerance {
                    numeric_ratio = 0.05          # test-a.py:5
                    comment = ["//", ""]          # hwut.conf:3
                }
            }
        }
    }

The PROVENANCE stands in a HOCON comment, and only where the value is not
this choice's own word (see provenance.py).

    no_default_f    drops every line that carries 'default': what
                    remains is what somebody stated.
    provenance_f    every stated value names its place -- the file and
                    the line it stands on -- rather than the short word.
    gnu_f           the place in the GNU error format, at the LINE'S
                    BEGINNING where an editor's error parser looks for
                    it:

                        test-a.py:5:23:     tolerance { numeric_ratio = 0.05 }
                        hwut.conf:3:21:     tolerance { whitespace = false }
                                            title = "T"

                    EVERY line carries a place. A line with none of
                    its own -- a brace, a title, a defaulted value --
                    INHERITS the place of what encloses it, so a walk
                    through the quickfix list never lands nowhere.

                    The places are one column, padded to the longest of
                    them.
______________________________________________________________________________
"""
from ....auxiliary.hwucon_facade import CText, CValues, call_text, key_text
from .relation      import RELATION, default_of, doc_of
from .configuration_tree import E_Origin, NO_LIMIT
from .configuration_tree import KEY_TO_FIELD, ROOT_ONLY_KEY_SET
from ....auxiliary.shown_path import shown_path

_INDENT      = "    "
_VALUE_COLUMN = 46


#  What the 'choices {' line says about where the list came from --
#  the provenance vocabulary of 'provenance.py', applied to the whole.
_CHOICES_ORIGIN_WORD = {E_Origin.HEADER:    "app",
                        E_Origin.CONF:      "hwut.conf"}


def app_text(app, no_default_f=False, provenance_f=False, gnu_f=False,
             verbose_f=False, doc_f=False):
    """
    RETURN: str, the whole test application in the specification
            language: its title and every choice, with every parameter
            the framework will use.

    'no_default_f' drops the values nobody stated -- the noise an author
    already knows -- leaving what somebody chose. 'provenance_f' names
    the place of every stated value; 'gnu_f' names it in the GNU error
    format. 'verbose_f' keeps the NULL parameters: a null says "nothing
    is set here", which a reader assumes for every line he does not
    see, so absent the flag the nulls are not written -- and a scope
    ('build', 'caps') whose every member is null is not written either.
    'doc_f' writes above every parameter its EXPLANATION and its default,
    as a comment -- the 'doc' metadata of the member it relates to
    ('engine/configuration/', 2026-12-01).
    """
    #  THE APPLICATION'S OWN PLACE: what every line of it inherits that
    #  has none nearer to hand.
    app_place = _gnu_place(app.source_file, app.position) if gnu_f else None

    pair_list = [(app_place, "%s {" % key_text(app.source_file)),
                 _line("title", app.title, None, 1, provenance_f, gnu_f)]
    if getattr(app, "doc", None) is not None:
        pair_list.append(_line("doc", app.doc, None, 1, provenance_f, gnu_f))
    if app.language is not None:
        place, text = _line("language", app.language, None, 1,
                            provenance_f, gnu_f)
        #  NEVER SILENT (R-73): a language the extension selected is
        #  said to be, whatever the flags -- the author did not write it.
        if getattr(app, "language_derived_f", False):
            text = "%s# derived: extension -> 'language-setup'" \
                   % text.ljust(_VALUE_COLUMN)
        pair_list.append((place, text))

    #  THE ROOT'S OWN WORDS (ROOT_ONLY_KEY_SET) stand where an author
    #  may write them -- once, beside the title -- not under every choice,
    #  where the validator refuses them (X-PRINTED). The resolution gave
    #  every choice the root's value; the first choice's is shown.
    first = sorted(app.choice_db, key=lambda c: (c is None, c or ""))[0]
    pair_list.extend(_parameter_line_list(
        app.choice_db[first], (app.origin_db or {}).get(first, {}), 1,
        no_default_f, provenance_f, gnu_f, app_place, verbose_f,
        key_set=ROOT_ONLY_KEY_SET, doc_f=doc_f, source_file=app.source_file))

    #  THE CHOICE LIST HAS A PROVENANCE OF ITS OWN -- the specification's
    #  source, which is the application's 'origin' -- and it reads in
    #  the leaves' own words: 'app' (the header) or 'hwut.conf'. A block whose members all say where they came
    #  from while the block itself says nothing left the one question a
    #  reader of choices asks first unanswered.
    choices_text = "%schoices {" % _INDENT
    choices_word = _CHOICES_ORIGIN_WORD.get(app.origin)
    if choices_word is not None and not gnu_f:
        choices_text = "%s# %s" % (choices_text.ljust(_VALUE_COLUMN),
                                   choices_word)
    pair_list.append((app_place, choices_text))
    for choice in sorted(app.choice_db, key=lambda c: (c is None, c or "")):
        pair_list.append((app_place, "%s%s {" % (_INDENT * 2,
                                                 "-" if choice is None
                                                 else choice)))
        pair_list.extend(_parameter_line_list(
            app.choice_db[choice],
            (app.origin_db or {}).get(choice, {}), 3, no_default_f,
            provenance_f, gnu_f, app_place, verbose_f,
            key_set=_CHOICE_KEY_SET, doc_f=doc_f, source_file=app.source_file))
        pair_list.append((app_place, "%s}" % (_INDENT * 2)))
    pair_list.append((app_place, "%s}" % _INDENT))
    pair_list.append((app_place, "}"))
    return _joined(_inherited(pair_list, app_place))


def case_text(case, origin_db=None, no_default_f=False,
              provenance_f=False, gnu_f=False, verbose_f=False,
              toolbox=None):
    """
    RETURN: str, one test case in the specification language -- the same
            shape as 'app_text', for a single choice. 'toolbox' is the one
            that serves the case: its caps are written, and no others (ruled
            2026-12-24, D-114 (a)); None: it is not known.
    """
    head = "%s {" % key_text("%s %s" % (case.source_file,
                                     "-" if case.choice is None
                                     else case.choice))
    if case.misdep_f: head += "   # [MISDEP]"
    case_place = _gnu_place(case.source_file, case.position) if gnu_f \
                 else None
    return _joined(_inherited([(case_place, head)]
                   + _parameter_line_list(case.parameters,
                                          origin_db or {}, 1,
                                          no_default_f, provenance_f,
                                          gnu_f, case_place, verbose_f,
                                          source_file=case.source_file,
                                          toolbox=toolbox)
                   + [(case_place, "}")], case_place))


#  What a choice may state: every parameter but the root's own words.
_CHOICE_KEY_SET = tuple(key for key in KEY_TO_FIELD
                        if key not in ROOT_ONLY_KEY_SET)


def _parameter_line_list(parameters, origin_db, depth, no_default_f,
                         provenance_f=False, gnu_f=False,
                         enclosing_place=None, verbose_f=False,
                         key_set=None, doc_f=False, source_file=None,
                         toolbox=None):
    """
    YIELD is a list here: [0] str | None  the line's PLACE, in the GNU
                                          error format, where it has one
                          [1] str         the line itself

    One pair per parameter the framework will use, scopes written as
    scopes.

    A scope whose every leaf would be dropped is dropped whole: an empty
    brace pair says nothing. A NULL leaf is dropped unless 'verbose_f':
    "nothing set here" is what every unwritten line already says.
    'key_set' restricts the parameters to those named; all where None.
    'doc_f': the explanation and the default above each parameter
    ('_doc_pair_list'). 'source_file': the test's, whose stem '%' is.
    'toolbox' as in 'case_text'.
    """
    result = []
    caps_toolbox = toolbox or CAPS_PRINT_PLATFORM
    for key in KEY_TO_FIELD:
        if key_set is not None and key not in key_set: continue
        field     = KEY_TO_FIELD[key]
        value     = getattr(parameters, field)
        leaf_list = [name for name in RELATION
                     if name.startswith("%s." % key)]

        if not leaf_list:
            origin    = origin_db.get(key)
            effective = _effective(key, value)
            if no_default_f and _default_f(origin): continue
            if effective is None and not verbose_f: continue
            if doc_f: result.extend(_doc_pair_list(key, depth))
            result.append(_line(key, _as_written(key, effective), origin,
                                depth, provenance_f, gnu_f,
                                _made_text(key, effective, source_file)))
            continue

        #  THE CAPS ARE WRITTEN FOR A PLATFORM (plan/50 PF-5c): outside
        #  'HWUT_ROOT/setup.conf' a cap stands under 'toolbox { <name> }'
        #  alone, so what is printed reads back (X-PRINTED). What a case
        #  on 'local' runs under -- the general part with local's block
        #  over it -- stands under 'local'; another platform's block as
        #  written.
        caps_f      = key == "caps"
        platform_db = (getattr(value, "platform_db", None) or {}) \
                      if caps_f else {}
        local_block = platform_db.get(caps_toolbox)
        shown_value = value.for_platform(caps_toolbox) \
                      if caps_f and value is not None else value
        leaf_depth  = depth + 3 if caps_f else depth + 1
        inner_list = []
        for name in leaf_list:
            member = name.split(".", 1)[1]
            leaf   = getattr(shown_value, member) \
                     if shown_value is not None else None
            origin = origin_db.get(name)
            #  A VALUE THE PLATFORM'S BLOCK STATES has the block's place.
            if local_block is not None \
               and getattr(local_block, member, None) is not None:
                origin = origin_db.get("caps.toolbox.%s.%s"
                                       % (caps_toolbox, member)) \
                         or _block_origin(value, caps_toolbox)
            shown  = leaf if leaf is not None else default_of(name)
            if no_default_f and _default_f(origin): continue
            if shown is None and not verbose_f: continue
            if doc_f: inner_list.extend(_doc_pair_list(name, leaf_depth))
            inner_list.append(_line(member, _as_written(name, shown),
                                    origin, leaf_depth, provenance_f, gnu_f,
                                    _made_text(name, shown, source_file)))
        if caps_f:
            block_list = []
            if inner_list:
                block_list.append((None, "%s%s {" % (_INDENT * (depth + 2),
                                                     caps_toolbox)))
                block_list.extend(inner_list)
                block_list.append((None, "%s}" % (_INDENT * (depth + 2))))
            for name in sorted(platform_db):
                if name == caps_toolbox or toolbox is not None: continue
                block = platform_db[name]
                block_list.append((None, "%s%s {" % (_INDENT * (depth + 2),
                                                     name)))
                for leaf in RELATION:
                    if not leaf.startswith("caps."): continue
                    member = leaf.split(".", 1)[1]
                    stated = getattr(block, member, None)
                    if stated is None: continue
                    block_list.append(_line(member, stated, None, depth + 3,
                                            provenance_f, gnu_f))
                block_list.append((None, "%s}" % (_INDENT * (depth + 2))))
            inner_list = []
            if block_list:
                inner_list = [(None, "%stoolbox {" % (_INDENT * (depth + 1)))] \
                             + block_list \
                             + [(None, "%s}" % (_INDENT * (depth + 1)))]
        if not inner_list: continue
        #  A SCOPE'S BRACES take the place of the first thing STATED
        #  inside them; where nothing is, the enclosing place.
        scope_place = next((place for place, _ in inner_list if place),
                           enclosing_place)
        result.append((scope_place, "%s%s {" % (_INDENT * depth, key)))
        result.extend(inner_list)
        result.append((scope_place, "%s}" % (_INDENT * depth)))
    return result


_DOC_WIDTH = 78

def _block_origin(caps, name):
    """RETURN: Provenance, the place of the platform 'name''s block in
    'caps' -- 'file:line' -- or the word 'app' where none is kept."""
    from .provenance import Provenance
    place = (caps.platform_position_db or {}).get(name)
    if place is None: return Provenance(text="app", file=None, line=None)
    file, position = place
    return Provenance(text="%s:%s" % (file, position.line), file=file,
                      line=position.line, column=position.column)


#  THE PLATFORM THE PRINTED CAPS STAND UNDER (plan/50 PF-5c): what a case
#  runs under where nothing names its platform.
CAPS_PRINT_PLATFORM = "local"


def _doc_pair_list(name, depth):
    """
    RETURN: list of (None, str), the comment lines above parameter 'name':
            its explanation -- the 'doc' metadata of the member RELATION
            relates it to -- wrapped to 78 columns, its default last
            ('default: <value>'); [] where 'name' relates to no member.

    A comment reads back as nothing (R-50): the printed text still pastes
    into a configuration section.
    """
    import textwrap
    doc = doc_of(name)
    if doc is None: return []
    indent = "%s# " % (_INDENT * depth)
    text   = "%s -- default: %s" % (doc, value_text(default_of(name)))
    return [(None, indent + line)
            for line in textwrap.wrap(text, max(_DOC_WIDTH - len(indent), 30),
                                      break_long_words=False,
                                      break_on_hyphens=False)]


def _gnu_place(file, position):
    """
    RETURN: str, 'file:line:column:' -- one place in the GNU error
            format.
            None, there is no position to name.
    """
    if position is None: return None
    return "%s:%d:%d:" % (shown_path(file), position.line, position.column)


def _inherited(pair_list, enclosing_place):
    """
    RETURN: list, the pairs with every empty place filled from the
            ENCLOSING one.

    A line with no place of its own -- a defaulted value, a brace --
    would otherwise be an entry in an editor's error list that jumps
    nowhere. It takes the place of what ENCLOSES it, not of the line
    above it: a default stands in no relation to whatever value happens
    to precede it.
    """
    return [(place or enclosing_place, text) for place, text in pair_list]


def _joined(pair_list):
    """
    RETURN: str, the lines. Where any line carries a PLACE, the places
            stand in a column of their own at the beginning, padded to
            the longest of them; a line without one keeps the column
            empty.
    """
    width = max((len(place) for place, _ in pair_list if place),
                default=0)
    if not width:
        return "\n".join(text for _, text in pair_list)
    return "\n".join("%s%s" % ((place or "").ljust(width + 1), text)
                      for place, text in pair_list)


def _effective(key, value):
    """RETURN: the value that will be used: the stated one, or the value
    the owning component declares."""
    return default_of(key) if value is None else value


def _default_f(origin):
    """RETURN: bool, nobody stated this value; the owner declared it."""
    return origin is None or str(origin) == "default"


#  WHAT THE TREE HOLDS of a call is the line inside its '$( )': printed as
#  a specification writes it, so it reads back (X-PRINTED).
_CALL_KEY_SET = ("execute", "deploy.flash")


def _as_written(key, value):
    """RETURN: the value of parameter 'key' as a specification writes it:
    a call inside its '$( )', any other as it is."""
    if isinstance(value, CText): value = value.raw
    if key in _CALL_KEY_SET and isinstance(value, str):
        return call_text(value)
    return value


def _made_text(key, value, source_file):
    """
    RETURN: str,  '=> <value>', what hwut makes of 'value', the parameter
                  'key' of the test in 'source_file', by putting in the
                  stem for its '%';
            None, where no '%' stands in it, or the file is not known.
    """
    if not isinstance(value, CText) or source_file is None: return None
    if not value.variable_f():                              return None
    return "=> %s" % value_text(_as_written(
                         key, value.filled(CValues.of_source(source_file))))


def _line(name, value, origin, depth, provenance_f=False, gnu_f=False,
          made=None):
    """
    RETURN: [0] str | None, the line's PLACE where '--gnu' asks for one:
                'file:line:column:', which is where an editor's error
                parser looks -- at the BEGINNING.
            [1] str, the line in the specification language, carrying the
                provenance in a comment where that is where it belongs.

    Without a flag, a value the author wrote HERE carries no comment: he
    is reading his own file. 'made' is what hwut makes of the value
    ('_made_text'): it ends the comment, whatever the flag; '--gnu' has
    none.
    """
    text = "%s%s: %s" % (_INDENT * depth, key_text(name), value_text(value))
    if origin is None and made is None: return (None, text)

    if gnu_f:
        if origin is None: return (None, text)
        place = origin.gnu_text()
        return ("%s:" % place if origin.file else None, text)

    comment = "" if origin is None else \
              _place_text(origin) if provenance_f else str(origin)
    comment = "  ".join(part for part in (comment, made) if part)
    if not comment: return (None, text)
    #  A VALUE LONGER THAN THE COLUMN keeps two blanks before its
    #  comment, so the comment never runs into it.
    return (None, "%s# %s" % (text.ljust(_VALUE_COLUMN)
                              if len(text) < _VALUE_COLUMN - 1
                              else text + "  ", comment))


def _place_text(origin):
    """RETURN: str, 'file:line' where the value has a place, followed by
    the form as written where the value was made from other keys; the
    short word where it has none."""
    if origin.file is None:  return origin.text
    file = origin.shown or origin.file
    if origin.line is None:  return file
    if origin.form is not None:
        #  A VALUE MADE FROM OTHER KEYS: the line prints the final value,
        #  the comment adds the form as written, on one line (intend/61
        #  o-4).
        return "%s:%d  %s" % (file, origin.line,
                              origin.form.replace("\n", "\\n"))
    return "%s:%d" % (file, origin.line)


def value_text(value):
    """
    RETURN: str, a value AS A SPECIFICATION WRITES IT -- strings in double
            quotes with backslash, quote, line break and tab escaped,
            booleans lower case,
            absence as 'null', tuples and lists as lists.

    WHAT IS PRINTED READS BACK AS WRITTEN (X-PRINTED): the header's
    "[\\\\/]+" is printed "[\\\\/]+", so a printed line pasted into a
    configuration section states the same value. ONE implementation:
    'hwut.config.show', the merge's tolerance pane and the keeping of a
    tolerance all print through here.
    """
    #  A CAP'S NO LIMIT (plan/50 PF-5b) reads back as written.
    if value is NO_LIMIT: return "null"
    match value:
        case None:   return "null"
        case True:   return "true"
        case False:  return "false"
        case str():
            #  AS THE READER TAKES IT: a line break or a tab inside a
            #  string is its escape, or the printed form could not be
            #  read back (R-50, R-89).
            return '"%s"' % (value.replace("\\", "\\\\")
                                  .replace('"', '\\"')
                                  .replace("\n", "\\n")
                                  .replace("\t", "\\t"))
        case tuple() | list():
            return "[%s]" % ", ".join(value_text(item) for item in value)
        case _:      return repr(value)

