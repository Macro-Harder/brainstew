"""Lint module for Brainstew.

Owns the lint check set and nothing else, including sentence
segmentation for the coverage figure and the summary
normalization function used for the
SD01 index comparison. It consumes a page set, an index parse,
and a log parse, and returns finding records and the citation
coverage figure. It fixes nothing: the command reports only.

The Finding family (CheckCode, Severity, PageLocation,
WikiLocation, Finding) stands in one home only, in
brainstew/frontmatter.py, which holds the full twenty code set
and types the finding location as the PageLocation or
WikiLocation union. This module imports the family and lands no
copy of it, and brainstew/log.py imports the same family, so a
finding crosses from the frontmatter reader or the log parser
into this module unchanged in type. The family does not stand
in this module, because a lint home would make the frontmatter
module depend on the lint module and stand the dependency on
its head.

The log checks LG01, LG02, LG03, and LO01 consume the one log
parser of brainstew/log.py through the LogResult value this
module is handed; no second log grammar stands
here. Date order is this module's own check, LO01, over the
parsed entries in file order: the parser returns a date order
faulted log as a Parsed result, and this
module reports an entry whose date is earlier than the date
of the entry before it under LO01, in the fault text form the
parser's former LG02 statement carried. A Malformed result's
findings pass through under their own codes, with a stated
date order fault among them still turned into LO01.
"""

import dataclasses
import datetime
import enum
import os
import pathlib
import re

from brainstew.frontmatter import (
    CheckCode,
    Finding,
    PageLocation,
    Severity,
    WikiLocation,
    is_slug,
)
from brainstew.log import LogResult, Malformed, Parsed
from brainstew.pages import (
    FaultedPage,
    FrontmatterFaulted,
    IndexEntry,
    IndexParse,
    IndexSection,
    Oversize,
    PageRecord,
    PageSet,
    PageValue,
    Unreadable,
    extract_links,
    state_changed_during_run,
)

CODE_ORDER = (
    CheckCode.FM01,
    CheckCode.FM02,
    CheckCode.TY01,
    CheckCode.DU01,
    CheckCode.SY01,
    CheckCode.LK01,
    CheckCode.OR01,
    CheckCode.IX01,
    CheckCode.IX02,
    CheckCode.IX03,
    CheckCode.LG01,
    CheckCode.LG02,
    CheckCode.LG03,
    CheckCode.SR01,
    CheckCode.SL01,
    CheckCode.AS01,
    CheckCode.SD01,
    CheckCode.LO01,
    CheckCode.DP01,
    CheckCode.CV01,
)
_CODE_RANK = {code: rank for rank, code in enumerate(CODE_ORDER)}
WARNING_CODES = frozenset(
    (CheckCode.OR01, CheckCode.DP01, CheckCode.CV01, CheckCode.SY01)
)
_SECTION_BY_TYPE = {}


class LintMode(enum.Enum):
    """The two lint modes: plain and strict."""

    Plain = "plain"
    Strict = "strict"


def count_line(errors: int, warnings: int) -> str:
    """Render the final lint count line.

    A count of one takes the singular form, for errors and for
    warnings alike. Every other count, zero included, takes the
    plural form. The counts themselves stand as given.
    """
    error_word = "error" if errors == 1 else "errors"
    warning_word = "warning" if warnings == 1 else "warnings"
    return f"lint: {errors} {error_word}, {warnings} {warning_word}"


_FAULT_TEXT_LIMIT = 200


def bounded_fault_text(text: str) -> str:
    """Bound one fault text embedded in a finding.

    A fault text longer than the limit is cut to the limit
    and the whole length is stated, in the same form the
    index and log parsers bound their excerpts, so one
    damaged name cannot make the report grow with the damage.
    """
    if len(text) <= _FAULT_TEXT_LIMIT:
        return text
    return (
        text[:_FAULT_TEXT_LIMIT]
        + "... [truncated: "
        + str(len(text))
        + " characters in all]"
    )


def discovery_failure_lines(page_set: PageSet) -> tuple[str, ...]:
    """Render the discovery failures the page set carries.

    Each recorded failure stands as one line naming the reason
    with its path, in discovery order. A page set with no
    recorded failure renders no line. The lines stand beside
    the findings in the report; they carry no check code and
    change no count, because the twenty code set holds no code
    for a discovery read failure and the skipped form already
    counts the folder case.
    """
    return tuple(
        bounded_fault_text("discovery failure: " + failure)
        for failure in page_set.discovery_failures
    )


