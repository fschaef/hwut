"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: One table relating HWUT's parameter names to the configuration
         members that carry them. It serves BOTH directions:

    write    the parsed values into a component's configuration
    read     the default a component DECLARES for a member

    RELATION = {
        "tolerance.numeric_ratio": (ConfigurationFace, "numeric_tolerance_ratio"),
        "build.target":            (ConfigBuild, "target"),
    }

EVERY CLASS NAMED HERE STANDS IN 'engine/configuration/', one file per
module (ruled 2026-12-01): the class, every parameter with its default, one
explanation per parameter. The module imports its configuration from there
and restates nothing; this table points at members, and a reader sees every
parameter and its default in that directory -- 'hwut.config.show' prints
the resolved values.

A configuration is a frozen dataclass, so its default stands in its
declaration and 'dataclasses.fields()' reads it without constructing
anything (R-41). ONE ENTRY NAMES ONE MEMBER: where one word of ours is
several fields of a component's, the component declares a flat FACE
(compare's 'ConfigurationFace', R-56) -- the adapter of R-57 is dropped.

NO PARAMETER IS 'None' AS AN END RESULT. Where a component declares 'None',
'None' IS the value: it documents that the thing is absent. The RECORD keeps
its own 'None's for a different reason: the store must know what was CHOSEN.

The table is checked AT IMPORT against the classes it names.
______________________________________________________________________________
"""
from dataclasses import fields, replace, MISSING

from ...configuration.procsitter import ProcsitterConfig, ConfigCaps
from ...configuration.compare    import (ConfigurationFace,
                                         ConfigurationDiffDisplayParameters)
from ...configuration.build      import ConfigBuild
from ...configuration.deploy     import ConfigDeploy
from ...configuration.pype       import ConfigCanonicalise
from ...configuration.bookkeeper import ConfigStore
from ...configuration.runner     import ConfigRunner
from ...configuration.plan       import ConfigRequires
from ...configuration.features   import ConfigFeatures
from ...bookkeeper.api           import CAPS_FIELD_DB


#  HWUT's word -> (class, member). A SCOPE of ours ('caps', 'build')
#  relates leaf by leaf: the scope is our grammar, the members are the
#  owner's.
RELATION = {
    "build.framework":           (ConfigBuild, "framework"),
    "build.target":              (ConfigBuild, "target"),
    "deploy.flash":              (ConfigDeploy, "flash"),

    #  THE SUPERVISOR'S OWN DOOR ANSWERS FOR WHAT IT ENFORCES (R-78):
    #  the default 'hwut.config.show' prints is the default the kill obeys,
    #  and the mapping is 'CAPS_FIELD_DB', the tree's one word for it.
    "caps.timeout_sec":          (ProcsitterConfig, CAPS_FIELD_DB["timeout_sec"]),
    "caps.cpu_sec":              (ProcsitterConfig, CAPS_FIELD_DB["cpu_sec"]),
    "caps.memory_mb":            (ProcsitterConfig, CAPS_FIELD_DB["memory_mb"]),
    "caps.file_size_mb":         (ProcsitterConfig, CAPS_FIELD_DB["file_size_mb"]),
    "caps.child_process_max_n":  (ProcsitterConfig, CAPS_FIELD_DB["child_process_max_n"]),
    "caps.disk_mb":              (ProcsitterConfig, CAPS_FIELD_DB["disk_mb"]),
    "caps.file_handle_max_n":    (ConfigCaps, "file_handle_max_n"),
    "caps.network":              (ConfigCaps, "network"),
    "caps.write_directory_list": (ConfigCaps, "write_directory_list"),

    "pype":            (ConfigCanonicalise, "pype"),

    #  EVERY LEXICAL TOLERANCE IS ONE SCOPE (E-42): there is no second
    #  place a tolerance may be written, and 'hwut.config.show' prints them
    #  inside the braces because the printer walks THESE keys.
    "tolerance.numeric_ratio": (ConfigurationFace, "numeric_tolerance_ratio"),
    "tolerance.whitespace":    (ConfigurationFace, "whitespace_f"),
    "tolerance.eq_pattern":    (ConfigurationFace, "equivalent_pattern_list"),
    "tolerance.nothing":       (ConfigurationFace,
                                "visible_nothing_pattern_list"),
    "tolerance.analogy":       (ConfigurationFace, "analogy_marker_pair"),
    "tolerance.constraints":   (ConfigurationFace,
                                "constraint_expression_list"),
    "tolerance.constraint_module": (ConfigurationFace, "constraint_module"),
    "tolerance.comment":       (ConfigurationFace, "comment_marker_pair"),
    #  REGION FRAMING, SWITCHABLE LIKE EVERY OTHER LEXICAL FEATURE
    #  (C-4). 'tolerance.regions = false': '##!' and '####' are
    #  ordinary content -- what a text that TALKS ABOUT framing needs.
    "tolerance.regions":       (ConfigurationFace, "regions_f"),
    #  THE ONE LEAF THAT IS NOT COMPARE'S (services E-110, E-136): what
    #  a word on stderr means is the runner's to judge.
    "tolerance.stderr_ignored": (ConfigRunner, "stderr_ignored_f"),

    #  THE LINE LEVEL'S NUMBERS (compare C-16), answered by compare's OWN
    #  declaration -- no mirror to keep in step.
    "diff_display_parameters.search_budget":  (ConfigurationDiffDisplayParameters, "search_budget"),
    "diff_display_parameters.margin":         (ConfigurationDiffDisplayParameters, "margin"),
    "diff_display_parameters.lowest_n":       (ConfigurationDiffDisplayParameters, "lowest_n"),
    "diff_display_parameters.context_k":      (ConfigurationDiffDisplayParameters, "context_k"),

    "same":            (ConfigStore,  "same_nominal_f"),
    "interactive":     (ConfigRunner, "interactive_f"),
    "execute":         (ConfigRunner, "execute"),
    "output":          (ConfigRunner, "output"),
    "exit":            (ConfigRunner, "exit_status"),

    #  WHICH FEATURES THE RUN PROVES. Read by the faces that report and
    #  sanitize the feature relation; 'hwut.run' does not read it.
    "features":        (ConfigFeatures, "feature_name_tuple"),

    #  WHICH TOOLS THE CASE NEEDS (intend/26 o-59): read where the plan
    #  admits the case on its bubble's platform.
    "requires":        (ConfigRequires, "tool_tuple"),
}


def _member_list(entry):
    """RETURN: list[str], the member one entry names, as a list of one --
    the shape '_assert_relation' walks."""
    return [entry[1]]


def _assert_relation():
    """RETURN: None. Checked at IMPORT: every related member exists on
    its class and declares a default.

    A member renamed or a default forgotten in a component fails HERE, at
    the import of this module, naming the parameter, the class and the
    member -- not at the first case that happens to need it.

    Raised, not 'assert'ed: the check must stand under 'python -O'.
    """
    complaint_list = []
    for name in sorted(RELATION):
        entry    = RELATION[name]
        cls      = entry[0]
        field_db = {f.name: f for f in fields(cls)}
        for member in _member_list(entry):
            if member not in field_db:
                complaint_list.append("'%s': %s has no member '%s'"
                                      % (name, cls.__name__, member))
                continue
            f = field_db[member]
            if f.default is MISSING and f.default_factory is MISSING:
                complaint_list.append("'%s': %s.%s declares no default"
                                      % (name, cls.__name__, member))
    if complaint_list:
        raise ImportError(
            "relation table and configuration classes disagree:\n    %s"
            % "\n    ".join(complaint_list))


_assert_relation()


def default_of(name):
    """
    RETURN: the value the owning component DECLARES for parameter 'name'
            -- what fills the blank where the author stated nothing.

    A declared 'None' IS the value: it says the thing is absent -- no
    build framework, no canonicalisation. Nothing replaces it.

    Raises KeyError for a name the table does not carry: an unknown
    parameter is refused at the door, not defaulted.
    """
    cls, member = RELATION[name]
    return _declared(cls, member, name)


def doc_of(name):
    """
    RETURN: str, the EXPLANATION of parameter 'name': the 'doc' metadata
            of the member RELATION relates it to -- the one place it
            lives ('engine/configuration/', 2026-12-01).
            None, 'name' relates to no member.
    """
    entry = RELATION.get(name)
    if entry is None: return None
    cls, member = entry
    return next(f.metadata.get("doc") for f in fields(cls)
                if f.name == member)


def configuration_of(cls, value_db):
    """
    RETURN: an instance of 'cls', every member this table relates to it
            set from 'value_db' where a value stands there, at the
            component's declared default where none does.

    'value_db' maps HWUT's parameter names to values; 'None' means the
    author stated nothing. What comes back is COMPLETE.
    """
    change_db = {}
    for name, (owner, member) in RELATION.items():
        if owner is not cls:               continue
        value = value_db.get(name)
        if value is None:                  continue
        change_db[member] = value
    return replace(cls(), **change_db)


def value_db_of(parameters):
    """
    RETURN: dict, HWUT parameter name -> the value the record states,
            'None' where it states nothing.

    The scopes of the record ('caps', 'build') are flattened onto the
    dotted names this table carries. The record itself is untouched: its
    'None's are what the store records.
    """
    from .configuration_tree import KEY_TO_FIELD
    result = {}
    for name in RELATION:
        if "." in name:
            scope_name, member = name.split(".", 1)
            scope = getattr(parameters, scope_name)
            result[name] = getattr(scope, member) if scope else None
        else:
            result[name] = getattr(parameters, KEY_TO_FIELD[name])
    return result


def effective(parameters, name):
    """
    RETURN: the EFFECTIVE value of parameter 'name': the record's where
            the author stated one, the owner's declared default else.
    """
    value = value_db_of(parameters)[name]
    return default_of(name) if value is None else value


def _declared(cls, member, name):
    """
    RETURN: the default 'cls' declares for 'member', the factory called
            where the default is a factory.

    Raises KeyError where nothing is declared, naming what is silent.
    """
    field_db = {f.name: f for f in fields(cls)}
    if member not in field_db:
        raise KeyError("'%s': %s has no member '%s'"
                       % (name, cls.__name__, member))
    f = field_db[member]
    if f.default is not MISSING:         return f.default
    if f.default_factory is not MISSING: return f.default_factory()
    raise KeyError("'%s': %s.%s declares no default"
                   % (name, cls.__name__, member))
