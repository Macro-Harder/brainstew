"""Slice S-02, frontmatter grammar. AC-9.

Covers, from DESIGN-BRIEF.md section 5.3 and DESIGN-PLAN.md sections
3.1, 3.2, and opening 4: every frontmatter finding code (FM01, FM02)
and its boundary, the field set, the quoting rule, the raw path form,
the slug form, and the calendar date rule. Valid forms are accepted at
the data-shape level: parse_frontmatter returns the Parsed variant of
FrontmatterResult, and a grammar fault returns the Faulted variant
holding Finding values, raising nothing.

The frontmatter and page form family generator stands in this file.
Its seed list is the recorded list of plan section 2.2, written in
tests/fixture-seeds.md by the fixture seeds act: 1101, 1102, 1103.
No seed outside that list is used here.

Product modules are imported inside test bodies, never at module
level, so this file collects cleanly while the product does not exist
and every failure is attributable to the missing product alone.
"""

import dataclasses
import datetime
import random

import pytest


SEEDS_FRONTMATTER_PAGE_FORM = (1101, 1102, 1103)

BASE_FIELDS = (
    ("title", "River Ferry"),
    ("type", "source"),
    ("summary", "A ferry crossing, in brief"),
    ("sources", "[raw/river-ferry.txt]"),
    ("updated", "2026-01-15"),
)


def page_text(fields, body="Body text.\n", prefix="", fence="---"):
    lines = [prefix + fence]
    for key, value in fields:
        lines.append(key + ": " + value)
    lines.append(fence)
    return "\n".join(lines) + "\n" + body


def with_field(key, value):
    return tuple(
        (k, value if k == key else v) for k, v in BASE_FIELDS
    )


def without_field(key):
    return tuple((k, v) for k, v in BASE_FIELDS if k != key)


def variant_name(result):
    return type(result).__name__


def payload_fields(result):
    """Return the dataclass field values of a result variant as a dict."""
    if dataclasses.is_dataclass(result):
        return {f.name: getattr(result, f.name) for f in dataclasses.fields(result)}
    return {}


def parsed_values(result):
    """Extract the parsed field values from a Parsed result, in any of
    the forms plan section 3.2 allows: fields held directly on the
    variant, or held in one mapping or record value on the variant."""
    direct = payload_fields(result)
    if "title" in direct:
        return direct
    for value in direct.values():
        if isinstance(value, dict) and "title" in value:
            return value
        if dataclasses.is_dataclass(value):
            inner = payload_fields(value)
            if "title" in inner:
                return inner
    raise AssertionError("Parsed result holds no reachable field values")


def fault_codes(result):
    """Extract the finding codes, as names, from a Faulted result."""
    codes = []
    for value in payload_fields(result).values():
        if isinstance(value, tuple):
            for item in value:
                code = getattr(item, "code", None)
                if code is not None:
                    codes.append(getattr(code, "name", code))
    return codes


def parse(text):
    from brainstew.frontmatter import parse_frontmatter

    return parse_frontmatter(text)


# ---------------------------------------------------------------------
# Calendar date rule: validate_date, the one shared validator
# (plan opening 7). A real calendar date in YYYY-MM-DD form parses;
# every other text returns None.
# ---------------------------------------------------------------------


@pytest.mark.parametrize(
    "text,expected",
    [
        ("2026-01-15", datetime.date(2026, 1, 15)),
        ("2024-02-29", datetime.date(2024, 2, 29)),
        ("2000-02-29", datetime.date(2000, 2, 29)),
        ("2026-12-31", datetime.date(2026, 12, 31)),
        ("0001-01-01", datetime.date(1, 1, 1)),
    ],
)
def test_validate_date_accepts_real_calendar_dates(text, expected):
    from brainstew.frontmatter import validate_date

    assert validate_date(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "2023-02-29",  # not a leap year
        "1900-02-29",  # century year, not a leap year
        "2026-02-30",
        "2026-04-31",
        "2026-13-01",
        "2026-00-10",
        "2026-01-00",
        "2026-01-32",
        "2026-1-15",  # not the YYYY-MM-DD form
        "2026-01-5",
        "26-01-15",
        "2026/01/15",
        "20260115",
        "2026-01-15 ",  # trailing space is outside the form
        " 2026-01-15",
        "2026-01-15T00:00:00",
        "",
        "not-a-date",
    ],
)
def test_validate_date_rejects_non_dates_and_wrong_forms(text):
    from brainstew.frontmatter import validate_date

    assert validate_date(text) is None


