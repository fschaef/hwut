==============================================================================
bin -- THE LAUNCHER ROOF
==============================================================================

Every launcher of the tool stands here, and beside them ONE file that is
not a launcher: '.hwut.conf', the installation's default PREFERENCES
(services E-78). The launchers are shell shims, nothing importable; each
resolves its own location ('readlink -f'), so it answers by PATH and by
path alike, and runs its face through 'services/_launch.py' -- or, where
no 'python3' stands on PATH, 'services/_no_python.sh', which says so
(the urgency reaction, services E-224).

    .hwut.conf      how hwut SHOWS things -- colours today. A person's
                    '~/.hwut.conf' is read over it, key by key; its
                    comments list the words a colour may be written
                    with. A project never holds a preference.

    hwut.<name>     runs 'python3 -m hwut.services._launch
                    hwut.services.<name>' with the
                    package root's parent prepended to PYTHONPATH --
                    one shim per service face:

                        hwut.config.show     hwut.plan     hwut.run
                        hwut.accept   hwut.execute
                        hwut.cov.run  hwut.cov.formats
                        hwut.cov.conv.to_humans  hwut.cov.conv.to_lcov
                        hwut.cov.conv.to_html  hwut.cov.conv.to_cobertura
                        hwut.cov.conv.to_jacoco  hwut.cov.conv.to_json
                        hwut.cov.conv.to_tex  hwut.cov.conv.to_pdf
                        hwut.dev.podman.build  hwut.dev.podman.enter
                        hwut.diff     hwut.report.details
                        hwut.run.stability  hwut.report.list  hwut.report
                        hwut.features.init  hwut.features.tree
                        hwut.features.find  hwut.features.set
                        hwut.features.rename  hwut.features.retire
                        hwut.features.report  hwut.features.matrix
                        hwut.features.open  hwut.features.proof
                        hwut.features.links  hwut.features.compare
                        hwut.help     hwut.about    hwut.affected
                        hwut.remove
                        hwut.rename   hwut.move
                        hwut.sanitize.propose  hwut.sanitize.apply
                        hwut.sanitize.<command>, one face per command:
                          remove forget move book remark unlink_good
                          unlink_feature ignore run root feature rename
                          retire matrix_forget
                        hwut.sanitize (alone: refuses, names the faces)
                        hwut.pype
                        hwut.support (<language> <dir>, the language one
                        of 17: python, perl, c, cpp, java, rust, go, node,
                        verilog, vhdl, bash, powershell, erlang, guile,
                        haskell, prolog, fortran); hwut.demo.python,
                        retired (E-217)

    hwut            THE DEFAULT FACE: 'hwut' alone is 'hwut.run'. A
                    bare 'hwut' states no wish, and a wish that states
                    nothing wants everything -- so it runs the whole
                    tree below the current directory.

                    A launcher's name is the face's name with '-' where
                    the module has '_': a face 'hwut.some-name' runs
                    'services/some_name.py'. A dot cannot stand in a
                    module name, and a module name is what the naming
                    law binds.

    hwut.pype       is one of them: 'services/pype.py', the face over
                    'services/lib/pype'. A '#! /usr/bin/env
                    hwut.pype' she-bang line reaches it when this
                    directory is on PATH.

A launcher holds no logic: no argument is read, no default is chosen,
no path but its own is resolved; the one question it asks is whether
'python3' stands at all. The face behind it owns everything the
command line means; 'services/README.txt' states the naming law that
binds the two.

TEST/ drives every launcher and pins that each answers, that the PATH
and by-path forms agree, and that a launcher adds nothing to its face's
own voice.
