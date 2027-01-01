"""Command line module for Brainstew.

This module owns argument parsing in two passes over one
argument list (plan opening 18), dispatch to the three
subcommands only, the one report header built as one
replaceable part (ReportHeader, openings 12 and 23), output
rendering for all three commands, the one line internal
failure form (opening 17), and map_exit as the single place
where an outcome becomes an exit code (opening 17). No other
module maps an outcome to a number.

Finding rendering consumes the one shared Finding family
whose home is brainstew/frontmatter.py, the RF-1 route settled
by brainstew-build-04 and brainstew-build-05: the family
stands in frontmatter only, brainstew/lint.py imports it and
lands no copy, and brainstew/log.py imports the same family,
so cli.py reads code, severity, location, and fault text from
that one family and builds no second finding form.
"""

import dataclasses
import enum
import os
import pathlib
import sys
import unicodedata
from collections.abc import Callable
from typing import cast

from brainstew.frontmatter import (
    CheckCode,
    Finding,
    PageLocation,
    Severity,
    WikiLocation,
)
from brainstew.lint import (
    CODE_ORDER,
    Coverage,
    LintMode,
    LintResult,
    effective_severity,
    run_lint,
)
from brainstew.log import LogOp, Malformed, Parsed, parse_log, select_entries
from brainstew.pages import (
    MissingTying,
    PageSet,
    Refused,
    Resolved,
    discover_pages,
    parse_index,
    resolve_root,
)
from brainstew.search import EmptyQuery, run_search

_COMMAND_NAMES = ("lint", "search", "log")
_OP_NAMES = ("ingest", "query", "lint")
_ESCAPE_CATEGORIES = frozenset(("Cc", "Cf", "Cs", "Zl", "Zp"))

GENERAL_HELP = """usage: wiki [--root ROOT] COMMAND [--root ROOT] [options]

Commands:
  log     show entries from wiki/log.md
  lint    report the check set over the wiki, and fix nothing
  search  search the wiki pages for a query

The --root option names the wiki root, default the current
directory, and is accepted both before and after the subcommand;
if it is given in both positions, the value after the subcommand
wins.
"""

LOG_HELP = """usage: wiki log [-n N] [--op OP] [--root ROOT]

Show entries from wiki/log.md, in file order, newest last.

  -n N       return the last N matching entries (default 10);
             -n 0 returns the header only, at exit 0, and reads
             no entries; a negative -n is a usage fault at exit 2
  --op OP    return only entries of one operation: ingest,
             query, or lint; an --op value outside those three
             values is a usage fault at exit 2
  --root ROOT
             the wiki root; accepted before and after the
             subcommand, and the value after the subcommand wins
             where both stand

Every log read parses the whole log file, a tail read included.
One malformed entry anywhere in the file blocks every log read
at exit 1 until the log repair exception cures it. No rotation,
archive, or second segment form for the log exists in this
version.
"""

LINT_HELP = """usage: wiki lint [--strict] [--root ROOT]

Report the check set over the wiki. The command reports only;
it fixes nothing.

  --strict   promote every warning to an error for the counts
             and the exit code
  --root ROOT
             the wiki root; accepted before and after the
             subcommand, and the value after the subcommand wins
             where both stand
"""

SEARCH_HELP = """usage: wiki search QUERY [--limit N] [--root ROOT]

Search the wiki pages for QUERY. Matching is any term: a page
matches if any query term matches, case insensitively, as a
substring of the title, the summary, the tags, or the body.

  --limit N  return at most N hits (default 10); --limit 0
             returns the header only, with the hit count in the
             header stating the full matched page count; a
             negative --limit is a usage fault at exit 2
  --root ROOT
             the wiki root; accepted before and after the
             subcommand, and the value after the subcommand wins
             where both stand

A query that holds no term after the term stripping of the
search form, as an empty or whitespace only query does, is a
usage fault at exit 2.
"""

