engine/configuration -- EVERY PARAMETER OF HWUT, ITS DEFAULT, WHAT IT MEANS
==============================================================================

ONE FILE PER MODULE (exploration R-38..R-41, ruled 2026-12-01). Each file
holds the module's configuration class: every parameter with its default
value and its explanation as 'field(..., metadata={"doc": "..."})' -- the
one place the explanation lives; a field without it is a fault
('TEST/test-doc.py'). The module IMPORTS its
configuration from here and restates nothing -- one source.
'exploration/relation.py' (RELATION) points at these members, HWUT's words
on the left; 'hwut.config.show' prints the values a case resolves to.

Every class is a FROZEN DATACLASS (R-41, R-56): its default stands in its
declaration, a change is a new instance ('dataclasses.replace'), and a
misspelt member is refused.

    bookkeeper.py   ConfigStore          how the store keeps a test's nominals
    build.py        ConfigBuild          the build of a test application
    compare.py      Configuration,       compare's working configuration;
                    ConfigurationPatternFinder,
                    ConfigurationDiffDisplayParameters,
                    ConfigurationFace    what HWUT may set, flat (R-56)
    deploy.py       ConfigDeploy         the deploy onto the platform
    features.py     ConfigFeatures       which features a run proves
    plan.py         ConfigRequires       the tools one test needs
    procsitter.py   ProcsitterConfig     the per-call caps procsitter enforces;
                    ConfigCaps           the caps it does not enforce yet (A-4)
    pype.py         ConfigCanonicalise   the canonicalisation of the stream
    runner.py       ConfigRunner         how a test application is called

A NEW PARAMETER: a member with its default and its 'doc' in the module's
file here, one line in RELATION, the word in the validator.
'hwut.config.show' prints each 'doc' and default above the value.
