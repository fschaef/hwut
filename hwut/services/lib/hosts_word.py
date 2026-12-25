"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE HOSTS FILE AS A WORD OF THE COMMAND LINE (spec/63 section 14,
         D-25): 'hwut.run hosts.conf', 'hwut.tools.list hosts.conf'. It may
         stand anywhere among the bare words, once.
______________________________________________________________________________
"""
from hwut.auxiliary.shown_path import shown_path

from ...engine.orchestrator.exploration.hosts_conf import (HostsRefused,
                                                           hosts_of, told_f)
from ...engine.orchestrator.exploration.tree_explorer import (
                                                           root_conf_directory)
from ...engine.orchestrator.plan.toolbox import defined_of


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


def far_argv(argv, hosts_word):
    """
    RETURN: tuple of str, 'argv' as the daemon of another host is to read it:
            without the hosts file, which stands here, and without '--jobs',
            which bounds this host alone.
    """
    result, word_iter = [], iter(argv)
    for word in word_iter:
        if word == hosts_word: continue
        if word == "--jobs":
            next(word_iter, None)
            continue
        if word.startswith("--jobs="): continue
        result.append(word)
    return tuple(result)
