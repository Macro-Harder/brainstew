"""Lint module for Brainstew.

Owns the check set of brief section 5.7 and nothing else,
including sentence segmentation for the coverage figure (plan
opening 11) and the summary normalization function used for the
SD01 index comparison. It consumes a page set, an index parse,
and a log parse, and returns finding records and the citation
coverage figure. It fixes nothing: the command reports only.

The Finding family (CheckCode, Severity, PageLocation,
WikiLocation, Finding) stands in one home only, in
brainstew/frontmatter.py, which holds the full twenty code set
and types the finding location as the PageLocation or
WikiLocation union. That route stands recorded by
brainstew-build-04 in records/STEP-14-build-04.md as the build
team decision on the Lead Engineer red flag RF-1. This module
imports the family and lands no copy of it, and
brainstew/log.py imports the same family, so a finding crosses
from the frontmatter reader or the log parser into this module
unchanged in type. Plan section 3.2 names the Finding record
under this module; the recorded route supersedes that naming,
because a lint home would make the frontmatter module depend
on the lint module and stand the dependency on its head.

The log checks LG01, LG02, LG03, and LO01 consume the one log
parser of brainstew/log.py through the LogResult value this
module is handed (opening 9); no second log grammar stands
here. The reading of the date order fault stands as this seat
recorded it in its first sitting: the parser reports a date
order fault as an LG02 finding whose fault text states that
the entry date is earlier than the date of the entry before
it, and this module turns that stated fault into its LO01
finding. LG01 findings, and LG02 findings of any other stated
fault, pass through under their own codes.
"""

import dataclasses
import enum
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
from brainstew.log import Malformed, Parsed
from brainstew.pages import (
    FaultedPage,
    FrontmatterFaulted,
    IndexSection,
    Oversize,
    PageRecord,
    Unreadable,
    extract_links,
)

CODE_ORDER = (
    CheckCode.FM01, CheckCode.FM02, CheckCode.TY01, CheckCode.DU01,
    CheckCode.SY01, CheckCode.LK01, CheckCode.OR01, CheckCode.IX01,
    CheckCode.IX02, CheckCode.IX03, CheckCode.LG01, CheckCode.LG02,
    CheckCode.LG03, CheckCode.SR01, CheckCode.SL01, CheckCode.AS01,
    CheckCode.SD01, CheckCode.LO01, CheckCode.DP01, CheckCode.CV01,
)
_CODE_RANK = {code: rank for rank, code in enumerate(CODE_ORDER)}
WARNING_CODES = frozenset(
    (CheckCode.OR01, CheckCode.DP01, CheckCode.CV01, CheckCode.SY01)
)
_SECTION_BY_TYPE = {}


class LintMode(enum.Enum):
    """The two lint modes of plan section 3.4 (opening 19)."""

    Plain = "plain"
    Strict = "strict"