def effective_severity(severity: Severity, mode: LintMode) -> Severity:
    """Return the effective severity of one severity under a mode.

    This is the one strict promotion point. It is
    applied at counting, at exit mapping, and at rendering, and
    no post pass rewrites a finding record: the stored severity
    of every finding stands as it was built.
    """
    if mode is LintMode.Strict and severity is Severity.Warning:
        return Severity.Error
    return severity


@dataclasses.dataclass(frozen=True)
class PageCoverage:
    """The coverage figure of one page: cited over counted."""

    slug: str
    cited: int
    counted: int


@dataclasses.dataclass(frozen=True)
class Coverage:
    """The citation coverage figure.

    Holds one PageCoverage per page in discovery order, in the
    per_page field, and the wiki total as the sums over the
    pages counted, in the total_cited and total_counted fields.
    The printed forms are, per page, coverage: X of Y claims
    cited, and as a total, coverage total: X of Y claims cited,
    with the limit line and the scope line standing under the
    figure in the report.
    """

    per_page: tuple[PageCoverage, ...]
    total_cited: int
    total_counted: int

    @property
    def total(self) -> tuple[int, int]:
        return (self.total_cited, self.total_counted)


@dataclasses.dataclass(frozen=True)
class LintResult:
    """The one return value of run_lint."""

    findings: tuple[Finding, ...]
    coverage: Coverage
    state_changed: bool = False


# ----------------------------------------------------------------
# Sentence segmentation
# ----------------------------------------------------------------

_RAW_TOKEN = re.compile(r"raw/[^\s\]]+")
_HEADING_LINE = re.compile(r"^\s{0,3}#{1,6}(\s|$)")
_ABBREVIATION_TAIL = re.compile(r"(?:^|\s)(?:[A-Za-z]\.\s*)+$")
_TITLE_ABBREVIATION = re.compile(r"^[A-Z][a-z]{1,3}$")


def _strip_code_spans(line: str) -> str:
    """Remove code span text from one line, as example text."""
    out = []
    index = 0
    length = len(line)
    while index < length:
        if line[index] == "`":
            run_end = index
            while run_end < length and line[run_end] == "`":
                run_end += 1
            marker = line[index:run_end]
            closing = line.find(marker, run_end)
            if closing < 0:
                out.append(line[index:])
                return "".join(out)
            index = closing + len(marker)
        else:
            out.append(line[index])
            index += 1
    return "".join(out)


def _abbreviation_dots(text: str) -> frozenset[int]:
    """The full stop positions that close an abbreviation form.

    An abbreviation form is a run of single letters each closed
    by a full stop, standing at the start of the text or after
    whitespace, with whitespace allowed between the letters.
    One left to right pass marks each closing full stop: a stop
    after a single letter whose own start stands at the text
    start or after whitespace opens the form, and a stop whose
    letter stands straight after a marked stop continues it.
    The pass reads each character once, so a body of repeated
    abbreviation forms costs time in proportion to its size.
    """
    marked = set()
    for index, char in enumerate(text):
        if char != "." or index == 0:
            continue
        letter = text[index - 1]
        if not ("a" <= letter <= "z" or "A" <= letter <= "Z"):
            continue
        before = index - 2
        if before < 0 or text[before].isspace():
            marked.add(index)
        elif text[before] == "." and before in marked:
            marked.add(index)
    return frozenset(marked)


def _dot_ends_sentence(
    text: str,
    index: int,
    abbreviation_dots: frozenset[int] | None = None,
) -> bool:
    """Decide whether the full stop at text[index] ends a unit."""
    if index > 0 and text[index - 1] == ".":
        return False
    if index + 1 < len(text) and text[index + 1] == ".":
        return False
    if (
        index > 0
        and index + 1 < len(text)
        and text[index - 1].isdigit()
        and text[index + 1].isdigit()
    ):
        return False
    if abbreviation_dots is None:
        abbreviation_dots = _abbreviation_dots(text[: index + 1])
    if index in abbreviation_dots:
        return False
    word_start = index
    while (
        word_start > 0
        and index - word_start < 5
        and text[word_start - 1].isalpha()
    ):
        word_start -= 1
    word = text[word_start:index]
    return not (
        _TITLE_ABBREVIATION.match(word)
        and index + 2 < len(text)
        and text[index + 1] == " "
        and text[index + 2].isupper()
    )


