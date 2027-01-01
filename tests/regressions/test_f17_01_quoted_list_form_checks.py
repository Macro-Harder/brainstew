"""Regression: double-quoted list items skip the FM02 form checks.

In brainstew/frontmatter.py the later checks
applied the raw path form, the slug form, and the tag form only
where a list item was not written double-quoted (the was_quoted
guard in _later_checks). The stated frontmatter form holds those
forms for every entry, and tests/frontmatter_oracle.py applies
them to every value in the list with no quoting exception.
"""

from brainstew.frontmatter import Faulted, Parsed, parse_frontmatter


def page(sources, kind="entity", tags=None):
    lines = [
        "---",
        "title: A Page",
        "type: " + kind,
        "summary: A summary in one line.",
        "sources: " + sources,
        "updated: 2026-01-02",
    ]
    if tags is not None:
        lines.append("tags: " + tags)
    lines.append("---")
    lines.append("")
    lines.append("Body text.")
    return "\n".join(lines) + "\n"


def codes(result):
    return [finding.code.value for finding in result.findings]


def test_quoted_sources_entry_outside_the_slug_form_is_fm02():
    result = parse_frontmatter(page('["River-Ferry"]'))
    assert isinstance(result, Faulted), result
    assert "FM02" in codes(result), codes(result)


def test_quoted_sources_entry_with_spaces_outside_the_slug_form_is_fm02():
    result = parse_frontmatter(page('["not a slug"]'))
    assert isinstance(result, Faulted), result
    assert "FM02" in codes(result), codes(result)


def test_quoted_raw_path_outside_the_raw_path_form_is_fm02():
    result = parse_frontmatter(page('["raw/bad name.txt"]', kind="source"))
    assert isinstance(result, Faulted), result
    assert "FM02" in codes(result), codes(result)


def test_quoted_tag_outside_the_tag_form_is_fm02():
    result = parse_frontmatter(page("[]", tags='["Bad Tag"]'))
    assert isinstance(result, Faulted), result
    assert "FM02" in codes(result), codes(result)


def test_quoted_items_inside_their_forms_still_parse():
    entity = parse_frontmatter(page('["river-ferry"]', tags='["river"]'))
    assert isinstance(entity, Parsed), entity
    assert entity.sources == ("river-ferry",)
    assert entity.tags == ("river",)
    source = parse_frontmatter(page('["raw/river.txt"]', kind="source"))
    assert isinstance(source, Parsed), source
    assert source.sources == ("raw/river.txt",)
