"""Log grammar module: parsing and selection of wiki log entries.

Owns the log grammar of brief section 5.4 and the tail and filter
selection of brief section 5.5. The date rule is not built here: entry
dates are validated through the one shared validator,
validate_date in brainstew/frontmatter.py (plan opening 7).

The parser returns an algebraic LogResult. Parsed holds the entries
tuple. Malformed holds a tuple of Finding values. One malformed entry
blocks every log read: no degraded or partial read form stands, so a
Malformed result carries no entries at all.

The Finding family (CheckCode, Severity, PageLocation, WikiLocation,
Finding) stands in one home only, in brainstew/frontmatter.py, under
the build team route on the Lead Engineer red flag RF-1 recorded by
brainstew-build-04 in records/STEP-14-build-04.md. This module imports
that family and holds no copy of it, so a finding this parser builds
crosses into the lint module unchanged in type. The frontmatter
CheckCode set carries LG03 and LO01 beside LG01 and LG02, as opening
9 assigns those checks to this parser through the lint module.
"""

import datetime
import re
from dataclasses import dataclass
from enum import Enum

from brainstew.frontmatter import (
    CheckCode,
    Finding,
    Severity,
    WikiLocation,
    validate_date,
)


class LogOp(Enum):
    """The three log operation values of brief section 5.4."""

    Ingest = "ingest"
    Query = "query"
    Lint = "lint"


@dataclass(frozen=True)
class LogEntry:
    """One parsed log entry, in the plan section 3.2 shape."""

    date: datetime.date
    op: LogOp
    title: str
    heading_line: str
    body_lines: tuple[str, ...]
    position: int


class LogResult:
    """Base of the algebraic log parse result."""


@dataclass(frozen=True)
class Parsed(LogResult):
    """A log that parsed whole, holding its entries in file order."""

    entries: tuple[LogEntry, ...]


@dataclass(frozen=True)
class Malformed(LogResult):
    """A log that failed the grammar, holding its findings only."""

    findings: tuple[Finding, ...]


_HEADING = re.compile(r"^## \[([0-9]{4}-[0-9]{2}-[0-9]{2})\] ([^ ]+) \| (.*)$")

_OP_BY_TEXT = {
    "ingest": LogOp.Ingest,
    "query": LogOp.Query,
    "lint": LogOp.Lint,
}


def _finding(code: CheckCode, fault_text: str) -> Finding:
    return Finding(
        code=code,
        severity=Severity.Error,
        location=WikiLocation(),
        fault_text=fault_text,
    )


def _normalise_line_endings(text: str) -> str:
    """Read CRLF and CR line endings as one line ending (opening 4)."""
    return text.replace("\r\n", "\n").replace("\r", "\n")


_FAULT_LINE_LIMIT = 120


def _excerpt(line: str) -> str:
    """A bounded excerpt of one offending line, for a fault text.

    R15-06: a fault text embeds at most the first 120 characters of
    the offending line, with the full length stated where the line
    is longer, so a damaged line cannot make the report that names
    it grow with the damage. The bound is this module's stated form
    of REQ-BOUND-01 for log fault texts.
    """
    if len(line) <= _FAULT_LINE_LIMIT:
        return line
    return line[:_FAULT_LINE_LIMIT] + f"... [line of {len(line)} characters, truncated]"