LEGEND_LINE = (
    "score: title matches weigh 10 per distinct term, summary "
    "matches weigh 5 per occurrence, tag matches weigh 5 per "
    "occurrence, body matches weigh 1 per occurrence"
)

LIMIT_LINE = (
    "presence only, per sentence unit as defined, not per "
    "claim as a reader counts claims"
)

SCOPE_LINE = (
    "scope: body text only; headings, code, and blockquote lines are not counted"
)


class CliCommand(enum.Enum):
    """The three subcommands, as plan section 3.4 names them."""

    Lint = "lint"
    Search = "search"
    Log = "log"


class Outcome(enum.Enum):
    """The outcome form of plan section 3.4."""

    Success = "success"
    CommandFailure = "command failure"
    UsageOrRefusal = "usage or refusal"
    InternalFailure = "internal failure"


class ExitCode(enum.Enum):
    """The three exit codes of brief section 5.5, and no others."""

    Success = 0
    Failure = 1
    Usage = 2


def map_exit(command: CliCommand, outcome: Outcome) -> ExitCode:
    """Turn one outcome into one exit code, in this place only.

    Built from the per command case table of brief section 5.5:
    success stands at 0, a command specific failure and an
    unexpected internal failure stand at 1, and a usage error or
    a refusal stands at 2, for every command.
    """
    if outcome is Outcome.Success:
        return ExitCode.Success
    if outcome is Outcome.UsageOrRefusal:
        return ExitCode.Usage
    return ExitCode.Failure


def escape_value(value: str) -> str:
    """Escape one printed value, under opening 12.

    A pipe stands in escaped form, and every character whose
    unicodedata category is Cc, Cf, Cs, Zl, or Zp stands in the
    literal backslash-u form of brief section 7, Boundary 3.
    """
    parts = []
    for char in value:
        if char == "|":
            parts.append("\\|")
        elif unicodedata.category(char) in _ESCAPE_CATEGORIES:
            parts.append(f"\\u{ord(char):04x}")
        else:
            parts.append(char)
    return "".join(parts)


def escape_line(value: str) -> str:
    """Escape one printed stored line, under brief section 7.

    Only the Boundary 3 characters are escaped here. A log entry
    line renders in its stored form (opening 15), so its pipe
    characters stand as they stand in the file.
    """
    parts = []
    for char in value:
        if unicodedata.category(char) in _ESCAPE_CATEGORIES:
            parts.append(f"\\u{ord(char):04x}")
        else:
            parts.append(char)
    return "".join(parts)


@dataclasses.dataclass(frozen=True)
class ReportHeader:
    """The one report header value, plan section 3.3.

    Built as one replaceable part in this one module, which is
    what makes the C2 fallback of opening 23 a one place change.
    Neither form marker line of opening 23 stands in this form.
    """

    root: str
    command: CliCommand
    errors: int = 0
    warnings: int = 0
    skipped: int = 0
    stray_markdown: int = 0
    stray_other: int = 0
    hits: int = 0
    limit: int = 0
    unreadable: int = 0
    returned: int = 0
    filter_name: str = "all"

    def lines(self) -> tuple[str, ...]:
        """Render the header in the exact form of opening 12."""
        head = [
            "root: " + escape_value(self.root),
            "command: " + self.command.value,
        ]
        if self.command is CliCommand.Lint:
            head.append(f"errors: {self.errors}")
            head.append(f"warnings: {self.warnings}")
            head.append(f"skipped: {self.skipped}")
            head.append(f"stray markdown: {self.stray_markdown}")
            head.append(f"stray other: {self.stray_other}")
        elif self.command is CliCommand.Search:
            head.append(f"hits: {self.hits}")
            head.append(f"limit: {self.limit}")
            head.append(f"unreadable: {self.unreadable}")
            head.append(f"skipped: {self.skipped}")
            head.append(f"stray markdown: {self.stray_markdown}")
            head.append(f"stray other: {self.stray_other}")
        else:
            head.append(f"returned: {self.returned}")
            head.append("filter: " + escape_value(self.filter_name))
        return tuple(head)


