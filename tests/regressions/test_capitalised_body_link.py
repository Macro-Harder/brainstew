"""Regression: a capitalised body link is silently not extracted.

The body scan in brainstew/pages.py kept only
link targets that pass the slug form test in their written case,
so [[River-Ferry]] was not extracted at all and no LK01 could name
it, surfacing only as a CV01 warning that does not name the cause.
The stated form is that link resolution compares slugs case-insensitively, by the
lower case form of each slug, so a target whose lower case form is
a slug is a link, carried as written for that comparison.
"""

from brainstew.pages import extract_links


def test_capitalised_body_link_is_extracted_as_written():
    assert extract_links("See [[River-Ferry]] for the crossing.") == ("River-Ferry",)


def test_upper_case_body_link_is_extracted_as_written():
    assert extract_links("See [[RIVER-FERRY]] for the crossing.") == ("RIVER-FERRY",)


def test_capitalised_and_lower_case_links_keep_document_order():
    body = "See [[river-ferry]] and then [[River-Ferry]] again."
    assert extract_links(body) == ("river-ferry", "River-Ferry")


def test_targets_outside_the_slug_form_even_lower_cased_are_not_links():
    assert extract_links("See [[River_Ferry]] here.") == ()
    assert extract_links("See [[river ferry]] here.") == ()
    assert extract_links("See [[123abc]] here.") == ()
    assert extract_links("See [[-river]] here.") == ()
    assert extract_links("See [[]] here.") == ()