# ---------------------------------------------------------------------
# Acceptances at the data-shape level (plan sections 3.1 and 3.2)
# ---------------------------------------------------------------------


def test_valid_page_parses_as_parsed_variant():
    result = parse(page_text(BASE_FIELDS))
    assert variant_name(result) == "Parsed"
    values = parsed_values(result)
    assert values["title"] == "River Ferry"
    assert values["summary"] == "A ferry crossing, in brief"
    assert values["updated"] == datetime.date(2026, 1, 15)
    assert tuple(values["sources"]) == ("raw/river-ferry.txt",)


def test_tags_optional_and_absent_tags_parse():
    result = parse(page_text(BASE_FIELDS))
    assert variant_name(result) == "Parsed"
    values = parsed_values(result)
    assert tuple(values.get("tags") or ()) == ()


def test_tags_present_parse_in_written_order():
    fields = BASE_FIELDS + (("tags", "[example, river-crossing, a1]"),)
    result = parse(page_text(fields))
    assert variant_name(result) == "Parsed"
    assert tuple(parsed_values(result)["tags"]) == (
        "example",
        "river-crossing",
        "a1",
    )


def test_plain_scalar_may_contain_commas():
    result = parse(page_text(with_field("summary", "One, two, and three")))
    assert variant_name(result) == "Parsed"
    assert parsed_values(result)["summary"] == "One, two, and three"


def test_plain_scalar_may_contain_an_apostrophe():
    result = parse(page_text(with_field("title", "The ferryman's log")))
    assert variant_name(result) == "Parsed"
    assert parsed_values(result)["title"] == "The ferryman's log"


def test_plain_scalar_may_contain_a_colon_not_followed_by_a_space():
    result = parse(page_text(with_field("title", "Ferry:the crossing")))
    assert variant_name(result) == "Parsed"
    assert parsed_values(result)["title"] == "Ferry:the crossing"


def test_double_quoted_scalar_may_contain_a_colon_and_a_space():
    result = parse(page_text(with_field("title", '"Ferry: the crossing"')))
    assert variant_name(result) == "Parsed"
    assert parsed_values(result)["title"] == "Ferry: the crossing"


def test_double_quoted_scalar_escapes_quote_and_backslash():
    fields = with_field("title", '"Say \\"hi\\" and \\\\ done"')
    result = parse(page_text(fields))
    assert variant_name(result) == "Parsed"
    assert parsed_values(result)["title"] == 'Say "hi" and \\ done'


def test_scalar_beginning_with_a_space_is_written_double_quoted():
    result = parse(page_text(with_field("summary", '" leading space"')))
    assert variant_name(result) == "Parsed"
    assert parsed_values(result)["summary"] == " leading space"


def test_scalar_ending_with_a_space_is_written_double_quoted():
    result = parse(page_text(with_field("summary", '"A ferry crossing "')))
    assert variant_name(result) == "Parsed"
    assert parsed_values(result)["summary"] == "A ferry crossing "


def test_list_item_escape_inside_double_quotes_is_resolved_after_split():
    fields = tuple(
        (k, "[alpha, \"beta\\\"gamma\", delta]" if k == "sources" else v)
        for k, v in with_field("type", "entity")
    )
    result = parse(page_text(fields))
    assert variant_name(result) == "Faulted"
    assert fault_codes(result) == ["FM02"]
    assert payload_fields(result)["findings"][0].fault_text == (
        'sources item fails the slug pattern: beta"gamma'
    )


def test_list_item_with_a_comma_inside_double_quotes_is_one_item():
    fields = tuple(
        (k, "[alpha, \"beta, gamma\", delta]" if k == "sources" else v)
        for k, v in with_field("type", "entity")
    )
    result = parse(page_text(fields))
    assert variant_name(result) == "Faulted"
    assert fault_codes(result) == ["FM02"]
    assert payload_fields(result)["findings"][0].fault_text == (
        "sources item fails the slug pattern: beta, gamma"
    )


def test_empty_list_form_parses_for_an_entity_page():
    fields = tuple(
        (k, "[]" if k == "sources" else v)
        for k, v in with_field("type", "entity")
    )
    result = parse(page_text(fields))
    assert variant_name(result) == "Parsed"
    assert tuple(parsed_values(result)["sources"]) == ()


def test_leading_byte_order_mark_is_stripped_and_never_a_fault():
    result = parse(page_text(BASE_FIELDS, prefix=chr(0xFEFF)))
    assert variant_name(result) == "Parsed"


