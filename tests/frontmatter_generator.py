"""Sealed frontmatter parser generator, Step 13, plan section 11.1.

Slice: S-02 frontmatter harness (AC-9 harness row). Written by
brainstew-build-02, Write tests member 2.

Generates valid page files under the brief section 5.3 grammar, and
declares the field mapping each generated page must parse to, so the
property tests of tests/test_properties.py (FM-P1, FM-P2) can compare
a product parse against the declaration and against the oracle at
tests/frontmatter_oracle.py.

Seeds: only 1701 and 1702, as recorded in tests/fixture-seeds.md
(frontmatter generator list, plan section 2.2). No other seed is used
by this module, and no run may pass it another seed.

The generator is test material only. It imports no product module.
"""

import random
from datetime import date, timedelta

SEEDS = (1701, 1702)

WORDS = (
    "harbour", "timetable", "lantern", "meadow", "quarry", "saddle",
    "tundra", "velvet", "walnut", "zephyr", "cobble", "drift",
    "estuary", "fathom", "glacier", "heron", "inkwell", "jetty",
    "keel", "lagoon", "mooring", "narrows", "outfall", "pontoon",
)
PAGE_TYPES = ("source", "entity", "concept", "synthesis")
SLUG_PARTS = (
    "river", "ferry", "harbour", "lantern", "meadow", "quarry",
    "jetty", "lagoon", "mooring", "estuary", "cobble", "drift",
)


def _slug(rng, index):
    return "%s-%s-%d" % (rng.choice(SLUG_PARTS), rng.choice(SLUG_PARTS), index)


def _real_date(rng):
    base = date(2024, 1, 1)
    return base + timedelta(days=rng.randrange(0, 1000))


def _render_scalar(value):
    """Render one scalar under the brief section 5.3 quoting rule."""
    needs_quote = (
        ": " in value
        or value.startswith(" ")
        or value.endswith(" ")
        or value.startswith('"')
    )
    if not needs_quote:
        return value
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return '"' + escaped + '"'


def _render_list(values):
    if not values:
        return "[]"
    return "[" + ", ".join(_render_scalar(item) for item in values) + "]"


def generate_case(rng, index):
    """Return one declared valid case as a dict.

    Keys: fields (the declared mapping, lists as lists of str, the
    other values as str), body (str), text (the full page file text),
    data (the page file as UTF-8 bytes).
    """
    page_type = PAGE_TYPES[index % len(PAGE_TYPES)]
    title_word = rng.choice(WORDS)
    style = index % 5
    if style == 0:
        title = "Notes on: the %s" % title_word
    elif style == 1:
        title = "A plain, comma carrying %s title" % title_word
    elif style == 2:
        title = "The keeper's %s record" % title_word
    elif style == 3:
        title = ' "Quoted %s" opening' % title_word
    else:
        title = "The %s at dawn" % title_word
    summary_word = rng.choice(WORDS)
    if style == 0:
        summary = "Summary with: a colon and the %s" % summary_word
    elif style == 1:
        summary = "One line, with comma, about the %s" % summary_word
    else:
        summary = "One line about the %s" % summary_word
    if page_type == "source":
        sources = ["raw/%s-%d.txt" % (rng.choice(SLUG_PARTS), index)]
        if index % 7 == 3:
            sources.append("raw/extra-%d.txt" % index)
    elif page_type == "synthesis":
        sources = [_slug(rng, index + 41)]
    elif index % 4 == 0:
        sources = []
    else:
        sources = [_slug(rng, index + 7)]
        if index % 6 == 2:
            sources.append(_slug(rng, index + 8))
    updated = _real_date(rng).isoformat()
    fields = {
        "title": title,
        "type": page_type,
        "summary": summary,
        "sources": sources,
        "updated": updated,
    }
    lines = [
        "---",
        "title: " + _render_scalar(title),
        "type: " + page_type,
        "summary: " + _render_scalar(summary),
        "sources: " + _render_list(sources),
        "updated: " + updated,
    ]
    if index % 3 != 2:
        tags = ["tag-%s" % rng.choice(WORDS)]
        if index % 5 == 1:
            tags.append("second-tag")
        fields["tags"] = tags
        lines.append("tags: " + _render_list(tags))
    lines.append("---")
    body = "Body text about the %s, kept outside the mapping.\n" % rng.choice(WORDS)
    if index % 4 == 1:
        body += "A second body line naming the %s.\n" % rng.choice(WORDS)
    text = "\n".join(lines) + "\n" + body
    return {"fields": fields, "body": body, "text": text, "data": text.encode("utf-8")}


def generate_cases(seed, count):
    """Return count declared valid cases for one recorded seed."""
    if seed not in SEEDS:
        raise ValueError("seed %r is not in the recorded frontmatter generator list" % (seed,))
    rng = random.Random(seed)
    return [generate_case(rng, index) for index in range(count)]


def declared_mapping(case):
    """The field mapping a product parse of case must return."""
    return case["fields"]