def _split_sentences(text: str) -> list[str]:
    units = []
    start = 0
    index = 0
    length = len(text)
    abbreviation_dots = _abbreviation_dots(text)
    last_text = length - 1
    while last_text >= 0 and text[last_text].isspace():
        last_text -= 1
    while index < length:
        char = text[index]
        if char in ".!?":
            if char == "." and not _dot_ends_sentence(
                text, index, abbreviation_dots
            ):
                index += 1
                continue
            if index >= last_text:
                units.append(text[start : index + 1].strip())
                start = length
                index = length
                break
            if (
                text[index + 1] == " "
                and index + 2 < length
                and text[index + 2].isupper()
            ):
                units.append(text[start : index + 1].strip())
                start = index + 1
                index = start
                continue
        index += 1
    tail = text[start:].strip()
    if tail:
        units.append(tail)
    return [unit for unit in units if unit]


def split_claim_units(body: str) -> tuple[str, ...]:
    """Split a page body into its claim units.

    The counted text is the body only, excluding headings, code
    fences and code spans, and blockquote lines. A claim unit is
    one sentence, whether the sentence stands in a paragraph or
    in a bullet line. A text fragment carrying no sentence
    ending punctuation stands as one unit, under the end of the
    paragraph limb of the rule.
    """
    text = body.replace("\r\n", "\n").replace("\r", "\n")
    units = []
    paragraph: list[str] = []

    def flush() -> None:
        if paragraph:
            joined = " ".join(part.strip() for part in paragraph if part.strip())
            paragraph.clear()
            if joined:
                units.extend(_split_sentences(joined))

    in_fence = False
    for raw_line in text.split("\n"):
        stripped = raw_line.lstrip()
        if stripped.startswith("```"):
            flush()
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if _HEADING_LINE.match(raw_line):
            flush()
            continue
        if stripped.startswith(">"):
            flush()
            continue
        if stripped == "":
            flush()
            continue
        cleaned = _strip_code_spans(raw_line)
        if stripped.startswith("- "):
            flush()
            paragraph.append(cleaned.lstrip()[2:])
        else:
            paragraph.append(cleaned)
    flush()
    return tuple(units)


def _normalize_summary(text: str) -> str:
    """The SD01 summary normalization.

    Leading and trailing whitespace is stripped and every
    internal run of whitespace collapses to a single space.
    Comparison after this is exact and case sensitive.
    """
    return " ".join(text.split())


def _trailing_citation_cut(unit: str) -> int:
    """The cut point where trailing after stop citations begin.

    A citation that stands after the closing full stop, question
    mark, or exclamation mark of a sentence, as the trailing text
    of the unit, does not count for that sentence, in the citation
    placement form the schema and the workflows teach. This helper
    returns the index just past that sentence ending punctuation
    where such a trailing citation stands alone after it, or the
    length of the unit where no such trailing citation stands.
    """
    text = unit
    cut_made = False
    while True:
        stripped = text.rstrip()
        if stripped.endswith("]]"):
            start = stripped.rfind("[[")
            if start < 0:
                return len(unit)
            before = stripped[:start].rstrip()
            if before and before[-1] in ".!?":
                if before[-1] == "." and not _dot_ends_sentence(
                    before, len(before) - 1
                ):
                    return len(unit)
                text = before
                cut_made = True
                continue
            return len(text) if cut_made else len(unit)
        matched_raw = False
        for token in _RAW_TOKEN.findall(stripped):
            if stripped.endswith(token):
                before = stripped[: -len(token)].rstrip()
                if before and before[-1] in ".!?":
                    if before[-1] == "." and not _dot_ends_sentence(
                        before, len(before) - 1
                    ):
                        return len(unit)
                    text = before
                    matched_raw = True
                    cut_made = True
                break
        if matched_raw:
            continue
        return len(text) if cut_made else len(unit)


def _raw_path_cited(text: str, source: str) -> bool:
    """Tell whether the exact raw path stands cited in text.

    The path counts only where it stands whole: the character
    before it is no letter, digit, or path character, and the
    character after it is no letter, digit, or path character
    either, with a sentence closing full stop after the path
    read as punctuation and not as part of a longer name. A
    longer name that merely contains the path, before it or
    after it, is a different file and counts for nothing.
    """
    start = text.find(source)
    while start >= 0:
        end = start + len(source)
        before_ok = start == 0 or not (
            text[start - 1].isalnum() or text[start - 1] in "/._-"
        )
        after_ok = True
        if end < len(text):
            following = text[end]
            if following.isalnum() or following in "/_-":
                after_ok = False
            elif following == "." and end + 1 < len(text):
                after_ok = not (
                    text[end + 1].isalnum() or text[end + 1] in "/_-"
                )
        if before_ok and after_ok:
            return True
        start = text.find(source, start + 1)
    return False