class _UsageFault(Exception):
    """One argument fault, carrying its printed fault line."""

    def __init__(self, line: str) -> None:
        super().__init__(line)
        self.line = line


@dataclasses.dataclass(frozen=True)
class _LogRequest:
    root: str
    count: int
    op: LogOp | None
    op_name: str


@dataclasses.dataclass(frozen=True)
class _LintRequest:
    root: str
    strict: bool


@dataclasses.dataclass(frozen=True)
class _SearchRequest:
    root: str
    query: str
    limit: int


_FAULT_VALUE_LIMIT = 200

STATE_CHANGED_LINE = (
    "state changed during run: this output may mix two states "
    "of the wiki; rerun before acting on it"
)


def _bounded(value: str) -> str:
    """Bound one input value embedded in a fault line (R15-06).

    A value longer than the limit is cut to the limit and the
    whole length is stated, so a fault line stays one line of
    ordinary size however large the offending input stands.
    """
    if len(value) <= _FAULT_VALUE_LIMIT:
        return value
    return (
        value[:_FAULT_VALUE_LIMIT] + f"... [truncated: {len(value)} characters in all]"
    )


def _fault(root: str, command_name: str, detail: str) -> _UsageFault:
    """Build one usage fault, escaped under Boundary 3 (R15-08).

    The whole line passes through escape_value, the Boundary 3
    helper of brief section 7, so an argument value holding a
    control character or a pipe reaches stderr in escaped form
    and cannot forge a new output line.
    """
    line = f"error: {_bounded(root)}: {command_name}: usage: {detail}"
    return _UsageFault(escape_value(line))


def _check_repeated(seen: set[str], name: str, root: str, command_name: str) -> None:
    """Refuse a valued option given more than once (F16-13).

    A repeated valued option in one parse stands refused with
    a usage fault, rather than silently taking the last value.
    The --root standing in both positions is not a repetition:
    the first pass and the main parse are separate parses, and
    the value after the subcommand wins as the help text states.
    """
    if name in seen:
        raise _fault(root, command_name, f"{name} given more than once")
    seen.add(name)


def _stat_snapshot(root: pathlib.Path) -> dict[str, tuple[int, int]]:
    """Record size and mtime of every file under root (brief 11)."""
    snapshot: dict[str, tuple[int, int]] = {}
    for path in sorted(root.rglob("*")):
        if path.is_file() and not path.is_symlink():
            info = path.stat()
            snapshot[str(path)] = (info.st_size, info.st_mtime_ns)
    return snapshot


def _state_changed(snapshot: dict[str, tuple[int, int]], root: pathlib.Path) -> bool:
    """Compare the closing stat pass against the opening record."""
    return _stat_snapshot(root) != snapshot


def _take_root(
    tokens: list[str], index: int, root: str, command_name: str
) -> tuple[str, int]:
    """Read one --root at tokens[index]; return (value, next index).

    An empty root value is a usage fault naming the value
    (R15-02): no command runs against the current directory on
    an empty root.
    """
    token = tokens[index]
    if token == "--root":
        if index + 1 >= len(tokens):
            raise _fault(root, command_name, "--root value is missing")
        value = tokens[index + 1]
        if value == "":
            raise _fault(root, command_name, '--root value "" is empty')
        return value, index + 2
    value = token[len("--root=") :]
    if value == "":
        raise _fault(root, command_name, '--root value "" is empty')
    return value, index + 1


