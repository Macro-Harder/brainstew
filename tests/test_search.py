"""Search contract tests, Step 13.

Slice: S-04 (search). Acceptance row: AC-11, search contract, with
the IM-04 executable two way scoring comparison of plan section 2.3
standing under the same row. Written by brainstew-build-02, Write
tests member 2.

Covered, from brief sections 5.5 and 5.8 and plan section 2.2 row
AC-11: any term matching with the separating case (a search for lint
matches a page whose only occurrence is the word linting, at body
weight); the comma carrying term case (a term carrying a comma at
its start or its end, stripped at the term edges under plan opening
18 and matching in the form the plain term matches); tag matching
with no occurrence counted across a tag boundary; the weights of
brief section 5.8 with the per field caps; both tie breaks; the
limit; the legend line; date display with the latest as-of date; the
unreadable and skipped page counts in the header; the AN-09 stray
fixture pin for the search header; and the no hit term.

The search behaviour fixture family stands inside this file as
generate_search_family, over the recorded seed list 1301, 1302,
1303 of tests/fixture-seeds.md (plan section 2.2). No other seed is
used in this file.

The IM-04 second computation stands in this file as
second_computation, written from brief section 5.8 alone: it states
the weights and sort rules directly, in its own words and code, and
imports no product scoring code and no product module at all. The
comparison test constructs its fixture at run time from the shipped
example tree plus the family members, once the example exists.

These tests run the product through its command line only. At
Step 13 no product code exists, so every test here fails on the
missing product and on nothing else.
"""

import os
import random
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

BUILD_ROOT = Path(__file__).resolve().parents[1]
FAMILY_SEEDS = (1301, 1302, 1303)
EDGE_PUNCTUATION = ",.;:!?" + "()\"'"


# ----------------------------------------------------------------
# Fixture building
# ----------------------------------------------------------------

def render_page(page):
    lines = [
        "---",
        "title: " + page["title"],
        "type: " + page["type"],
        "summary: " + page["summary"],
        "sources: [" + ", ".join(page["sources"]) + "]",
        "updated: " + page["updated"],
    ]
    if "tags" in page:
        lines.append("tags: [" + ", ".join(page["tags"]) + "]")
    lines.append("---")
    return "\n".join(lines) + "\n" + page["body"]


def make_wiki(root, pages, name="Search Wiki", log_text=None, index_order=None):
    wiki = root / "wiki"
    for folder in ("sources", "entities", "concepts", "synthesis"):
        (wiki / folder).mkdir(parents=True, exist_ok=True)
    (root / "AGENTS.md").write_text("# %s\n" % name, encoding="utf-8")
    folder_of = {
        "source": "sources",
        "entity": "entities",
        "concept": "concepts",
        "synthesis": "synthesis",
    }
    for page in pages:
        path = wiki / folder_of[page["type"]] / (page["slug"] + ".md")
        path.write_text(render_page(page), encoding="utf-8")
    heading_of = {
        "source": "Sources",
        "entity": "Entities",
        "concept": "Concepts",
        "synthesis": "Synthesis",
    }
    ordered = list(pages) if index_order is None else index_order
    index_lines = ["# %s" % name, ""]
    for kind in ("source", "entity", "concept", "synthesis"):
        index_lines.append("## " + heading_of[kind])
        index_lines.append("")
        for page in ordered:
            if page["type"] == kind:
                index_lines.append("- [[%s]] - %s" % (page["slug"], page["summary"]))
        index_lines.append("")
    (wiki / "index.md").write_text("\n".join(index_lines), encoding="utf-8")
    if log_text is None:
        log_text = "## [2026-01-01] ingest | First entry\n- Built the wiki.\n"
    (wiki / "log.md").write_text(log_text, encoding="utf-8")
    return root


def run_search(root, query, *extra):
    argv = [sys.executable, "-m", "brainstew", "search", query,
            "--root", str(root)] + list(extra)
    return subprocess.run(argv, cwd=str(BUILD_ROOT), capture_output=True,
                          text=True, timeout=30)


def parse_header(output):
    header = {}
    for line in output.splitlines():
        if ": " not in line:
            break
        key, _, value = line.partition(": ")
        if key in ("root", "command", "hits", "limit", "unreadable",
                   "skipped", "stray markdown", "stray other"):
            header[key] = value
        else:
            break
    return header


