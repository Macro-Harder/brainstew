"""Shipped text in the whole tracked tree is self contained.

No tracked text file points at material that does not ship with
the product, and none names the people, papers, or registers
behind the work. Live rules stand stated in the text itself.
Workflow step references in the shipped workflow texts are
product text and stand; build step references in code and tests
do not. Tracked filenames are shipped text too: a tracked path
must name the behaviour it holds, never a register, finding, or
build step token. Product finding codes are product vocabulary
and stand in a filename as they stand in the text.
"""

import re
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SWEEP_FILES = {
    "tests/regressions/test_assembly_text_references.py",
    "tests/regressions/test_shipped_text_references.py",
    "tests/regressions/test_frontmatter_pages_text_references.py",
}
TEXT_SUFFIXES = {".py", ".md", ".toml", ".yml", ".yaml", ".txt", ""}
BANNED = (
    "DES" + "IGN-",
    "rec" + "ords/",
    "ST" + "EP-",
    "brainstew-" + "build-",
    "brainstew-" + "fix-",
    "brainstew-" + "audit-",
    "brainstew-" + "pm-",
    "brief" + " section",
    "plan" + " section",
    "plan" + " opening",
    "FIX" + "19-",
    "DQ" + "19-",
    "sea" + "led",
    "seal" + ".json",
    "evidence/" + "quality",
    "bp" + "-2",
    "Broken " + "revision",
    "J" + "-06",
    "this " + "step",
    "pre " + "cure",
    "Brea" + "ker",
    "regis" + "ter",
)
BANNED_PATTERNS = (
    r"\bopening \d+",
    r"\bR15-\d+",
    r"\bAC-\d+",
    r"\bOP-\d+",
    r"\bF1[67]-\d+",
    r"\bR-0\d\b",
    r"\bSlice S-\d+",
    r"\bRF-\d+",
    r"\bS13-\d+",
    r"\bQ-F\d+-\d+",
    r"\bDQ-[A-Z]+-\d+",
    r"def test_(?:ac|r15|f16|f17)\d",
    r"\bthe brief\b",
    r"\bbrief \d",
    r"\bthe the\b",
    r"\bbuild head [0-9a-f]{7,}\b",
)
CODE_STEP_PATTERN = r"\bStep \d+"
FILENAME_PATTERNS = (
    r"(?:^|[/_.\-])(?:" + "fix" + r"|" + "step" + r")\d+(?:[/_.\-]|$)",
    r"(?:^|[/_.\-])f1[67][_\-]\d+(?:[/_.\-]|$)",
    r"(?:^|[/_.\-])r15[_\-]\d+(?:[/_.\-]|$)",
    r"(?:^|[/_.\-])" + "oc" + r"\d+(?:[/_.\-]|$)",
    r"(?:^|[/_.\-])(?:ac|op|rf|s13)[_\-]\d+(?:[/_.\-]|$)",
    r"(?:^|[/_.\-])dq\d+[_\-]\d+(?:[/_.\-]|$)",
    r"(?:^|[/_.\-])brainstew[_\-](?:build|fix|audit|pm)[_\-]\d+",
    r"(?:^|[/_.\-])" + "regis" + r"ter(?:[/_.\-]|$)",
    r"(?:^|[/_.\-])" + "des" + r"ign[_\-]",
    r"(?:^|[/_.\-])" + "rec" + r"ords[/_.\-]",
)


SHIPPED_ROOTS = ("brainstew", "tests", "wiki", "raw", ".agents", ".github")


def tracked_text_files():
    candidates = [path for path in sorted(REPO_ROOT.iterdir()) if path.is_file()]
    for root_name in SHIPPED_ROOTS:
        candidates.extend(sorted((REPO_ROOT / root_name).rglob("*")))
    for path in candidates:
        if not path.is_file():
            continue
        rel = path.relative_to(REPO_ROOT).as_posix()
        if "__pycache__" in rel:
            continue
        if rel in SWEEP_FILES or path.suffix not in TEXT_SUFFIXES:
            continue
        yield rel, path


def test_tracked_text_carries_no_unshipped_references():
    hits = []
    for rel, path in tracked_text_files():
        text = path.read_text(encoding="utf-8")
        for number, line in enumerate(text.splitlines(), start=1):
            for banned in BANNED:
                if banned.lower() in line.lower():
                    hits.append(rel + ":" + str(number) + ": " + line.strip())
            for pattern in BANNED_PATTERNS:
                if re.search(pattern, line):
                    hits.append(rel + ":" + str(number) + ": " + line.strip())
            if rel.startswith(("brainstew/", "tests/")):
                if re.search(CODE_STEP_PATTERN, line):
                    hits.append(rel + ":" + str(number) + ": " + line.strip())
    assert hits == [], "\n".join(hits)


def tracked_filenames():
    if (REPO_ROOT / ".git").exists():
        result = subprocess.run(
            ["git", "ls-files"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode == 0:
            return [line for line in result.stdout.splitlines() if line]
    names = []
    candidates = [path for path in sorted(REPO_ROOT.iterdir()) if path.is_file()]
    for root_name in SHIPPED_ROOTS:
        candidates.extend(sorted((REPO_ROOT / root_name).rglob("*")))
    for path in candidates:
        if not path.is_file():
            continue
        rel = path.relative_to(REPO_ROOT).as_posix()
        if "__pycache__" in rel:
            continue
        names.append(rel)
    return sorted(set(names))


def test_tracked_filenames_carry_no_register_tokens():
    hits = []
    for name in tracked_filenames():
        for pattern in FILENAME_PATTERNS:
            if re.search(pattern, name, flags=re.IGNORECASE):
                hits.append(name)
                break
    assert hits == [], "\n".join(hits)
