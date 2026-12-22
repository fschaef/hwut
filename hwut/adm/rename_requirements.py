#! /usr/bin/env python3
"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE RENAME OF intend/64 AS A SCRIPT, NOT A DIFF (c-6): what a user
         reads or writes says 'requirement' where it said 'feature', and
         hwuf is hwurq. Run again on a later base, it does the same work
         over whatever that base holds; run twice, the second run changes
         nothing.

    python3 adm/rename_requirements.py [--dry] [<hwut directory>]

    --dry     name what would move and what would change, change nothing

WHAT MOVES (intend/64 T-1, T-3, T-4):
    paths     the three faces' shims, doc/HOWTO-FEATURES.txt, every
              'feature_db.csv', 'feature-old-to-new.csv', and the
              directories FEATURES/, GENERIC_FEATURES/, RETIRED_FEATURES/
    texts     the spellings a user reads or writes (SPELLING_RULE_LIST):
              faces, file and directory names, the header key and the
              conf section 'features', the label prefix 'f/', the CSV
              header, hwuf; and the phrases of hwut's messages
              (PHRASE_RULE_LIST)

WHAT STAYS (T-1): the names INSIDE hwut. In a Python file only the
string literals and the comments are read -- a module, a function, a
variable, a key of a dict is code, and code is never touched. A string
that is a key of hwut's own (a dict key, 'feature_name_db') matches no
rule: the rules name spellings, never the bare word.

WHAT IS NEVER READ (EXCLUDED_RE): history -- 'adm/WORK/', every
RATIONALE and DISCUSSIONS file, 'doc/OLD/' --, the registers of 'BOOK/',
binaries, and the files that hold the OLD spellings on purpose: the
refusals of T-2 ('auxiliary/requirement_spelling.py'), the shims of the
old faces, the GOOD of the page that drives the refusals
('services/lib/features/TEST', choice 'old'), and this script.