def _unit_is_cited(
    unit: str, page: PageRecord, known_slugs: set[str]
) -> bool:
    citable = unit[: _trailing_citation_cut(unit)]
    for link in extract_links(citable):
        lowered = link.lower()
        if lowered != page.slug.lower() and lowered in known_slugs:
            return True
    for source in page.sources:
        if source.startswith("raw/") and _raw_path_cited(citable, source):
            return True
    return False



def _link_like_forms(body: str) -> tuple[str, ...]:
    """The double bracket forms in a body outside the slug form.

    Code fence lines and code span text stand as example text
    and are not scanned, in the same form the link scan reads
    a body. A form whose whole content stands as a slug, letter
    case aside, is the stated link form and is not returned.
    Every other closed double bracket form is returned once,
    in the order it first stands, bounded in length so a long
    form cannot make a finding line grow with the damage.
    """
    forms: list[str] = []
    in_fence = False
    for raw_line in body.split("\n"):
        stripped = raw_line.lstrip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        line = _strip_code_spans(raw_line)
        index = 0
        while True:
            start = line.find("[[", index)
            if start < 0:
                break
            end = line.find("]]", start + 2)
            if end < 0:
                break
            content = line[start + 2 : end]
            if not is_slug(content.lower()) and content not in forms:
                if len(content) > 120:
                    shown = (
                        content[:120]
                        + "... ["
                        + str(len(content))
                        + " characters in all]"
                    )
                else:
                    shown = content
                if shown not in forms:
                    forms.append(shown)
            index = end + 2
    return tuple(forms)


_SYNTHESIS_SECTIONS = ("Question", "Answer", "Evidence", "Open questions")


def _synthesis_section_faults(page: PageRecord) -> tuple[str, ...]:
    """The section form faults of one synthesis page body.

    The four stated sections stand as headings in the stated
    order, and the Evidence section lists each supporting page
    named in the sources field once, by a double bracket link.
    Headings and links inside code fences stand as example
    text and are not read. Each missing section, each section
    standing out of the stated order, each supporting page
    missing from Evidence, and each page listed more than
    once in Evidence stands as its own named fault text.
    """
    headings: list[tuple[str, int]] = []
    lines = page.body.split("\n")
    in_fence = False
    for position, raw_line in enumerate(lines):
        stripped = raw_line.lstrip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if _HEADING_LINE.match(raw_line):
            heading_text = raw_line.strip().lstrip("#").strip()
            headings.append((heading_text, position))
    faults: list[str] = []
    positions: dict[str, int] = {}
    for section in _SYNTHESIS_SECTIONS:
        found = [pos for name, pos in headings if name == section]
        if not found:
            faults.append(
                "synthesis page carries no " + section + " section"
            )
        else:
            positions[section] = found[0]
    misordered: list[str] = []
    present = [name for name in _SYNTHESIS_SECTIONS if name in positions]
    for earlier in present:
        for later in present:
            if _SYNTHESIS_SECTIONS.index(earlier) < (
                _SYNTHESIS_SECTIONS.index(later)
            ) and positions[earlier] > positions[later]:
                for name in (earlier, later):
                    if name not in misordered:
                        misordered.append(name)
    for section in _SYNTHESIS_SECTIONS:
        if section in misordered:
            faults.append(
                "synthesis page section "
                + section
                + " stands out of the stated order: Question, "
                "Answer, Evidence, Open questions"
            )
    if "Evidence" in positions:
        start = positions["Evidence"]
        later_headings = [pos for _name, pos in headings if pos > start]
        end = min(later_headings) if later_headings else len(lines)
        evidence_links = extract_links("\n".join(lines[start + 1 : end]))
        lowered = [link.lower() for link in evidence_links]
        for source in page.sources:
            if source.startswith("raw/"):
                continue
            if source.lower() not in lowered:
                faults.append(
                    "synthesis page Evidence section does not list "
                    "the supporting page " + source
                )
        seen: list[str] = []
        for link in evidence_links:
            if link.lower() in seen:
                faults.append(
                    "synthesis page Evidence section lists "
                    + link
                    + " more than once, and each supporting page "
                    "stands listed once"
                )
                seen.append(link.lower() + " reported")
            else:
                seen.append(link.lower())
    return tuple(faults)


