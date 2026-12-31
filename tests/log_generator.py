"""Sealed log grammar generator, Step 13, plan section 11.1.

Slice: S-05 log harness (AC-12 harness row). Written by
brainstew-build-02, Write tests member 2.

Generates valid log files under the brief section 5.4 grammar, and
declares the entry sequence each generated log must parse to, so the
property tests of tests/test_properties.py (LG-P1, LG-P2) can compare
a product parse against the declaration and against the oracle at
tests/log_oracle.py.

Seeds: only 1801 and 1802, as recorded in tests/fixture-seeds.md
(log grammar generator list, plan section 2.2). No other seed is used
by this module, and no run may pass it another seed.

The generator is test material only. It imports no product module.
"""

import random
from datetime import date, timedelta

SEEDS = (1801, 1802)

OPERATIONS = ("ingest", "query", "lint")
WORDS = (
    "harbour", "timetable", "lantern", "meadow", "quarry", "saddle",
    "tundra", "velvet", "walnut", "zephyr", "cobble", "drift",
    "estuary", "fathom", "glacier", "heron", "inkwell", "jetty",
)
SLUG_PARTS = (
    "river", "ferry", "harbour", "lantern", "meadow", "quarry",
    "jetty", "lagoon", "mooring", "estuary", "cobble", "drift",
)


def _entry(rng, entry_date, index):
    op = OPERATIONS[index % len(OPERATIONS)]
    title = "The %s operation %d" % (rng.choice(WORDS), index)
    body_lines = [
        "- Read the %s page." % rng.choice(SLUG_PARTS),
        "- Updated the %s page." % rng.choice(SLUG_PARTS),
    ]
    if index % 4 == 3:
        body_lines.append("- Wrote one note about the %s." % rng.choice(WORDS))
    heading = "## [%s] %s | %s" % (entry_date.isoformat(), op, title)
    return {
        "date": entry_date.isoformat(),
        "op": op,
        "title": title,
        "heading_line": heading,
        "body_lines": body_lines,
    }


def generate_case(rng, index):
    """Return one declared valid case as a dict.

    Keys: entries (the declared entries, in file order, each a dict
    with date, op, title, heading_line, body_lines), text (the full
    log file text), data (the log file as UTF-8 bytes).
    Entry dates are non-decreasing in file order, equal dates allowed,
    as the brief section 5.4 grammar requires.
    """
    count = 1 + (index % 4)
    day = date(2024, 1, 1) + timedelta(days=rng.randrange(0, 300))
    entries = []
    for offset in range(count):
        if offset and offset % 2 == 0:
            day = day + timedelta(days=rng.randrange(0, 3))
        entries.append(_entry(rng, day, index * 10 + offset))
    blocks = []
    for entry in entries:
        blocks.append("\n".join([entry["heading_line"]] + entry["body_lines"]))
    text = "\n\n".join(blocks) + "\n"
    return {"entries": entries, "text": text, "data": text.encode("utf-8")}


def generate_cases(seed, count):
    """Return count declared valid cases for one recorded seed."""
    if seed not in SEEDS:
        raise ValueError("seed %r is not in the recorded log grammar generator list" % (seed,))
    rng = random.Random(seed)
    return [generate_case(rng, index) for index in range(count)]


def declared_entries(case):
    """The entry sequence a product parse of case must return."""
    return case["entries"]


def append_form(entry):
    """The OP-5 append form of one entry: its heading and bullet
    lines as one text, ending with a newline, as brief section 11
    OP-5 and plan section 11.1 state for the appended entry case."""
    return "\n".join([entry["heading_line"]] + entry["body_lines"]) + "\n"