def parse_hits(output):
    hits = []
    for line in output.splitlines():
        if " | score: " in line:
            slug, _, rest = line.partition(" | ")
            page_type, _, rest = rest.partition(" | ")
            score_text, _, rest = rest.partition(" | ")
            summary, _, rest = rest.partition(" | ")
            updated = rest.replace("updated: ", "").split(" | ")[0]
            latest = None
            if "latest as-of: " in rest:
                latest = rest.split("latest as-of: ")[1]
            hits.append({
                "slug": slug,
                "type": page_type,
                "score": int(score_text.replace("score: ", "")),
                "summary": summary,
                "updated": updated,
                "latest_as_of": latest,
                "line": line,
            })
    return hits


def base_page(slug, title, summary, body, page_type="concept",
              sources=None, updated="2026-01-02", tags=None):
    page = {
        "slug": slug,
        "title": title,
        "type": page_type,
        "summary": summary,
        "sources": sources if sources is not None else [],
        "updated": updated,
        "body": body,
    }
    if tags is not None:
        page["tags"] = tags
    return page


# ----------------------------------------------------------------
# Search behaviour fixture family (seeds 1301, 1302, 1303 only)
# ----------------------------------------------------------------

FAMILY_WORDS = ("ferry", "river", "lantern", "harbour", "meadow", "quarry")


def generate_search_family(seed):
    """Return a list of page dicts for one recorded family seed.

    Each member places the family words in stated fields a stated
    number of times, so the second computation in this file can score
    every member from its dict form alone.
    """
    if seed not in FAMILY_SEEDS:
        raise ValueError("seed %r is not in the recorded search behaviour list" % (seed,))
    rng = random.Random(seed)
    pages = []
    for index in range(6):
        word = FAMILY_WORDS[index % len(FAMILY_WORDS)]
        other = FAMILY_WORDS[(index + 2) % len(FAMILY_WORDS)]
        title = "The %s page %d" % (word if index % 2 == 0 else other, index)
        summary = "A %s note and a %s note." % (word, other)
        body = " ".join([word] * (index % 4)) + " plain water text."
        tags = ["tag-%s" % word] if index % 3 == 0 else ["plain-tag"]
        pages.append(base_page(
            "family-%d" % index, title, summary, body + "\n",
            sources=[], tags=tags, updated="2026-01-0%d" % (index + 1),
        ))
    return pages


# ----------------------------------------------------------------
# IM-04 second computation, from brief section 5.8 alone.
#
# The query is split on whitespace and lower cased; the punctuation
# of plan opening 18 is stripped from the start and the end of each
# term and from nowhere else, and a term reduced to nothing is
# dropped. A term matches a field when the lower cased field text
# contains the term as a substring occurrence. Weights: the title
# counts each distinct term at most once and contributes 10 for it;
# the summary contributes 5 per occurrence; the tags contribute 5
# per occurrence, counted inside each single tag item and summed
# over the items, with no occurrence spanning a boundary between
# two tag items; the body contributes 1 per occurrence. In each of
# the summary, the tag, and the body fields, each distinct term is
# counted at most three times. A page whose total is above zero is
# a hit. Sorting: descending score, then ascending title compared
# case insensitively, then ascending slug.
# ----------------------------------------------------------------

def second_computation_terms(query):
    terms = []
    for raw in query.lower().split():
        term = raw.strip(EDGE_PUNCTUATION)
        if term and term not in terms:
            terms.append(term)
    return terms


def _overlapping_count(text, term):
    # Brief section 5.8 counting, in the overlapping reading of
    # Step 15 item R15-09: every substring occurrence counts,
    # including occurrences that share a character.
    if not term:
        return 0
    lowered = text.lower()
    return sum(
        1
        for start in range(len(lowered) - len(term) + 1)
        if lowered.startswith(term, start)
    )


def _capped_count(text, term):
    return min(_overlapping_count(text, term), 3)


