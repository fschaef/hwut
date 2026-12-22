"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE PLATFORMS (spec/50 section 1; intend/42 rulings 14, 16) --
         where test applications run. A platform is an OBJECT walked
         through its steps ('platform.py'); this package hands it out.

    of(name, spec)              the Platform of an entry: 'Local' for the
                                reserved name, else the class of its kind
    entry_faults(name, spec)    the faults of an entry's own keys
    keys(kind)                  the keys a kind knows
    kind_tuple()                the kinds a conf may name

'spec' is the platform's entry in a 'HWUT_ROOT/setup.conf', as read: hwut
knows 'name' and 'kind'; every other key is the kind's (ruling 14).
'local' is the reserved platform (ruling 16): no kind, always available --
the machine this hwut runs on; a platform like every other, its entry may
state the step scripts (run O-57).

THE ENGINE IMPORTS NOTHING OF THE FACES: this package imports the engine,
the foundation ('auxiliary', 'adm') and the standard library, as
adm/LAYERING.txt allows (spec/42 section 4, amended 2026-12-22).
______________________________________________________________________________
"""
from .board     import Board
from .container import Container
from .ssh       import Ssh
from .local     import Local
from .platform  import (CStepResult, E_PlatformFailure,        # noqa: F401
                        E_PlatformStage, Platform)

LOCAL = "local"

#  THE KINDS A CONF MAY NAME (ruling 15: built in, no plugins). 'local' is
#  no kind: it is the reserved name, and has no entry to carry one.
_KIND_DB = {
    Board.KIND:     Board,
    Container.KIND: Container,
    Ssh.KIND:       Ssh,
}


def kind_tuple():
    """
    RETURN: tuple of str, the kinds a 'platform' entry may name, sorted
            -- the list a fault for an unknown kind shows.
    """
    return tuple(sorted(_KIND_DB))


def keys(kind):
    """
    RETURN: tuple of str, the keys the kind knows beside 'name' and
            'kind', in the order its documentation gives them, if 'kind'
            is one of 'kind_tuple()'.
            None, else.
    """
    kind_class = _KIND_DB.get(kind)
    return None if kind_class is None else kind_class.KEY_TUPLE


def scripted_f(spec):
    """RETURN: bool, True where the entry 'spec' states a step script
    (check .. teardown) -- the steps of its platform are planned."""
    from .platform import STEP_KEY_TUPLE
    return any((spec or {}).get(key) for key in STEP_KEY_TUPLE)


def entry_faults(name, spec):
    """
    RETURN: tuple of (str, str), one (key, text) per fault of the entry's
            own keys -- the keys beside 'name' and 'kind', which only the
            kind knows (ruling 14): a key it does not know, a key it
            needs and does not find, a value it cannot take. 'key' is the
            key the fault stands at; 'text' one line naming the platform.
            Empty, where the kind takes the entry as it stands.

    'spec["kind"]' must be one of 'kind_tuple()': the conf's reader
    refuses an unknown kind before it asks. An entry with faults has no
    Platform object ('of' is asked after this answered empty).
    """
    return _class_of(name, spec).entry_faults(name, spec)


def of(name, spec, program_tuple=(), root=None):
    """
    RETURN: Platform, the platform 'name' at stage UNPREPARED -- 'Local'
            for the reserved name, else the class of 'spec["kind"]' over
            the entry 'spec'; 'program_tuple' the programs of its tools,
            'root' the project's root (see 'Platform'). A fresh object
            each call: who walks its steps holds it.

    Raises KeyError where the kind is not known: the conf's reader
    refuses that before any platform is asked for.
    """
    return _class_of(name, spec)(name, spec, program_tuple, root)


def _class_of(name, spec):
    """
    RETURN: class, the Platform class that serves 'name' -- 'Local' for
            the reserved name, else the class of 'spec["kind"]'.

    Raises KeyError where the kind is not known.
    """
    if name == LOCAL: return Local
    #  A CONTAINER IN THE ROLE OF A REMOTE HOST (U-60; spec/50 section 9):
    #  its own scheme, the daemon's.
    if spec.get("kind") == Container.KIND and spec.get("role") == "host":
        from .host import Host
        return Host
    return _KIND_DB[spec["kind"]]


def host_f(spec):
    """RETURN: bool, True where the entry 'spec' is a remote host -- a
    container in the role 'host', or an 'ssh' entry (spec/50 section 9)."""
    return bool(spec) and (spec.get("role") == "host"
                           or spec.get("kind") == Ssh.KIND)
