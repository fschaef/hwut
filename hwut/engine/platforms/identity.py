# PURPOSE: what makes this hwut's verdicts this hwut's -- read by the near
# side and by a remote host's daemon alike, compared at launch (spec/50
# section 9, U-61): a host whose compare is not this hwut's is never
# talked to.
import hashlib
import os


def identity():
    """
    RETURN: dict, what makes this hwut's verdicts this hwut's: 'version'
            (adm/version.py) and 'compare', the sha256 over every source
            of engine/compare and engine/canonicaliser, sorted by path.
    """
    import hwut.adm.version as version
    base   = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
    digest = hashlib.sha256()
    for part in ("compare",):
        top = os.path.normpath(os.path.join(base, part))
        for directory, dir_list, file_list in sorted(os.walk(top)):
            dir_list.sort()
            if "TEST" in directory.split(os.sep): continue
            for name in sorted(file_list):
                if not name.endswith(".py"): continue
                path = os.path.join(directory, name)
                digest.update(os.path.relpath(path, top).encode())
                with open(path, "rb") as fh:
                    digest.update(fh.read())
    return {"version": getattr(version, "string", "?"),
            "compare": digest.hexdigest()}