def test_crlf_line_endings_read_as_one_line_ending():
    text = page_text(BASE_FIELDS).replace("\n", "\r\n")
    result = parse(text)
    assert variant_name(result) == "Parsed"
    assert parsed_values(result)["title"] == "River Ferry"


def test_cr_line_endings_read_as_one_line_ending():
    text = page_text(BASE_FIELDS).replace("\n", "\r")
    result = parse(text)
    assert variant_name(result) == "Parsed"
    assert parsed_values(result)["title"] == "River Ferry"


def test_fence_line_with_trailing_spaces_is_a_fence_line():
    text = page_text(BASE_FIELDS, fence="---   ")
    result = parse(text)
    assert variant_name(result) == "Parsed"


# ---------------------------------------------------------------------
# FM01: the block or the field does not stand (plan opening 4)
# ---------------------------------------------------------------------


def test_missing_opening_fence_is_fm01():
    text = "title: River Ferry\ntype: source\n---\nBody.\n"
    result = parse(text)
    assert variant_name(result) == "Faulted"
    assert "FM01" in fault_codes(result)


def test_unclosed_fence_is_fm01():
    lines = ["---"] + [k + ": " + v for k, v in BASE_FIELDS]
    result = parse("\n".join(lines) + "\nBody.\n")
    assert variant_name(result) == "Faulted"
    assert "FM01" in fault_codes(result)


def test_empty_text_is_fm01():
    result = parse("")
    assert variant_name(result) == "Faulted"
    assert "FM01" in fault_codes(result)


@pytest.mark.parametrize("key", ["title", "type", "summary", "sources", "updated"])
def test_missing_required_field_is_fm01(key):
    result = parse(page_text(without_field(key)))
    assert variant_name(result) == "Faulted"
    assert "FM01" in fault_codes(result)
    assert "FM02" not in fault_codes(result)


# ---------------------------------------------------------------------
# FM02: what stands is not valid (plan opening 4)
# ---------------------------------------------------------------------


def test_unknown_key_is_fm02():
    fields = BASE_FIELDS + (("owner", "someone"),)
    result = parse(page_text(fields))
    assert variant_name(result) == "Faulted"
    assert fault_codes(result) == ["FM02"]


def test_duplicate_key_is_fm02():
    fields = BASE_FIELDS + (("title", "Second Title"),)
    result = parse(page_text(fields))
    assert variant_name(result) == "Faulted"
    assert "FM02" in fault_codes(result)


def test_indented_frontmatter_line_is_fm02():
    lines = ["---", " title: River Ferry"] + [
        k + ": " + v for k, v in BASE_FIELDS if k != "title"
    ] + ["---"]
    result = parse("\n".join(lines) + "\nBody.\n")
    assert variant_name(result) == "Faulted"
    assert "FM02" in fault_codes(result)


def test_frontmatter_line_indented_with_a_tab_is_fm02():
    lines = ["---", "\ttitle: River Ferry"] + [
        k + ": " + v for k, v in BASE_FIELDS if k != "title"
    ] + ["---"]
    result = parse("\n".join(lines) + "\nBody.\n")
    assert variant_name(result) == "Faulted"
    assert "FM02" in fault_codes(result)


def test_line_without_a_colon_is_fm02():
    lines = ["---", "title River Ferry"] + [
        k + ": " + v for k, v in BASE_FIELDS if k != "title"
    ] + ["---"]
    result = parse("\n".join(lines) + "\nBody.\n")
    assert variant_name(result) == "Faulted"
    assert "FM02" in fault_codes(result)


@pytest.mark.parametrize(
    "bad_date", ["2023-02-29", "2026-02-30", "2026-13-01", "15-01-2026", "soon"]
)
def test_updated_value_not_a_real_calendar_date_is_fm02(bad_date):
    result = parse(page_text(with_field("updated", bad_date)))
    assert variant_name(result) == "Faulted"
    assert "FM02" in fault_codes(result)


# ---------------------------------------------------------------------
# Sources emptiness rules by page kind (brief section 5.3)
# ---------------------------------------------------------------------


def test_empty_sources_for_a_source_page_is_fm02():
    result = parse(page_text(with_field("sources", "[]")))
    assert variant_name(result) == "Faulted"
    assert "FM02" in fault_codes(result)


def test_empty_sources_for_a_synthesis_page_is_fm02():
    fields = tuple(
        (k, "[]" if k == "sources" else "synthesis" if k == "type" else v)
        for k, v in BASE_FIELDS
    )
    result = parse(page_text(fields))
    assert variant_name(result) == "Faulted"
    assert "FM02" in fault_codes(result)


