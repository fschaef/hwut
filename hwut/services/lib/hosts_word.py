"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE HOSTS FILE AS A WORD OF THE COMMAND LINE (spec/63 section 14,
         D-25): 'hwut.run hosts.conf', 'hwut.tools.list hosts.conf'. It may
         stand anywhere among the bare words, once.

    split(words)                 the word that is a hosts file, and the rest
    read(path, directory)        the file, read for a project
    runners_said(text, ...)      hosts that no file names, '--runners'
                                 (spec/88 3.1)
    durations_read(path_list)    what an earlier run took, '--durations'
                                 (spec/88 3.11)
    with_plan(hosts, plan)       the hosts for a run that reads the cut among
                                 them in a plan file ('--plan', spec/63 o-24;
                                 spec/88 3.9); without a hosts file, the
                                 runners that the plan names
    with_reports(hosts, ...)     the same, for a run that reads the reports
                                 of its runners ('--reports', spec/63 D-55)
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
from ...engine.platforms.report         import SUFFIX, report_read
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


def durations_read(path_list):
    """
    RETURN: (CDurations, tuple of str), what the cases took of which the files
            'path_list' tell, each the whole report of a run, that of a host,
            or what 'hwut.run.indirect' sent along: of a case that several
            know, what the first of them says; None, where none tells of one;
            and a NOTE for each file that tells of none: why.

    A DURATION IS A HINT, and no reason to refuse a run: the first run of a
    service has no file yet, and one that does not read would stop every run
    after it.
    """
    from ...engine.orchestrator.plan.duration import CDurations
    found, silent_list = CDurations(), []
    for path in path_list:
        durations, why = _durations_in(path)
        if why is None: found = found.filled_by(durations)
        else:           silent_list.append("NOTE: '--durations': '%s' %s"
                                           % (shown_path(path), why))
    if found.case_db: return found, tuple(silent_list)
    silent_list[-1] += "; the cut goes by the number of cases"
    return None, tuple(silent_list)


def _durations_in(path):
    """RETURN: (CDurations, None), what the cases took of which the file 'path'
    tells; (None, str), why it tells of none."""
    from ...engine.orchestrator.plan.duration import (durations_of, packed_f,
                                                      unpacked)
    try:
        with open(path, encoding="utf-8") as handle: text = handle.read()
    except (OSError, UnicodeDecodeError):
        text = ""                     # 'report_read' says why
    if packed_f(text):
        durations = unpacked(text)
        if durations is None: return None, "is not whole"
    else:
        report = report_read(path)
        if report is None:           return None, "does not stand"
        if report.fault is not None: return None, report.fault
        durations = durations_of(report.message_tuple)
    return (durations, None) if durations.case_db \
           else (None, "tells of no case that ran")


def with_reports(hosts, hosts_file, reports):
    """
    RETURN: CHosts, 'hosts' -- of the hosts file 'hosts_file'; where that is
            None, the runners of a plan file; None, where the command line
            names neither -- for a run that reads the reports of its runners
            in the directory 'reports' (None: the command line names none).
    Raises HostsRefused where the two do not fit, before anything is read or
    run: a doubt is not passed over (intend/76).
    """
    if reports is None:
        if hosts is None or hosts_file is not None: return hosts
        raise HostsRefused(
            "the runners of '%s' answer by a report => --reports=<directory>, "
            "where the reports stand" % shown_path(hosts.file))
    if hosts_file is not None:
        raise HostsRefused(
            "'--reports': every host of '%s' is started from here, none "
            "answers by a report => without it, or a run that was cut among "
            "runners: hwut.run --plan=<file> --reports=<directory>"
            % shown_path(hosts_file))
    if hosts is None:
        raise HostsRefused("'--reports' without '--plan': the run reads what "
                           "its runners were handed => --plan=<file>, the "
                           "file that 'hwut.plan --json=<file>' wrote")
    if not os.path.isdir(reports):
        raise HostsRefused("'--reports': '%s' is no directory"
                           % shown_path(reports))
    reported = hosts.reported_tuple()
    stray    = sorted(file for file in os.listdir(reports)
                      if file.endswith(SUFFIX)
                      and file[:-len(SUFFIX)] not in reported)
    if stray:
        name = shown_path(hosts.file)
        raise HostsRefused(
            "'--reports': %s in '%s' %s of no runner of '%s' => the "
            "directory, or '%s'"
            % (_named(stray), shown_path(reports),
               "is" if len(stray) == 1 else "are", name, name))
    return replace(hosts, reports=reports)


def directory_of(plan, directory):
    """
    RETURN: str, where a run that reads the plan file 'plan' walks: the
            directory that the plan was asked for in, of the project in which
            'directory' stands; 'directory', where 'plan' is None or is none
            ('with_plan' says so).
    Raises HostsRefused, where the plan names a directory that this project
    does not have.
    """
    document = None if plan is None else plan_file.read(plan)
    if not isinstance(document, dict): return directory
    top   = root_conf_directory(directory)
    place = plan_file.place_of(document, top)
    if place is None:
        raise HostsRefused("'--plan': '%s' was cut for the directory '%s', "
                           "which this project does not have => the revision "
                           "it was cut for"
                           % (shown_path(plan), document["directory"]))
    return directory if place == os.path.realpath(directory) else place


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