_AS_OF_LIKE = re.compile(r"(?i:as of) +(\d+-\d+-\d+)")
_AS_OF_EXACT = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def _as_of_shape_faults(body: str) -> tuple[str, ...]:
    """The as-of stamps in a body outside the exact digit shape.

    A stamp in the exact YYYY-MM-DD shape stands with the
    calendar check over the recorded invalid stamp texts. A
    stamp whose fields stand in another digit shape, single
    digit fields or digits from another digit set among them,
    is returned here once per distinct stamp text, bounded in
    length, so it draws AS01 instead of evading the check.
    Code fence lines and code span text are not scanned.
    """
    faults: list[str] = []
    in_fence = False
    for raw_line in body.split("\n"):
        stripped = raw_line.lstrip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        line = _strip_code_spans(raw_line)
        for match in _AS_OF_LIKE.finditer(line):
            stamp_text = match.group(1)
            if _AS_OF_EXACT.fullmatch(stamp_text):
                continue
            if len(stamp_text) > 40:
                shown = (
                    stamp_text[:40]
                    + "... ["
                    + str(len(stamp_text))
                    + " characters in all]"
                )
            else:
                shown = stamp_text
            if shown not in faults:
                faults.append(shown)
    return tuple(faults)

# ----------------------------------------------------------------
# The check set, and no other codes
# ----------------------------------------------------------------