The moved GOODs are a claim until a run proves them: the census after
the script is the gate; a GOOD it moved that a run does not reproduce is
re-recorded through 'hwut.play' and 'hwut.accept', never edited.
______________________________________________________________________________
"""
import io
import os
import re
import subprocess
import sys
import tokenize

#  THE PATHS THAT MOVE: (regex over a path relative to hwut, '/' between,
#  replacement). Applied in order, to every tracked and untracked file.
PATH_RULE_LIST = [
    (re.compile(r"^bin/hwut\.features\.report$"),  "bin/hwut.requirements.report"),
    (re.compile(r"^bin/hwut\.features\.rename$"),  "bin/hwut.requirements.rename"),
    (re.compile(r"^bin/hwut\.sanitize\.unlink_feature$"),
                                                  "bin/hwut.sanitize.unlink_requirement"),
    (re.compile(r"^doc/HOWTO-FEATURES\.txt$"),     "doc/HOWTO-REQUIREMENTS.txt"),
    (re.compile(r"(^|/)RETIRED_FEATURES(?=/)"),    r"\1RETIRED_REQUIREMENTS"),
    (re.compile(r"(^|/)GENERIC_FEATURES(?=/)"),    r"\1GENERIC_REQUIREMENTS"),
    (re.compile(r"(^|/)FEATURES(?=/)"),            r"\1REQUIREMENTS"),
    (re.compile(r"(^|/)feature_db\.csv$"),         r"\1requirement_db.csv"),
    (re.compile(r"(^|/)feature-old-to-new\.csv$"), r"\1requirement-old-to-new.csv"),
]

#  THE OLD FACES STAY AS SHIMS THAT REFUSE (T-2): created, not moved.
OLD_FACE_DB = {
    "hwut.features.report":         "hwut.requirements.report",
    "hwut.features.rename":         "hwut.requirements.rename",
    "hwut.sanitize.unlink_feature": "hwut.sanitize.unlink_requirement",
}

#  THE SPELLINGS: (regex, replacement), applied in order to a whole text
#  file, and to each string literal and comment of a Python file.
SPELLING_RULE_LIST = [
    #  the faces (before any rule that reads 'features.')
    (r"\bhwut\.features\.report\b",          "hwut.requirements.report"),
    (r"\bhwut\.features\.rename\b",          "hwut.requirements.rename"),
    (r"\bhwut\.sanitize\.unlink_feature\b",  "hwut.sanitize.unlink_requirement"),
    #  the sanitize verb -- never the module 'lib/sanitize/unlink_feature.py'
    (r"(?<![\w./])unlink_feature(?![\w.]|/)", "unlink_requirement"),
    (r"--test-to-feature\b",                 "--test-to-requirement"),
    (r"--feature-to-test\b",                 "--requirement-to-test"),
    #  the files and directories
    (r"\bfeature_db\.csv\b",                 "requirement_db.csv"),
    (r"\bfeature-old-to-new\.csv\b",         "requirement-old-to-new.csv"),
    (r"\bHOWTO-FEATURES\b",                  "HOWTO-REQUIREMENTS"),
    (r"\bRETIRED_FEATURES\b",                "RETIRED_REQUIREMENTS"),
    (r"\bGENERIC_FEATURES\b",                "GENERIC_REQUIREMENTS"),
    (r"(?<![\w])FEATURES(?=[/'\"])",         "REQUIREMENTS"),
    (r"\(feature\)",                         "(requirement)"),
    #  the side-kick
    (r"\bhwuf\b",                            "hwurq"),
    #  the header key and the conf section, and their paths
    (r"\bfeatures(?=\s*(?::|=|\{))",         "requirements"),
    (r"(?<![\w\-])features\.(?=source\b|names\b|%s)", "requirements."),
    #  the key quoted -- never an item of a quoted list of module names
    (r"(?<!, )'features'(?!, ')",            "'requirements'"),
    (r"'features \{",                        "'requirements {"),
    #  the label prefix (T-3)
    (r"(?<![\w./\-])f/(?=[<\"'\w+*?\[~$%.\\])", "rq/"),
]

#  THE PHRASES of hwut's messages and docs: 'feature' as the thing a test
#  links. Each names its context; the bare word is never a rule.
PHRASE_RULE_LIST = [
    (r"\b(names|name|selects|select|asks for|links to|link to|proves|prove)"
     r" no feature\b",                       r"\1 no requirement"),
    (r"\bto no feature\b",                   "to no requirement"),
    (r"\bLINK TO NO FEATURE\b",              "LINK TO NO REQUIREMENT"),
    (r"\bfeature id(s?)\b",                  r"requirement id\1"),
    (r"\bFEATURE ID(S?)\b",                  r"REQUIREMENT ID\1"),
    (r"\bfeature (source|column|tree|file|label|link|name)(s?)\b",
                                             r"requirement \1\2"),
    (r"\bgeneric feature(s?)\b",             r"generic requirement\1"),
    (r"\b(names|links|asks for|proves) a feature\b", r"\1 a requirement"),
    (r"\bof a feature\b",                    "of a requirement"),
    (r"\bfeature\(s\)",                      "requirement(s)"),
    (r"\bwithout a feature\b",               "without a requirement"),
    (r"\bevery feature once\b",              "every requirement once"),
    (r"\bnone of the features\b",            "none of the requirements"),
    (r"\blink features\b",                   "link requirements"),
    (r"\ba feature( retired| \"$|\s+never)", r"a requirement\1"),
    (r"\bfeature retired\b",                 "requirement retired"),
    (r"\b(write|name) the feature\b",        r"\1 the requirement"),
    (r"NOTE  feature '",                     "NOTE  requirement '"),
    (r"\blabels are the feature \"",          "labels are the requirement \""),
]

_SPELLING = [(re.compile(p), r) for p, r in SPELLING_RULE_LIST]
_PHRASE   = [(re.compile(p), r) for p, r in PHRASE_RULE_LIST]

EXCLUDED_RE = re.compile(
    r"^adm/WORK/|(^|/)RATIONALE[^/]*$|(^|/)DISCUSSIONS[^/]*$|^doc/OLD/"
    r"|(^|/)BOOK/[^/]*\.csv$|^LICENSES?/"
    r"|^HWUT_ROOT/RETIRED_REQUIREMENTS/|^HWUT_ROOT/RETIRED_FEATURES/"
    r"|^auxiliary/requirement_spelling\.py$|^adm/rename_requirements\.py$"
    r"|^services/_renamed_face\.sh$"
    r"|^services/lib/features/TEST/GOOD/test-faces\.py--old\.txt$"
    r"|\.(png|jpg|jpeg|gif|eps|svg|pdf|ico|gz|zip|xz|whl|mp4|ttf|otf|woff2?)$")
OLD_SHIM_RE = re.compile(r"^bin/(%s)$" % "|".join(
    re.escape(each) for each in OLD_FACE_DB))


#  THE TEXTS OF hwut's OWN REQUIREMENT TREE take the spellings alone:
#  what they name changed its name; their prose is the tree's (T-4).
SPELLING_ONLY_RE = re.compile(r"^HWUT_ROOT/(REQUIREMENTS|FEATURES)/")


def renamed(text, spelling_only_f=False):
    """
    RETURN: str, 'text' with every spelling rule applied, in order, then
            every phrase rule -- unless 'spelling_only_f'.
    """
    for regex, replacement in _SPELLING + ([] if spelling_only_f
                                           else _PHRASE):
        text = regex.sub(replacement, text)
    return text


def renamed_python(text):
    """
    RETURN: str, the Python source 'text' with the rules applied to its
            string literals and comments alone -- code untouched (T-1);
            'text' itself where it cannot be tokenized.
    """
    try:
        token_list = list(tokenize.generate_tokens(io.StringIO(text).readline))
    except (tokenize.TokenError, SyntaxError, IndentationError):
        return text
    kind_set = {tokenize.STRING, tokenize.COMMENT}
    for name in ("FSTRING_MIDDLE", "TSTRING_MIDDLE"):
        if hasattr(tokenize, name): kind_set.add(getattr(tokenize, name))
    line_list = text.splitlines(keepends=True)
    offset = [0]
    for line in line_list: offset.append(offset[-1] + len(line))
    span_list = []
    for token in token_list:
        if token.type not in kind_set: continue
        begin = offset[token.start[0] - 1] + token.start[1]
        end   = offset[token.end[0] - 1] + token.end[1]
        span_list.append((begin, end))
    for begin, end in reversed(span_list):
        piece = text[begin:end]
        new   = renamed(piece)
        if new != piece: text = text[:begin] + new + text[end:]
    return text


def file_list(top):
    """
    RETURN: list of str, the files below 'top' that git tracks, and those
            it does not track and does not ignore (a later base may hold
            files of bundles not yet committed), relative, '/' between.
    """
    done = subprocess.run(["git", "-C", top, "ls-files", "-z", "--cached",
                           "--others", "--exclude-standard", "."],
                          capture_output=True, text=True, check=True)
    return sorted(set(p for p in done.stdout.split("\0")
                      if p and os.path.isfile(os.path.join(top, p))))


def moved_path(path):
    """RETURN: str, where 'path' moves to; 'path' where it stays."""
    for regex, replacement in PATH_RULE_LIST:
        path = regex.sub(replacement, path)
    return path


def git_tracked_f(top, path):
    """RETURN: True, git tracks 'path' below 'top'; False else."""
    return subprocess.run(["git", "-C", top, "ls-files", "--error-unmatch",
                           "--", path], capture_output=True).returncode == 0


def move(top, old, new, dry_f):
    """Moves 'old' to 'new' below 'top' -- 'git mv' where git tracks it."""
    print("MOVE    %s -> %s" % (old, new))
    if dry_f: return
    os.makedirs(os.path.dirname(os.path.join(top, new)) or top, exist_ok=True)
    if git_tracked_f(top, old):
        subprocess.run(["git", "-C", top, "mv", "--", old, new], check=True)
    else:
        os.replace(os.path.join(top, old), os.path.join(top, new))
    #  A DIRECTORY THE MOVE EMPTIED GOES WITH IT: no old name stays behind.
    directory = os.path.dirname(os.path.join(top, old))
    while directory != top and not os.listdir(directory):
        os.rmdir(directory)
        directory = os.path.dirname(directory)


def rewritten(top, path, dry_f):
    """
    RETURN: True, the text of 'path' changed (or would, with 'dry_f');
            False, it holds nothing to change, is excluded, or no text.
    """
    if EXCLUDED_RE.search(path) or OLD_SHIM_RE.search(path): return False
    full = os.path.join(top, path)
    with open(full, "rb") as handle:
        data = handle.read()
    if b"\0" in data: return False
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return False
    new = renamed_python(text) if path.endswith(".py") \
          else renamed(text, SPELLING_ONLY_RE.search(path) is not None)
    if new == text: return False
    print("CHANGE  %s" % path)
    if not dry_f:
        with open(full, "w", encoding="utf-8", newline="") as handle:
            handle.write(new)
    return True


OLD_SHIM_TEXT = """\
#! /bin/sh
# SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
# THE OLD NAME OF '%(new)s' (intend/64 T-2): refused, naming the new one.
HERE=$(dirname "$(readlink -f "$0")")
exec sh "$HERE/../services/_renamed_face.sh" %(old)s %(new)s
"""


def old_shims(top, dry_f):
    """Writes the shims of the old faces that refuse (T-2) where none
    stands."""
    for old, new in OLD_FACE_DB.items():
        path = os.path.join(top, "bin", old)
        text = OLD_SHIM_TEXT % {"old": old, "new": new}
        try:
            with open(path, encoding="utf-8") as handle:
                if handle.read() == text: continue
        except OSError:
            pass
        print("SHIM    bin/%s" % old)
        if dry_f: continue
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.chmod(path, 0o755)


def main(argv):
    """RETURN: int, 0 -- the tree renamed (or named, with '--dry'); 2 the
    command line means nothing."""
    dry_f = "--dry" in argv
    rest  = [each for each in argv if each != "--dry"]
    if len(rest) > 1 or any(each.startswith("-") for each in rest):
        print("usage: rename_requirements.py [--dry] [<hwut directory>]")
        return 2
    top = os.path.abspath(rest[0] if rest else
                          os.path.join(os.path.dirname(__file__), ".."))
    path_list = file_list(top)
    for path in path_list:
        if OLD_SHIM_RE.search(path) and os.path.isfile(
               os.path.join(top, moved_path(path))):
            continue                     # a shim of an earlier run
        new = moved_path(path)
        if new != path: move(top, path, new, dry_f)
    change_n = sum(rewritten(top, path, dry_f)
                   for path in (path_list if dry_f else file_list(top)))
    old_shims(top, dry_f)
    print("%i file(s) %s" % (change_n, "would change" if dry_f
                             else "changed"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