def _pre_parse(
    argv: list[str],
) -> tuple[str | None, str | None, list[str]]:
    """First pass of opening 18: the global --root, either position.

    Reads a --root standing before the subcommand without
    consuming the subcommand, and returns (pre_root, command
    name, tokens after the subcommand). A --root standing after
    the subcommand is read by the main parse, and wins.
    """
    pre_root = None
    seen: set[str] = set()
    index = 0
    while index < len(argv):
        token = argv[index]
        if token in _COMMAND_NAMES:
            return pre_root, token, list(argv[index + 1 :])
        if token == "--root" or token.startswith("--root="):
            _check_repeated(seen, "--root", ".", "wiki")
            pre_root, index = _take_root(argv, index, ".", "wiki")
            continue
        raise _fault(
            ".",
            "wiki",
            f"unknown command {_bounded(token)}; "
            "the available commands are lint, search, log",
        )
    return pre_root, None, []


def _parse_log(root: str, tokens: list[str]) -> _LogRequest:
    """Main parse for the log path: its options, and a second --root."""
    count = 10
    op = None
    op_name = "all"
    seen: set[str] = set()
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token == "--root" or token.startswith("--root="):
            _check_repeated(seen, "--root", root, "log")
            root, index = _take_root(tokens, index, root, "log")
            continue
        if (
            token == "-n"
            or token.startswith("-n=")
            or (token.startswith("-n") and len(token) > 2)
        ):
            _check_repeated(seen, "-n", root, "log")
            if token == "-n":
                if index + 1 >= len(tokens):
                    raise _fault(root, "log", "-n value is missing")
                value = tokens[index + 1]
                index += 2
            elif token.startswith("-n="):
                value = token[len("-n=") :]
                index += 1
            else:
                value = token[len("-n") :]
                index += 1
            try:
                count = int(value)
            except ValueError:
                raise _fault(
                    root,
                    "log",
                    f"-n value {_bounded(value)} is not a whole number",
                ) from None
            if count < 0:
                raise _fault(
                    root,
                    "log",
                    f"-n value {_bounded(value)} must not be negative",
                )
            continue
        if token == "--op" or token.startswith("--op="):
            _check_repeated(seen, "--op", root, "log")
            if token == "--op":
                if index + 1 >= len(tokens):
                    raise _fault(root, "log", "--op value is missing")
                value = tokens[index + 1]
                index += 2
            else:
                value = token[len("--op=") :]
                index += 1
            if value not in _OP_NAMES:
                raise _fault(
                    root,
                    "log",
                    f"--op value {_bounded(value)} is not one of ingest, query, lint",
                )
            op = LogOp(value)
            op_name = value
            continue
        raise _fault(root, "log", f"unexpected argument {_bounded(token)}")
    return _LogRequest(root=root, count=count, op=op, op_name=op_name)


def _parse_lint(root: str, tokens: list[str]) -> _LintRequest:
    """Main parse for the lint path: --strict, and a second --root."""
    strict = False
    seen: set[str] = set()
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token == "--root" or token.startswith("--root="):
            _check_repeated(seen, "--root", root, "lint")
            root, index = _take_root(tokens, index, root, "lint")
            continue
        if token == "--strict":
            strict = True
            index += 1
            continue
        raise _fault(root, "lint", f"unexpected argument {_bounded(token)}")
    return _LintRequest(root=root, strict=strict)


def _parse_search(root: str, tokens: list[str]) -> _SearchRequest:
    """Main parse for search: one query, --limit, a second --root."""
    query = None
    limit = 10
    seen: set[str] = set()
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token == "--root" or token.startswith("--root="):
            _check_repeated(seen, "--root", root, "search")
            root, index = _take_root(tokens, index, root, "search")
            continue
        if token == "--limit" or token.startswith("--limit="):
            _check_repeated(seen, "--limit", root, "search")
            if token == "--limit":
                if index + 1 >= len(tokens):
                    raise _fault(root, "search", "--limit value is missing")
                value = tokens[index + 1]
                index += 2
            else:
                value = token[len("--limit=") :]
                index += 1
            try:
                limit = int(value)
            except ValueError:
                raise _fault(
                    root,
                    "search",
                    f"--limit value {_bounded(value)} is not a whole number",
                ) from None
            if limit < 0:
                raise _fault(
                    root,
                    "search",
                    f"--limit value {_bounded(value)} must not be negative",
                )
            continue
        if token.startswith("-") and token != "":
            raise _fault(root, "search", f"unexpected argument {_bounded(token)}")
        if query is not None:
            raise _fault(root, "search", f"unexpected argument {_bounded(token)}")
        query = token
        index += 1
    if query is None:
        raise _fault(root, "search", "query is missing")
    return _SearchRequest(root=root, query=query, limit=limit)


