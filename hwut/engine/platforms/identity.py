# PURPOSE: what makes this hwut's verdicts this hwut's -- read by the near
# side and by a remote host's daemon alike, compared at launch (spec/50
# section 9, U-61): a host whose compare is not this hwut's is never
# talked to.
import hashlib
import os

#  THE FORM OF A 'platform.record' (orchestrator/run/host_record.py; spec/63
#  D-59). A daemon says it with its identity. A PACKED DAEMON OF AN OLDER
#  BUILD has this hwut's version and compare, and writes records that this
#  hwut cannot read: by the number it is told apart before its part begins.
#  1 was the Outcome as a pickle; it is read by nobody. 2 was the order
#  'plan.run' as a command line, the far side planning again. 3: THE ORDER
#  HANDS A PLAN (intend/82 H-2) -- a daemon or a share of the form 2 is not
#  talked to: it would be told what it cannot read. 4: THE HOST IS TOLD THE
#  TOOLS THAT IT PROVIDES (intend/85 law 24), no longer who has which toolbox. 5: and
#  the limits that it states (law 31). 6: THE OUTPUT OF A RED CASE COMES HOME,
#  'case.output' before its record (spec/88 4.2).
RECORD_FORM = 6


def identity():
    """
    RETURN: dict, what makes this hwut's verdicts this hwut's: 'version'
            (adm/version.py) and 'compare', the 'digest_of' the sources of
            engine/compare.
    """
    import hwut.adm.version as version
    base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
    return {"version": getattr(version, "string", "?"),
            "compare": digest_of(os.path.normpath(os.path.join(base,
                                                               "compare")))}


def digest_of(top):
    """
    RETURN: str, the sha256 over every '.py' below the directory 'top', but for
            'TEST/': its path and its text, in the order of the paths.

    ONE hwut, ONE DIGEST ON EVERY SYSTEM. MEASURED 2027-01-01: the paths were
    digested as the system writes them, '\\' on Windows, and a run on Windows
    was refused at a desk with Linux ("compares in another way"): the same
    commit. So are the ends of the lines: a checkout on Windows may have given
    them another.
    """
    found = []
    for directory, _dir_list, file_list in os.walk(top):
        place = os.path.relpath(directory, top).replace(os.sep, "/")
        if "TEST" in place.split("/"): continue
        found += [("" if place == "." else place + "/", name)
                  for name in file_list if name.endswith(".py")]
    digest = hashlib.sha256()
    for place, name in sorted(found):
        digest.update((place + name).encode())
        with open(os.path.join(top, place, name), "rb") as handle:
            digest.update(handle.read().replace(b"\r\n", b"\n"))
    return digest.hexdigest()