def run_lint(
    page_set: PageSet,
    index: IndexParse,
    log: LogResult,
    mode: LintMode,
    schema_name: str,
) -> LintResult:
    """Run the full lint check set over one loaded wiki.

    page_set is the one PageSet of the run, index its IndexParse,
    log its LogResult from the one log parser, mode a LintMode,
    and schema_name the wiki name carried from the schema file
    title line, which the IX01 name check compares against the
    index title name. Returns a LintResult holding the findings
    tuple, grouped by page in discovery order with the wiki
    level group last and check code order inside a group,
    and the Coverage value. The mode is carried
    for the caller's counting, exit mapping, and rendering
    through effective_severity; the stored severity of every
    finding stands unpromoted in the record.
    """
    from brainstew.pages import PageType

    _SECTION_BY_TYPE.update(
        {
            PageType.Source: IndexSection.Sources,
            PageType.Entity: IndexSection.Entities,
            PageType.Concept: IndexSection.Concepts,
            PageType.Synthesis: IndexSection.Synthesis,
        }
    )
    pages = list(page_set.pages)
    page_group = {id(page): position for position, page in enumerate(pages)}
    wiki_group = len(pages)
    collected = []
    sequence = [0]

    def emit(
        group: int,
        code: CheckCode,
        severity: Severity,
        location: PageLocation | WikiLocation,
        fault_text: str,
    ) -> None:
        collected.append(
            (
                group,
                _CODE_RANK[code],
                sequence[0],
                Finding(
                    code=code,
                    severity=severity,
                    location=location,
                    fault_text=bounded_fault_text(fault_text),
                ),
            )
        )
        sequence[0] += 1

    def emit_page(page: PageValue, code: CheckCode, fault_text: str) -> None:
        severity = Severity.Warning if code in WARNING_CODES else Severity.Error
        emit(
            page_group[id(page)],
            code,
            severity,
            PageLocation(slug=page.slug),
            fault_text,
        )

    all_slugs_lower = {page.slug.lower() for page in pages}
    entries_by_slug: dict[str, list[IndexEntry]] = {}
    for entry in index.entries:
        entries_by_slug.setdefault(entry.slug.lower(), []).append(entry)

    # Incoming body links and source listings, counted once over
    # the whole page set: for each lowered slug, the
    # number of pages that link to it in a body, and the number
    # of pages that list it as a non raw source entry. The per
    # page OR01 check below reads these two counts and subtracts
    # the page's own contribution, which is the "other page"
    # form of the check, instead of rescanning the whole
    # page set for every page.
    link_counts: dict[str, int] = {}
    source_counts: dict[str, int] = {}
    for other in pages:
        if not isinstance(other, PageRecord):
            continue
        for lowered in {link.lower() for link in other.links}:
            link_counts[lowered] = link_counts.get(lowered, 0) + 1
        for lowered in {
            source.lower() for source in other.sources if not source.startswith("raw/")
        }:
            source_counts[lowered] = source_counts.get(lowered, 0) + 1

    # Per page checks over the read pages, and the read fault
    # findings of the faulted pages.
    coverage_rows = []
    for page in pages:
        if isinstance(page, FaultedPage):
            state = page.read_state
            if isinstance(state, FrontmatterFaulted):
                for fault in state.findings:
                    emit(
                        page_group[id(page)],
                        fault.code,
                        fault.severity,
                        PageLocation(slug=page.slug),
                        fault.fault_text,
                    )
            elif isinstance(state, Oversize):
                emit_page(
                    page,
                    CheckCode.FM02,
                    f"page file is {state.size} bytes, over the "
                    "1000000 byte limit, and was not read as a page",
                )
            elif isinstance(state, Unreadable):
                emit_page(
                    page,
                    CheckCode.FM02,
                    f"page file could not be read: {state.reason}",
                )
            else:
                emit_page(
                    page,
                    CheckCode.FM02,
                    "page file could not be read as a page",
                )
            if page.declared_type is not None and (
                page.declared_type is not page.page_type
            ):
                emit_page(
                    page,
                    CheckCode.TY01,
                    f"page type {page.declared_type.value} does not match "
                    f"its folder type {page.page_type.value}",
                )
            if not is_slug(page.slug):
                emit_page(
                    page,
                    CheckCode.SL01,
                    f"page file stem {page.slug} is not a slug in "
                    "the slug form",
                )
            coverage_rows.append(PageCoverage(slug=page.slug, cited=0, counted=0))
            continue
        if not isinstance(page, PageRecord):
            continue
        if not is_slug(page.slug):
            emit_page(
                page,
                CheckCode.SL01,
                f"page file stem {page.slug} is not a slug in "
                "the slug form, naming the file "
                f"{page.path}",
            )
            coverage_rows.append(PageCoverage(slug=page.slug, cited=0, counted=0))
            continue
        if page.page_type is not page.folder_type:
            emit_page(
                page,
                CheckCode.TY01,
                f"page type {page.page_type.value} does not match "
                f"its folder type {page.folder_type.value}",
            )
        if page.page_type.value == "synthesis":
            for fault_text in _synthesis_section_faults(page):
                emit_page(page, CheckCode.TY01, fault_text)
        broken = []
        for link in page.links:
            if link.lower() not in all_slugs_lower and link not in broken:
                broken.append(link)
        for link in broken:
            emit_page(
                page,
                CheckCode.LK01,
                f"body link [[{link}]] names no page in the wiki",
            )
        for form in _link_like_forms(page.body):
            emit_page(
                page,
                CheckCode.LK01,
                f"body link [[{form}]] is not in the stated "
                "double bracket slug form",
            )
        # OR01, both limbs: no other page
        # links to this page in a body, and no other page lists
        # it in its sources as a source page for a raw file. The
        # counts above include this page's own contribution,
        # which is subtracted here, so a self link or a self
        # listing does not defeat the warning.
        lowered_slug = page.slug.lower()
        incoming_count = link_counts.get(lowered_slug, 0)
        if lowered_slug in {link.lower() for link in page.links}:
            incoming_count -= 1
        listed_count = source_counts.get(lowered_slug, 0)
        if any(
            source.lower() == lowered_slug and not source.startswith("raw/")
            for source in page.sources
        ):
            listed_count -= 1
        if incoming_count <= 0 and listed_count <= 0:
            emit_page(
                page,
                CheckCode.OR01,
                "no other page links to this page, and it is not "
                "listed as a source page for a raw file",
            )
        root = pathlib.Path(page.path).parents[2]
        for source in page.sources:
            if source.startswith("raw/"):
                if os.path.islink(root / "raw") or os.path.islink(
                    root / source
                ):
                    emit_page(
                        page,
                        CheckCode.SR01,
                        f"sources entry {source} is reached through "
                        "a symlinked raw file or folder",
                    )
                elif not (root / source).is_file():
                    emit_page(
                        page,
                        CheckCode.SR01,
                        f"sources entry {source} names no file standing under raw/",
                    )
            elif source.lower() == page.slug.lower():
                emit_page(
                    page,
                    CheckCode.SR01,
                    f"sources entry {source} names the page itself, "
                    "and a page is not a source for itself",
                )
            elif source.lower() not in all_slugs_lower:
                emit_page(
                    page,
                    CheckCode.SR01,
                    f"sources entry {source} names no page in the wiki",
                )
        for stamp_text in page.invalid_as_of_texts:
            emit_page(
                page,
                CheckCode.AS01,
                f"as of stamp {stamp_text} is not a real calendar date",
            )
        for stamp_text in _as_of_shape_faults(page.body):
            emit_page(
                page,
                CheckCode.AS01,
                f"as of stamp {stamp_text} is not in the "
                "YYYY-MM-DD form",
            )
        seen_sections: dict[tuple[int, str], int] = {}
        for link, section in zip(page.links, page.link_sections):
            key = (section, link.lower())
            seen_sections[key] = seen_sections.get(key, 0) + 1
        reported = set()
        for link, section in zip(page.links, page.link_sections):
            key = (section, link.lower())
            if seen_sections[key] > 1 and key not in reported:
                reported.add(key)
                emit_page(
                    page,
                    CheckCode.DP01,
                    f"slug {link} is linked more than once within "
                    "one section of this page body",
                )
        own_entries = entries_by_slug.get(page.slug.lower(), [])
        if own_entries:
            entry = own_entries[0]
            if _normalize_summary(entry.summary_text) != _normalize_summary(
                page.summary
            ):
                emit_page(
                    page,
                    CheckCode.SD01,
                    "index entry summary differs from the page "
                    "summary after normalization",
                )
        units = split_claim_units(page.body)
        cited = sum(
            1
            for unit in units
            if _unit_is_cited(unit, page, all_slugs_lower)
        )
        coverage_rows.append(
            PageCoverage(slug=page.slug, cited=cited, counted=len(units))
        )
        if len(units) > cited:
            emit_page(
                page,
                CheckCode.CV01,
                f"{len(units) - cited} of {len(units)} claim units "
                "on this page carry no citation",
            )

    # Duplicate slugs, at wiki level.
    by_lower: dict[str, list[str]] = {}
    for page in pages:
        by_lower.setdefault(page.slug.lower(), []).append(page.slug)
    for lowered, slugs in by_lower.items():
        if len(slugs) > 1:
            emit(
                wiki_group,
                CheckCode.DU01,
                Severity.Error,
                WikiLocation(),
                f"duplicate slug {lowered} stands on {len(slugs)} "
                "pages, compared case insensitively",
            )

    # Skipped files and folders, as SY01 warnings. A folder
    # skipped because it could not be listed is named for
    # that condition, never as symlinked, and the discovery
    # failure line beside it keeps the true reason. Only the
    # schema file at the root itself is suppressed
    # here, because the schema fault stands in its own IX01
    # form in the index checks below. A symlinked file named
    # AGENTS.md inside a page folder is a skipped symlinked
    # page file like any other name and draws SY01.
    schema_path = (
        pathlib.Path(page_set.root) / "AGENTS.md" if page_set.root else None
    )
    unlistable = set(page_set.unlistable_folders)
    for skipped_path in page_set.skipped:
        if schema_path is not None and pathlib.Path(skipped_path) == schema_path:
            continue
        if skipped_path in unlistable:
            fault_text = (
                "skipped page folder that could not be listed: "
                + skipped_path
            )
        else:
            fault_text = (
                "skipped symlinked page file or folder: "
                + skipped_path
            )
        emit(
            wiki_group,
            CheckCode.SY01,
            Severity.Warning,
            WikiLocation(),
            fault_text,
        )

    # Index checks.
    if index.wiki_name == "":
        emit(
            wiki_group,
            CheckCode.IX01,
            Severity.Error,
            WikiLocation(),
            "the index title line is missing",
        )
    elif page_set.schema_failure is not None:
        # A schema file that could not be read is reported
        # in its own form, carrying the recorded failure text,
        # never as a name disagreement against an empty name.
        emit(
            wiki_group,
            CheckCode.IX01,
            Severity.Error,
            WikiLocation(),
            page_set.schema_failure,
        )
    elif schema_name == "":
        emit(
            wiki_group,
            CheckCode.IX01,
            Severity.Error,
            WikiLocation(),
            "no schema name stands from the schema file AGENTS.md, "
            "so the index name cannot be checked against the "
            "schema name",
        )
    elif index.wiki_name != schema_name:
        emit(
            wiki_group,
            CheckCode.IX01,
            Severity.Error,
            WikiLocation(),
            f"index name {index.wiki_name} does not agree with "
            f"the schema name {schema_name}",
        )
    for fault_line in index.faults:
        emit(
            wiki_group,
            CheckCode.IX01,
            Severity.Error,
            WikiLocation(),
            f"index line stands in no known form: {fault_line}",
        )
    for page in pages:
        if not is_slug(page.slug):
            continue
        own_entries = entries_by_slug.get(page.slug.lower(), [])
        if not own_entries:
            emit_page(
                page,
                CheckCode.IX01,
                "page stands in the page set and is not listed in the index",
            )
            continue
        if len(own_entries) > 1:
            emit_page(
                page,
                CheckCode.IX01,
                f"page is listed {len(own_entries)} times in the "
                "index, not exactly once",
            )
        expected_section = _SECTION_BY_TYPE.get(page.page_type)
        if (
            isinstance(page, PageRecord)
            and expected_section is not None
            and own_entries[0].section is not expected_section
        ):
            emit_page(
                page,
                CheckCode.IX01,
                "page is listed under the index heading "
                f"{own_entries[0].section.value}, not under its "
                f"type heading {expected_section.value}",
            )
    for entry in index.entries:
        if entry.slug.lower() not in all_slugs_lower:
            emit(
                wiki_group,
                CheckCode.IX02,
                Severity.Error,
                WikiLocation(),
                f"index entry names the unknown slug {entry.slug}",
            )
    expected_headings = (
        (2, "Sources"),
        (2, "Entities"),
        (2, "Concepts"),
        (2, "Synthesis"),
    )
    if tuple(index.headings) != expected_headings:
        emit(
            wiki_group,
            CheckCode.IX03,
            Severity.Error,
            WikiLocation(),
            "index headings do not stand in the required "
            "order: Sources, Entities, Concepts, Synthesis, "
            "each a level two heading",
        )

    # Log checks, consuming the one log parser result.
    if isinstance(log, Malformed):
        for fault in log.findings:
            if (
                fault.code is CheckCode.LG02
                and "earlier than the date of the entry before it" in fault.fault_text
            ):
                emit(
                    wiki_group,
                    CheckCode.LO01,
                    Severity.Error,
                    WikiLocation(),
                    fault.fault_text,
                )
            else:
                emit(
                    wiki_group,
                    fault.code,
                    fault.severity,
                    fault.location,
                    fault.fault_text,
                )
    elif isinstance(log, Parsed):
        # LO01, date order over the parsed entries in file order
        #: an entry dated earlier than the entry before
        # it is reported here, in the form the parser's former
        # LG02 statement carried.
        previous_date: datetime.date | None = None
        for log_entry in log.entries:
            if previous_date is not None and log_entry.date < previous_date:
                emit(
                    wiki_group,
                    CheckCode.LO01,
                    Severity.Error,
                    WikiLocation(),
                    f"log entry date {log_entry.date.isoformat()} is "
                    "earlier than the date of the entry before it",
                )
            previous_date = log_entry.date
        # LG03 naming, read off two token sets built once over
        # the whole log body text, instead of one regex
        # search of the whole text per page. A slug stands named
        # exactly when it stands as a whole token of slug
        # characters, which is the boundary form the former
        # regex read; a page path stands named when it stands as
        # a whole token of path characters, the delimited form
        # log entry bodies name paths in, with a sentence final
        # full stop read as a delimiter and not as part of the
        # path.
        named_slugs: set[str] = set()
        named_paths: set[str] = set()
        for entry in log.entries:
            for line in entry.body_lines:
                named_slugs.update(
                    re.findall(r"[A-Za-z0-9-]+", line.lower())
                )
                for token in re.findall(r"[A-Za-z0-9/._-]+", line):
                    named_paths.add(token)
                    named_paths.add(token.rstrip("."))
        for page in pages:
            if not is_slug(page.slug):
                continue
            if page.slug.lower() not in entries_by_slug:
                continue
            named = page.slug.lower() in named_slugs or page.path in named_paths
            if not named:
                emit_page(
                    page,
                    CheckCode.LG03,
                    "no log entry body names this page by its slug or by its file path",
                )

    collected.sort(key=lambda item: (item[0], item[1], item[2]))
    findings = tuple(item[3] for item in collected)
    coverage = Coverage(
        per_page=tuple(coverage_rows),
        total_cited=sum(row.cited for row in coverage_rows),
        total_counted=sum(row.counted for row in coverage_rows),
    )
    # The end of run stat only comparison over the state
    # discovery recorded. The outcome rides on the result for
    # the command
    # line module's reporting line; the exit form of the run is
    # unchanged by it.
    return LintResult(
        findings=findings,
        coverage=coverage,
        state_changed=state_changed_during_run(page_set),
    )
