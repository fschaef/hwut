"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: A SCRATCH TREE OF FEATURES for the pages of the feature view and
         the detector: 'HWUT_ROOT/FEATURES/' as given, tests linking ids,
         the book verdicts written by the bookkeeper. Not a test
         application ('hwut-info.dat' says so).

    tree(file_db, test_db=None, verdict_db=None)  -> root
    removed()                                   every tree made, gone
______________________________________________________________________________
"""
import os
import shutil
import tempfile

_ROOT_LIST = []


def write(root, path, text):
    """RETURN: None. Writes 'text' to 'root/path', directories made."""
    full = os.path.join(root, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as handle:
        handle.write(text)


def test(root, path, body):
    """RETURN: None. A shell test at 'root/path' whose block holds the
    lines of 'body'."""
    write(root, path, "#! /bin/sh\n# @hwut {\n%s\n# }\necho x\n"
          % "\n".join("#     " + line for line in body))
    os.chmod(os.path.join(root, path), 0o755)


def tree(file_db=None, test_db=None, verdict_db=None):
    """
    RETURN: str, the root of a new scratch tree: 'HWUT_ROOT/setup.conf', the
            files of 'file_db' (path below 'HWUT_ROOT/' -> text; a path
            ending in '/' an empty directory), the tests of 'test_db' (path
            -> lines of its block), and the verdicts of 'verdict_db' ((TEST
            directory, test, choice) -> True pass, False fail, None
            aspirant) written by the book.
    """
    from hwut.engine.bookkeeper.api import Bookkeeper
    root = tempfile.mkdtemp(prefix="hwut-features-", dir="/tmp")
    _ROOT_LIST.append(root)
    write(root, "HWUT_ROOT/setup.conf", "hwut {\n}\n")
    for path, text in sorted((file_db or {}).items()):
        if path.endswith("/"):
            os.makedirs(os.path.join(root, "HWUT_ROOT", path), exist_ok=True)
        else:
            write(root, "HWUT_ROOT/" + path, text)
    for path, body in (test_db or {}).items():
        test(root, path, body)
    for (directory, name, choice), verdict in (verdict_db or {}).items():
        book = Bookkeeper(os.path.join(root, directory))
        if verdict is None:
            book.note_accept(name, choice, aspirant_f=True)
        else:
            book.note_accept(name, choice, equivalent_f=verdict)
    return root


def masked(text):
    """RETURN: str, 'text' with every scratch root written '<root>'."""
    for root in _ROOT_LIST:
        text = text.replace(os.path.realpath(root), "<root>") \
                   .replace(root, "<root>")
    return text


def removed():
    """RETURN: None. Every tree made here, gone."""
    for root in _ROOT_LIST:
        shutil.rmtree(root, ignore_errors=True)
    del _ROOT_LIST[:]


#  THE GATEWAY: a root with an aggregate below it, a directory without
#  description ('buses'), a feature nobody links ('encode'), a root
#  singleton ('lonely'), a retired feature ('old'), a published id.
FEATURE_DB = {
    "FEATURES/gateway/this.txt":             "The gateway forwards what "
                                             "reaches it.\n",
    "FEATURES/gateway/forwarding/this.txt":  "Frames reach their "
                                             "destination.\n",
    "FEATURES/gateway/forwarding/fwd.txt":   "A frame is forwarded.\n",
    "FEATURES/gateway/forwarding/keeporder.txt": "Order is kept per "
                                                 "sender.\n",
    "FEATURES/gateway/buses/decode.txt":     "A frame is decoded.\n",
    "FEATURES/gateway/buses/encode.txt":     "A frame is encoded.\n",
    "FEATURES/lonely.txt":                   "A promise nobody links.\n",
    "RETIRED_FEATURES/old.txt":              "What was once claimed.\n",
}

TEST_DB = {
    "gw/TEST/test-fwd.sh":    ['features = ["gateway.forwarding.fwd"]',
                               'choices = ["one", "two"]'],
    "gw/TEST/test-order.sh":  ['features = ["gateway.forwarding.keeporder", '
                               '"gateway.forwarding"]'],
    "gw/TEST/test-plain.sh":  ['choices = ["x"]'],
    "bus/TEST/test-bus.sh":   ['features = ["gateway.buses.decode", '
                               '"lonely"]'],
    "bus/TEST/test-typo.sh":  ['features = ["gateway.buses.decod", "old", '
                               '"+show.greet", "$p.fwd"]'],
}

VERDICT_DB = {
    ("gw/TEST", "test-fwd.sh", "one"):   True,
    ("gw/TEST", "test-fwd.sh", "two"):   False,
    ("gw/TEST", "test-order.sh", None):  True,
    ("bus/TEST", "test-bus.sh", None):   True,
}


def gateway(published=None):
    """RETURN: str, the root of the gateway tree: the features and the
    tests above; 'published' the text of 'FEATURES/PUBLISHED.csv'."""
    file_db = dict(FEATURE_DB)
    if published is not None:
        file_db["FEATURES/PUBLISHED.csv"] = published
    return tree(file_db, TEST_DB, VERDICT_DB)
