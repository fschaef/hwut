"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: WHAT COMES BACK AS DATA IS HELD TO ITS FORM (spec/63 R-1, 2026-12-26:
         "Nothing that is read may execute."). What travels between two hwut
         -- a record of a case ('run/host_record.py'), a plan
         ('plan/plan_data.py') -- is JSON, and each kind names its keys and
         the types of their values in a table. The one judgement "this
         object has those keys and no other, each of a type the table
         names" is made HERE, for every kind.

Moved out of 'run/host_record.py' as it stood, when the plan became the
second kind that travels (intend/82 H-1): one judgement, one place.
______________________________________________________________________________
"""


def fault_of_keys(value_db, form_db, what):
    """RETURN: None, where 'value_db' has the keys of 'form_db' and no other,
    each with a value of a type that 'form_db' names; str, else: what is
    wrong, 'what' being what 'value_db' should be."""
    for key in sorted(value_db):
        if key not in form_db: return "'%s' is no key of %s" % (key, what)
    for key, type_tuple in form_db.items():
        if key not in value_db:
            return "%s has no '%s'" % (what, key)
        value = value_db[key]
        #  A bool IS AN int TO PYTHON; to what travels it is not a number.
        if not isinstance(value, type_tuple) \
           or (isinstance(value, bool) and bool not in type_tuple):
            return "'%s' of %s is of another type" % (key, what)
    return None