@pytest.mark.parametrize("kind", ["entity", "concept"])
def test_empty_sources_permitted_for_entity_and_concept_pages(kind):
    fields = tuple(
        (k, "[]" if k == "sources" else kind if k == "type" else v)
        for k, v in BASE_FIELDS
    )
    result = parse(page_text(fields))
    assert variant_name(result) == "Parsed"


def test_nonempty_sources_for_a_synthesis_page_parse():
    fields = tuple(
        (k, "[river-ferry]" if k == "sources" else "synthesis" if k == "type" else v)
        for k, v in BASE_FIELDS
    )
    result = parse(page_text(fields))
    assert variant_name(result) == "Parsed"


# ---------------------------------------------------------------------
# Raw path form (brief section 5.3): raw/<name>, one path step, the
# stated character set, beginning with a letter or a digit, no space
# and no comma. A source page sources entry outside it is FM02.
# ---------------------------------------------------------------------


@pytest.mark.parametrize(
    "good", ["raw/river.txt", "raw/a", "raw/9lives.md", "raw/a-b_c.d.txt"]
)
def test_raw_path_form_accepted(good):
    result = parse(page_text(with_field("sources", "[" + good + "]")))
    assert variant_name(result) == "Parsed"


@pytest.mark.parametrize(
    "bad",
    [
        "raw/sub/river.txt",  # a further slash
        "raw/",  # no name
        "river.txt",  # no raw/ step
        "other/river.txt",  # a different first step
        "raw/-river.txt",  # begins with a hyphen
        "raw/.river.txt",  # begins with a dot
        "raw/has space.txt",  # a space
        "raw/has,comma.txt",  # a comma outside quotes
        "RAW/river.txt",  # the raw step is lower case
    ],
)
def test_sources_entry_outside_the_raw_path_form_is_fm02(bad):
    result = parse(page_text(with_field("sources", "[" + bad + "]")))
    assert variant_name(result) == "Faulted"
    assert "FM02" in fault_codes(result)


# ---------------------------------------------------------------------
# Slug form (brief section 5.3), exercised through the sources entries
# of non-source pages: a lower-case stem of letters, digits, and
# hyphens, beginning with a letter and ending with a letter or digit.
# ---------------------------------------------------------------------


@pytest.mark.parametrize("good", ["river-ferry", "a", "a1", "x-2-y"])
def test_slug_form_accepted_in_sources(good):
    fields = tuple(
        (k, "[" + good + "]" if k == "sources" else "entity" if k == "type" else v)
        for k, v in BASE_FIELDS
    )
    result = parse(page_text(fields))
    assert variant_name(result) == "Parsed"


@pytest.mark.parametrize(
    "bad",
    [
        "River-Ferry",  # upper case
        "9lives",  # begins with a digit
        "-river",  # begins with a hyphen
        "river-",  # ends with a hyphen
        "---",  # only hyphens
        "river_ferry",  # an underscore is outside the form
        "river ferry",  # a space
    ],
)
def test_sources_entry_outside_the_slug_form_is_fm02(bad):
    fields = tuple(
        (k, "[" + bad + "]" if k == "sources" else "entity" if k == "type" else v)
        for k, v in BASE_FIELDS
    )
    result = parse(page_text(fields))
    assert variant_name(result) == "Faulted"
    assert "FM02" in fault_codes(result)


# ---------------------------------------------------------------------
# Tag character form (brief section 5.3): a lower-case word of letters,
# digits, and hyphens, beginning with a letter. Outside it is FM02.
# ---------------------------------------------------------------------


@pytest.mark.parametrize("good", ["example", "a", "a1-b2", "river-crossing"])
def test_tag_form_accepted(good):
    fields = BASE_FIELDS + (("tags", "[" + good + "]"),)
    result = parse(page_text(fields))
    assert variant_name(result) == "Parsed"


@pytest.mark.parametrize(
    "bad", ["Example", "1tag", "-tag", "tag_name", "tag name", "tag.name"]
)
def test_tag_outside_its_character_form_is_fm02(bad):
    fields = BASE_FIELDS + (("tags", "[" + bad + "]"),)
    result = parse(page_text(fields))
    assert variant_name(result) == "Faulted"
    assert "FM02" in fault_codes(result)


# ---------------------------------------------------------------------
# Type field values (brief section 5.3): one of the four page kinds.
# ---------------------------------------------------------------------


