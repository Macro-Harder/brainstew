"""Regression tests: the stated frontmatter shape rules stand
enforced. An empty title, an empty summary, fields out of the
stated order title, type, summary, sources, updated, tags, and
duplicate sources or tags entries each draw a named finding
instead of standing clean."""

FIELDS = (
    ("title", "Alpha"),
    ("type", "concept"),
    ("summary", "Alpha summary"),
    ("sources", "[beta]"),
    ("updated", "2026-01-15"),
)


def page_text(fields):
    lines = ["---"]
    lines.extend(key + ": " + value for key, value in fields)
    lines.append("---")
    lines.append("Body.")
    return "\n".join(lines) + "\n"


def with_field(key, value):
    return tuple((k, value if k == key else v) for k, v in FIELDS)


def fault_texts(result):
    return [finding.fault_text for finding in result.findings]


def test_empty_title_draws_named_finding():
    from brainstew.frontmatter import Faulted, parse_frontmatter

    for value in ("", '""', '"   "'):
        result = parse_frontmatter(page_text(with_field("title", value)))
        assert isinstance(result, Faulted), value
        assert any("title" in item for item in fault_texts(result))


def test_empty_summary_draws_named_finding():
    from brainstew.frontmatter import Faulted, parse_frontmatter

    for value in ("", '""', '"   "'):
        result = parse_frontmatter(page_text(with_field("summary", value)))
        assert isinstance(result, Faulted), value
        assert any("summary" in item for item in fault_texts(result))


def test_fields_out_of_stated_order_draw_named_finding():
    from brainstew.frontmatter import Faulted, parse_frontmatter

    result = parse_frontmatter(page_text(tuple(reversed(FIELDS))))
    assert isinstance(result, Faulted)
    assert any("order" in item for item in fault_texts(result))
    tags_early = FIELDS[:4] + (("tags", "[x]"), FIELDS[4])
    result = parse_frontmatter(page_text(tags_early))
    assert isinstance(result, Faulted)
    assert any("order" in item for item in fault_texts(result))


def test_duplicate_sources_and_tags_draw_named_findings():
    from brainstew.frontmatter import Faulted, parse_frontmatter

    fields = with_field("sources", "[beta, beta]") + (("tags", "[x, x]"),)
    result = parse_frontmatter(page_text(fields))
    assert isinstance(result, Faulted)
    texts = fault_texts(result)
    assert any("duplicate" in item and "sources" in item for item in texts)
    assert any("duplicate" in item and "tags" in item for item in texts)


def test_stated_shape_still_parses():
    from brainstew.frontmatter import Parsed, parse_frontmatter

    fields = FIELDS + (("tags", "[x, y]"),)
    result = parse_frontmatter(page_text(fields))
    assert isinstance(result, Parsed)
