"""Slice S-03, the lint command checks. AC-10.

Covers, from DESIGN-BRIEF.md section 5.7 and DESIGN-PLAN.md openings
11, 12, 13, 16, and 19: every check code of the lint check set (FM01,
FM02, TY01, DU01, SY01, LK01, OR01, IX01, IX02, IX03, LG01, LG02,
LG03, SR01, SL01, AS01, SD01, LO01, DP01, CV01) with its boundary,
the severities and the strict promotion that is the exit effect of a
warning, the finding sort order, the citation coverage figure and its
denominator (including the hand counted 4 of 6 fixture and the 0 of 0
case), the report body order, the stray counts in the lint header,
and the index checks.

The lint faults family generator and the coverage counting family
generator stand in this file. Their seed lists are the recorded lists
of plan section 2.2, written in tests/fixture-seeds.md by the fixture
seeds act: lint faults 1201, 1202, 1203; coverage counting 1501,
1502, 1503. No seed outside those lists is used here.

Fixture wikis are built on disk and judged through the public module
functions of plan opening 3: discover_pages, parse_index, parse_log,
and run_lint. Product modules are imported inside test bodies, never
at module level, so this file collects cleanly while the product does
not exist and every failure is attributable to the missing product
alone.
"""

import dataclasses
import random

import pytest


SEEDS_LINT_FAULTS = (1201, 1202, 1203)
SEEDS_COVERAGE_COUNTING = (1501, 1502, 1503)

CODE_ORDER = (
    "FM01", "FM02", "TY01", "DU01", "SY01", "LK01", "OR01", "IX01",
    "IX02", "IX03", "LG01", "LG02", "LG03", "SR01", "SL01", "AS01",
    "SD01", "LO01", "DP01", "CV01",
)
WARNING_CODES = ("OR01", "DP01", "CV01", "SY01")

PAGE = """---
title: {title}
type: {kind}
summary: {summary}
sources: {sources}
updated: 2026-01-15
tags: [example]
---
{body}
"""


def fields_of(value):
    if dataclasses.is_dataclass(value):
        return {f.name: getattr(value, f.name) for f in dataclasses.fields(value)}
    return {}


class Wiki:
    """A fixture wiki on disk. By default it stands clean: two pages
    that link to each other, both indexed with agreeing summaries,
    both named in the log, and every claim unit cited."""

    def __init__(self, root):
        self.root = root
        self.wiki = root / "wiki"
        for name in ("sources", "entities", "concepts", "synthesis"):
            (self.wiki / name).mkdir(parents=True, exist_ok=True)
        (root / "raw").mkdir(parents=True, exist_ok=True)
        (root / "raw" / "river.txt").write_text("raw text\n", encoding="utf-8")
        (root / "AGENTS.md").write_text("# Test Wiki\n", encoding="utf-8")
        self.pages = {}  # slug -> (folder, kind, summary)
        self.log_entries = []  # (date, op, title, [bullet lines])
        self.add_page(
            "sources", "river-source", "source",
            body="See [[ferry-entity]] for the vessel.\n",
        )
        self.add_page(
            "entities", "ferry-entity", "entity",
            body="See [[river-source]] for the source.\n",
        )

    def add_page(self, folder, slug, kind, body=None, summary=None,
                 sources=None, title=None, extra_lines=()):
        summary = summary or ("Summary of " + slug)
        if sources is None:
            sources = "[raw/river.txt]" if kind == "source" else "[]"
            if kind == "synthesis":
                sources = "[river-source]"
        lines = [
            "---",
            "title: " + (title or slug.replace("-", " ").title()),
            "type: " + kind,
            "summary: " + summary,
            "sources: " + sources,
            "updated: 2026-01-15",
            "tags: [example]",
        ]
        lines.extend(extra_lines)
        lines.append("---")
        lines.append(body if body is not None else "A claim [[river-source]] stands.\n")
        path = self.wiki / folder / (slug + ".md")
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        self.pages[slug] = (folder, kind, summary)
        return path

    def write_index(self, order=None, extra_entries=(), drop=(), summaries=None):
        headings = (
            ("sources", "Sources"),
            ("entities", "Entities"),
            ("concepts", "Concepts"),
            ("synthesis", "Synthesis"),
        )
        if order is not None:
            headings = tuple(headings[i] for i in order)
        lines = ["# Test Wiki", ""]
        by_folder = {}
        for slug, (folder, kind, summary) in self.pages.items():
            if slug in drop:
                continue
            text = (summaries or {}).get(slug, summary)
            by_folder.setdefault(folder, []).append("- [[" + slug + "]] - " + text)
        for folder, heading in headings:
            lines.append("## " + heading)
            lines.append("")
            lines.extend(by_folder.get(folder, ()))
            lines.append("")
        for entry in extra_entries:
            lines.append(entry)
        (self.wiki / "index.md").write_text("\n".join(lines), encoding="utf-8")

    def write_log(self, entries=None):
        entries = self.log_entries if entries is None else entries
        if not entries:
            named = ", ".join(sorted(self.pages))
            entries = [("2026-01-15", "ingest", "Start", ["Pages: " + named])]
        lines = []
        for date, op, title, bullets in entries:
            lines.append("## [" + date + "] " + op + " | " + title)
            lines.append("")
            for bullet in bullets:
                lines.append("- " + bullet)
            lines.append("")
        (self.wiki / "log.md").write_text("\n".join(lines), encoding="utf-8")

    def finish(self):
        self.write_index()
        self.write_log()
        return self.root


