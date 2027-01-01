"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE PLAN FILE, 'plan.json' (intend/88 L-14; spec/88 3.6 to 3.10): ONE
         FILE for a run cut among hosts, in which stands for every host what
         it has to do. 'hwut.plan --json=<file>' writes it, '--plan=<file>'
         reads it, in 'hwut.run.remote_agent' and in 'hwut.run'.

    {"kind":     "hwut.plan.json",
     "record":   the form of the talk ('platforms/identity.RECORD_FORM')
     "directory": where the run was asked for, below the top of the project;
                 the key stands only where that is not the top itself
     "hosts":    {"github-1": <its share>, "github-2": <its share>, ...}
     "here":     <a share>, or null
     "no_place": [[<case>, <reason>], ...]
     "refused":  [[<case>, <reason>], ...]}

THE KEYS BELOW 'hosts' ARE THE HOSTS TO BE STARTED, no more and no fewer: a
workflow loops over them. A host without a case has no share. The share of the
host that cut the run, where a hosts file gives it one, stands under 'here':
nobody is started for it.

<a share>  what a wire would have brought the host:

    {"toolboxes": what the host has to provide for it
     "provides":  the tools that this host is said to have: with them it
                  places a case as it was placed there
     "caps":      the limits that are stated for this host
     "toolless":  whether a case that needs no tool runs on this host: so
                  among runners, else on the 'local' of who cut
     "plan":      the run plan of the share, as 'plan/plan_data.py' writes it}

THE DIRECTORY BELONGS TO THE PLAN: its cases are counted from there. A machine
that is handed the file stands at the top of its checkout; who reads the file
goes where it says ('place_of').

"no_place" are the cases that no host may take; "refused" those that no host
runs for another reason: no GOOD file stands. <case> is [test, choice], the
test below the directory that was asked about.

    CShareText(...)             a share, its plan as JSON text
    text_of(...)                the file, written
    plan_file_f(path)           whether a file is one
    read(path)                  the file, read and held to its form -- or why
                                not
    place_of(document, top)     the directory of the run, in this checkout
    share_of(document, host)    the share of one host in it -- or why there is
                                none

