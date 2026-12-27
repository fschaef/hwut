"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE HOSTS FILE AS A WORD OF THE COMMAND LINE (spec/63 section 14,
         D-25): 'hwut.run hosts.conf', 'hwut.tools.list hosts.conf'. It may
         stand anywhere among the bare words, once.

    split(words)                 the word that is a hosts file, and the rest
    read(path, directory)        the file, read for a project
    with_reports(hosts, ...)     the same, for a run that reads the reports
                                 of its hosts ('--reports', spec/63 D-55)
    far_argv(argv, word)         the command line as another host reads it
______________________________________________________________________________
"""
import os
from dataclasses import replace

from hwut.auxiliary.shown_path import shown_path

from ...engine.orchestrator.exploration.hosts_conf import (HostsRefused,
                                                           hosts_of, told_f)
from ...engine.orchestrator.exploration.tree_explorer import (
                                                           root_conf_directory)
from ...engine.orchestrator.plan.toolbox import defined_of
from ...engine.platforms.report         import SUFFIX

#  THE OPTIONS OF A RUN THAT THE DAEMON OF ANOTHER HOST IS NOT TOLD.
HERE_ALONE_TUPLE = ("--jobs", "--reports")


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
    Raises HostsRefused with every fault of it; RootConfMissing where no
    project bounds 'directory'.
    """
    return hosts_of(path, tuple(name for name, _ in
                                defined_of(root_conf_directory(directory))))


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


def _named(name_iterable, limit=3):
    """RETURN: str, the names in quotes, the first 'limit' of them and how
    many more."""
    name_list = ["'%s'" % name for name in name_iterable]
    more      = len(name_list) - limit
    return ", ".join(name_list[:limit]) + (" (+%i)" % more if more > 0 else "")


def far_argv(argv, hosts_word):
    """
    RETURN: tuple of str, 'argv' as the daemon of another host is to read it:
            without the hosts file and '--reports', which stand here, and
            without '--jobs', which bounds this host alone.
    """
    result, word_iter = [], iter(argv)
    for word in word_iter:
        if word == hosts_word: continue
        if word in HERE_ALONE_TUPLE:
            next(word_iter, None)
            continue
        if word.startswith(tuple(w + "=" for w in HERE_ALONE_TUPLE)): continue
        result.append(word)
    return tuple(result)