def _print_header(header: ReportHeader) -> None:
    for line in header.lines():
        sys.stdout.write(line + "\n")


def _refusal(root: str, command: CliCommand, resolved: Refused) -> int:
    sys.stderr.write(
        f"error: {escape_value(root)}: {command.value}: "
        f"{escape_value(resolved.reason.value)}\n"
    )
    return map_exit(command, Outcome.UsageOrRefusal).value


def _missing_tying(root: str, command: CliCommand, resolved: MissingTying) -> int:
    sys.stderr.write(
        f"error: {escape_value(root)}: {command.value}: "
        f"missing tying file: {escape_value(resolved.missing)}\n"
    )
    return map_exit(command, Outcome.UsageOrRefusal).value


def _run_log(request: _LogRequest) -> int:
    """Run the log command path end to end."""
    command = CliCommand.Log
    resolved = resolve_root(pathlib.Path(request.root))
    if isinstance(resolved, Refused):
        return _refusal(request.root, command, resolved)
    if isinstance(resolved, MissingTying):
        return _missing_tying(request.root, command, resolved)
    if not isinstance(resolved, Resolved):
        raise TypeError("root resolution returned an unknown form")
    if request.count == 0:
        # A run with -n 0 returns the header only and reads no
        # entries, as brief OP-8 and opening 9 state.
        _print_header(
            ReportHeader(
                root=request.root,
                command=command,
                returned=0,
                filter_name=request.op_name,
            )
        )
        return map_exit(command, Outcome.Success).value
    log_path = pathlib.Path(request.root) / "wiki" / "log.md"
    result = parse_log(log_path.read_bytes())
    if isinstance(result, Malformed):
        _print_header(
            ReportHeader(
                root=request.root,
                command=command,
                returned=0,
                filter_name=request.op_name,
            )
        )
        # The parser findings carry the reason for the failure
        # and stand printed under the header (R15-07); the same
        # surfacing names the fault on the R15-01 path, whose
        # entries half stands in the log parser itself.
        for finding in result.findings:
            sys.stdout.write(_finding_line(finding, LintMode.Plain) + "\n")
        return map_exit(command, Outcome.CommandFailure).value
    if not isinstance(result, Parsed):
        raise TypeError("log parsing returned an unknown form")
    selected = select_entries(result.entries, request.op, request.count)
    _print_header(
        ReportHeader(
            root=request.root,
            command=command,
            returned=len(selected),
            filter_name=request.op_name,
        )
    )
    for entry in selected:
        rendered = (entry.heading_line,) + tuple(entry.body_lines)
        for line in rendered:
            sys.stdout.write(escape_line(line) + "\n")
    return map_exit(command, Outcome.Success).value


def _finding_line(finding: Finding, mode: LintMode) -> str:
    """Render one finding in the exact form of opening 13."""
    severity = effective_severity(finding.severity, mode)
    if isinstance(finding.location, PageLocation):
        location = escape_value(finding.location.slug)
    elif isinstance(finding.location, WikiLocation):
        location = "wiki"
    else:
        raise TypeError("finding location returned an unknown form")
    return (
        f"{finding.code.value} {severity.value} {location}: "
        f"{escape_value(finding.fault_text)}"
    )


