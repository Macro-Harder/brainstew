"""Regression tests: the slug form stands as stated, lower case
letters, digits, and hyphens in the plain ASCII form, so a page
that can never be named in the log draws SL01 at the door
instead of passing the slug rule and failing only the log
naming scan. The five measured Unicode names, a sources entry
naming one, and the NFC and NFD spellings of one visible name
are each refused by the slug rule."""

import unicodedata

MEASURED_NAMES = (
    "caf\u00e9",
    "a\u00b2",
    "\u00dfa",
    "a\u0661\u0662",
    "\uff41\uff42",
)

PAGE = (
    "---\ntitle: Alpha\ntype: concept\nsummary: Alpha summary\n"
    "sources: [{sources}]\nupdated: 2026-01-15\n---\nBody.\n"
)


def test_measured_unicode_names_are_not_slugs():
    from brainstew.frontmatter import is_slug

    for name in MEASURED_NAMES:
        assert is_slug(name) is False, name


def test_plain_slug_form_still_stands():
    from brainstew.frontmatter import is_slug

    assert is_slug("river-ferry-2") is True
    assert is_slug("a") is True
    assert is_slug("River") is False
    assert is_slug("-river") is False
    assert is_slug("river-") is False
    assert is_slug("2river") is False


def test_sources_entry_naming_unicode_slug_faults():
    from brainstew.frontmatter import Faulted, parse_frontmatter

    result = parse_frontmatter(PAGE.format(sources="caf\u00e9"))
    assert isinstance(result, Faulted)
    assert any(
        "slug pattern" in finding.fault_text for finding in result.findings
    )


def test_nfc_and_nfd_spellings_cannot_stand_as_two_pages(tmp_path):
    from brainstew.frontmatter import is_slug
    from brainstew.pages import discover_pages

    root = tmp_path / "kit"
    wiki = root / "wiki"
    (wiki / "concepts").mkdir(parents=True)
    (root / "AGENTS.md").write_text("# Test Wiki\n", encoding="utf-8")
    (wiki / "index.md").write_text("# Test Wiki\n", encoding="utf-8")
    (wiki / "log.md").write_text("", encoding="utf-8")
    nfc = unicodedata.normalize("NFC", "caf\u00e9")
    nfd = unicodedata.normalize("NFD", "caf\u00e9")
    assert nfc != nfd
    for name in (nfc, nfd):
        (wiki / "concepts" / (name + ".md")).write_text(
            PAGE.format(sources=""), encoding="utf-8"
        )
    page_set = discover_pages(root)
    assert len(page_set.pages) == 2
    # Neither spelling passes the slug rule, so neither stands
    # as a valid page and each draws SL01 in lint.
    assert all(is_slug(page.slug) is False for page in page_set.pages)