def parse_log(text: str | bytes) -> LogResult:
    """Parse log text under the brief section 5.4 grammar.

    Returns Parsed holding the entries tuple, or Malformed holding a
    tuple of Finding values. A log holding no entries, standing as
    blank lines only, is a Parsed result with an empty entries tuple
    (plan opening 9). Raises nothing for a grammar fault.

    A leading byte order mark is stripped before parsing, as the
    page and index grammars strip one (brief section 5.3). Date
    order is not a grammar fault: entries stand in file order in a
    Parsed result whatever their dates, and the date order check is
    lint's LO01 over the parsed entries (plan OP-8).
    """
    if isinstance(text, bytes):
        try:
            text = text.decode("utf-8")
        except UnicodeDecodeError as exc:
            return Malformed(
                findings=(
                    _finding(
                        CheckCode.LG01,
                        f"log text is not valid UTF-8: {exc}",
                    ),
                )
            )
    text = _normalise_line_endings(text)
    text = text.removeprefix("\ufeff")
    lines = text.split("\n")

    findings: list[Finding] = []
    entries: list[LogEntry] = []
    current_date: datetime.date | None = None
    current_op: LogOp | None = None
    current_title = ""
    current_heading = ""
    current_body: list[str] = []
    have_entry = False
    in_broken_entry = False

    def close_entry() -> None:
        if have_entry and current_date is not None and current_op is not None:
            entries.append(
                LogEntry(
                    date=current_date,
                    op=current_op,
                    title=current_title,
                    heading_line=current_heading,
                    body_lines=tuple(current_body),
                    position=len(entries),
                )
            )

    for line in lines:
        if line.strip() == "":
            continue
        if line.startswith("## "):
            match = _HEADING.match(line)
            if match is None:
                findings.append(
                    _finding(
                        CheckCode.LG01,
                        f"malformed log heading: {_excerpt(line)}",
                    )
                )
                in_broken_entry = True
                continue
            date_text, op_text, title = match.groups()
            if op_text not in _OP_BY_TEXT:
                findings.append(
                    _finding(
                        CheckCode.LG01,
                        "log heading names an operation outside ingest, "
                        f"query, and lint: {_excerpt(line)}",
                    )
                )
                in_broken_entry = True
                continue
            if "|" in title:
                findings.append(
                    _finding(
                        CheckCode.LG01,
                        f"log entry title contains a pipe character: {_excerpt(line)}",
                    )
                )
                in_broken_entry = True
                continue
            if title.strip() == "":
                findings.append(
                    _finding(
                        CheckCode.LG01,
                        f"log entry title is empty: {_excerpt(line)}",
                    )
                )
                in_broken_entry = True
                continue
            entry_date = validate_date(date_text)
            if entry_date is None:
                findings.append(
                    _finding(
                        CheckCode.LG02,
                        f"log entry date is not a real calendar date: {date_text}",
                    )
                )
                in_broken_entry = True
                continue
            # Date order stands unchecked here: it is lint's LO01
            # over the parsed entries, not a grammar fault, so an
            # out of order date never blocks the read (OP-8).
            close_entry()
            current_date = entry_date
            current_op = _OP_BY_TEXT[op_text]
            current_title = title
            current_heading = line
            current_body = []
            have_entry = True
            in_broken_entry = False
            continue
        if in_broken_entry:
            continue
        if not have_entry:
            findings.append(
                _finding(
                    CheckCode.LG01,
                    f"content outside a log entry: {_excerpt(line)}",
                )
            )
            continue
        if line.startswith("- "):
            current_body.append(line)
            continue
        findings.append(
            _finding(
                CheckCode.LG01,
                f"line inside a log entry is not a bullet line: {_excerpt(line)}",
            )
        )

    close_entry()
    if findings:
        return Malformed(findings=tuple(findings))
    return Parsed(entries=tuple(entries))


def _coerce_op(op: LogOp | str | None) -> LogOp | None:
    if op is None or isinstance(op, LogOp):
        return op
    if isinstance(op, str):
        if op in _OP_BY_TEXT:
            return _OP_BY_TEXT[op]
        for member in LogOp:
            if member.name == op:
                return member
    raise ValueError(
        f"select_entries: op must be one of ingest, query, lint, or None; got {op!r}"
    )


def select_entries(
    entries: tuple[LogEntry, ...],
    op: LogOp | None,
    count: int,
) -> tuple[LogEntry, ...]:
    """Select the last count entries matching op, in file order.

    A count of zero selects no entries. Equal dates stand in file
    order, because selection never reorders the entries it is given.
    """
    if count < 0:
        raise ValueError(f"select_entries: count must not be negative; got {count}")
    wanted = _coerce_op(op)
    if wanted is None:
        matched = tuple(entries)
    else:
        matched = tuple(entry for entry in entries if entry.op is wanted)
    if count == 0:
        return ()
    return matched[-count:]


def render_entry(entry: LogEntry) -> str:
    """Render one entry in its stored form (plan opening 15).

    The heading line stands exactly as it stands in the file, then
    its bullet lines exactly as they stand. No heading is rebuilt.
    """
    return "\n".join((entry.heading_line,) + tuple(entry.body_lines))