def second_computation(pages, query):
    """Return the hit list for pages under the rules stated above.

    pages is a list of dicts with title, summary, tags (a list of
    str), body, slug, type, updated. The result is a list of dicts
    with slug, score, title, in the sorted order.
    """
    terms = second_computation_terms(query)
    hits = []
    for page in pages:
        score = 0
        for term in terms:
            if term in page["title"].lower():
                score += 10
            score += 5 * _capped_count(page["summary"], term)
            tag_total = 0
            for item in page.get("tags", []):
                tag_total += _overlapping_count(item, term)
            score += 5 * min(tag_total, 3)
            score += 1 * _capped_count(page["body"], term)
        if score > 0:
            hits.append({"slug": page["slug"], "score": score,
                         "title": page["title"]})
    hits.sort(key=lambda hit: (-hit["score"], hit["title"].lower(), hit["slug"]))
    return hits


# ----------------------------------------------------------------
# Matching and scoring cases
# ----------------------------------------------------------------

def test_separating_case_lint_matches_linting_at_body_weight(tmp_path):
    page = base_page("only-linting", "A quiet page", "A quiet summary",
                     "The word linting stands here once.\n")
    root = make_wiki(tmp_path, [page])
    result = run_search(root, "lint")
    assert result.returncode == 0, result.stdout + result.stderr
    hits = parse_hits(result.stdout)
    assert [hit["slug"] for hit in hits] == ["only-linting"]
    assert hits[0]["score"] == 1


def test_any_term_matching(tmp_path):
    first = base_page("alpha-page", "Alpha title", "Alpha summary", "Still water.\n")
    second = base_page("beta-page", "Beta title", "Beta summary", "Still water.\n")
    root = make_wiki(tmp_path, [first, second])
    result = run_search(root, "alpha beta")
    assert result.returncode == 0, result.stdout + result.stderr
    assert {hit["slug"] for hit in parse_hits(result.stdout)} == {"alpha-page", "beta-page"}


def test_comma_carrying_term_matches_the_plain_term(tmp_path):
    page = base_page("comma-page", "A quiet page", "A quiet summary",
                     "The ferry leaves at dawn.\n")
    root = make_wiki(tmp_path, [page])
    plain = run_search(root, "ferry")
    assert plain.returncode == 0, plain.stdout + plain.stderr
    for query in (",ferry", "ferry,"):
        result = run_search(root, query)
        assert result.returncode == 0, result.stdout + result.stderr
        assert parse_hits(result.stdout) == parse_hits(plain.stdout)


def test_title_weight_counts_each_distinct_term_once(tmp_path):
    page = base_page("title-page", "Ferry ferry ferry", "A quiet summary",
                     "Still water.\n")
    root = make_wiki(tmp_path, [page])
    result = run_search(root, "ferry")
    assert result.returncode == 0, result.stdout + result.stderr
    assert parse_hits(result.stdout)[0]["score"] == 10


def test_summary_weight_with_the_three_occurrence_cap(tmp_path):
    page = base_page("summary-page", "A quiet page",
                     "ferry ferry ferry ferry ferry", "Still water.\n")
    root = make_wiki(tmp_path, [page])
    result = run_search(root, "ferry")
    assert result.returncode == 0, result.stdout + result.stderr
    assert parse_hits(result.stdout)[0]["score"] == 15


def test_body_weight_with_the_three_occurrence_cap(tmp_path):
    page = base_page("body-page", "A quiet page", "A quiet summary",
                     "ferry ferry ferry ferry ferry\n")
    root = make_wiki(tmp_path, [page])
    result = run_search(root, "ferry")
    assert result.returncode == 0, result.stdout + result.stderr
    assert parse_hits(result.stdout)[0]["score"] == 3


def test_tag_weight_and_no_occurrence_across_a_tag_boundary(tmp_path):
    tagged = base_page("tagged-page", "A quiet page", "A quiet summary",
                       "Still water.\n", tags=["ferry", "harbour"])
    split = base_page("split-page", "Another page", "Another summary",
                      "Still water.\n", tags=["fer", "ry"])
    root = make_wiki(tmp_path, [tagged, split])
    result = run_search(root, "ferry")
    assert result.returncode == 0, result.stdout + result.stderr
    hits = parse_hits(result.stdout)
    assert [hit["slug"] for hit in hits] == ["tagged-page"]
    assert hits[0]["score"] == 5


