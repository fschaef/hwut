#! /usr/bin/env python3
#
# @hwut {
#     title: "The tools that a copied demonstration gets"
#     requirements: ["services.lib.support.written"]
#     choices: ["names", "paths"]
# }
#
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: 'services/lib/support/core.py _tools_written': the file beside the
         'setup.conf' of a copy, on the machine of whoever receives it.

CHOICES:

names     the copied files name tools by a bare name: 'HWUT_ROOT/tools.conf'.
paths     they name them by a path, 'dev.gcc', in 'tools:' or in a tool call
          (intend/85; spec/85 S-5d): 'HWUT_ROOT/toolbox.conf', the namespace
          with the tools of this machine in it, so that every header stands
          as it is; 'make' and the start word in it, where a file builds; a
          tool of the outer toolbox beside it. What is written reads without
          fault.
______________________________________________________________________________
"""
import os
import sys
import tempfile

import config                                                     # noqa F401
from hwut.auxiliary import command
from hwut.engine.orchestrator.exploration.toolbox_conf import read_toolbox
from hwut.engine.orchestrator.exploration.tools_conf   import read_tools
from hwut.services.lib.support.core import _tools_written

_FILE_DB = {
    "names": {"hwut.conf": 'hwut { tools: ["gcc", "make", "nosuch"] }\n',
              "a.c": '/* @hwut { tools: ["execute"] } */\n'},
    "paths": {"hwut.conf": 'hwut { tools: ["dev.gcc", "libvterm"]\n'
                           '       build { framework: "make" }\n'
                           '       on_entry: "%( dev.sh ./x.sh )" }\n',
              "a.c": '/* @hwut { execute: "%( lab.dev.java A )" } */\n'}}


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as target:
        for name, text in _FILE_DB[sys.argv[1]].items():
            with open(os.path.join(target, name), "w") as fh: fh.write(text)
        record = os.path.join(target, "HWUT_ROOT")
        os.mkdir(record)
        print("%i tools" % _tools_written(record, target))
        for name in sorted(os.listdir(record)):
            print("## %s" % name)
            with open(os.path.join(record, name)) as fh: text = fh.read()
            print(text, end="")
            read = read_toolbox if name == "toolbox.conf" else read_tools
            print("## faults: %s" % (", ".join(map(str, read(
                      text, name, **command.system_reading("linux"))[1]))
                      or "none"))
    print("<hwut-end>")