def run_lint_on(root, strict=False, schema_name="Test Wiki"):
    from brainstew.lint import LintMode, run_lint
    from brainstew.log import parse_log
    from brainstew.pages import discover_pages, parse_index

    page_set = discover_pages(root)
    index = parse_index((root / "wiki" / "index.md").read_text(encoding="utf-8"))
    log = parse_log((root / "wiki" / "log.md").read_text(encoding="utf-8"))
    mode = LintMode.Strict if strict else LintMode.Plain
    return run_lint(page_set, index, log, mode, schema_name)


def findings_of(result):
    data = fields_of(result)
    for name in ("findings", "finding_records"):
        if name in data:
            return list(data[name])
    raise AssertionError("findings not reachable on the lint result")


def codes_of(result):
    return [getattr(f.code, "name", f.code) for f in findings_of(result)]


def severity_name(finding):
    return getattr(finding.severity, "name", finding.severity)


def location_slug(finding):
    location = fields_of(finding).get("location")
    if location is None:
        return None
    if type(location).__name__ == "WikiLocation":
        return "wiki"
    inner = fields_of(location)
    for name in ("slug", "page", "page_slug"):
        if name in inner:
            return inner[name]
    return getattr(location, "slug", None)


def coverage_of(result):
    data = fields_of(result)
    for name in ("coverage", "coverage_figure"):
        if name in data:
            return data[name]
    raise AssertionError("coverage not reachable on the lint result")


def coverage_numbers(coverage):
    """Return (per page dict slug -> (cited, counted), (total cited,
    total counted)) in any of the forms plan section 3.3 allows."""
    data = fields_of(coverage)
    per_page = {}
    for name in ("per_page", "pages", "by_page", "page_figures"):
        if name in data:
            raw = data[name]
            if isinstance(raw, dict):
                items = raw.items()
            else:
                items = ((getattr(v, "slug", None), v) for v in raw)
            for slug, value in items:
                inner = fields_of(value)
                if inner:
                    per_page[slug] = (inner.get("cited"), inner.get("counted"))
                else:
                    per_page[slug] = tuple(value)
            break
    total = None
    for cited_name, counted_name in (
        ("total_cited", "total_counted"),
        ("cited", "counted"),
    ):
        if cited_name in data and counted_name in data:
            total = (data[cited_name], data[counted_name])
            break
    if total is None and "total" in data:
        inner = fields_of(data["total"])
        if inner:
            total = (inner.get("cited"), inner.get("counted"))
        else:
            total = tuple(data["total"])
    return per_page, total


def clean_wiki(tmp_path):
    return Wiki(tmp_path).finish()


# ---------------------------------------------------------------------
# The clean control, and the severity set
# ---------------------------------------------------------------------


def test_clean_wiki_reports_no_findings(tmp_path):
    result = run_lint_on(clean_wiki(tmp_path))
    assert findings_of(result) == []


def test_clean_wiki_reports_no_findings_in_strict_mode(tmp_path):
    result = run_lint_on(clean_wiki(tmp_path), strict=True)
    assert findings_of(result) == []


def test_effective_severity_promotes_warnings_only_in_strict_mode():
    from brainstew.lint import LintMode, Severity, effective_severity

    assert effective_severity(Severity.Warning, LintMode.Strict) == Severity.Error
    assert effective_severity(Severity.Warning, LintMode.Plain) == Severity.Warning
    assert effective_severity(Severity.Error, LintMode.Strict) == Severity.Error
    assert effective_severity(Severity.Error, LintMode.Plain) == Severity.Error


# ---------------------------------------------------------------------
# One planted fault per code
# ---------------------------------------------------------------------


def test_fm01_missing_required_field(tmp_path):
    wiki = Wiki(tmp_path)
    path = wiki.wiki / "sources" / "river-source.md"
    text = path.read_text(encoding="utf-8").replace("updated: 2026-01-15\n", "")
    path.write_text(text, encoding="utf-8")
    wiki.finish()
    assert "FM01" in codes_of(run_lint_on(tmp_path))


def test_fm02_invalid_field_value(tmp_path):
    wiki = Wiki(tmp_path)
    path = wiki.wiki / "sources" / "river-source.md"
    text = path.read_text(encoding="utf-8").replace("2026-01-15", "2026-02-30")
    path.write_text(text, encoding="utf-8")
    wiki.finish()
    assert "FM02" in codes_of(run_lint_on(tmp_path))


def test_ty01_type_does_not_match_its_folder(tmp_path):
    wiki = Wiki(tmp_path)
    path = wiki.wiki / "sources" / "river-source.md"
    text = path.read_text(encoding="utf-8").replace("type: source", "type: entity")
    path.write_text(text, encoding="utf-8")
    wiki.finish()
    assert "TY01" in codes_of(run_lint_on(tmp_path))


def test_du01_duplicate_slugs_case_insensitive(tmp_path):
    wiki = Wiki(tmp_path)
    wiki.add_page("concepts", "River-Source", "concept")
    # The slug form fault of the upper case stem is a separate code;
    # DU01 is judged on the pair standing on disk in two folders with
    # stems that differ only in case, here carried by a second file.
    wiki.finish()
    codes = codes_of(run_lint_on(tmp_path))
    assert "DU01" in codes


