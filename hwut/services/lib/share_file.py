"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE FILE OF A SHARE (spec/63 section 15, D-42; intend/82 H-2): what
         'hwut.plan <hosts file> --shares=<directory>' writes for a host that
         no wire reaches, and what 'hwut.run.remote_agent --plan' takes. It
         holds what a wire would have brought the host: THE PLAN OF ITS
         SHARE.

    <directory>/<host>.plan.json     one JSON document:

        {"kind":      "hwut.share",
         "record":    the form of the talk ('platforms/identity.RECORD_FORM')
         "host":      whose share it is
         "toolboxes": what the host has to provide for it
         "provides":  the tools that the hosts file says this host has: with
                      them it places a case as it was placed there
         "caps":      the limits that it states for this host
         "toolless":  whether a case that needs no tool runs on this host: so
                      among runners, else on the 'local' of who cut
         "plan":      the run plan of the share, as 'plan/plan_data.py'
                      writes it}

    text_of(host, toolbox_tuple, plan_text, handed_db)
                                              the document, written
    read(path, host)                          the document, read and held to
                                              its form -- or why not

WHAT IS READ IS DATA (spec/63 R-1): a file that is no share, of another form,
of another host, or whose plan is none is refused with the remedy; nothing of
it is run.
______________________________________________________________________________
"""
import json

from ...engine.orchestrator.exploration.configuration_tree import Caps
from ...engine.orchestrator.plan   import plan_data
from ...engine.platforms.identity  import RECORD_FORM

KIND = "hwut.share"
NAME = "%s.plan.json"            # the file of a host's share, by the host
REMEDY = "'hwut.plan <hosts file> --shares=<directory>' writes '%s'" \
         % (NAME % "<host>")


def text_of(host, toolbox_tuple, plan_text, handed_db):
    """
    RETURN: str, the file of the share of 'host': its kind, the form of the
            talk, the host, the toolboxes that it has to provide, what the
            hosts file says of it ('handed_db': 'provides', the tools it has;
            'caps', the limits it states; 'toolless', whether it takes the
            cases that need no tool), and its plan --
            'plan_text', the plan as JSON text.
    """
    return '{"kind": %s, "record": %i, "host": %s, "toolboxes": %s,\n' \
           ' "provides": %s, "caps": %s, "toolless": %s,\n' \
           ' "plan": %s}\n' \
           % (json.dumps(KIND), RECORD_FORM, json.dumps(host),
              json.dumps(list(toolbox_tuple)),
              json.dumps(handed_db["provides"]),
              json.dumps(handed_db["caps"], sort_keys=True),
              json.dumps(handed_db["toolless"]), plan_text)


def read(path, host):
    """
    RETURN: dict, the share that the file 'path' holds, where it is one of
                  this form and of the host 'host': its 'plan' is a plan
                  ('plan_data.fault_of' finds no fault);
            str,  else: why this host does not take it, with the remedy.
    """
    try:
        with open(path, encoding="utf-8") as handle:
            share = json.load(handle)
    except OSError as error:
        return "the share '%s' cannot be read: %s => %s" \
               % (path, error.strerror, REMEDY)
    except ValueError:
        return "'%s' is no share: it is no JSON => %s" % (path, REMEDY)
    if not isinstance(share, dict) or share.get("kind") != KIND:
        return "'%s' is no share: its kind is not '%s' => %s" \
               % (path, KIND, REMEDY)
    if share.get("record") != RECORD_FORM:
        return "the share '%s' is of the form %s; this hwut talks in the " \
               "form %i => cut the shares with this hwut" \
               % (path, share.get("record"), RECORD_FORM)
    if share.get("host") != host:
        return "the share '%s' is of the host '%s', not of '%s' => '%s'" \
               % (path, share.get("host"), host, NAME % host)
    if not _handed_f(share):
        return "the share '%s' does not say which tools its host has " \
               "('provides'), which limits it states ('caps') and whether " \
               "it takes a case without a tool ('toolless') => %s" \
               % (path, REMEDY)
    fault = plan_data.fault_of(share.get("plan"))
    if fault is not None:
        return "the plan of the share '%s' is none: %s => %s" \
               % (path, fault, REMEDY)
    return share


def _handed_f(share):
    """RETURN: bool, True where the dict 'share' says what a wire brings
    beside a plan: 'provides', a list of tools; 'caps', the limits that the
    host states; 'toolless', a bool."""
    provides = share.get("provides")
    return isinstance(provides, list) \
           and all(isinstance(tool, str) for tool in provides) \
           and Caps.of_data(share.get("caps")) is not None \
           and isinstance(share.get("toolless"), bool)
