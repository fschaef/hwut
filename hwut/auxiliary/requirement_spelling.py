"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE OLD SPELLINGS OF intend/64, EACH REFUSED ONCE, NAMING ITS
         SUCCESSOR (T-2, ruled 2026-12-21). What a test links is a
         REQUIREMENT everywhere a user reads or writes it; the word
         'feature' a user wrote before is refused where it is read -- no
         alias, no grace period: nobody uses it yet.

    OLD_SPELLING_DB        old spelling -> its successor
    refusal_text(old)      the words of the refusal, one place

THE ONE PLACE OF THE OLD WORDS. 'adm/rename_requirements.py' reads every
file but this one; whoever reads an old spelling asks here and refuses
with what 'refusal_text' says.
______________________________________________________________________________
"""

#  THE RULING NAMED IN EVERY REFUSAL.
RULING = "intend/64"

#  WHAT WAS SPELT HOW, AND HOW IT IS SPELT NOW.
OLD_SPELLING_DB = {
    #  the faces
    "hwut.features.report":         "hwut.requirements.report",
    "hwut.features.rename":         "hwut.requirements.rename",
    "hwut.sanitize.unlink_feature": "hwut.sanitize.unlink_requirement",
    "unlink_feature":               "unlink_requirement",
    "--test-to-feature":            "--test-to-requirement",
    "--feature-to-test":            "--requirement-to-test",
    #  the files and directories of HWUT_ROOT
    "feature_db.csv":               "requirement_db.csv",
    "feature-old-to-new.csv":       "requirement-old-to-new.csv",
    "FEATURES/":                    "REQUIREMENTS/",
    #  the header key, the conf section, its keys
    "features":                     "requirements",
    "features.source":              "requirements.source",
    "features.names":               "requirements.names",
    #  the label prefix (T-3)
    "f/":                           "rq/",
}


#  THE OLD SPELLINGS A READER TESTS FOR BY NAME -- here, never in its own
#  module, so that the rename script, run again, leaves them standing.
OLD_LABEL_PREFIX   = "f/"
OLD_DB_NAME        = "feature_db.csv"
OLD_TABLE_NAME     = "feature-old-to-new.csv"
OLD_UNLINK_VERB    = "unlink_feature"


def successor_of(old):
    """
    RETURN: str, what 'old' is spelt now, if success;
            None, 'old' is no old spelling.
    """
    return OLD_SPELLING_DB.get(old)


def refusal_text(old, shown=None):
    """
    RETURN: str, the refusal of the old spelling 'old' -- written as
            'shown' where the user wrote more than the spelling itself
            ('f/play.ship.*') -- naming its successor: "'features' is
            'requirements' now (intend/64)".
    """
    new = OLD_SPELLING_DB[old]
    if shown is None:
        return "'%s' is '%s' now (%s)" % (old, new, RULING)
    return "'%s': '%s' is '%s' now (%s) => '%s'" \
           % (shown, old, new, RULING, new + shown[len(old):])