def test_sy01_symlinked_page_file_is_a_warning(tmp_path):
    import os

    wiki = Wiki(tmp_path)
    outside = tmp_path / "outside.md"
    outside.write_text("outside\n", encoding="utf-8")
    os.symlink(outside, wiki.wiki / "sources" / "linked-page.md")
    wiki.finish()
    result = run_lint_on(tmp_path)
    sy = [f for f in findings_of(result) if getattr(f.code, "name", f.code) == "SY01"]
    assert sy
    assert severity_name(sy[0]) == "Warning"


def test_lk01_broken_body_link(tmp_path):
    wiki = Wiki(tmp_path)
    path = wiki.wiki / "sources" / "river-source.md"
    text = path.read_text(encoding="utf-8") + "\nSee [[no-such-page]] here.\n"
    path.write_text(text, encoding="utf-8")
    wiki.finish()
    assert "LK01" in codes_of(run_lint_on(tmp_path))


def test_lk01_link_inside_a_code_fence_is_not_a_link(tmp_path):
    wiki = Wiki(tmp_path)
    path = wiki.wiki / "sources" / "river-source.md"
    text = path.read_text(encoding="utf-8") + "\n```\n[[no-such-page]]\n```\n"
    path.write_text(text, encoding="utf-8")
    wiki.finish()
    assert "LK01" not in codes_of(run_lint_on(tmp_path))


def test_or01_orphan_page_is_a_warning(tmp_path):
    wiki = Wiki(tmp_path)
    wiki.add_page("concepts", "lonely-concept", "concept",
                  body="See [[river-source]] for the source.\n")
    wiki.finish()
    result = run_lint_on(tmp_path)
    orphans = [
        f for f in findings_of(result)
        if getattr(f.code, "name", f.code) == "OR01"
        and location_slug(f) == "lonely-concept"
    ]
    assert orphans
    assert severity_name(orphans[0]) == "Warning"


def test_or01_a_self_link_does_not_defeat_the_warning(tmp_path):
    wiki = Wiki(tmp_path)
    wiki.add_page("concepts", "self-linked", "concept",
                  body="See [[self-linked]] and [[river-source]].\n")
    wiki.finish()
    codes = [
        (getattr(f.code, "name", f.code), location_slug(f))
        for f in findings_of(run_lint_on(tmp_path))
    ]
    assert ("OR01", "self-linked") in codes


def test_ix01_page_missing_from_the_index(tmp_path):
    wiki = Wiki(tmp_path)
    wiki.finish()
    wiki.write_index(drop=("ferry-entity",))
    assert "IX01" in codes_of(run_lint_on(tmp_path))


def test_ix01_index_and_schema_names_disagree(tmp_path):
    clean_wiki(tmp_path)
    result = run_lint_on(tmp_path, schema_name="Another Wiki")
    assert "IX01" in codes_of(result)
    ix = [f for f in findings_of(result) if getattr(f.code, "name", f.code) == "IX01"]
    assert location_slug(ix[0]) == "wiki"


def test_ix02_index_entry_names_an_unknown_slug(tmp_path):
    wiki = Wiki(tmp_path)
    wiki.finish()
    wiki.write_index(extra_entries=("- [[ghost-page]] - Summary of ghost-page",))
    assert "IX02" in codes_of(run_lint_on(tmp_path))


def test_ix03_index_headings_out_of_order(tmp_path):
    wiki = Wiki(tmp_path)
    wiki.finish()
    wiki.write_index(order=(1, 0, 2, 3))
    assert "IX03" in codes_of(run_lint_on(tmp_path))


def test_ix03_index_headings_in_order_pass(tmp_path):
    wiki = Wiki(tmp_path)
    wiki.finish()
    wiki.write_index(order=(0, 1, 2, 3))
    assert "IX03" not in codes_of(run_lint_on(tmp_path))


def test_lg01_log_heading_with_a_second_pipe_is_malformed(tmp_path):
    wiki = Wiki(tmp_path)
    wiki.finish()
    wiki.write_log(entries=[("2026-01-15", "ingest", "Bad | Title",
                             ["Pages: river-source, ferry-entity"])])
    assert "LG01" in codes_of(run_lint_on(tmp_path))


