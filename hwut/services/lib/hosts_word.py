"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE HOSTS FILE AS A WORD OF THE COMMAND LINE (spec/63 section 14,
         D-25): 'hwut.run hosts.conf', 'hwut.tools.list hosts.conf'. It may
         stand anywhere among the bare words, once.

    split(words)                 the word that is a hosts file, and the rest
    read(path, directory)        the file, read for a project
    runners_said(text, ...)      hosts that no file names, '--runners'
                                 (spec/88 3.1)
    with_plan(hosts, plan)       the hosts for a run that reads the cut among
                                 them in a plan file ('--plan', spec/63 o-24;
                                 spec/88 3.9); without a hosts file, the
                                 runners that the plan names
    with_reports(hosts, ...)     the same, for a run that reads the reports
                                 of its hosts ('--reports', spec/63 D-55)
______________________________________________________________________________
"""
import os
import re
from dataclasses import replace

from hwut.auxiliary.shown_path import shown_path

from ...engine.orchestrator.exploration.configuration_tree import Caps
from ...engine.orchestrator.exploration.hosts_conf import (HostsRefused,
                                                           hosts_of,
                                                           runners_of,
                                                           runners_provided,
                                                           told_f)
from ...engine.orchestrator.exploration.tools_conf import tool_db_of
from ...engine.orchestrator.exploration.tree_explorer import (
                                                           root_conf_directory)
from ...engine.platforms                import LOCAL
from ...engine.platforms.report         import SUFFIX
from .                                  import plan_file

#  WHAT A RUNNER MAY BE CALLED: its name is part of the name of a file, of a
#  key of JSON and of a word of a shell.
RUNNER_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_-]*")


def split(word_iterable):
    """
    RETURN: [0] str, the word that is a hosts file; None, where none is
            [1] list of str, the other words, in order.
    Raises HostsRefused, where two are.
    """
    file_list, rest_list = [], []
    for word in word_iterable:
        (file_list if told_f(word) else rest_list).append(word)
    if len(file_list) > 1:
        raise HostsRefused("two hosts files, %s => one"
                           % " and ".join("'%s'" % shown_path(name)
                                          for name in file_list))
    return (file_list[0] if file_list else None), rest_list


def read(path, directory):
    """
    RETURN: CHosts, the hosts file 'path' read for the project of 'directory'.
    Raises HostsRefused with every fault of it -- with those of
    'HWUT_ROOT/toolbox.conf', where that does not read: what a host provides is
    judged by it --; RootConfMissing where no project bounds 'directory'.
    """
    return hosts_of(path, _tree_of(directory))


def _tree_of(directory):
    """RETURN: CToolTree, the tools of the project of 'directory'. Raises as
    'read' does, where 'HWUT_ROOT/toolbox.conf' does not read or no project
    stands."""
    tree, fault_list = tool_db_of(root_conf_directory(directory))[:2]
    if fault_list:
        raise HostsRefused(("\n" + " " * 9).join(map(str, fault_list)))
    return tree


def runners_said(text, directory):
    """
    RETURN: CHosts, the runners that '--runners=<name>:<n>' states ('text' is
            what stands behind the '='), for the project of 'directory':
            '<name>-1' to '<name>-<n>', all alike, each with every tool of
            'HWUT_ROOT/toolbox.conf' (spec/88 3.1).
    Raises HostsRefused, where 'text' is no such word or the toolbox does not
    read; RootConfMissing where no project bounds 'directory'.
    """
    name, colon, number = text.partition(":")
    if not colon or not RUNNER_NAME.fullmatch(name) \
       or not number.isascii() or not number.isdigit() or int(number) < 1:
        raise HostsRefused("'--runners=%s' => a name and how many, "
                           "'--runners=github:19'" % text)
    return runners_of(name, int(number), _tree_of(directory))


def with_reports(hosts, hosts_file, reports):
    """
    RETURN: CHosts, 'hosts' -- of the hosts file 'hosts_file'; where that is
            None, of a plan file; None, where the command line names neither
            -- for a run that reads the reports of its hosts in the directory
            'reports' (None: the command line names none).
    Raises HostsRefused where the two do not fit, before anything is read or
    run: a doubt is not passed over (intend/76).
    """
    if hosts is None:
        if reports is None: return None
        raise HostsRefused("'--reports' without '--plan': the run reads what "
                           "its hosts were handed => --plan=<file>, the "
                           "file that 'hwut.plan --json=<file>' wrote")
    reported, name = hosts.reported_tuple(), shown_path(hosts.file)
    if reports is None:
        if not reported: return hosts
        raise HostsRefused(
            "%s of '%s' answer%s by a report => --reports=<directory>, where "
            "the reports stand%s"
            % (_named(reported), name, "s" if len(reported) == 1 else "",
               "" if hosts_file is None else
               "; 'hwut.plan %s --json=<file>' cuts their shares" % name))
    if not reported:
        raise HostsRefused("'--reports': no host of '%s' answers by a report"
                           % name)
    if not os.path.isdir(reports):
        raise HostsRefused("'--reports': '%s' is no directory"
                           % shown_path(reports))
    stray = sorted(file for file in os.listdir(reports)
                   if file.endswith(SUFFIX)
                   and file[:-len(SUFFIX)] not in reported)
    if stray:
        raise HostsRefused(
            "'--reports': %s in '%s' %s of no host of '%s' that answers by a "
            "report => the directory, or '%s'"
            % (_named(stray), shown_path(reports),
               "is" if len(stray) == 1 else "are", name, name))
    if hosts.cut is None:
        raise HostsRefused(
            "'--reports' without '--plan': the run reads what its hosts were "
            "handed, it does not cut again => --plan=<file>, the file that "
            "'hwut.plan %s --json=<file>' wrote" % name)
    return replace(hosts, reports=reports)


def with_plan(hosts, plan):
    """
    RETURN: CHosts, for a run that READS THE CUT among its hosts in the plan
            file 'plan' (None: the command line names none, and 'hosts' is
            what comes out): 'hosts', of a hosts file, with that cut; where
            'hosts' is None, THE RUNNERS THAT THE PLAN NAMES, and the cases
            of the plan are the cases of the run (spec/88 3.3).
    Raises HostsRefused where the two do not fit, before anything is run. THE
    CUT IS MADE ONCE (spec/63 o-24 (a)): a run that reads reports reads the
    cut that their hosts were handed, and is refused without it.
    """
    if plan is None: return hosts
    document = plan_file.read(plan)
    if isinstance(document, str): raise HostsRefused("'--plan': %s" % document)
    share_db = _share_db_of(document, plan)
    if hosts is None: return _runners_read(document, share_db, plan)
    known = {name for name, _ in hosts.provide_tuple}
    stray = [name for name in share_db if name not in known]
    if stray:
        raise HostsRefused("'--plan': %s of '%s' %s no host of '%s' => the "
                           "plan, or the hosts file"
                           % (_named(stray), shown_path(plan),
                              "is" if len(stray) == 1 else "are",
                              shown_path(hosts.file)))
    return replace(hosts, cut=_cut_of(share_db))


def _runners_read(document, share_db, plan):
    """RETURN: CHosts, the runners that the plan file 'document' names, with
    the shares 'share_db', the cut among them and the cases of the run. Raises
    HostsRefused, where the plan was cut over a hosts file: what its hosts
    leave runs here, and only that file says what."""
    if any(not share["toolless"] for share in share_db.values()):
        raise HostsRefused("'--plan': '%s' was cut over a hosts file => "
                           "hwut.run <hosts file> --plan=%s ..."
                           % (shown_path(plan), shown_path(plan)))
    cut = _cut_of(share_db)
    return replace(
        runners_provided(plan, [(name, share["provides"],
                                 Caps.of_data(share["caps"])
                                 if share["caps"] else None)
                                for name, share in share_db.items()]),
        cut=cut,
        case_set=frozenset(case for _, _, case_tuple in cut
                           for case in case_tuple)
                 | frozenset(plan_file.refused_case_tuple(document)))


def _share_db_of(document, plan):
    """RETURN: dict, host -> its share in the plan file 'document' of the path
    'plan'; that of the host that cut the run under 'local'. Raises
    HostsRefused for one that does not read."""
    share_db = {}
    for host in list(document["hosts"]) \
                + ([] if document[plan_file.HERE] is None
                   else [plan_file.HERE]):
        share = plan_file.share_of(document, host, plan)
        if isinstance(share, str): raise HostsRefused("'--plan': %s" % share)
        share_db[LOCAL if host == plan_file.HERE else host] = share
    return share_db


def _cut_of(share_db):
    """RETURN: tuple of (str, tuple, tuple), per share of 'share_db' the host,
    the toolboxes of the share, its cases -- (test below the root of the run,
    choice) --, by the name of the host."""
    return tuple((host, tuple(share["toolboxes"]),
                  plan_file.case_tuple_of(share))
                 for host, share in sorted(share_db.items()))


def _named(name_iterable, limit=3):
    """RETURN: str, the names in quotes, the first 'limit' of them and how
    many more."""
    name_list = ["'%s'" % name for name in name_iterable]
    more      = len(name_list) - limit
    return ", ".join(name_list[:limit]) + (" (+%i)" % more if more > 0 else "")