def _group_findings(
    findings: tuple[Finding, ...], page_set: PageSet, mode: LintMode
) -> list[str]:
    """Group findings under opening 13 and return rendered lines.

    Groups stand by page in discovery order, the wiki level
    group stands last, and findings inside a group stand in
    check code order as the codes stand in brief section 5.7,
    which is the CODE_ORDER order of brainstew/lint.py.
    """
    rank = {code: place for place, code in enumerate(CODE_ORDER)}
    order: dict[str, int] = {}
    for place, page in enumerate(page_set.pages):
        order.setdefault(page.slug, place)
    grouped: dict[str | None, list[Finding]] = {}
    for finding in findings:
        if isinstance(finding.location, PageLocation):
            key = finding.location.slug
        elif isinstance(finding.location, WikiLocation):
            key = None
        else:
            raise TypeError("finding location returned an unknown form")
        grouped.setdefault(key, []).append(finding)

    def group_key(
        item: tuple[str | None, list[Finding]],
    ) -> tuple[int, int, str]:
        key = item[0]
        if key is None:
            return (1, 0, "")
        return (0, order.get(key, len(order)), key)

    lines = []
    for key, group in sorted(grouped.items(), key=group_key):
        for finding in sorted(group, key=lambda item: rank.get(item.code, len(rank))):
            lines.append(_finding_line(finding, mode))
    return lines


def _print_lint_report(
    root: str,
    page_set: PageSet | None,
    result: LintResult,
    mode: LintMode,
) -> int:
    """Print one lint report in the body order of opening 12."""
    command = CliCommand.Lint
    errors = 0
    warnings = 0
    for finding in result.findings:
        if effective_severity(finding.severity, mode) is Severity.Error:
            errors += 1
        else:
            warnings += 1
    _print_header(
        ReportHeader(
            root=root,
            command=command,
            errors=errors,
            warnings=warnings,
            skipped=page_set.skipped_count if page_set is not None else 0,
            stray_markdown=(
                page_set.stray_markdown_count if page_set is not None else 0
            ),
            stray_other=(page_set.stray_other_count if page_set is not None else 0),
        )
    )
    coverage = result.coverage
    for page_coverage in coverage.per_page:
        sys.stdout.write(
            f"coverage: {page_coverage.cited} of {page_coverage.counted} claims cited: "
            f"{escape_value(page_coverage.slug)}\n"
        )
    sys.stdout.write(
        f"coverage total: {coverage.total_cited} of "
        f"{coverage.total_counted} claims cited\n"
    )
    sys.stdout.write(LIMIT_LINE + "\n")
    sys.stdout.write(SCOPE_LINE + "\n")
    if page_set is None:
        for finding in result.findings:
            sys.stdout.write(_finding_line(finding, mode) + "\n")
    else:
        for line in _group_findings(result.findings, page_set, mode):
            sys.stdout.write(line + "\n")
    sys.stdout.write(f"lint: {errors} errors, {warnings} warnings\n")
    if errors > 0:
        return map_exit(command, Outcome.CommandFailure).value
    return map_exit(command, Outcome.Success).value