def test_lg01_content_outside_an_entry(tmp_path):
    wiki = Wiki(tmp_path)
    wiki.finish()
    log_path = wiki.wiki / "log.md"
    log_path.write_text(
        "A stray line before any entry.\n\n" + log_path.read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    assert "LG01" in codes_of(run_lint_on(tmp_path))


def test_lg02_log_entry_date_is_not_a_real_calendar_date(tmp_path):
    wiki = Wiki(tmp_path)
    wiki.finish()
    wiki.write_log(entries=[("2026-02-30", "ingest", "Start",
                             ["Pages: river-source, ferry-entity"])])
    assert "LG02" in codes_of(run_lint_on(tmp_path))


def test_lg03_page_named_by_no_log_entry(tmp_path):
    wiki = Wiki(tmp_path)
    wiki.finish()
    wiki.write_log(entries=[("2026-01-15", "ingest", "Start",
                             ["Pages: river-source"])])
    result = run_lint_on(tmp_path)
    gaps = [
        f for f in findings_of(result)
        if getattr(f.code, "name", f.code) == "LG03"
        and location_slug(f) == "ferry-entity"
    ]
    assert gaps


def test_sr01_raw_path_that_stands_nowhere_under_raw(tmp_path):
    wiki = Wiki(tmp_path)
    wiki.add_page("sources", "second-source", "source",
                  sources="[raw/missing.txt]",
                  body="See [[river-source]] for the source.\n")
    # Give the new page an incoming link so only SR01 is in question.
    path = wiki.wiki / "sources" / "river-source.md"
    path.write_text(
        path.read_text(encoding="utf-8") + "\nSee [[second-source]] too.\n",
        encoding="utf-8",
    )
    wiki.finish()
    codes = [
        (getattr(f.code, "name", f.code), location_slug(f))
        for f in findings_of(run_lint_on(tmp_path))
    ]
    assert ("SR01", "second-source") in codes


def test_sr01_slug_that_no_page_carries(tmp_path):
    wiki = Wiki(tmp_path)
    path = wiki.wiki / "entities" / "ferry-entity.md"
    text = path.read_text(encoding="utf-8").replace(
        "sources: []", "sources: [ghost-page]"
    )
    path.write_text(text, encoding="utf-8")
    wiki.finish()
    codes = [
        (getattr(f.code, "name", f.code), location_slug(f))
        for f in findings_of(run_lint_on(tmp_path))
    ]
    assert ("SR01", "ferry-entity") in codes


def test_sr01_a_page_is_not_a_source_for_itself(tmp_path):
    wiki = Wiki(tmp_path)
    path = wiki.wiki / "entities" / "ferry-entity.md"
    text = path.read_text(encoding="utf-8").replace(
        "sources: []", "sources: [ferry-entity]"
    )
    path.write_text(text, encoding="utf-8")
    wiki.finish()
    assert "SR01" in codes_of(run_lint_on(tmp_path))


def test_sl01_page_file_whose_stem_breaks_the_slug_form(tmp_path):
    wiki = Wiki(tmp_path)
    bad = wiki.wiki / "sources" / "9Bad_Stem.md"
    bad.write_text("---\ntitle: Bad\ntype: source\nsummary: Bad page\n"
                   "sources: [raw/river.txt]\nupdated: 2026-01-15\n---\nBody.\n",
                   encoding="utf-8")
    wiki.finish()
    codes = [
        (getattr(f.code, "name", f.code))
        for f in findings_of(run_lint_on(tmp_path))
    ]
    assert "SL01" in codes


def test_as01_as_of_stamp_with_an_impossible_date(tmp_path):
    wiki = Wiki(tmp_path)
    path = wiki.wiki / "sources" / "river-source.md"
    text = path.read_text(encoding="utf-8") + (
        "\nThe count stands as of 2026-02-30 in this note [[ferry-entity]].\n"
    )
    path.write_text(text, encoding="utf-8")
    wiki.finish()
    assert "AS01" in codes_of(run_lint_on(tmp_path))


def test_as01_stamp_inside_a_code_span_is_example_text(tmp_path):
    wiki = Wiki(tmp_path)
    path = wiki.wiki / "sources" / "river-source.md"
    text = path.read_text(encoding="utf-8") + "\nUse `as of 2026-02-30` as an example.\n"
    path.write_text(text, encoding="utf-8")
    wiki.finish()
    assert "AS01" not in codes_of(run_lint_on(tmp_path))


def test_as01_valid_stamp_passes(tmp_path):
    wiki = Wiki(tmp_path)
    path = wiki.wiki / "sources" / "river-source.md"
    text = path.read_text(encoding="utf-8") + (
        "\nThe count stands as of 2026-01-10 in this note [[ferry-entity]].\n"
    )
    path.write_text(text, encoding="utf-8")
    wiki.finish()
    assert "AS01" not in codes_of(run_lint_on(tmp_path))


def test_sd01_summary_disagreement(tmp_path):
    wiki = Wiki(tmp_path)
    wiki.finish()
    wiki.write_index(summaries={"river-source": "A different summary"})
    codes = [
        (getattr(f.code, "name", f.code), location_slug(f))
        for f in findings_of(run_lint_on(tmp_path))
    ]
    assert ("SD01", "river-source") in codes


def test_sd01_whitespace_difference_is_normalized_away(tmp_path):
    wiki = Wiki(tmp_path)
    wiki.finish()
    wiki.write_index(summaries={"river-source": "Summary  of   river-source"})
    assert "SD01" not in codes_of(run_lint_on(tmp_path))


def test_sd01_punctuation_difference_is_a_disagreement(tmp_path):
    wiki = Wiki(tmp_path)
    wiki.finish()
    wiki.write_index(summaries={"river-source": "Summary of river-source."})
    assert "SD01" in codes_of(run_lint_on(tmp_path))


def test_sd01_case_difference_is_a_disagreement(tmp_path):
    wiki = Wiki(tmp_path)
    wiki.finish()
    wiki.write_index(summaries={"river-source": "summary of river-source"})
    assert "SD01" in codes_of(run_lint_on(tmp_path))


def test_lo01_log_date_order_fault(tmp_path):
    wiki = Wiki(tmp_path)
    wiki.finish()
    wiki.write_log(entries=[
        ("2026-01-16", "ingest", "Start", ["Pages: river-source, ferry-entity"]),
        ("2026-01-15", "lint", "Later pass", ["Counts recorded"]),
    ])
    assert "LO01" in codes_of(run_lint_on(tmp_path))


def test_lo01_equal_dates_are_allowed(tmp_path):
    wiki = Wiki(tmp_path)
    wiki.finish()
    wiki.write_log(entries=[
        ("2026-01-15", "ingest", "Start", ["Pages: river-source, ferry-entity"]),
        ("2026-01-15", "lint", "Same day pass", ["Counts recorded"]),
    ])
    assert "LO01" not in codes_of(run_lint_on(tmp_path))


def test_dp01_duplicate_link_within_one_section(tmp_path):
    wiki = Wiki(tmp_path)
    path = wiki.wiki / "sources" / "river-source.md"
    text = path.read_text(encoding="utf-8") + "\nAgain [[ferry-entity]] here.\n"
    path.write_text(text, encoding="utf-8")
    wiki.finish()
    result = run_lint_on(tmp_path)
    hits = [
        f for f in findings_of(result)
        if getattr(f.code, "name", f.code) == "DP01"
        and location_slug(f) == "river-source"
    ]
    assert hits
    assert severity_name(hits[0]) == "Warning"


def test_dp01_repetition_across_sections_is_no_finding(tmp_path):
    wiki = Wiki(tmp_path)
    path = wiki.wiki / "sources" / "river-source.md"
    text = path.read_text(encoding="utf-8") + (
        "\n## Later\n\nAgain [[ferry-entity]] here.\n"
    )
    path.write_text(text, encoding="utf-8")
    wiki.finish()
    assert "DP01" not in codes_of(run_lint_on(tmp_path))


def test_cv01_uncited_claim_is_a_warning(tmp_path):
    wiki = Wiki(tmp_path)
    path = wiki.wiki / "sources" / "river-source.md"
    text = path.read_text(encoding="utf-8") + "\nAn uncited claim stands here.\n"
    path.write_text(text, encoding="utf-8")
    wiki.finish()
    result = run_lint_on(tmp_path)
    hits = [
        f for f in findings_of(result)
        if getattr(f.code, "name", f.code) == "CV01"
        and location_slug(f) == "river-source"
    ]
    assert hits
    assert severity_name(hits[0]) == "Warning"


# ---------------------------------------------------------------------
# Finding sort order (opening 13): grouped by page in discovery
# order, the wiki level group last, check code order inside a group.
# ---------------------------------------------------------------------


def test_findings_grouped_by_page_discovery_order_wiki_last(tmp_path):
    wiki = Wiki(tmp_path)
    # river-source (sources, first in discovery order): LK01 and SD01.
    path = wiki.wiki / "sources" / "river-source.md"
    path.write_text(
        path.read_text(encoding="utf-8") + "\nSee [[no-such-page]] here.\n",
        encoding="utf-8",
    )
    # ferry-entity (entities, second): FM02 by an impossible date.
    path2 = wiki.wiki / "entities" / "ferry-entity.md"
    path2.write_text(
        path2.read_text(encoding="utf-8").replace("2026-01-15", "2026-02-30"),
        encoding="utf-8",
    )
    wiki.finish()
    wiki.write_index(summaries={"river-source": "A different summary"})
    # A wiki level IX01 stands from the name disagreement input.
    result = run_lint_on(tmp_path, schema_name="Another Wiki")
    sequence = [
        (location_slug(f), getattr(f.code, "name", f.code))
        for f in findings_of(result)
    ]
    page_sequence = [item for item in sequence if item[0] != "wiki"]
    wiki_sequence = [item for item in sequence if item[0] == "wiki"]
    assert sequence == page_sequence + wiki_sequence
    river = [code for slug, code in page_sequence if slug == "river-source"]
    assert river == sorted(river, key=CODE_ORDER.index)
    assert "LK01" in river and "SD01" in river
    ferry = [code for slug, code in page_sequence if slug == "ferry-entity"]
    assert ferry == ["FM02"]
    assert page_sequence.index(("river-source", "LK01")) < page_sequence.index(
        ("ferry-entity", "FM02")
    )
    assert ("wiki", "IX01") in wiki_sequence


def test_finding_line_form_and_report_order_via_the_command(tmp_path, capsys):
    from brainstew.cli import main

    wiki = Wiki(tmp_path)
    path = wiki.wiki / "sources" / "river-source.md"
    path.write_text(
        path.read_text(encoding="utf-8") + "\nAn uncited claim stands here.\n",
        encoding="utf-8",
    )
    wiki.finish()
    exit_code = main(["lint", "--root", str(tmp_path)])
    out = capsys.readouterr().out
    lines = out.splitlines()
    assert exit_code == 0  # a warning alone does not fail a plain run
    assert lines[0] == "root: " + str(tmp_path)
    assert lines[1] == "command: lint"
    assert "errors: 0" in lines
    assert "warnings: 1" in lines
    assert "skipped: 0" in lines
    assert "stray markdown: 0" in lines
    assert "stray other: 0" in lines
    coverage_at = next(
        i for i, line in enumerate(lines) if line.startswith("coverage")
    )
    finding_at = next(i for i, line in enumerate(lines) if line.startswith("CV01"))
    assert coverage_at < finding_at
    assert lines[finding_at].startswith("CV01 warning river-source: ")
    assert lines[-1] == "lint: 0 errors, 1 warnings"


def test_strict_mode_turns_a_warning_into_an_exit_failure(tmp_path, capsys):
    from brainstew.cli import main

    wiki = Wiki(tmp_path)
    path = wiki.wiki / "sources" / "river-source.md"
    path.write_text(
        path.read_text(encoding="utf-8") + "\nAn uncited claim stands here.\n",
        encoding="utf-8",
    )
    wiki.finish()
    exit_code = main(["lint", "--strict", "--root", str(tmp_path)])
    out = capsys.readouterr().out
    assert exit_code == 1
    assert "CV01 error river-source: " in out
    assert out.rstrip().endswith("lint: 1 errors, 0 warnings")


def test_error_finding_fails_a_plain_run(tmp_path, capsys):
    from brainstew.cli import main

    wiki = Wiki(tmp_path)
    path = wiki.wiki / "sources" / "river-source.md"
    path.write_text(
        path.read_text(encoding="utf-8") + "\nSee [[no-such-page]] here.\n",
        encoding="utf-8",
    )
    wiki.finish()
    exit_code = main(["lint", "--root", str(tmp_path)])
    out = capsys.readouterr().out
    assert exit_code == 1
    assert "LK01 error river-source: " in out


# ---------------------------------------------------------------------
# Coverage figure and denominator (brief section 5.7, opening 11
# and opening 16)
# ---------------------------------------------------------------------


def split_units(body):
    from brainstew.lint import split_claim_units

    return split_claim_units(body)


def test_split_claim_units_sentence_boundaries():
    body = "First claim stands. Second claim follows! Is this third? Yes it is.\n"
    assert split_units(body) == (
        "First claim stands.",
        "Second claim follows!",
        "Is this third?",
        "Yes it is.",
    )


def test_split_claim_units_fragment_without_punctuation_is_one_unit():
    assert split_units("A fragment with no ending mark\n") == (
        "A fragment with no ending mark",
    )


def test_split_claim_units_bullet_line_with_two_sentences_is_two_units():
    units = split_units("- First claim stands. Second claim follows.\n")
    assert len(units) == 2


def test_split_claim_units_decimal_point_does_not_split():
    units = split_units("The depth is 3.5 Metres at the pier.\n")
    assert len(units) == 1


def test_split_claim_units_abbreviation_does_not_split():
    units = split_units("Boats, e.g. Ferries and barges, cross daily.\n")
    assert len(units) == 1


def test_split_claim_units_ellipsis_does_not_split():
    units = split_units("The ferry waits... Then it crosses.\n")
    assert len(units) == 1


def test_split_claim_units_excludes_headings_code_and_blockquotes():
    body = (
        "# A heading claim.\n"
        "\n"
        "A counted claim.\n"
        "\n"
        "```\n"
        "A code claim.\n"
        "```\n"
        "\n"
        "> A quoted claim.\n"
    )
    assert split_units(body) == ("A counted claim.",)


def hand_counted_body():
    # Exactly 6 claim units, exactly 4 carrying a citation in the
    # unit: units 1, 2, 3 (a bullet line holding two sentences,
    # counted as two units), and 4 carry citations; units 5 and 6
    # carry none.
    return (
        "The ferry crosses daily [[river-source]].\n"
        "\n"
        "- It leaves at dawn [[river-source]]. It returns at dusk [[river-source]].\n"
        "\n"
        "The pier stands by the raw landing raw/river.txt here.\n"
        "\n"
        "An uncited claim about the timetable.\n"
        "\n"
        "Another uncited claim about the crew.\n"
    )


def test_coverage_hand_counted_fixture_reports_4_of_6(tmp_path):
    wiki = Wiki(tmp_path)
    # The counted page is a source page, so the raw path its fourth
    # unit names stands in its sources field and counts as a citation
    # for that unit under the section 5.7 rule.
    wiki.add_page("sources", "counted-page", "source", body=hand_counted_body())
    # Incoming links so OR01 is not in question, and log coverage.
    path = wiki.wiki / "sources" / "river-source.md"
    path.write_text(
        path.read_text(encoding="utf-8") + "\nSee [[counted-page]] too.\n",
        encoding="utf-8",
    )
    wiki.finish()
    result = run_lint_on(tmp_path)
    per_page, total = coverage_numbers(coverage_of(result))
    assert per_page["counted-page"] == (4, 6)


def test_coverage_zero_case_reports_0_of_0_and_no_cv01(tmp_path):
    wiki = Wiki(tmp_path)
    wiki.add_page("concepts", "empty-page", "concept",
                  body="# Only a heading\n", sources="[river-source]")
    path = wiki.wiki / "sources" / "river-source.md"
    path.write_text(
        path.read_text(encoding="utf-8") + "\nSee [[empty-page]] too.\n",
        encoding="utf-8",
    )
    wiki.finish()
    result = run_lint_on(tmp_path)
    per_page, total = coverage_numbers(coverage_of(result))
    assert per_page["empty-page"] == (0, 0)
    hits = [
        f for f in findings_of(result)
        if getattr(f.code, "name", f.code) == "CV01"
        and location_slug(f) == "empty-page"
    ]
    assert hits == []


def test_coverage_report_lines_and_total_via_the_command(tmp_path, capsys):
    from brainstew.cli import main

    wiki = Wiki(tmp_path)
    wiki.add_page("sources", "counted-page", "source", body=hand_counted_body())
    path = wiki.wiki / "sources" / "river-source.md"
    path.write_text(
        path.read_text(encoding="utf-8") + "\nSee [[counted-page]] too.\n",
        encoding="utf-8",
    )
    wiki.finish()
    main(["lint", "--root", str(tmp_path)])
    out = capsys.readouterr().out
    assert "coverage: 4 of 6 claims cited" in out
    assert "presence only, per sentence unit as defined, not per claim as a reader counts claims" in out
    assert "scope: body text only; headings, code, and blockquote lines are not counted" in out
    total_line = next(
        line for line in out.splitlines() if line.startswith("coverage total: ")
    )
    total_parts = total_line.removeprefix("coverage total: ").split(" of ")
    cited = int(total_parts[0])
    counted = int(total_parts[1].split(" ")[0])
    # The total is the sum over the pages counted: the counted page
    # contributes 4 of 6, and no page contributes a negative figure.
    assert cited >= 4
    assert counted >= 6


def test_coverage_self_link_counts_as_no_citation(tmp_path):
    wiki = Wiki(tmp_path)
    wiki.add_page("concepts", "self-citer", "concept",
                  body="This claim cites only itself [[self-citer]].\n",
                  sources="[river-source]")
    path = wiki.wiki / "sources" / "river-source.md"
    path.write_text(
        path.read_text(encoding="utf-8") + "\nSee [[self-citer]] too.\n",
        encoding="utf-8",
    )
    wiki.finish()
    result = run_lint_on(tmp_path)
    per_page, total = coverage_numbers(coverage_of(result))
    assert per_page["self-citer"] == (0, 1)


# ---------------------------------------------------------------------
# Stray counts in the lint header (opening 12, the AN-09 pin of
# plan section 2.2 AC-10)
# ---------------------------------------------------------------------


def test_lint_header_stray_counts_on_the_stray_fixture(tmp_path, capsys):
    from brainstew.cli import main

    wiki = Wiki(tmp_path)
    nested = wiki.wiki / "sources" / "nested"
    nested.mkdir()
    (nested / "nested-page.md").write_text("nested\n", encoding="utf-8")
    (wiki.wiki / "loose.md").write_text("# Loose\n", encoding="utf-8")
    (wiki.wiki / "sources" / "notes.txt").write_text("notes\n", encoding="utf-8")
    wiki.finish()
    main(["lint", "--root", str(tmp_path)])
    out = capsys.readouterr().out
    assert "stray markdown: 2" in out
    assert "stray other: 1" in out


# ---------------------------------------------------------------------
# Lint faults family generator (seeds 1201, 1202, 1203) and coverage
# counting family generator (seeds 1501, 1502, 1503). Members are
# generated only from the recorded seeds, inside the case classes the
# brief names: one planted fault per member for the faults family,
# and bodies with a stated cited over counted figure for the
# coverage family.
# ---------------------------------------------------------------------

_FAULT_PLANTERS = (
    ("LK01", "broken-link"),
    ("AS01", "bad-stamp"),
    ("SD01", "summary-mismatch"),
    ("LG03", "log-gap"),
)


def plant_fault(wiki, kind):
    if kind == "broken-link":
        path = wiki.wiki / "sources" / "river-source.md"
        path.write_text(
            path.read_text(encoding="utf-8") + "\nSee [[ghost-page]] here.\n",
            encoding="utf-8",
        )
        return "LK01"
    if kind == "bad-stamp":
        path = wiki.wiki / "sources" / "river-source.md"
        path.write_text(
            path.read_text(encoding="utf-8")
            + "\nThe count stands as of 2026-02-30 here [[ferry-entity]].\n",
            encoding="utf-8",
        )
        return "AS01"
    if kind == "summary-mismatch":
        wiki.write_index(summaries={"river-source": "A different summary"})
        return "SD01"
    if kind == "log-gap":
        wiki.write_log(entries=[("2026-01-15", "ingest", "Start",
                                 ["Pages: river-source"])])
        return "LG03"
    raise ValueError(kind)


@pytest.mark.parametrize("seed", SEEDS_LINT_FAULTS)
def test_lint_faults_family_members_report_their_planted_code(tmp_path, seed):
    rng = random.Random(seed)
    for index in range(3):
        case_root = tmp_path / ("case-" + str(index))
        wiki = Wiki(case_root)
        wiki.finish()
        expected = plant_fault(wiki, _FAULT_PLANTERS[rng.randrange(len(_FAULT_PLANTERS))][1])
        assert expected in codes_of(run_lint_on(case_root)), (seed, index, expected)


def coverage_family_member(seed, index):
    """Returns (body, cited, counted): units are built one per line,
    a unit is cited when it carries the river-source link."""
    rng = random.Random(seed * 100 + index)
    counted = rng.randrange(1, 7)
    cited = rng.randrange(0, counted + 1)
    lines = []
    for unit in range(counted):
        if unit < cited:
            lines.append("Claim " + str(unit) + " stands [[river-source]].")
        else:
            lines.append("Claim " + str(unit) + " stands uncited.")
    return "\n\n".join(lines) + "\n", cited, counted


@pytest.mark.parametrize("seed", SEEDS_COVERAGE_COUNTING)
def test_coverage_counting_family_members_report_their_figure(tmp_path, seed):
    for index in range(3):
        case_root = tmp_path / ("case-" + str(index))
        body, cited, counted = coverage_family_member(seed, index)
        wiki = Wiki(case_root)
        slug = "family-page"
        wiki.add_page("concepts", slug, "concept", body=body,
                      sources="[river-source]")
        path = wiki.wiki / "sources" / "river-source.md"
        path.write_text(
            path.read_text(encoding="utf-8") + "\nSee [[family-page]] too.\n",
            encoding="utf-8",
        )
        wiki.finish()
        result = run_lint_on(case_root)
        per_page, total = coverage_numbers(coverage_of(result))
        assert per_page[slug] == (cited, counted), (seed, index)


# ----------------------------------------------------------------
# Step 15 round 1 cures, brainstew-fix-16 (lint.py items)
# ----------------------------------------------------------------

def test_r15_05_or01_page_listed_in_another_pages_sources_is_not_orphan(
    tmp_path,
):
    # R15-05: OR01 has two limbs in brief section 5.7. A page no
    # other page links to is still not an orphan when another page
    # lists it in its sources field as a source page.
    wiki = Wiki(tmp_path)
    wiki.add_page(
        "concepts", "crossing-schedule", "concept",
        body="A claim [[river-source]] stands.\n",
    )
    wiki.add_page(
        "entities", "ferry-entity", "entity",
        body="See [[river-source]] for the source.\n",
        sources="[crossing-schedule]",
    )
    wiki.add_page(
        "concepts", "lonely-page", "concept",
        body="A claim [[river-source]] stands.\n",
    )
    wiki.finish()
    result = run_lint_on(tmp_path)
    or01_slugs = [
        location_slug(f) for f in findings_of(result)
        if getattr(f.code, "name", f.code) == "OR01"
    ]
    assert "crossing-schedule" not in or01_slugs, or01_slugs
    assert "lonely-page" in or01_slugs, or01_slugs


def test_r15_03_missing_schema_file_reports_in_its_own_form(tmp_path):
    # R15-03, the lint.py reporting part: a missing AGENTS.md is
    # not a skipped symlinked page file or folder, and it is not a
    # name disagreement against an empty schema name. It stands as
    # an IX01 finding that names the schema file fault itself.
    wiki = Wiki(tmp_path)
    wiki.finish()
    (tmp_path / "AGENTS.md").unlink()
    result = run_lint_on(tmp_path, schema_name="")
    findings = findings_of(result)
    sy01 = [f for f in findings
            if getattr(f.code, "name", f.code) == "SY01"]
    assert sy01 == [], [f.fault_text for f in sy01]
    texts = [f.fault_text for f in findings]
    assert not any("does not agree with the schema name" in t
                   for t in texts), texts
    schema_findings = [
        f for f in findings
        if getattr(f.code, "name", f.code) == "IX01"
        and "schema" in f.fault_text
    ]
    assert schema_findings, texts


def test_r15_01_date_order_log_yields_lo01_only(tmp_path):
    # R15-01, the lint side: a date order faulted log now parses,
    # so lint reports the fault as LO01 over the parsed entries,
    # with no LG02 standing beside it, on an otherwise clean wiki.
    wiki = Wiki(tmp_path)
    wiki.finish()
    wiki.write_log(entries=[
        ("2026-01-16", "ingest", "Start",
         ["Pages: river-source, ferry-entity"]),
        ("2026-01-15", "lint", "Later pass", ["Counts recorded"]),
    ])
    result = run_lint_on(tmp_path)
    codes = codes_of(result)
    assert codes.count("LO01") == 1, codes
    assert "LG02" not in codes, codes


def test_r15_14_wide_wiki_cross_checks_stay_correct(tmp_path):
    # R15-14: the per page cross checks (incoming links for OR01,
    # log naming for LG03) stand correct on a wide wiki, where the
    # repeated whole set scans they replace would dominate the run.
    wiki = Wiki(tmp_path)
    count = 120
    for i in range(count):
        slug = "page-%03d" % i
        nxt = "page-%03d" % ((i + 1) % count)
        wiki.add_page(
            "concepts", slug, "concept",
            body="A claim [[%s]] stands.\n" % nxt,
        )
    wiki.finish()
    result = run_lint_on(tmp_path)
    codes = codes_of(result)
    assert "OR01" not in codes, codes
    assert "LG03" not in codes, codes


def test_r15_11_lint_result_carries_state_changed_false_on_quiet_run(
    tmp_path,
):
    # R15-11, the lint run's use of the brief section 11 state
    # recording: the lint result carries the detection outcome
    # for the reporting line, and a quiet run carries False.
    wiki = Wiki(tmp_path)
    wiki.finish()
    result = run_lint_on(tmp_path)
    assert fields_of(result).get("state_changed") is False


def test_r15_11_lint_result_reports_a_change_after_discovery(tmp_path):
    # R15-11: a page file changed after discovery, before the
    # lint run's end of run comparison, stands reported on the
    # lint result.
    from brainstew.lint import LintMode, run_lint
    from brainstew.log import parse_log
    from brainstew.pages import discover_pages, parse_index

    wiki = Wiki(tmp_path)
    wiki.finish()
    page_set = discover_pages(tmp_path)
    index = parse_index(
        (tmp_path / "wiki" / "index.md").read_text(encoding="utf-8")
    )
    log = parse_log(
        (tmp_path / "wiki" / "log.md").read_text(encoding="utf-8")
    )
    page_path = tmp_path / "wiki" / "sources" / "river-source.md"
    page_path.write_text(
        page_path.read_text(encoding="utf-8") + "A later line.\n",
        encoding="utf-8",
    )
    result = run_lint(page_set, index, log, LintMode.Plain, "Test Wiki")
    assert fields_of(result).get("state_changed") is True