def effective_severity(severity: Severity, mode: LintMode) -> Severity:
    """Return the effective severity of one severity under a mode.

    This is the one strict promotion point of opening 19. It is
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
    """The coverage figure of plan section 3.3.

    Holds one PageCoverage per page in discovery order, in the
    per_page field, and the wiki total as the sums over the
    pages counted, in the total_cited and total_counted fields.
    The printed forms stand in opening 16: per page, coverage:
    X of Y claims cited; as a total, coverage total: X of Y
    claims cited; with the limit line and the scope line of
    brief section 5.7 standing under the figure in the report.
    """

    per_page: tuple
    total_cited: int
    total_counted: int

    @property
    def total(self):
        return (self.total_cited, self.total_counted)


@dataclasses.dataclass(frozen=True)
class LintResult:
    """The one return value of run_lint (plan section 3.3)."""

    findings: tuple
    coverage: Coverage


# ----------------------------------------------------------------
# Sentence segmentation (opening 11)
# ----------------------------------------------------------------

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


def _dot_ends_sentence(text: str, index: int) -> bool:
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
    if _ABBREVIATION_TAIL.search(text[: index + 1]):
        return False
    word_start = index
    while word_start > 0 and text[word_start - 1].isalpha():
        word_start -= 1
    word = text[word_start:index]
    rest = text[index + 1:]
    if (
        _TITLE_ABBREVIATION.match(word)
        and rest.startswith(" ")
        and len(rest) > 1
        and rest[1].isupper()
    ):
        return False
    return True


def _split_sentences(text: str) -> list:
    units = []
    start = 0
    index = 0
    length = len(text)
    while index < length:
        char = text[index]
        if char in ".!?":
            if char == "." and not _dot_ends_sentence(text, index):
                index += 1
                continue
            rest = text[index + 1:]
            if rest.strip() == "":
                units.append(text[start: index + 1].strip())
                start = length
                index = length
                break
            if rest[0] == " " and len(rest) > 1 and rest[1].isupper():
                units.append(text[start: index + 1].strip())
                start = index + 1
                index = start
                continue
        index += 1
    tail = text[start:].strip()
    if tail:
        units.append(tail)
    return [unit for unit in units if unit]


def split_claim_units(body: str) -> tuple:
    """Split a page body into its claim units (opening 11).

    The counted text is the body only, excluding headings, code
    fences and code spans, and blockquote lines. A claim unit is
    one sentence, whether the sentence stands in a paragraph or
    in a bullet line. A text fragment carrying no sentence
    ending punctuation stands as one unit, under the end of the
    paragraph limb of the rule.
    """
    text = body.replace("\r\n", "\n").replace("\r", "\n")
    units = []
    paragraph = []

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
    """The SD01 normalization of brief section 5.7.

    Leading and trailing whitespace is stripped and every
    internal run of whitespace collapses to a single space.
    Comparison after this is exact and case sensitive.
    """
    return " ".join(text.split())


def _unit_is_cited(unit: str, page: PageRecord) -> bool:
    for link in extract_links(unit):
        if link.lower() != page.slug.lower():
            return True
    for source in page.sources:
        if source.startswith("raw/") and source in unit:
            return True
    return False


# ----------------------------------------------------------------
# The check set (brief section 5.7, and no other codes)
# ----------------------------------------------------------------


def run_lint(page_set, index, log, mode, schema_name: str) -> LintResult:
    """Run the full lint check set over one loaded wiki.

    page_set is the one PageSet of the run, index its IndexParse,
    log its LogResult from the one log parser, mode a LintMode,
    and schema_name the wiki name carried from the schema file
    title line, which the IX01 name check compares against the
    index title name. Returns a LintResult holding the findings
    tuple, grouped by page in discovery order with the wiki
    level group last and check code order inside a group
    (opening 13), and the Coverage value. The mode is carried
    for the caller's counting, exit mapping, and rendering
    through effective_severity; the stored severity of every
    finding stands unpromoted in the record (opening 19).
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

    def emit(group: int, code, severity, location, fault_text: str) -> None:
        collected.append(
            (
                group,
                _CODE_RANK[code],
                sequence[0],
                Finding(
                    code=code,
                    severity=severity,
                    location=location,
                    fault_text=fault_text,
                ),
            )
        )
        sequence[0] += 1

    def emit_page(page, code, fault_text: str) -> None:
        severity = (
            Severity.Warning if code in WARNING_CODES else Severity.Error
        )
        emit(
            page_group[id(page)],
            code,
            severity,
            PageLocation(slug=page.slug),
            fault_text,
        )

    all_slugs_lower = {page.slug.lower() for page in pages}
    entries_by_slug = {}
    for entry in index.entries:
        entries_by_slug.setdefault(entry.slug.lower(), []).append(entry)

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
                    "page file is %d bytes, over the 1000000 byte "
                    "limit, and was not read as a page" % state.size,
                )
            elif isinstance(state, Unreadable):
                emit_page(
                    page,
                    CheckCode.FM02,
                    "page file could not be read: %s" % state.reason,
                )
            else:
                emit_page(
                    page,
                    CheckCode.FM02,
                    "page file could not be read as a page",
                )
            if not is_slug(page.slug):
                emit_page(
                    page,
                    CheckCode.SL01,
                    "page file stem %s is not a slug in the brief "
                    "section 5.3 form" % page.slug,
                )
            coverage_rows.append(PageCoverage(slug=page.slug, cited=0, counted=0))
            continue
        if not isinstance(page, PageRecord):
            continue
        if not is_slug(page.slug):
            emit_page(
                page,
                CheckCode.SL01,
                "page file stem %s is not a slug in the brief "
                "section 5.3 form, naming the file %s"
                % (page.slug, page.path),
            )
            coverage_rows.append(PageCoverage(slug=page.slug, cited=0, counted=0))
            continue
        if page.page_type is not page.folder_type:
            emit_page(
                page,
                CheckCode.TY01,
                "page type %s does not match its folder type %s"
                % (page.page_type.value, page.folder_type.value),
            )
        broken = []
        for link in page.links:
            if link.lower() not in all_slugs_lower and link not in broken:
                broken.append(link)
        for link in broken:
            emit_page(
                page,
                CheckCode.LK01,
                "body link [[%s]] names no page in the wiki" % link,
            )
        incoming = False
        for other in pages:
            if other is page or not isinstance(other, PageRecord):
                continue
            if page.slug.lower() in {link.lower() for link in other.links}:
                incoming = True
                break
        if not incoming:
            emit_page(
                page,
                CheckCode.OR01,
                "no other page links to this page, and it is not "
                "listed as a source page for a raw file",
            )
        root = pathlib.Path(page.path).parents[2]
        for source in page.sources:
            if source.startswith("raw/"):
                if not (root / source).is_file():
                    emit_page(
                        page,
                        CheckCode.SR01,
                        "sources entry %s names no file standing "
                        "under raw/" % source,
                    )
            elif source.lower() == page.slug.lower():
                emit_page(
                    page,
                    CheckCode.SR01,
                    "sources entry %s names the page itself, and a "
                    "page is not a source for itself" % source,
                )
            elif source.lower() not in all_slugs_lower:
                emit_page(
                    page,
                    CheckCode.SR01,
                    "sources entry %s names no page in the wiki" % source,
                )
        for stamp_text in page.invalid_as_of_texts:
            emit_page(
                page,
                CheckCode.AS01,
                "as of stamp %s is not a real calendar date" % stamp_text,
            )
        seen_sections = {}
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
                    "slug %s is linked more than once within one "
                    "section of this page body" % link,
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
        cited = sum(1 for unit in units if _unit_is_cited(unit, page))
        coverage_rows.append(
            PageCoverage(slug=page.slug, cited=cited, counted=len(units))
        )
        if len(units) > cited:
            emit_page(
                page,
                CheckCode.CV01,
                "%d of %d claim units on this page carry no citation"
                % (len(units) - cited, len(units)),
            )

    # Duplicate slugs, at wiki level (brief section 5.5 grouping).
    by_lower = {}
    for page in pages:
        by_lower.setdefault(page.slug.lower(), []).append(page.slug)
    for lowered, slugs in by_lower.items():
        if len(slugs) > 1:
            emit(
                wiki_group,
                CheckCode.DU01,
                Severity.Error,
                WikiLocation(),
                "duplicate slug %s stands on %d pages, compared "
                "case insensitively" % (lowered, len(slugs)),
            )

    # Skipped symlinked files and folders, as SY01 warnings.
    for skipped_path in page_set.skipped:
        emit(
            wiki_group,
            CheckCode.SY01,
            Severity.Warning,
            WikiLocation(),
            "skipped symlinked page file or folder: %s" % skipped_path,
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
    elif index.wiki_name != schema_name:
        emit(
            wiki_group,
            CheckCode.IX01,
            Severity.Error,
            WikiLocation(),
            "index name %s does not agree with the schema name %s"
            % (index.wiki_name, schema_name),
        )
    for fault_line in index.faults:
        emit(
            wiki_group,
            CheckCode.IX01,
            Severity.Error,
            WikiLocation(),
            "index line stands in no known form: %s" % fault_line,
        )
    for page in pages:
        if not is_slug(page.slug):
            continue
        own_entries = entries_by_slug.get(page.slug.lower(), [])
        if not own_entries:
            emit_page(
                page,
                CheckCode.IX01,
                "page stands in the page set and is not listed "
                "in the index",
            )
            continue
        if len(own_entries) > 1:
            emit_page(
                page,
                CheckCode.IX01,
                "page is listed %d times in the index, not "
                "exactly once" % len(own_entries),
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
                "page is listed under the index heading %s, not "
                "under its type heading %s"
                % (own_entries[0].section.value, expected_section.value),
            )
    for entry in index.entries:
        if entry.slug.lower() not in all_slugs_lower:
            emit(
                wiki_group,
                CheckCode.IX02,
                Severity.Error,
                WikiLocation(),
                "index entry names the unknown slug %s" % entry.slug,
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
            "index headings do not stand in the brief section "
            "5.4 order: Sources, Entities, Concepts, Synthesis, "
            "each a level two heading",
        )

    # Log checks, consuming the one log parser result (opening 9).
    if isinstance(log, Malformed):
        for fault in log.findings:
            if (
                fault.code is CheckCode.LG02
                and "earlier than the date of the entry before it"
                in fault.fault_text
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
        body_text = "\n".join(
            line for entry in log.entries for line in entry.body_lines
        )
        for page in pages:
            if not is_slug(page.slug):
                continue
            if page.slug.lower() not in entries_by_slug:
                continue
            named = (
                re.search(
                    r"(?<![A-Za-z0-9-])"
                    + re.escape(page.slug)
                    + r"(?![A-Za-z0-9-])",
                    body_text,
                    flags=re.IGNORECASE,
                )
                is not None
                or page.path in body_text
            )
            if not named:
                emit_page(
                    page,
                    CheckCode.LG03,
                    "no log entry body names this page by its slug "
                    "or by its file path",
                )

    collected.sort(key=lambda item: (item[0], item[1], item[2]))
    findings = tuple(item[3] for item in collected)
    coverage = Coverage(
        per_page=tuple(coverage_rows),
        total_cited=sum(row.cited for row in coverage_rows),
        total_counted=sum(row.counted for row in coverage_rows),
    )
    return LintResult(findings=findings, coverage=coverage)
