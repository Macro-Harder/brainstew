"""Log grammar module: parsing and selection of wiki log entries.

Owns the log grammar and the tail and filter selection. The
date rule is not built here: entry dates are validated through
the one shared validator, validate_date in
brainstew/frontmatter.py.

The parser returns an algebraic LogResult. Parsed holds the entries
tuple. Malformed holds a tuple of Finding values. One malformed entry
blocks every log read: no degraded or partial read form stands, so a
Malformed result carries no entries at all.

The Finding family (CheckCode, Severity, PageLocation, WikiLocation,
Finding) stands in one home only, in brainstew/frontmatter.py. This module imports that family and
holds no copy of it, so a finding this parser builds crosses
into the lint module unchanged in type. The frontmatter
CheckCode set carries LG03 and LO01 beside LG01 and LG02,
because those checks read the log through this parser and the
lint module.
"""

import collections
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


ZERO_COUNT_LINE = (
    "log: -n 0 reads and parses no entries; "
    "the whole log file was not parsed"
)
"""The output line for a zero count log read.

A zero count read returns the header only at exit 0. It reads
and parses no entries, so the whole log file parse rule that
governs every other log read does not apply to it, and a
malformed log does not block it. The line states that
precedence in the output itself.
"""


class LogOp(Enum):
    """The three log operation values."""

    Ingest = "ingest"
    Query = "query"
    Lint = "lint"


@dataclass(frozen=True)
class LogEntry:
    """One parsed log entry."""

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
    """Read CRLF and CR line endings as one line ending."""
    return text.replace("\r\n", "\n").replace("\r", "\n")


_FAULT_LINE_LIMIT = 120


def _excerpt(line: str) -> str:
    """A bounded excerpt of one offending line, for a fault text.

    A fault text embeds at most the first 120 characters of the
    offending line, with the full length stated where the line
    is longer, so a damaged line cannot make the report that
    names it grow with the damage.
    """
    if len(line) <= _FAULT_LINE_LIMIT:
        return line
    return line[:_FAULT_LINE_LIMIT] + f"... [line of {len(line)} characters, truncated]"


class _LineDecodeProblem(Exception):
    """Internal signal carrying one line decode failure."""


def _text_lines(lines):
    """Yield text lines from str or bytes lines, one at a time.

    Line endings in the CRLF and CR forms read as one line
    ending, in the same form the whole text parse reads them.
    A bytes line that is not valid UTF-8 raises the internal
    decode signal carrying the decode error.
    """
    for item in lines:
        if isinstance(item, bytes):
            try:
                item = item.decode("utf-8")
            except UnicodeDecodeError as exc:
                raise _LineDecodeProblem(str(exc)) from exc
        for part in _normalise_line_endings(item).split("\n"):
            yield part


def _parse_log_lines(lines, select_op, select_count):
    """Parse log lines incrementally under the log grammar.

    Lines are read one at a time and no whole file text or
    whole line list stands in memory. Where select_count
    stands as None every parsed entry is retained, as the
    lint checks require. Where a count stands, only the last
    count entries matching select_op are retained, in file
    order, while every line of the file still stands
    validated and one malformed entry anywhere still blocks
    the read. No size ceiling value stands in this form. A
    line that cannot be decoded returns a Malformed result
    carrying the finding that names the failure.
    """
    findings: list[Finding] = []
    if select_count is None:
        retained: collections.deque[LogEntry] = collections.deque()
        window = None
    else:
        window = collections.deque(maxlen=select_count)
        retained = window
    entry_count = 0
    current_date: datetime.date | None = None
    current_op: LogOp | None = None
    current_title = ""
    current_heading = ""
    current_body: list[str] = []
    have_entry = False
    in_broken_entry = False

    def close_entry() -> None:
        nonlocal entry_count
        if have_entry and current_date is not None and current_op is not None:
            entry = LogEntry(
                date=current_date,
                op=current_op,
                title=current_title,
                heading_line=current_heading,
                body_lines=tuple(current_body),
                position=entry_count,
            )
            entry_count += 1
            if window is None:
                retained.append(entry)
            elif select_op is None or entry.op is select_op:
                window.append(entry)

    first_line = True
    try:
        for line in _text_lines(lines):
            if first_line:
                line = line.removeprefix("\ufeff")
                first_line = False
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
                            "log entry title contains a pipe character: "
                            f"{_excerpt(line)}",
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
                            "log entry date is not a real calendar date: "
                            f"{date_text}",
                        )
                    )
                    in_broken_entry = True
                    continue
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
                    "line inside a log entry is not a bullet line: "
                    f"{_excerpt(line)}",
                )
            )
    except _LineDecodeProblem as exc:
        return Malformed(
            findings=(
                _finding(
                    CheckCode.LG01,
                    f"log text is not valid UTF-8: {exc}",
                ),
            )
        )
    close_entry()
    if findings:
        return Malformed(findings=tuple(findings))
    return Parsed(entries=tuple(retained))


def parse_log_lines(lines) -> LogResult:
    """Parse log lines incrementally, retaining every entry."""
    return _parse_log_lines(lines, None, None)


def parse_log_selection(lines, op, count: int) -> LogResult:
    """Parse log lines, retaining only the selected tail.

    The whole file stands validated line by line, and a
    Parsed result holds only the last count entries matching
    op, in file order, so a tail read of a large log holds
    neither the whole file nor every entry in memory.
    """
    if count < 0:
        raise ValueError(
            f"parse_log_selection: count must not be negative; got {count}"
        )
    return _parse_log_lines(lines, _coerce_op(op), count)


def parse_log(text: str | bytes) -> LogResult:
    """Parse log text under the log grammar.

    Returns Parsed holding the entries tuple, or Malformed
    holding a tuple of Finding values. A log holding no
    entries, standing as blank lines only, is a Parsed result
    with an empty entries tuple. Raises nothing for a grammar
    fault. A leading byte order mark is stripped before
    parsing, as the page and index grammars strip one. Date
    order is not a grammar fault: entries stand in file order
    in a Parsed result whatever their dates, and the date
    order check is lint's LO01 over the parsed entries. The
    line form, parse_log_lines, is the incremental form the
    commands read a log file through.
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
    return parse_log_lines(text.split("\n"))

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
    """Render one entry in its stored form.

    The heading line stands exactly as it stands in the file, then
    its bullet lines exactly as they stand. No heading is rebuilt.
    """
    return "\n".join((entry.heading_line,) + tuple(entry.body_lines))