def test_one_term_can_reach_at_most_43(tmp_path):
    page = base_page(
        "full-page", "ferry", "ferry ferry ferry",
        "ferry ferry ferry\n", tags=["ferry", "ferry", "ferry"],
    )
    root = make_wiki(tmp_path, [page])
    result = run_search(root, "ferry")
    assert result.returncode == 0, result.stdout + result.stderr
    assert parse_hits(result.stdout)[0]["score"] == 43


# ----------------------------------------------------------------
# Sorting, limit, legend, dates
# ----------------------------------------------------------------

def test_sorting_by_score_then_title_then_slug(tmp_path):
    pages = [
        base_page("zeta-slug", "Same Title", "ferry", "Still water.\n"),
        base_page("alpha-slug", "Same Title", "ferry", "Still water.\n"),
        base_page("middle-page", "Aardvark Title", "ferry", "Still water.\n"),
        base_page("top-page", "Zulu Title", "ferry ferry", "Still water.\n"),
    ]
    root = make_wiki(tmp_path, pages)
    result = run_search(root, "ferry")
    assert result.returncode == 0, result.stdout + result.stderr
    order = [hit["slug"] for hit in parse_hits(result.stdout)]
    assert order == ["top-page", "middle-page", "alpha-slug", "zeta-slug"]


def test_title_tie_break_is_case_insensitive(tmp_path):
    pages = [
        base_page("upper-page", "BANANA title", "ferry", "Still water.\n"),
        base_page("lower-page", "apple title", "ferry", "Still water.\n"),
    ]
    root = make_wiki(tmp_path, pages)
    result = run_search(root, "ferry")
    assert result.returncode == 0, result.stdout + result.stderr
    order = [hit["slug"] for hit in parse_hits(result.stdout)]
    assert order == ["lower-page", "upper-page"]


def test_limit_applies_and_the_header_counts_returned_hits(tmp_path):
    pages = [
        base_page("page-%d" % index, "Ferry page %d" % index, "ferry",
                  "Still water.\n")
        for index in range(4)
    ]
    root = make_wiki(tmp_path, pages)
    result = run_search(root, "ferry", "--limit", "2")
    assert result.returncode == 0, result.stdout + result.stderr
    header = parse_header(result.stdout)
    assert header["hits"] == "2"
    assert header["limit"] == "2"
    assert len(parse_hits(result.stdout)) == 2


def test_legend_line_names_the_weights(tmp_path):
    page = base_page("legend-page", "Ferry page", "ferry", "Still water.\n")
    root = make_wiki(tmp_path, [page])
    result = run_search(root, "ferry")
    assert result.returncode == 0, result.stdout + result.stderr
    lines = result.stdout.splitlines()
    hit_index = next(i for i, line in enumerate(lines) if " | score: " in line)
    legend = [line for line in lines[:hit_index]
              if "title" in line.lower() and "body" in line.lower()]
    assert legend, result.stdout
    legend_text = legend[0].lower()
    assert "summary" in legend_text and "tag" in legend_text


def test_date_display_and_latest_as_of_is_the_greatest_stamp(tmp_path):
    page = base_page(
        "dated-page", "Ferry page", "ferry",
        "The crossing ran as of 2026-03-01 in spring.\n"
        "An older note stands as of 2025-12-01 here.\n",
        updated="2026-02-02",
    )
    plain = base_page("plain-page", "Ferry annex", "ferry", "Still water.\n",
                      updated="2026-01-05")
    root = make_wiki(tmp_path, [page, plain])
    result = run_search(root, "ferry")
    assert result.returncode == 0, result.stdout + result.stderr
    hits = {hit["slug"]: hit for hit in parse_hits(result.stdout)}
    assert hits["dated-page"]["updated"] == "2026-02-02"
    assert hits["dated-page"]["latest_as_of"] == "2026-03-01"
    assert hits["plain-page"]["latest_as_of"] is None


def test_no_hit_term_exits_1_with_the_header_printed(tmp_path):
    page = base_page("some-page", "Ferry page", "ferry", "Still water.\n")
    root = make_wiki(tmp_path, [page])
    result = run_search(root, "timetable")
    assert result.returncode == 1, result.stdout + result.stderr
    header = parse_header(result.stdout)
    assert header["hits"] == "0"
    assert parse_hits(result.stdout) == []