def _run_lint(request: _LintRequest) -> int:
    """Run the lint command path end to end.

    No empty log cross check stands here: an empty log parses
    to a Parsed result holding no entries, and the log
    completeness gap is a lint matter only under LG03, in the
    form opening 9 as cured at Step 12 states.
    """
    command = CliCommand.Lint
    mode = LintMode.Strict if request.strict else LintMode.Plain
    resolved = resolve_root(pathlib.Path(request.root))
    if isinstance(resolved, Refused):
        return _refusal(request.root, command, resolved)
    if isinstance(resolved, MissingTying):
        # The missing tying divergence of plan section 3.3: for
        # lint a missing tying file is a wiki level error at
        # exit 1, under IX01 for a missing index and LG01 for a
        # missing log, with the header printed. The result is a
        # real Coverage and LintResult of brainstew/lint.py
        # (Q-F17-01 route (a)); no local stub form stands here.
        if resolved.missing.endswith("index.md"):
            fault_code = CheckCode.IX01
        else:
            fault_code = CheckCode.LG01
        finding = Finding(
            code=fault_code,
            severity=Severity.Error,
            location=WikiLocation(),
            fault_text="missing tying file: " + resolved.missing,
        )
        coverage = Coverage(per_page=(), total_cited=0, total_counted=0)
        result = LintResult(findings=(finding,), coverage=coverage)
        return _print_lint_report(request.root, None, result, mode)
    if not isinstance(resolved, Resolved):
        raise TypeError("root resolution returned an unknown form")
    root_path = pathlib.Path(request.root)
    page_set = discover_pages(root_path)
    # A damaged index returns its fault in the IndexParse value
    # from parse_index (the pages.py half of R15-04), and the
    # lint report printed from here surfaces it in its IX01
    # form; no internal failure stands on that path.
    index = parse_index((root_path / "wiki" / "index.md").read_bytes())
    log_result = parse_log((root_path / "wiki" / "log.md").read_bytes())
    result = run_lint(page_set, index, log_result, mode, page_set.schema_name)
    code = _print_lint_report(request.root, page_set, result, mode)
    # The state changed during run line of brief section 11
    # stands after the report's ordinary form, in the cli.py
    # reporting part of R15-11: discovery recorded the state,
    # the lint run compared it, and the result carries the
    # outcome in its state_changed field. The exit code is
    # unchanged by the line.
    if result.state_changed:
        sys.stdout.write(STATE_CHANGED_LINE + "\n")
    return code


def _run_search(request: _SearchRequest) -> int:
    """Run the search command path end to end."""
    command = CliCommand.Search
    resolved = resolve_root(pathlib.Path(request.root))
    if isinstance(resolved, Refused):
        return _refusal(request.root, command, resolved)
    if isinstance(resolved, MissingTying):
        return _missing_tying(request.root, command, resolved)
    if not isinstance(resolved, Resolved):
        raise TypeError("root resolution returned an unknown form")
    root_path = pathlib.Path(request.root)
    snapshot = _stat_snapshot(root_path)
    page_set = discover_pages(root_path)
    outcome = run_search(page_set, request.query, request.limit)
    if isinstance(outcome, EmptyQuery):
        fault = _fault(
            request.root,
            "search",
            f"query {_bounded(request.query)} holds no term",
        )
        sys.stderr.write(fault.line + "\n")
        return map_exit(command, Outcome.UsageOrRefusal).value
    hits, matched = outcome
    if request.limit == 0:
        header_hits = matched
    else:
        header_hits = len(hits)
    _print_header(
        ReportHeader(
            root=request.root,
            command=command,
            hits=header_hits,
            limit=request.limit,
            unreadable=page_set.unreadable_count,
            skipped=page_set.skipped_count,
            stray_markdown=page_set.stray_markdown_count,
            stray_other=page_set.stray_other_count,
        )
    )
    sys.stdout.write(LEGEND_LINE + "\n")
    for hit in hits:
        line = (
            f"{escape_value(hit.slug)} | {hit.page_type.value} | "
            f"score: {hit.score} | {escape_value(hit.summary)} | "
            f"updated: {hit.updated.isoformat()}"
        )
        if hit.latest_as_of is not None:
            line += f" | latest as-of: {hit.latest_as_of.isoformat()}"
        sys.stdout.write(line + "\n")
    if request.limit == 0:
        if matched > 0:
            code = map_exit(command, Outcome.Success).value
        else:
            code = map_exit(command, Outcome.CommandFailure).value
    elif hits:
        code = map_exit(command, Outcome.Success).value
    else:
        code = map_exit(command, Outcome.CommandFailure).value
    if _state_changed(snapshot, root_path):
        sys.stdout.write(STATE_CHANGED_LINE + "\n")
    return code


_Request = _LogRequest | _LintRequest | _SearchRequest


