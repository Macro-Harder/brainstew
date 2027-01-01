"""Search module for Brainstew.

Owns term splitting, field texts, scoring, and sorting. It consumes one PageSet value and returns search hit
records. It reads no disk of its own.

The Finding family does not stand in this module. Scoring is
defined as follows: for each distinct query term, the
title contributes 10 when the term stands in the title at all,
the summary contributes 5 per occurrence, the tags contribute 5
per occurrence counted inside each single tag item and summed
over the items, and the body contributes 1 per occurrence, with
each distinct term counted at most three times in any one of the
summary, the tag, and the body fields.
"""

import dataclasses
import datetime

from brainstew.pages import PageRecord, PageSet, PageType

EDGE_PUNCTUATION = ",.;:!?" + "()\"'"


@dataclasses.dataclass(frozen=True)
class SearchHit:
    """One search hit record."""

    slug: str
    title: str
    page_type: PageType
    score: int
    summary: str
    updated: datetime.date
    latest_as_of: datetime.date | None


@dataclasses.dataclass(frozen=True)
class EmptyQuery:
    """The return form for a query that holds no term.

    A query whose terms all strip to nothing
    stands as a usage fault that the command line module maps at
    exit 2. run_search exposes that state in this return form
    rather than scoring any page, so no page is scored for such
    a query and no hit tuple stands in its place.
    """

    query: str


def empty_query_detail(query: str) -> str:
    """Render the fault detail for a query that holds no term.

    The rejected query stands in quoted form, so an empty query
    reads as two quote marks, a whitespace only query shows its
    spaces inside the quotes, and a punctuation only query shows
    its punctuation. Control characters stand escaped in the
    quoted form, so the detail stays on one line. The caller
    bounds the query length before this rendering and escapes
    the whole fault line after it.
    """
    return f"query {query!r} holds no term"


def query_terms(query: str) -> tuple[str, ...]:
    """Split one query into its distinct terms.

    The query is split on whitespace and case folded, and the
    stated punctuation is stripped from the start and the
    end of each term and from nowhere else. A term that stripping
    reduces to nothing is dropped. Distinct terms stand in the
    order they first appear.
    """
    terms = []
    for raw in query.casefold().split():
        term = raw.strip(EDGE_PUNCTUATION)
        if term and term not in terms:
            terms.append(term)
    return tuple(terms)


def _overlapping_count(text: str, term: str) -> int:
    """Count the substring occurrences of term in text.

    Every occurrence counts, including occurrences that share a
    character with the one before them: the term
    aa stands in the text aaa twice, not once.
    """
    if not term:
        return 0
    lowered = text.casefold()
    count = 0
    start = lowered.find(term)
    while start != -1:
        count += 1
        start = lowered.find(term, start + 1)
    return count


def _capped_count(text: str, term: str) -> int:
    return min(_overlapping_count(text, term), 3)


def score_page(page: PageRecord, terms: tuple[str, ...]) -> int:
    """Score one page against the distinct terms."""
    score = 0
    for term in dict.fromkeys(term.casefold() for term in terms if term):
        if term in page.title.casefold():
            score += 10
        score += 5 * _capped_count(page.summary, term)
        tag_total = 0
        for item in page.tags:
            tag_total += _overlapping_count(item, term)
        score += 5 * min(tag_total, 3)
        score += 1 * _capped_count(page.body, term)
    return score


def run_search(
    page_set: PageSet, query: str, limit: int
) -> tuple[tuple[SearchHit, ...], int] | EmptyQuery:
    """Run one search over a page set.

    Returns a pair holding the tuple of SearchHit values after
    the limit is applied and the matched count, the count of
    pages whose score is above zero whether or not a hit is
    returned for them. At limit 0 no hit is returned and the
    matched count still stands, which is the limit 0 case of
    the stated limit form. A query holding no term returns an EmptyQuery
    value instead of the pair, and no page is scored.
    """
    terms = query_terms(query)
    if not terms:
        return EmptyQuery(query=query)
    hits = []
    for page in page_set.pages:
        if not isinstance(page, PageRecord):
            continue
        score = score_page(page, terms)
        if score > 0:
            latest = max(page.as_of_dates) if page.as_of_dates else None
            hits.append(
                SearchHit(
                    slug=page.slug,
                    title=page.title,
                    page_type=page.page_type,
                    score=score,
                    summary=page.summary,
                    updated=page.updated,
                    latest_as_of=latest,
                )
            )
    hits.sort(key=lambda hit: (-hit.score, hit.title.casefold(), hit.slug))
    matched = len(hits)
    if limit == 0:
        return ((), matched)
    return (tuple(hits[:limit]), matched)
