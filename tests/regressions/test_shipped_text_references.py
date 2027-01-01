"""Shipped text in the lint, log, and search areas is self contained.

The product modules and their contract tests must not point at
material that does not ship with the product, and must not name
the people or papers behind the work. Live rules stand stated in
the text itself.
"""

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TARGETS = (
    "brainstew/lint.py",
    "brainstew/log.py",
    "tests/test_lint.py",
    "tests/test_search.py",
)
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
    "fixture" + "-seeds",
    "AN" + "-09",
    "IM" + "-04",
    "RF" + "-",
)
BANNED_PATTERNS = (
    r"\bopening \d+",
    r"\bStep \d+",
    r"\bR15-\d+",
    r"\bAC-\d+",
    r"\bOP-\d+",
    r"\bSlice S-\d+",
)


def test_shipped_text_carries_no_unshipped_references():
    hits = []
    for name in TARGETS:
        text = (REPO_ROOT / name).read_text(encoding="utf-8")
        for number, line in enumerate(text.splitlines(), start=1):
            for banned in BANNED:
                if banned.lower() in line.lower():
                    hits.append(name + ":" + str(number) + ": " + line.strip())
            for pattern in BANNED_PATTERNS:
                if re.search(pattern, line):
                    hits.append(name + ":" + str(number) + ": " + line.strip())
    assert hits == [], "\n".join(hits)
