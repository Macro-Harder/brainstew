"""Sentence splitting stays near linear on a large page body.

A body built from a repeated abbreviation form stands far under
the page ceiling, yet a splitter that copies the remaining text
or the whole prefix at every full stop takes seconds that grow
with the square of the body size. The sentence verdicts on the
ordinary forms stand unchanged beside the timed form.
"""

import time


def test_large_abbreviation_body_splits_in_linear_time():
    from brainstew.lint import split_claim_units

    body = "a. " * 40000 + "See [[beta]] here.\n"
    started = time.perf_counter()
    units = split_claim_units(body)
    elapsed = time.perf_counter() - started
    assert elapsed < 2.0, elapsed
    assert len(units) == 1, units[:3]


def test_sentence_verdicts_unchanged_on_ordinary_forms():
    from brainstew.lint import split_claim_units

    cases = [
        ("One claim stands. Another follows.\n", 2),
        ("Dr. Smith recorded it. The record stands.\n", 2),
        ("The value is 3.5 units today. It rose.\n", 2),
        ("Use e.g. this form here. It stands.\n", 2),
        ("Wait... then it stood. Done.\n", 2),
        ("A fragment with no ending mark\n", 1),
        ("First! Second? Third.\n", 3),
        ("a.b. c stands here. Done.\n", 2),
    ]
    for body, expected in cases:
        units = split_claim_units(body)
        assert len(units) == expected, (body, units)
