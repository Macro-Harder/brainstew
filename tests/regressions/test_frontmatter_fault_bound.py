"""Regression tests: frontmatter fault excerpts carry the bound
the log and index parsers already carry. A header key of
500,000 characters, a long sources entry, and a long tag entry
each make a bounded fault line, never a line that grows with
the damage."""

LONG = "K" * 500000

BASE = (
    "---\ntitle: Alpha\ntype: concept\nsummary: Alpha summary\n"
    "sources: [{sources}]\nupdated: 2026-01-15\n{extra}---\nBody.\n"
)


def fault_texts(result):
    return [finding.fault_text for finding in result.findings]


def test_long_unknown_key_makes_bounded_fault_line():
    from brainstew.frontmatter import Faulted, parse_frontmatter

    text = BASE.format(sources="", extra=LONG + ": value\n")
    result = parse_frontmatter(text)
    assert isinstance(result, Faulted)
    assert fault_texts(result)
    assert all(len(item) <= 210 for item in fault_texts(result))


def test_long_sources_entry_makes_bounded_fault_line():
    from brainstew.frontmatter import Faulted, parse_frontmatter

    result = parse_frontmatter(BASE.format(sources=LONG, extra=""))
    assert isinstance(result, Faulted)
    assert all(len(item) <= 210 for item in fault_texts(result))


def test_long_tag_entry_makes_bounded_fault_line():
    from brainstew.frontmatter import Faulted, parse_frontmatter

    text = BASE.format(sources="", extra="tags: [" + LONG + "]\n")
    result = parse_frontmatter(text)
    assert isinstance(result, Faulted)
    assert all(len(item) <= 210 for item in fault_texts(result))


def test_short_fault_text_stands_whole():
    from brainstew.frontmatter import Faulted, parse_frontmatter

    text = BASE.format(sources="", extra="bogus: value\n")
    result = parse_frontmatter(text)
    assert isinstance(result, Faulted)
    assert any("bogus" in item for item in fault_texts(result))
