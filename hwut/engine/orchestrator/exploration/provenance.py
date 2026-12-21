"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: Say where each value came from, while the sources still stand
         apart -- once they are folded, the answer is unrecoverable.

The provenances, in the order they overrule one another:

    None              the choice's own word: the author wrote it here
    "app"             the application's root, reaching every choice
    "hwut.conf:<n>"   'app_defaults' of the directory, or the 'apps' entry
                      that carries this application; the line is the key's
    "../hwut.conf:<n>"  the same of a conf ABOVE the directory, named by
                      its path from the test directory (R-87)
    "default"         the component that owns the parameter declared it

The names are the relation table's, so a scope's leaf reads
'caps.timeout_sec' and a plain parameter reads 'numeric'.
______________________________________________________________________________
"""
import os
from dataclasses    import dataclass

from .relation      import RELATION
from .configuration_tree import KEY_TO_FIELD, E_Origin
from ....auxiliary.shown_path import shown_path


@dataclass(frozen=True, slots=True)
class Provenance:
    """Where one value came from, said two ways.

    'text' is what a reader wants beside the value -- 'app', 'default',
    'hwut.conf:3'. 'file' and 'line' are the place itself, for the
    services that print places ('--provenance', '--gnu'); they are 'None'
    where there is no place, which is what a declared default has.
    'shown' is the file as a reader is told it -- a conf above the test
    directory by its path from there; None where 'file' is that already.
    'form' is the value as written where it was made from other keys
    ('$"{root}/log"', '!{ {base} + 0x10 }'); None where it was written as
    it is (intend/61 o-4: the value printed is the final one).
    """
    text: str
    file: str | None = None
    line: int | None = None
    column: int | None = None
    shown: str | None = None
    form: str | None = None

    def __str__(self):
        """RETURN: str, the short form -- what stands in a comment."""
        return self.text

    def gnu_text(self):
        """
        RETURN: str, the place in the GNU error format,
                'file:line:column'; the short form where there is no
                place.
        """
        if self.file is None: return self.text
        if self.column is None: return "%s:%d" % (shown_path(self.file),
                                                  self.line)
        return "%s:%d:%d" % (shown_path(self.file), self.line, self.column)


def of_choice(spec, choice, app_defaults, directory_spec, directory=None):
    """
    RETURN: dict, parameter name -> Provenance, for one choice of one
            specification -- 'directory' the test directory, from which
            a conf above it is named.
    """
    result             = {}
    choice_parameters  = spec.choice_db[choice]
    choice_position_db = (spec.choice_position_db or {}).get(choice, {})
    root_position_db   = spec.position_db or {}
    conf_position_db   = getattr(directory_spec, "app_defaults_position_db",
                                 None) or {}
    conf_file_db       = getattr(directory_spec, "app_defaults_file_db",
                                 None) or {}

    #  An application whose carrier is 'hwut.conf' has ONE provenance
    #  for everything it states: the carrier that spoke.
    carrier = None
    if spec.origin is E_Origin.CONF: carrier = "hwut.conf"

    conf_file = "hwut.conf"
    for name in _name_list():
        if _stated_f(choice_parameters, name):
            result[name] = _made(carrier, None, spec.source_file,
                                 choice_position_db, name, conf_file)
        elif _stated_f(spec.root_parameters, name):
            result[name] = _made(carrier, "app", spec.source_file,
                                 root_position_db, name, conf_file)
        elif app_defaults is not None and _stated_f(app_defaults, name):
            stated_in = conf_file_db.get(name) \
                        or conf_file_db.get(name.split(".")[0]) or conf_file
            result[name] = _made(stated_in, None, stated_in,
                                 conf_position_db, name, stated_in,
                                 directory)
        else:
            result[name] = Provenance("default")
    #  THE CAPS OF THE PLATFORM 'local', cap by cap (plan/50 PF-5): what
    #  the printer writes under 'platform { local { } }'.
    for name in [n for n in _name_list() if n.startswith("caps.")]:
        member = name.split(".", 1)[1]
        key    = "caps.platform.%s.%s" % (CAPS_ORIGIN_PLATFORM, member)
        if _block_stated_f(choice_parameters, member):
            result[key] = _made(carrier, None, spec.source_file,
                                choice_position_db, key, conf_file)
        elif _block_stated_f(spec.root_parameters, member):
            result[key] = _made(carrier, "app", spec.source_file,
                                root_position_db, key, conf_file)
        elif app_defaults is not None \
             and _block_stated_f(app_defaults, member):
            stated_in = conf_file_db.get(key) or conf_file
            result[key] = _made(stated_in, None, stated_in,
                                conf_position_db, key, stated_in, directory)
    return result


#  THE PLATFORM WHOSE CAPS CARRY A PROVENANCE OF THEIR OWN: the one the
#  printer writes them under (printer.CAPS_PRINT_PLATFORM).
CAPS_ORIGIN_PLATFORM = "local"


def _block_stated_f(parameters, member):
    """RETURN: bool, the record's 'caps.platform.local' block states
    'member'."""
    caps = None if parameters is None else parameters.caps
    if caps is None or not caps.platform_db: return False
    block = caps.platform_db.get(CAPS_ORIGIN_PLATFORM)
    return block is not None and getattr(block, member, None) is not None


def _made(carrier, own_text, file, position_db, name, conf_file,
          directory=None):
    """
    RETURN: Provenance, the text a reader wants and the place itself.

    'own_text' is what a value stated by the file ITSELF reads as --
    'app' for the application's root, nothing at all for the choice's own
    word. A carrier speaks in its own name instead.
    """
    position = position_db.get(name) or position_db.get(name.split(".")[0])
    if (carrier is not None and carrier.endswith(".conf")) \
       or carrier is None and file == conf_file:
        #  THE CONF THAT SPOKE: the directory's own is 'hwut.conf'; one
        #  met on the climb is named by its path FROM THE TEST DIRECTORY
        #  ('../hwut.conf', '../../HWUT_ROOT/setup.conf'), never by an absolute
        #  path -- two confs of one name are two places (R-87).
        if not os.path.isabs(conf_file): label = conf_file
        elif directory is None:          label = os.path.basename(conf_file)
        else:
            label = os.path.relpath(
                conf_file, os.path.abspath(directory)).replace(os.sep, "/")
        text = ("%s:%d" % (label, position.line)) if position else label
        return Provenance(text, conf_file,
                          position.line if position else None,
                          position.column if position else None,
                          label if label != conf_file else None,
                          getattr(position, "form", None))
    return Provenance(own_text or "", file,
                      position.line if position else None,
                      position.column if position else None,
                      form=getattr(position, "form", None))


def _name_list():
    """
    YIELD: [0] str  one parameter name: a scope's leaf as
                    'caps.timeout_sec', a plain parameter as 'numeric'.
    """
    for key in KEY_TO_FIELD:
        leaf_list = [name for name in RELATION
                     if name.startswith("%s." % key)]
        if leaf_list: yield from leaf_list
        else:         yield key


def _stated_f(parameters, name):
    """RETURN: bool, this record states a value for 'name'."""
    if parameters is None: return False
    if "." in name:
        key, member = name.split(".", 1)
        scope       = getattr(parameters, KEY_TO_FIELD[key])
        return scope is not None and getattr(scope, member) is not None
    return getattr(parameters, KEY_TO_FIELD[name]) is not None