def _silence_stdout() -> None:
    """Point stdout at the null device after a broken pipe.

    The interpreter flushes stdout again at shutdown; with the
    descriptor standing on the null device that flush cannot
    raise, so no exception report follows a closed pipe
    (R15-12). A stdout with no real descriptor, as a test
    capture installs, needs no silencing.
    """
    try:
        descriptor = sys.stdout.fileno()
    except (OSError, ValueError):
        return
    devnull = os.open(os.devnull, os.O_WRONLY)
    os.dup2(devnull, descriptor)


def main(argv: list[str] | None = None) -> int:
    """Entry point: parse in two passes, dispatch, map the exit.

    Main takes the argument list and returns an int. The list
    stands optional so the installed console command, which
    calls main with no argument, runs as the module form does:
    with no list given, the process argument list stands in
    (F16-03). The flush of stdout
    stands inside this wrapper so a closed stdout surfaces
    here, as a BrokenPipeError, and is closed over in the form
    of R15-12: the descriptor is silenced, no exception report
    is printed, and the exit code is the run's own code from
    the brief section 5.5 table, or the failure code where the
    pipe broke before a code stood.
    """
    code = ExitCode.Failure.value
    try:
        code = _main(list(sys.argv[1:]) if argv is None else argv)
        sys.stdout.flush()
    except BrokenPipeError:
        _silence_stdout()
    except KeyboardInterrupt:
        sys.stderr.write("error: .: wiki: internal failure\n")
        return ExitCode.Failure.value
    return code


def _main(argv: list[str]) -> int:
    """The dispatch body of main, under its broken pipe wrapper."""
    argv = list(argv)
    if argv and argv[0] in ("-h", "--help"):
        sys.stdout.write(GENERAL_HELP)
        return ExitCode.Success.value
    try:
        pre_root, command_name, rest = _pre_parse(argv)
    except _UsageFault as fault:
        sys.stderr.write(fault.line + "\n")
        return ExitCode.Usage.value
    if command_name is None:
        sys.stderr.write(
            f"error: {escape_value(pre_root or '.')}: wiki: usage: no command given; "
            "the available commands are lint, search, log\n"
        )
        return ExitCode.Usage.value
    command = CliCommand(command_name)
    root = pre_root or "."
    helps = {
        CliCommand.Log: LOG_HELP,
        CliCommand.Lint: LINT_HELP,
        CliCommand.Search: SEARCH_HELP,
    }
    if rest and rest[0] in ("-h", "--help"):
        sys.stdout.write(helps[command])
        return ExitCode.Success.value
    parsers = {
        CliCommand.Log: _parse_log,
        CliCommand.Lint: _parse_lint,
        CliCommand.Search: _parse_search,
    }
    runners = {
        CliCommand.Log: _run_log,
        CliCommand.Lint: _run_lint,
        CliCommand.Search: _run_search,
    }
    try:
        # The dispatch tables stand (Q-F17-02 route (c)): the
        # two call sites cast to the named request types the
        # tables pair, stating the pairing in type form.
        request = cast(_Request, parsers[command](root, rest))
    except _UsageFault as fault:
        sys.stderr.write(fault.line + "\n")
        return map_exit(command, Outcome.UsageOrRefusal).value
    try:
        runner = cast(Callable[[_Request], int], runners[command])
        return runner(request)
    except KeyboardInterrupt:
        sys.stderr.write(
            f"error: {escape_value(request.root)}: {command_name}: internal failure\n"
        )
        return map_exit(command, Outcome.InternalFailure).value
    except Exception as exc:  # the internal failure boundary of the exit table: it writes one error line and returns the mapped exit code, and never prints a traceback
        if isinstance(exc, BrokenPipeError):
            raise
        sys.stderr.write(
            f"error: {escape_value(request.root)}: {command_name}: internal failure\n"
        )
        return map_exit(command, Outcome.InternalFailure).value