# ----------------------------------------------------------------
# Header counts: unreadable, skipped, stray
# ----------------------------------------------------------------

def test_unreadable_and_skipped_counts_stand_in_the_header(tmp_path):
    good = base_page("good-page", "Ferry page", "ferry", "Still water.\n")
    root = make_wiki(tmp_path, [good])
    wiki = root / "wiki"
    faulted = wiki / "concepts" / "faulted-page.md"
    faulted.write_text(
        "---\ntitle: One\ntitle: Two\ntype: concept\nsummary: ferry\n"
        "sources: []\nupdated: 2026-01-01\n---\nferry body\n",
        encoding="utf-8",
    )
    outside = tmp_path / "outside-page.md"
    outside.write_text(render_page(base_page(
        "outside-page", "Ferry outside", "ferry", "Still water.\n")), encoding="utf-8")
    os.symlink(str(outside), str(wiki / "concepts" / "linked-page.md"))
    result = run_search(root, "ferry")
    assert result.returncode == 0, result.stdout + result.stderr
    header = parse_header(result.stdout)
    assert header["unreadable"] == "1", result.stdout
    assert header["skipped"] == "1", result.stdout
    assert [hit["slug"] for hit in parse_hits(result.stdout)] == ["good-page"]


def test_stray_counts_an09_fixture_and_clean_control(tmp_path):
    page = base_page("stray-page", "Ferry page", "ferry", "Still water.\n")
    root = make_wiki(tmp_path / "stray", [page])
    wiki = root / "wiki"
    nested = wiki / "concepts" / "nested"
    nested.mkdir()
    (nested / "deep-page.md").write_text("deep\n", encoding="utf-8")
    (wiki / "root-level.md").write_text("root level\n", encoding="utf-8")
    (wiki / "concepts" / "notes.txt").write_text("notes\n", encoding="utf-8")
    result = run_search(root, "ferry")
    assert result.returncode == 0, result.stdout + result.stderr
    header = parse_header(result.stdout)
    assert header["stray markdown"] == "2", result.stdout
    assert header["stray other"] == "1", result.stdout

    clean_root = make_wiki(tmp_path / "clean", [page])
    clean = run_search(clean_root, "ferry")
    assert clean.returncode == 0, clean.stdout + clean.stderr
    clean_header = parse_header(clean.stdout)
    assert clean_header["stray markdown"] == "0"
    assert clean_header["stray other"] == "0"
    assert clean_header["unreadable"] == "0"
    assert clean_header["skipped"] == "0"


# ----------------------------------------------------------------
# Family members scored by the second computation in this file
# ----------------------------------------------------------------

def test_search_family_members_match_the_second_computation(tmp_path):
    for seed in FAMILY_SEEDS:
        pages = generate_search_family(seed)
        root = make_wiki(tmp_path / ("family-%d" % seed), pages)
        for query in ("ferry", "river", "lantern harbour"):
            result = run_search(root, query)
            expected = second_computation(pages, query)
            if not expected:
                assert result.returncode == 1, result.stdout + result.stderr
                continue
            assert result.returncode == 0, result.stdout + result.stderr
            got = [(hit["slug"], hit["score"]) for hit in parse_hits(result.stdout)]
            want = [(hit["slug"], hit["score"]) for hit in expected]
            assert got == want, (seed, query, got, want)


# ----------------------------------------------------------------
# IM-04: the comparison against the shipped example plus family
# ----------------------------------------------------------------

def _parse_example_page(path, folder_type):
    text = path.read_text(encoding="utf-8")
    assert text.startswith("---\n"), path
    block, _, body = text[4:].partition("\n---\n")
    fields = {}
    for line in block.splitlines():
        key, _, value = line.partition(": ")
        fields[key] = value
    tags = []
    if "tags" in fields:
        inner = fields["tags"].strip()
        assert inner.startswith("[") and inner.endswith("]")
        tags = [item.strip() for item in inner[1:-1].split(",") if item.strip()]
    stamps = []
    for match in re.finditer(r"as of ([0-9]{4})-([0-9]{2})-([0-9]{2})", body):
        try:
            stamps.append(date(int(match.group(1)), int(match.group(2)),
                               int(match.group(3))))
        except ValueError:
            continue
    return {
        "slug": path.stem,
        "title": fields["title"],
        "type": folder_type,
        "summary": fields["summary"],
        "sources": [],
        "updated": fields["updated"],
        "tags": tags,
        "body": body,
        "as_of_dates": stamps,
    }


