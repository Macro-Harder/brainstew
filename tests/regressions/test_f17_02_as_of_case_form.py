"""Regression: F17-02, a capitalised as-of stamp is invisible to the scan.

Step 17 fix register item F17-02, from records/STEP-17-audit-29.md
finding F17-29-02 and records/STEP-17-testing-01.md case C-27,
break B-02. The stamp scan in brainstew/pages.py (_AS_OF) matched
only the lower-case form as of, so a sentence-initial As of stamp
with an impossible date raised no AS01 and a valid sentence-initial
stamp was not carried for the search display. The landed form is
stated in records/STEP-17-fix-21.md: the stamp words are matched
case-insensitively, by case folding of the phrase.
Broken revision output: Broken revision output: 3 failed, 2 passed at pre cure f8c250a; a sentence-initial As of stamp with the impossible date 2023-02-29 and a capitalised mid-sentence form returned no invalid stamp, and a valid sentence-initial stamp returned no valid stamp, while the lower-case and code controls passed.
"""

import datetime

from brainstew.pages import extract_as_of


def test_sentence_initial_as_of_with_an_impossible_date_is_invalid():
    valid, invalid = extract_as_of("As of 2023-02-29 the pier is closed.")
    assert valid == ()
    assert invalid == ("2023-02-29",)


def test_sentence_initial_as_of_with_a_real_date_is_a_valid_stamp():
    valid, invalid = extract_as_of("As of 2027-01-15 the pier is closed.")
    assert valid == (datetime.date(2027, 1, 15),)
    assert invalid == ()


def test_capitalised_as_of_mid_sentence_is_also_a_stamp():
    valid, invalid = extract_as_of("The note says As of 2023-02-29 in this line.")
    assert valid == ()
    assert invalid == ("2023-02-29",)


def test_lower_case_as_of_still_scans_in_both_forms():
    valid, invalid = extract_as_of("The count stands as of 2026-01-10 here.")
    assert valid == (datetime.date(2026, 1, 10),)
    assert invalid == ()
    valid, invalid = extract_as_of("The count stands as of 2026-02-30 here.")
    assert valid == ()
    assert invalid == ("2026-02-30",)


def test_capitalised_stamp_inside_code_still_scans_as_no_stamp():
    valid, invalid = extract_as_of("Use `As of 2023-02-29` as an example.")
    assert valid == ()
    assert invalid == ()
    fenced = "```\nAs of 2023-02-29 the pier is closed.\n```\n"
    valid, invalid = extract_as_of(fenced)
    assert valid == ()
    assert invalid == ()