@pytest.mark.parametrize("kind", ["source", "entity", "concept", "synthesis"])
def test_each_page_kind_value_parses(kind):
    sources = "[raw/river.txt]" if kind in ("source", "synthesis") else "[]"
    if kind == "synthesis":
        sources = "[river-ferry]"
    fields = tuple(
        (k, sources if k == "sources" else kind if k == "type" else v)
        for k, v in BASE_FIELDS
    )
    result = parse(page_text(fields))
    assert variant_name(result) == "Parsed"


def test_type_value_outside_the_four_kinds_is_fm02():
    result = parse(page_text(with_field("type", "journal")))
    assert variant_name(result) == "Faulted"
    assert "FM02" in fault_codes(result)


# ---------------------------------------------------------------------
# Frontmatter and page form family generator (seeds 1101, 1102, 1103).
# Members are generated only from the recorded seeds. The generator
# adds members inside the named acceptance case classes: valid pages
# in the quoting and list forms, and pages carrying one FM02 fault.
# The fault members cycle, by index, over the FM02 classes of plan
# section 3.5 opening 4 beyond the missing-field FM01 class: an
# impossible updated date, an unknown key, a duplicate key, an
# indented frontmatter line, a line without a colon, a sources entry
# outside its stated form, a tag outside its character form, and a
# type value outside the four page kinds.
# ---------------------------------------------------------------------

_TITLES = (
    "River Ferry",
    "The ferryman's log",
    "Ferry:the crossing",
    '"Ferry: the crossing"',
    "One, two, and three",
)
_SUMMARIES = (
    "A short note",
    "Crossing, twice daily",
    '"Note: read first"',
    "The pilot's summary",
)
_TAG_SETS = ("[]", "[example]", "[river-crossing, a1]", "[a]")
_SOURCE_SETS = ("[raw/river.txt]", "[raw/a-b_c.d.txt]", "[raw/9lives.md]")
_DATES = ("2024-02-29", "2026-01-15", "2026-12-31", "2000-02-29")
_BAD_DATES = ("2023-02-29", "2026-02-30", "2026-13-01")


def family_member(seed, index):
    rng = random.Random(seed * 1000 + index)
    fields = (
        ("title", rng.choice(_TITLES)),
        ("type", "source"),
        ("summary", rng.choice(_SUMMARIES)),
        ("sources", rng.choice(_SOURCE_SETS)),
        ("updated", rng.choice(_DATES)),
        ("tags", rng.choice(_TAG_SETS)),
    )
    return page_text(fields)


_BAD_SOURCES = ("[river.txt]", "[raw/has space.txt]", "[]", "[raw/sub/river.txt]")
_BAD_TAGS = ("[Example]", "[tag_name]", "[1tag]")


def family_fault_member(seed, index):
    rng = random.Random(seed * 7000 + index)
    fault_class = index % 8
    if fault_class == 0:
        return page_text(with_field("updated", rng.choice(_BAD_DATES)))
    if fault_class == 1:
        return page_text(BASE_FIELDS + (("owner", "someone"),))
    if fault_class == 2:
        return page_text(BASE_FIELDS + (("title", "Second Title"),))
    if fault_class == 3:
        lines = ["---"] + [k + ": " + v for k, v in BASE_FIELDS] + ["---"]
        lines[1] = " " + lines[1]
        return "\n".join(lines) + "\nBody text.\n"
    if fault_class == 4:
        lines = ["---"] + [k + ": " + v for k, v in BASE_FIELDS] + ["---"]
        lines[1] = "title River Ferry"
        return "\n".join(lines) + "\nBody text.\n"
    if fault_class == 5:
        return page_text(with_field("sources", rng.choice(_BAD_SOURCES)))
    if fault_class == 6:
        return page_text(BASE_FIELDS + (("tags", rng.choice(_BAD_TAGS)),))
    return page_text(with_field("type", "journal"))


@pytest.mark.parametrize("seed", SEEDS_FRONTMATTER_PAGE_FORM)
def test_family_generated_valid_pages_parse(seed):
    for index in range(6):
        result = parse(family_member(seed, index))
        assert variant_name(result) == "Parsed", (seed, index)


@pytest.mark.parametrize("seed", SEEDS_FRONTMATTER_PAGE_FORM)
def test_family_generated_fault_pages_are_fm02(seed):
    for index in range(8):
        result = parse(family_fault_member(seed, index))
        assert variant_name(result) == "Faulted", (seed, index)
        assert "FM02" in fault_codes(result), (seed, index)