def test_im04_comparison_example_plus_family(tmp_path):
    example_wiki = BUILD_ROOT / "wiki"
    assert example_wiki.is_dir(), (
        "the shipped example tree does not stand yet; it lands with "
        "the product at Step 14, so the IM-04 comparison cannot run"
    )
    pages = []
    folder_type = {
        "sources": "source",
        "entities": "entity",
        "concepts": "concept",
        "synthesis": "synthesis",
    }
    for folder, kind in folder_type.items():
        for path in sorted((example_wiki / folder).glob("*.md")):
            pages.append(_parse_example_page(path, kind))
    family = generate_search_family(1301)
    root = tmp_path / "im04"
    wiki = root / "wiki"
    for folder in folder_type:
        (wiki / folder).mkdir(parents=True, exist_ok=True)
    for folder in folder_type:
        for source in sorted((example_wiki / folder).glob("*.md")):
            (wiki / folder / source.name).write_bytes(source.read_bytes())
    (root / "AGENTS.md").write_bytes((BUILD_ROOT / "AGENTS.md").read_bytes())
    (wiki / "index.md").write_bytes((example_wiki / "index.md").read_bytes())
    (wiki / "log.md").write_bytes((example_wiki / "log.md").read_bytes())
    # Family members join the copy, with index entries appended under
    # their type headings by a fresh index build over all pages.
    all_pages = pages + family
    for page in family:
        target = wiki / "concepts" / (page["slug"] + ".md")
        target.write_text(render_page(page), encoding="utf-8")
    # Rebuild the index over the full page set in this copy only.
    heading_of = {"source": "Sources", "entity": "Entities",
                  "concept": "Concepts", "synthesis": "Synthesis"}
    name_line = (example_wiki / "index.md").read_text(encoding="utf-8").splitlines()[0]
    lines = [name_line, ""]
    for kind in ("source", "entity", "concept", "synthesis"):
        lines.append("## " + heading_of[kind])
        lines.append("")
        for page in all_pages:
            if page["type"] == kind:
                lines.append("- [[%s]] - %s" % (page["slug"], page["summary"]))
        lines.append("")
    (wiki / "index.md").write_text("\n".join(lines), encoding="utf-8")

    for query in ("ferry", "crossing schedule", "river", "lint", "timetable"):
        expected = second_computation(all_pages, query)
        result = run_search(root, query, "--limit", "100")
        if query == "timetable":
            assert expected == [], "timetable is the recorded no hit term"
            assert result.returncode == 1, result.stdout + result.stderr
            assert parse_header(result.stdout)["hits"] == "0"
            continue
        assert result.returncode == 0, (query, result.stdout, result.stderr)
        got = [(hit["slug"], hit["score"]) for hit in parse_hits(result.stdout)]
        want = [(hit["slug"], hit["score"]) for hit in expected]
        assert got == want, (query, got, want)


# ----------------------------------------------------------------
# Step 15 round 1 cure, brainstew-fix-16 (search.py item)
# ----------------------------------------------------------------

def test_r15_09_overlapping_occurrences_are_counted(tmp_path):
    # R15-09: brief section 5.8 counts substring occurrences, in
    # the overlapping reading. The term aa stands in the text aaa
    # twice in the summary and twice in the body, so the page
    # scores 2 * 5 + 2 * 1 = 12, not the 6 of a non overlapping
    # count.
    pages = [base_page("overlap-page", "Plain title", "aaa", "aaa")]
    root = make_wiki(tmp_path, pages)
    result = run_search(root, "aa")
    assert result.returncode == 0, result.stdout + result.stderr
    hits = parse_hits(result.stdout)
    assert hits and hits[0]["slug"] == "overlap-page", hits
    assert hits[0]["score"] == 12, hits
