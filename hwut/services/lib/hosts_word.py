"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE HOSTS FILE AS A WORD OF THE COMMAND LINE (spec/63 section 14,
         D-25): 'hwut.run hosts.conf', 'hwut.tools.list hosts.conf'. It may
         stand anywhere among the bare words, once.

    split(words)                 the word that is a hosts file, and the rest
    read(path, directory)        the file, read for a project
    with_reports(hosts, ...)     the same, for a run that reads the reports
                                 of its hosts ('--reports', spec/63 D-55)
    with_shares(hosts, ...)      the same, for a run that reads the cut
                                 among its hosts ('--shares', spec/63 o-24)
______________________________________________________________________________
"""
import os
from dataclasses import replace

from hwut.auxiliary.shown_path import shown_path

from ...engine.orchestrator.exploration.hosts_conf import (HostsRefused,
                                                           hosts_of, told_f)
from ...engine.orchestrator.exploration.tools_conf import tool_db_of
from ...engine.orchestrator.exploration.tree_explorer import (
                                                           root_conf_directory)
from ...engine.orchestrator.plan.toolbox import defined_of
from ...engine.orchestrator.plan        import plan_data
from ...engine.platforms.report         import SUFFIX
from .                                  import share_file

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
    root       = root_conf_directory(directory)
    fault_list = tool_db_of(root)[1]
    if fault_list:
        raise HostsRefused(("\n" + " " * 9).join(map(str, fault_list)))
    return hosts_of(path, tuple(name for name, _ in defined_of(root)))


def with_reports(hosts, hosts_file, reports):
    """
    RETURN: CHosts, 'hosts' (of the file 'hosts_file'; None where the command
            line names none) for a run that reads the reports of its hosts in
            the directory 'reports' (None: the command line names none).
    Raises HostsRefused where the two do not fit, before anything is read or
    run: a doubt is not passed over (intend/76).
    """
    reported = () if hosts_file is None else hosts.reported_tuple()
    if reports is None:
        if not reported: return hosts
        raise HostsRefused(
            "%s of '%s' answer%s by a report => --reports=<directory>, where "
            "the reports stand; 'hwut.plan %s --shares=<directory>' cuts "
            "their shares"
            % (_named(reported), shown_path(hosts_file),
               "s" if len(reported) == 1 else "", shown_path(hosts_file)))
    if hosts_file is None:
        raise HostsRefused("'--reports' reads the reports of the hosts of a "
                           "hosts file; none is named => hwut.run <hosts "
                           "file> --reports=%s" % reports)
    if not reported:
        raise HostsRefused("'--reports': no host of '%s' answers by a report"
                           % shown_path(hosts_file))
    if not os.path.isdir(reports):
        raise HostsRefused("'--reports': '%s' is no directory"
                           % shown_path(reports))
    stray = sorted(name for name in os.listdir(reports)
                   if name.endswith(SUFFIX)
                   and name[:-len(SUFFIX)] not in reported)
    if stray:
        raise HostsRefused(
            "'--reports': %s in '%s' %s of no host of '%s' that answers by a "
            "report => the directory, or the hosts file"
            % (_named(stray), shown_path(reports),
               "is" if len(stray) == 1 else "are", shown_path(hosts_file)))
    return replace(hosts, reports=reports)


def with_shares(hosts, hosts_file, shares):
    """
    RETURN: CHosts, 'hosts' (as 'with_reports' answers it) for a run that
            READS THE CUT among its hosts in the directory 'shares' -- the
            plans that 'hwut.plan <hosts file> --shares=<directory>' wrote,
            one per host with cases (None: the command line names none).
    Raises HostsRefused where the two do not fit, before anything is read or
    run. THE CUT IS MADE ONCE (spec/63 o-24 (a)): a run that reads reports
    reads the cut that their hosts were handed, and is refused without it.
    """
    if shares is None:
        if hosts is None or hosts.reports is None: return hosts
        raise HostsRefused(
            "'--reports' without '--shares': the run reads what its hosts "
            "were handed, it does not cut again => --shares=<directory>, "
            "where 'hwut.plan %s --shares=<directory>' wrote their plans"
            % shown_path(hosts_file))
    if hosts_file is None:
        raise HostsRefused("'--shares' reads the cut among the hosts of a "
                           "hosts file; none is named => hwut.run <hosts "
                           "file> --shares=%s" % shares)
    if not os.path.isdir(shares):
        raise HostsRefused("'--shares': '%s' is no directory"
                           % shown_path(shares))
    return replace(hosts, cut=_cut_read(hosts, hosts_file, shares))


def _cut_read(hosts, hosts_file, shares):
    """RETURN: tuple of (str, tuple, tuple), per share that stands in the
    directory 'shares', by the name of its host: the host, the toolboxes of
    the share, its cases -- (test below the root of the run, choice).
    Raises HostsRefused for a share of no host of 'hosts', and for one that
    does not read ('share_file.read')."""
    ending   = share_file.NAME % ""
    known    = {name for _, name_tuple in hosts.toolbox_tuple
                for name in name_tuple}
    cut_list = []
    for file in sorted(os.listdir(shares)):
        if not file.endswith(ending): continue
        host = file[:-len(ending)]
        if host not in known:
            raise HostsRefused(
                "'--shares': '%s' in '%s' is of no host of '%s' => the "
                "directory, or the hosts file"
                % (file, shown_path(shares), shown_path(hosts_file)))
        share = share_file.read(os.path.join(shares, file), host)
        if isinstance(share, str): raise HostsRefused("'--shares': %s" % share)
        cut_list.append((host, tuple(share.get("toolboxes") or ()),
                         plan_data.case_tuple_of(
                             plan_data.plan_of(share["plan"]))))
    return tuple(cut_list)


def _named(name_iterable, limit=3):
    """RETURN: str, the names in quotes, the first 'limit' of them and how
    many more."""
    name_list = ["'%s'" % name for name in name_iterable]
    more      = len(name_list) - limit
    return ", ".join(name_list[:limit]) + (" (+%i)" % more if more > 0 else "")