WHAT IS READ IS DATA (spec/63 R-1): a file that is no plan file, of another
form, or a share whose plan is none is refused with the remedy; nothing of it
is run.
______________________________________________________________________________
"""
import json
import os
from   dataclasses import dataclass, field

from ...engine.orchestrator.exploration.configuration_tree import Caps
from ...engine.orchestrator.plan   import plan_data
from ...engine.platforms.identity  import RECORD_FORM

KIND   = "hwut.plan.json"
HERE   = "here"                 # the share of the host that cut the run
REMEDY = "'hwut.plan --json=<file>' writes one"


@dataclass(frozen=True)
class CShareText:
    """A share to be written: 'host', whose it is; 'toolbox_tuple', what the
    host has to provide for it; 'case_n', how many cases it holds;
    'plan_text', its plan as JSON text, None where it holds no case;
    'handed_db', what a wire brings beside the plan ('provides', 'caps',
    'toolless')."""
    host:          str
    toolbox_tuple: tuple      = ()
    case_n:        int        = 0
    plan_text:     str | None = None
    handed_db:     dict       = field(default_factory=dict)

    def text(self):
        """RETURN: str, the share as a JSON object, on three lines."""
        return '{"toolboxes": %s, "toolless": %s, "caps": %s,\n' \
               '   "provides": %s,\n' \
               '   "plan": %s}' \
               % (json.dumps(list(self.toolbox_tuple)),
                  json.dumps(self.handed_db["toolless"]),
                  json.dumps(self.handed_db["caps"], sort_keys=True),
                  json.dumps(list(self.handed_db["provides"])),
                  self.plan_text)


def text_of(share_iterable, here=None, no_place=(), refused=(),
            directory=None):
    """
    RETURN: str, the plan file: the shares of 'share_iterable' under the names
            of their hosts, in that order, each of them a CShareText that
            holds a case; 'here', the CShareText of the host that cut the run,
            or None; 'no_place' and 'refused', each of ((test, choice),
            reason); 'directory', of the run below the top of the project,
            '/' between, None: the top.
    """
    def listed(case_iterable):
        """RETURN: str, cases and their reasons, one a line."""
        line_list = [json.dumps([list(case), reason], ensure_ascii=False)
                     for case, reason in case_iterable]
        return "[%s]" % ",\n  ".join(line_list)

    return '{"kind": %s, "record": %i,%s\n"hosts": {%s},\n"here": %s,\n' \
           '"no_place": %s,\n"refused": %s}\n' \
           % (json.dumps(KIND), RECORD_FORM,
              "" if directory is None
              else " \"directory\": %s," % json.dumps(directory),
              ",".join("\n  %s: %s" % (json.dumps(share.host), share.text())
                       for share in share_iterable),
              "null" if here is None else here.text(),
              listed(no_place), listed(refused))


def plan_file_f(path):
    """RETURN: bool, True where the file 'path' is a plan file of hwut, of
    whatever form; False, else."""
    document = _loaded(path)
    return isinstance(document, dict) and document.get("kind") == KIND


def read(path):
    """
    RETURN: dict, what the plan file 'path' holds, where it is one of this
                  form; its shares are looked at by 'share_of';
            str,  else: why it is not taken, with the remedy.
    """
    document = _loaded(path)
    if isinstance(document, str): return document
    if not isinstance(document, dict) or document.get("kind") != KIND:
        return "'%s' is no plan file: its kind is not '%s' => %s" \
               % (path, KIND, REMEDY)
    if document.get("record") != RECORD_FORM:
        return "the plan file '%s' is of the form %s; this hwut talks in " \
               "the form %i => cut the run with this hwut" \
               % (path, document.get("record"), RECORD_FORM)
    if not isinstance(document.get("hosts"), dict) \
       or not isinstance(document.get(HERE), (dict, type(None))) \
       or not all(_case_list_f(document.get(key))
                  for key in ("no_place", "refused")):
        return "'%s' is no plan file: 'hosts', 'here', 'no_place' and " \
               "'refused' do not stand in it as they must => %s" \
               % (path, REMEDY)
    return document


def place_of(document, top):
    """
    RETURN: str, the directory in which the run of the plan file 'document' was
                 asked for, in the project at 'top'; 'top', where the file
                 names none;
            None, where it names no directory that stands below 'top'.
    """
    inner = document.get("directory")
    if inner is None: return top
    if not isinstance(inner, str) or "\0" in inner or os.path.isabs(inner):
        return None
    top   = os.path.realpath(top)
    place = os.path.realpath(os.path.join(top, inner))
    return place if os.path.isdir(place) \
                    and os.path.commonpath([top, place]) == top else None


def share_of(document, host, path):
    """
    RETURN: dict, the share of 'host' in the plan file 'document', read from
                  'path'; 'host' HERE: of the host that cut the run. Its
                  'plan' is a plan ('plan_data.fault_of' finds no fault);
            str,  else: why there is none, with the remedy.
    """
    share = document[HERE] if host == HERE else document["hosts"].get(host)
    if share is None:
        return "the plan file '%s' has nothing for a host '%s' => one of: " \
               "%s" % (path, host, ", ".join(document["hosts"]) or "none")
    if not _handed_f(share):
        return "the share of '%s' in '%s' does not say which toolboxes it " \
               "needs ('toolboxes'), which tools its host has ('provides'), " \
               "which limits are stated ('caps') and whether it takes a " \
               "case without a tool ('toolless') => %s" % (host, path, REMEDY)
    fault = plan_data.fault_of(share.get("plan"))
    if fault is not None:
        return "the plan of '%s' in '%s' is none: %s => %s" \
               % (host, path, fault, REMEDY)
    return share


def case_tuple_of(share):
    """RETURN: tuple of (str, str), the cases of the dict 'share': the test
    below the root of the run, its choice."""
    return plan_data.case_tuple_of(plan_data.plan_of(share["plan"]))


def refused_case_tuple(document):
    """RETURN: tuple of (str, str), the cases that no host has, whatever the
    reason: the test below the root of the run, its choice."""
    return tuple(tuple(case) for key in ("no_place", "refused")
                 for case, _reason in document[key])


def _loaded(path):
    """RETURN: what the JSON file 'path' holds; str, one line, why it cannot
    be read -- or a str that it holds, which is no plan either."""
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except OSError as error:
        return "the plan file '%s' cannot be read: %s => %s" \
               % (path, error.strerror, REMEDY)
    except ValueError:
        return "'%s' is no plan file: it is no JSON => %s" % (path, REMEDY)


def _case_list_f(data):
    """RETURN: bool, True where 'data' is a list of [[test, choice],
    reason]."""
    return isinstance(data, list) and all(
        isinstance(item, list) and len(item) == 2
        and isinstance(item[1], str)
        and isinstance(item[0], list) and len(item[0]) == 2
        and isinstance(item[0][0], str)
        and isinstance(item[0][1], (str, type(None))) for item in data)


def _handed_f(share):
    """RETURN: bool, True where 'share' says what a wire brings beside a
    plan: 'toolboxes' and 'provides', lists of names; 'caps', the limits
    that are stated for the host; 'toolless', a bool."""
    return isinstance(share, dict) \
           and all(isinstance(share.get(key), list)
                   and all(isinstance(name, str) for name in share[key])
                   for key in ("toolboxes", "provides")) \
           and Caps.of_data(share.get("caps")) is not None \
           and isinstance(share.get("toolless"), bool)
