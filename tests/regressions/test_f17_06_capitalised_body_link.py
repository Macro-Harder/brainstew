"""Regression: F17-06, a capitalised body link is silently not extracted.

Step 17 fix register item F17-06, from records/STEP-17-audit-29.md
finding F17-29-05. The body scan in brainstew/pages.py kept only
link targets that pass the slug form test in their written case,
so [[River-Ferry]] was not extracted at all and no LK01 could name
it, surfacing only as a CV01 warning that does not name the cause.
DESIGN-PLAN.md section 3.5 opening 20, as cured at Step 12, states
that link resolution compares slugs case-insensitively, by the
lower case form of each slug, so a target whose lower case form is
a slug is a link, carried as written for that comparison.
Broken revision output: Broken revision output: 3 failed, 1 passed at pre cure f8c250a; [[River-Ferry]] and [[RIVER-FERRY]] extracted as no link and a mixed-case pair extracted only its lower-case member, while targets outside the slug form even lower-cased stayed unextracted.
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
