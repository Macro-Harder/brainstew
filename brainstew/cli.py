"""Command line module for Brainstew.

This module owns argument parsing in two passes over one
argument list, dispatch to the three
subcommands only, the one report header built as one
replaceable part (ReportHeader), output
rendering for all three commands, the one line internal
failure form, and map_exit as the single place
where an outcome becomes an exit code. No other
module maps an outcome to a number.

Finding rendering consumes the one shared Finding family
whose home is brainstew/frontmatter.py: the family
stands in frontmatter only, brainstew/lint.py imports it and
lands no copy, and brainstew/log.py imports the same family,
so cli.py reads code, severity, location, and fault text from
that one family and builds no second finding form.
"""

import dataclasses
import enum
import os
import pathlib
import stat
import sys
import unicodedata
from collections.abc import Callable
from typing import TextIO, cast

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
    count_line,
    discovery_failure_lines,
    effective_severity,
    run_lint,
)
from brainstew.log import (
    ZERO_COUNT_LINE,
    LogOp,
    Malformed,
    Parsed,
    parse_log_lines,
    parse_log_selection,
)
from brainstew.pages import (
    MissingTying,
    PageSet,
    Refused,
    Resolved,
    TyingReadProblem,
    discover_pages,
    file_state_snapshot,
    guarded_tying_open,
    identity_of,
    parse_index_lines,
    resolve_root,
    state_changed_during_run,
)
from brainstew.search import EmptyQuery, empty_query_detail, run_search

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
wins. A valued option given more than once in one position is
refused at exit 2, and the error line names the option and the
repeated value. The --root in both positions is not a repetition.

  -h, --help
             print help and run nothing; alone it prints this
             help, and among otherwise valid arguments for a
             command it prints that command help; junk standing with a help
             flag is a usage fault at exit 2

Valued options take the space form, as --root ROOT, and the
equals form, as --root=ROOT. A valued option followed by a
flag in space form is a usage fault naming the missing
value; the equals form stands as the escape for a root
named like a flag.
"""

LOG_HELP = """usage: wiki log [-n N] [--op OP] [--root ROOT]

Show entries from wiki/log.md, in file order, newest last.
Options stand in any order.

  -n N       return the last N matching entries (default 10);
             -n 0 returns the header only, at exit 0, reads and
             parses no entries, and a malformed log does not
             block it; a negative -n is a usage fault at exit 2;
             the attached form -nN and the equals form -n=N
             stand as well
  --op OP    return only entries of one operation: ingest,
             query, or lint; an --op value outside those three
             values is a usage fault at exit 2; the equals
             form --op=OP stands as well
  --root ROOT
             the wiki root; accepted before and after the
             subcommand, and the value after the subcommand wins
             where both stand; the equals form --root=ROOT
             stands as well
  -h, --help
             print this help and run nothing; junk standing with a help
             flag is a usage fault at exit 2

A tying file that stands present and unreadable fails the
log read at exit 1 with the fault named and no header or
entries printed, the -n 0 form included, and a missing tying
file stands at exit 2. Log does not read the index content.
Every other log read parses the whole log file, a tail read
included. One malformed entry anywhere in the file blocks every
such log read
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
             where both stand; the equals form --root=ROOT
             stands as well
  -h, --help
             print this help and run nothing; junk standing with a help
             flag is a usage fault at exit 2
"""

SEARCH_HELP = """usage: wiki search QUERY [--limit N] [--root ROOT]

Search the wiki pages for QUERY. Matching is any term: a page
matches if any query term matches, case insensitively, as a
substring of the title, the summary, the tags, or the body.
Options stand before or after QUERY, as search --limit 1 ferry
and search ferry --limit 1 both stand.

  --limit N  return at most N hits (default 10); --limit 0
             returns the header only, with the hit count in the
             header stating the full matched page count; a
             negative --limit is a usage fault at exit 2; the
             equals form --limit=N stands as well
  --root ROOT
             the wiki root; accepted before and after the
             subcommand, and the value after the subcommand wins
             where both stand; the equals form --root=ROOT
             stands as well
  -h, --help
             print this help and run nothing; junk standing with a help
             flag is a usage fault at exit 2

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
    """The three subcommands."""

    Lint = "lint"
    Search = "search"
    Log = "log"


class Outcome(enum.Enum):
    """The outcome form."""

    Success = "success"
    CommandFailure = "command failure"
    UsageOrRefusal = "usage or refusal"
    InternalFailure = "internal failure"


class ExitCode(enum.Enum):
    """The three exit codes, and no others."""

    Success = 0
    Failure = 1
    Usage = 2


def map_exit(command: CliCommand, outcome: Outcome) -> ExitCode:
    """Turn one outcome into one exit code, in this place only.

    Built from the per command case table:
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
    """Escape one printed value.

    A pipe stands in escaped form, and every character whose
    unicodedata category is Cc, Cf, Cs, Zl, or Zp stands in the
    literal backslash-u form, Boundary 3.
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
    """Escape one printed stored line.

    Only the Boundary 3 characters are escaped here. A log entry
    line renders in its stored form, so its pipe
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
    """The one report header value.

    Built as one replaceable part in this one module, which is
    what makes a fallback header form a one place change.
    No form marker line stands in this form.
    """

    root: str
    command: CliCommand
    errors: int = 0
    warnings: int = 0
    skipped: int = 0
    stray_markdown: int = 0
    stray_other: int = 0
    hits: int = 0
    matched: int = 0
    limit: int = 0
    unreadable: int = 0
    returned: int = 0
    filter_name: str = "all"

    def lines(self) -> tuple[str, ...]:
        """Render the header in its exact stated form."""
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
            head.append(f"matched: {self.matched}")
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


class _OutputFailure(Exception):
    """Stdout could not take the report.

    A full sink, a closed stream, and a missing stdout all
    stand in this form, so the run ends in the exit table
    with one error line where a line can stand, never with
    a traceback and never with a success exit for a report
    nobody received. A broken pipe stands apart and keeps
    its own form.
    """


@dataclasses.dataclass
class _RunContext:
    """The root, command, and standing code of one run.

    Main reads this when output fails after the dispatch
    has moved past the point where the root and command
    were chosen, so the one error line names them.
    """

    root: str = "."
    command_name: str = "wiki"
    code: int = ExitCode.Failure.value


@dataclasses.dataclass(frozen=True)
class _LogRequest:
    root: str
    count: int
    op: LogOp | None
    op_name: str
    help: bool = False


@dataclasses.dataclass(frozen=True)
class _LintRequest:
    root: str
    strict: bool
    help: bool = False


@dataclasses.dataclass(frozen=True)
class _SearchRequest:
    root: str
    query: str
    limit: int
    help: bool = False


_FAULT_VALUE_LIMIT = 200

STATE_CHANGED_LINE = (
    "state changed during run: this output may mix two states "
    "of the wiki; rerun before acting on it"
)


def _bounded(value: str) -> str:
    """Bound one input value embedded in a fault line.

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
    """Build one usage fault, escaped under Boundary 3.

    The whole line passes through escape_value, the Boundary 3
    helper, so an argument value holding a
    control character or a pipe reaches stderr in escaped form
    and cannot forge a new output line.
    """
    line = f"error: {_bounded(root)}: {command_name}: usage: {detail}"
    return _UsageFault(escape_value(line))


def _repeated_value(tokens: list[str], index: int, name: str) -> str:
    """The value carried by the option token at index, in any form."""
    token = tokens[index]
    if "=" in token:
        return token.split("=", 1)[1]
    if name == "-n" and token.startswith("-n") and len(token) > 2:
        return token[2:]
    if index + 1 < len(tokens):
        return tokens[index + 1]
    return ""


def _check_repeated(
    seen: set[str], name: str, value: str, root: str, command_name: str
) -> None:
    """Refuse a valued option given more than once.

    A repeated valued option in one parse stands refused with
    a usage fault at exit 2, rather than silently taking the
    last value, and the error line names the option and the
    repeated value in bounded, escaped form. The --root
    standing in both positions is not a repetition: the first
    pass and the main parse are separate parses, and the value
    after the subcommand wins as the help text states.
    """
    if name in seen:
        raise _fault(
            root, command_name, f"{name} given more than once: {_bounded(value)}"
        )
    seen.add(name)


def _check_space_value(
    tokens: list[str], index: int, root: str, command_name: str, option: str
) -> None:
    """Refuse a flag standing where a space form value stands.

    A valued option followed by a flag in space form is a
    usage fault naming the missing value, so strictness is
    never silently swallowed as a root value. The equals
    form stands as the escape for a flag named root. A
    negative number is no flag here: it keeps its own fault
    in the numeric parsers, and a lone dash stands as a
    value in its own right.
    """
    if index + 1 >= len(tokens):
        return
    value = tokens[index + 1]
    if len(value) > 1 and value[0] == "-" and not value[1].isdigit():
        raise _fault(root, command_name, f"{option} value is missing")


def _take_root(
    tokens: list[str], index: int, root: str, command_name: str
) -> tuple[str, int]:
    """Read one --root at tokens[index]; return (value, next index).

    An empty root value is a usage fault naming the value: no command runs against the current directory on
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
    """First pass: the global --root, either position.

    Reads a --root standing before the subcommand without
    consuming the subcommand, and returns (pre_root, command
    name, tokens after the subcommand). A --root standing after
    the subcommand is read by the main parse, and wins. A help
    flag standing where the subcommand stands returns in the
    command place, so the dispatch prints the general help
    only where no trailing token stands with it.
    """
    pre_root = None
    seen: set[str] = set()
    index = 0
    while index < len(argv):
        token = argv[index]
        if token in _COMMAND_NAMES:
            return pre_root, token, list(argv[index + 1 :])
        if token in ("-h", "--help"):
            return pre_root, "--help", list(argv[index + 1 :])
        if token == "--root" or token.startswith("--root="):
            if token == "--root":
                _check_space_value(
                    argv, index, pre_root or ".", "wiki", "--root"
                )
            _check_repeated(
                seen,
                "--root",
                _repeated_value(argv, index, "--root"),
                pre_root or ".",
                "wiki",
            )
            pre_root, index = _take_root(argv, index, pre_root or ".", "wiki")
            continue
        raise _fault(
            pre_root or ".",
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
    help_requested = False
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token in ("-h", "--help"):
            help_requested = True
            index += 1
            continue
        if token == "--root" or token.startswith("--root="):
            if token == "--root":
                _check_space_value(tokens, index, root, "log", "--root")
            _check_repeated(seen, "--root", _repeated_value(tokens, index, "--root"), root, "log")
            root, index = _take_root(tokens, index, root, "log")
            continue
        if (
            token == "-n"
            or token.startswith("-n=")
            or (token.startswith("-n") and len(token) > 2)
        ):
            if token == "-n":
                _check_space_value(tokens, index, root, "log", "-n")
            _check_repeated(seen, "-n", _repeated_value(tokens, index, "-n"), root, "log")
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
            if token == "--op":
                _check_space_value(tokens, index, root, "log", "--op")
            _check_repeated(seen, "--op", _repeated_value(tokens, index, "--op"), root, "log")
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
    return _LogRequest(
        root=root, count=count, op=op, op_name=op_name, help=help_requested
    )


def _parse_lint(root: str, tokens: list[str]) -> _LintRequest:
    """Main parse for the lint path: --strict, and a second --root."""
    strict = False
    seen: set[str] = set()
    help_requested = False
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token in ("-h", "--help"):
            help_requested = True
            index += 1
            continue
        if token == "--root" or token.startswith("--root="):
            if token == "--root":
                _check_space_value(tokens, index, root, "lint", "--root")
            _check_repeated(seen, "--root", _repeated_value(tokens, index, "--root"), root, "lint")
            root, index = _take_root(tokens, index, root, "lint")
            continue
        if token == "--strict":
            strict = True
            index += 1
            continue
        raise _fault(root, "lint", f"unexpected argument {_bounded(token)}")
    return _LintRequest(root=root, strict=strict, help=help_requested)


def _parse_search(root: str, tokens: list[str]) -> _SearchRequest:
    """Main parse for search: one query, --limit, a second --root."""
    query = None
    limit = 10
    seen: set[str] = set()
    help_requested = False
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token in ("-h", "--help"):
            help_requested = True
            index += 1
            continue
        if token == "--root" or token.startswith("--root="):
            if token == "--root":
                _check_space_value(tokens, index, root, "search", "--root")
            _check_repeated(seen, "--root", _repeated_value(tokens, index, "--root"), root, "search")
            root, index = _take_root(tokens, index, root, "search")
            continue
        if token == "--limit" or token.startswith("--limit="):
            if token == "--limit":
                _check_space_value(tokens, index, root, "search", "--limit")
            _check_repeated(seen, "--limit", _repeated_value(tokens, index, "--limit"), root, "search")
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
    if query is None and not help_requested:
        raise _fault(root, "search", "query is missing")
    return _SearchRequest(
        root=root, query=query or "", limit=limit, help=help_requested
    )


def _silence_stream(stream: TextIO | None) -> None:
    """Point one stream at the null device after output failure.

    The interpreter flushes the standard streams again at
    shutdown; with the descriptor standing on the null
    device that flush cannot raise, so no exception report
    follows a failed sink. A stream with no real descriptor,
    as a test capture installs, needs no silencing, and a
    missing stream has no descriptor to point.
    """
    if stream is None:
        return
    try:
        descriptor = stream.fileno()
    except (OSError, ValueError, AttributeError):
        return
    try:
        devnull = os.open(os.devnull, os.O_WRONLY)
    except OSError:
        return
    try:
        os.dup2(devnull, descriptor)
    except OSError:
        return
    finally:
        os.close(devnull)


def _emit_stdout(text: str) -> None:
    """Write report text to stdout.

    A broken pipe propagates as BrokenPipeError, in its own
    form. Every other write failure, a full sink, a closed
    stream, or a missing stdout, becomes _OutputFailure
    after the descriptor is silenced, so no shutdown flush
    can raise over the same sink a second time.
    """
    stream = sys.stdout
    if stream is None:
        raise _OutputFailure("stdout is closed")
    try:
        stream.write(text)
    except BrokenPipeError:
        _silence_stream(stream)
        raise
    except (OSError, ValueError) as failure:
        _silence_stream(stream)
        raise _OutputFailure(str(failure)) from None


def _flush_stdout() -> None:
    """Flush stdout inside the wrapper, in the same forms.

    A small report can stand whole in the buffer until this
    flush, so a full sink first surfaces here. The failure
    forms are the write forms: a broken pipe propagates,
    and every other failure becomes _OutputFailure.
    """
    stream = sys.stdout
    if stream is None:
        raise _OutputFailure("stdout is closed")
    try:
        stream.flush()
    except BrokenPipeError:
        _silence_stream(stream)
        raise
    except (OSError, ValueError) as failure:
        _silence_stream(stream)
        raise _OutputFailure(str(failure)) from None


def _emit_stderr(text: str) -> None:
    """Write one error line to stderr where a line can stand.

    A closed or full stderr takes no line. That failure
    never raises and never changes the exit code the run
    already stands at; the descriptor is silenced so the
    shutdown flush cannot add an exception report.
    """
    stream = sys.stderr
    if stream is None:
        return
    try:
        stream.write(text)
        stream.flush()
    except (OSError, ValueError, AttributeError):
        _silence_stream(stream)
        return


def _print_header(header: ReportHeader) -> None:
    for line in header.lines():
        _emit_stdout(line + "\n")


def _refusal(root: str, command: CliCommand, resolved: Refused) -> int:
    _emit_stderr(
        f"error: {escape_value(root)}: {command.value}: "
        f"{escape_value(resolved.reason.value)}\n"
    )
    return map_exit(command, Outcome.UsageOrRefusal).value


def _missing_tying(root: str, command: CliCommand, resolved: MissingTying) -> int:
    _emit_stderr(
        f"error: {escape_value(root)}: {command.value}: "
        f"missing tying file: {escape_value(resolved.missing)}\n"
    )
    return map_exit(command, Outcome.UsageOrRefusal).value


def _tying_fault(root: str, command: CliCommand, detail: str) -> int:
    """Print one named tying file fault and return its exit code.

    The fault stands in the failure form of the exit table:
    one error line on stderr naming the root, the command, the
    file, and the reason, at exit 1. It never stands as the
    bare internal failure form.
    """
    _emit_stderr(
        f"error: {escape_value(root)}: {command.value}: "
        f"{escape_value(detail)}\n"
    )
    return map_exit(command, Outcome.CommandFailure).value


def _open_tying(root_path, resolved: Resolved, name: str):
    """Open one tying file through the guarded point of use read."""
    if name == "index.md":
        expected = resolved.index_identity
        label = "index"
    else:
        expected = resolved.log_identity
        label = "log"
    return guarded_tying_open(
        root_path / "wiki" / name, expected, label
    )


def _root_changed_detail(resolved: Resolved, root_path) -> str | None:
    """Name a root or wiki folder changed since resolution.

    Returns a fault detail naming the root where the root or
    its wiki folder now stands missing or stands as another
    directory than the one resolution checked, and None where
    both stand as checked.
    """
    if identity_of(root_path) != resolved.root_identity:
        return (
            "the wiki root changed during the run: " + str(root_path)
        )
    if identity_of(root_path / "wiki") != resolved.wiki_identity:
        return (
            "the wiki folder changed during the run: "
            + str(root_path / "wiki")
        )
    return None


def _tying_standing_detail(resolved: Resolved, root_path) -> str | None:
    """Name a tying file that no longer stands as a regular file.

    For a command that does not read the tying files, a tying
    file deleted, swapped for a symlink, or swapped for a
    non-regular form during the run is still named, while a
    regular file standing in its place stands with the state
    signal of the run.
    """
    for name in ("index.md", "log.md"):
        path = root_path / "wiki" / name
        label = name[:-3]
        try:
            state = os.lstat(path)
        except OSError as exc:
            return (
                "the "
                + label
                + " file could not be read: "
                + str(path)
                + ": "
                + (exc.strerror or str(exc))
            )
        if os.path.islink(path):
            return (
                "the " + label + " file is a symlink and is refused: "
                + str(path)
            )
        if not stat.S_ISREG(state.st_mode):
            return (
                "the " + label + " file is not a regular file: "
                + str(path)
            )
    return None


def _run_log(request: _LogRequest) -> int:
    """Run the log command path end to end.

    The verdict stands before printing starts in every
    branch, so a broken pipe during printing returns that
    verdict and never a failure code standing in for a
    code not yet computed. A tying read problem returns
    the _tying_fault result naming the root, the command,
    and the problem detail.
    """
    command = CliCommand.Log
    verdict = map_exit(command, Outcome.InternalFailure).value
    try:
        resolved = resolve_root(pathlib.Path(request.root))
        if isinstance(resolved, Refused):
            return _refusal(request.root, command, resolved)
        if isinstance(resolved, MissingTying):
            return _missing_tying(request.root, command, resolved)
        if not isinstance(resolved, Resolved):
            raise TypeError("root resolution returned an unknown form")
        root_path = pathlib.Path(request.root)
        # A tying file that stands present but unreadable fails
        # the log read closed before any header or entry is
        # printed, in the same tying fault form the other
        # commands use, index named before log, the zero count
        # form included as the limit 0 search form stands. Log
        # opens each tying file through the guarded point of
        # use read and closes the index without parsing, so no
        # index content enters the report and malformed index
        # content does not block a log read. A deleted tying
        # file never reaches here: root resolution names it
        # missing at exit 2.
        try:
            with _open_tying(root_path, resolved, "index.md"):
                pass
            with _open_tying(root_path, resolved, "log.md"):
                pass
        except TyingReadProblem as problem:
            return _tying_fault(request.root, command, problem.detail)
        if request.count == 0:
            # A run with -n 0 returns the header only and reads no
            # entries, as stated.
            verdict = map_exit(command, Outcome.Success).value
            _print_header(
                ReportHeader(
                    root=request.root,
                    command=command,
                    returned=0,
                    filter_name=request.op_name,
                )
            )
            _emit_stdout(ZERO_COUNT_LINE + "\n")
            return verdict
        log_state = file_state_snapshot(root_path / "wiki" / "log.md")
        try:
            with _open_tying(root_path, resolved, "log.md") as handle:
                result = parse_log_selection(
                    handle, request.op, request.count
                )
        except TyingReadProblem as problem:
            return _tying_fault(request.root, command, problem.detail)
        changed = _root_changed_detail(resolved, root_path)
        if changed is not None:
            return _tying_fault(request.root, command, changed)
        standing = _tying_standing_detail(resolved, root_path)
        if standing is not None:
            return _tying_fault(request.root, command, standing)
        log_changed = (
            file_state_snapshot(root_path / "wiki" / "log.md")
            != log_state
        )
        if isinstance(result, Malformed):
            verdict = map_exit(command, Outcome.CommandFailure).value
            _print_header(
                ReportHeader(
                    root=request.root,
                    command=command,
                    returned=0,
                    filter_name=request.op_name,
                )
            )
            # The parser findings carry the reason for the failure
            # and stand printed under the header; the same
            # surfacing names the fault on the path, whose
            # entries half stands in the log parser itself.
            for line in _bounded_finding_lines(
                [
                    _finding_line(finding, LintMode.Plain)
                    for finding in result.findings
                ]
            ):
                _emit_stdout(line + "\n")
            if log_changed:
                _emit_stdout(STATE_CHANGED_LINE + "\n")
            return verdict
        if not isinstance(result, Parsed):
            raise TypeError("log parsing returned an unknown form")
        selected = result.entries
        verdict = map_exit(command, Outcome.Success).value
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
                _emit_stdout(escape_line(line) + "\n")
        if log_changed:
            _emit_stdout(STATE_CHANGED_LINE + "\n")
        return verdict
    except BrokenPipeError:
        return verdict


_FINDING_LINE_LIMIT = 100


def _bounded_finding_lines(lines: list[str]) -> list[str]:
    """Bound the finding lines one report prints.

    The first lines stand as rendered. Where more findings
    stand than the limit, one truncation line states how many
    more findings stand not shown and how many stand in all,
    so the report size stands bounded however many findings
    one damaged page carries. The header counts are computed
    over every finding and stand unchanged by this bound.
    """
    if len(lines) <= _FINDING_LINE_LIMIT:
        return lines
    omitted = len(lines) - _FINDING_LINE_LIMIT
    return lines[:_FINDING_LINE_LIMIT] + [
        "findings truncated: "
        + str(omitted)
        + " more findings not shown, "
        + str(len(lines))
        + " findings in all"
    ]


def _finding_line(finding: Finding, mode: LintMode) -> str:
    """Render one finding in its exact stated form."""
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
    """Group findings and return rendered lines.

    Groups stand by page in discovery order, the wiki level
    group stands last, and findings inside a group stand in
    check code order as the codes stand in the check code list,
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
    """Print one lint report in its body order.

    The verdict is counted before printing starts, so a
    broken pipe during printing returns that verdict.
    """
    command = CliCommand.Lint
    errors = 0
    warnings = 0
    for finding in result.findings:
        if effective_severity(finding.severity, mode) is Severity.Error:
            errors += 1
        else:
            warnings += 1
    if errors > 0:
        verdict = map_exit(command, Outcome.CommandFailure).value
    else:
        verdict = map_exit(command, Outcome.Success).value
    try:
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
                stray_other=(
                    page_set.stray_other_count if page_set is not None else 0
                ),
            )
        )
        coverage = result.coverage
        for page_coverage in coverage.per_page:
            _emit_stdout(
                f"coverage: {page_coverage.cited} of {page_coverage.counted} claims cited: "
                f"{escape_value(page_coverage.slug)}\n"
            )
        _emit_stdout(
            f"coverage total: {coverage.total_cited} of "
            f"{coverage.total_counted} claims cited\n"
        )
        _emit_stdout(LIMIT_LINE + "\n")
        _emit_stdout(SCOPE_LINE + "\n")
        if page_set is None:
            finding_lines = [
                _finding_line(finding, mode) for finding in result.findings
            ]
        else:
            finding_lines = _group_findings(result.findings, page_set, mode)
        for line in _bounded_finding_lines(finding_lines):
            _emit_stdout(line + "\n")
        if page_set is not None:
            for line in discovery_failure_lines(page_set):
                _emit_stdout(escape_value(line) + "\n")
        _emit_stdout(count_line(errors, warnings) + "\n")
    except BrokenPipeError:
        return verdict
    return verdict


def _run_lint(request: _LintRequest) -> int:
    """Run the lint command path end to end.

    No empty log cross check stands here: an empty log parses
    to a Parsed result holding no entries, and the log
    completeness gap is a lint matter only under LG03, in the
    form stated for that check. A tying read problem returns
    the _tying_fault result naming the root, the command, and
    the problem detail, with the state changed line first
    where the state changed during the run. A broken pipe on
    that line returns the standing code.
    """
    command = CliCommand.Lint
    mode = LintMode.Strict if request.strict else LintMode.Plain
    resolved = resolve_root(pathlib.Path(request.root))
    if isinstance(resolved, Refused):
        return _refusal(request.root, command, resolved)
    if isinstance(resolved, MissingTying):
        # The missing tying divergence: for
        # lint a missing tying file is a wiki level error at
        # exit 1, under IX01 for a missing index and LG01 for a
        # missing log, with the header printed. The result is a
        # real Coverage and LintResult of brainstew/lint.py
        # (); no local stub form stands here.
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
    changed = _root_changed_detail(resolved, root_path)
    if changed is not None:
        return _tying_fault(request.root, command, changed)
    # A damaged index returns its fault in the IndexParse value
    # from parse_index, and the
    # lint report printed from here surfaces it in its IX01
    # form; no internal failure stands on that path.
    try:
        with _open_tying(root_path, resolved, "index.md") as handle:
            index = parse_index_lines(handle)
        with _open_tying(root_path, resolved, "log.md") as handle:
            log_result = parse_log_lines(handle)
    except TyingReadProblem as problem:
        if state_changed_during_run(page_set):
            _emit_stdout(STATE_CHANGED_LINE + "\n")
            return _tying_fault(request.root, command, problem.detail)
        else:
            return _tying_fault(request.root, command, problem.detail)
    result = run_lint(page_set, index, log_result, mode, page_set.schema_name)
    standing = _tying_standing_detail(resolved, root_path)
    if standing is not None:
        return _tying_fault(request.root, command, standing)
    code = _print_lint_report(request.root, page_set, result, mode)
    # The state changed during run line
    # stands after the report's ordinary form, in the cli.py
    # reporting part of discovery recorded the state,
    # the lint run compared it, and the result carries the
    # outcome in its state_changed field. The exit code is
    # unchanged by the line.
    if result.state_changed or state_changed_during_run(page_set):
        try:
            _emit_stdout(STATE_CHANGED_LINE + "\n")
        except BrokenPipeError:
            return code
    return code


def _run_search(request: _SearchRequest) -> int:
    """Run the search command path end to end.

    The verdict stands from the hits before printing
    starts, so a broken pipe during printing returns that
    verdict: a successful large search previewed through
    a closing pipe never exits as no hits. A tying read
    problem returns the _tying_fault result naming the
    root, the command, and the problem detail.
    """
    command = CliCommand.Search
    resolved = resolve_root(pathlib.Path(request.root))
    if isinstance(resolved, Refused):
        return _refusal(request.root, command, resolved)
    if isinstance(resolved, MissingTying):
        return _missing_tying(request.root, command, resolved)
    if not isinstance(resolved, Resolved):
        raise TypeError("root resolution returned an unknown form")
    root_path = pathlib.Path(request.root)
    page_set = discover_pages(root_path)
    changed = _root_changed_detail(resolved, root_path)
    if changed is not None:
        return _tying_fault(request.root, command, changed)
    standing = _tying_standing_detail(resolved, root_path)
    if standing is not None:
        return _tying_fault(request.root, command, standing)
    outcome = run_search(page_set, request.query, request.limit)
    if isinstance(outcome, EmptyQuery):
        fault = _fault(
            request.root,
            "search",
            empty_query_detail(_bounded(request.query)),
        )
        _emit_stderr(fault.line + "\n")
        return map_exit(command, Outcome.UsageOrRefusal).value
    # A tying file that stands present but unreadable fails
    # the search closed before any header or hit is printed,
    # in the same tying fault form the other commands use,
    # index named before log. Search opens each tying file
    # through the guarded point of use read and parses
    # neither, so no tying file content enters the report
    # and malformed tying content stays a lint and log
    # matter. A deleted tying file never reaches here: root
    # resolution names it missing at exit 2.
    try:
        with _open_tying(root_path, resolved, "index.md"):
            pass
        with _open_tying(root_path, resolved, "log.md"):
            pass
    except TyingReadProblem as problem:
        return _tying_fault(request.root, command, problem.detail)
    changed = _root_changed_detail(resolved, root_path)
    if changed is not None:
        return _tying_fault(request.root, command, changed)
    standing = _tying_standing_detail(resolved, root_path)
    if standing is not None:
        return _tying_fault(request.root, command, standing)
    hits, matched = outcome
    if request.limit == 0:
        header_hits = matched
        if matched > 0:
            verdict = map_exit(command, Outcome.Success).value
        else:
            verdict = map_exit(command, Outcome.CommandFailure).value
    else:
        header_hits = len(hits)
        if hits:
            verdict = map_exit(command, Outcome.Success).value
        else:
            verdict = map_exit(command, Outcome.CommandFailure).value
    try:
        _print_header(
            ReportHeader(
                root=request.root,
                command=command,
                hits=header_hits,
                matched=matched,
                limit=request.limit,
                unreadable=page_set.unreadable_count,
                skipped=page_set.skipped_count,
                stray_markdown=page_set.stray_markdown_count,
                stray_other=page_set.stray_other_count,
            )
        )
        _emit_stdout(LEGEND_LINE + "\n")
        for hit in hits:
            line = (
                f"{escape_value(hit.slug)} | {hit.page_type.value} | "
                f"score: {hit.score} | {escape_value(hit.summary)} | "
                f"updated: {hit.updated.isoformat()}"
            )
            if hit.latest_as_of is not None:
                line += f" | latest as-of: {hit.latest_as_of.isoformat()}"
            _emit_stdout(line + "\n")
        if state_changed_during_run(page_set):
            _emit_stdout(STATE_CHANGED_LINE + "\n")
    except BrokenPipeError:
        return verdict
    return verdict


_Request = _LogRequest | _LintRequest | _SearchRequest


def main(argv: list[str] | None = None) -> int:
    """Entry point: parse in two passes, dispatch, map the exit.

    Main takes the argument list and returns an int. The list
    stands optional so the installed console command, which
    calls main with no argument, runs as the module form
    does: with no list given, the process argument list stands
    in. The flush of stdout stands inside this wrapper so a
    failed sink surfaces here, in the stated form: an output
    failure writes the one internal failure error line where
    a line can stand and returns the failure code, a broken
    pipe silences stdout, prints no exception report, and
    returns the run own verdict code, or the failure code
    where the pipe broke before a verdict stood, and an
    interrupt writes the
    one error line and returns the failure code. No form
    prints a traceback, and no exit stands outside the table.
    """
    context = _RunContext()
    try:
        context.code = _main(
            list(sys.argv[1:]) if argv is None else argv, context
        )
        _flush_stdout()
    except BrokenPipeError:
        _silence_stream(sys.stdout)
    except _OutputFailure:
        _emit_stderr(
            f"error: {escape_value(context.root)}: "
            f"{context.command_name}: internal failure\n"
        )
        return ExitCode.Failure.value
    except KeyboardInterrupt:
        _emit_stderr(
            f"error: {escape_value(context.root)}: "
            f"{context.command_name}: internal failure\n"
        )
        return ExitCode.Failure.value
    return context.code


def _main(argv: list[str], context: _RunContext) -> int:
    """The dispatch body of main, under its output wrapper."""
    argv = list(argv)
    try:
        pre_root, command_name, rest = _pre_parse(argv)
    except _UsageFault as fault:
        _emit_stderr(fault.line + "\n")
        return ExitCode.Usage.value
    context.root = pre_root or "."
    if command_name == "--help":
        if rest:
            fault = _fault(
                context.root,
                "wiki",
                f"unexpected argument {_bounded(rest[0])}",
            )
            _emit_stderr(fault.line + "\n")
            return ExitCode.Usage.value
        context.code = ExitCode.Success.value
        _emit_stdout(GENERAL_HELP)
        return ExitCode.Success.value
    if command_name is None:
        _emit_stderr(
            f"error: {escape_value(pre_root or '.')}: wiki: usage: no command given; "
            "the available commands are lint, search, log\n"
        )
        return ExitCode.Usage.value
    context.command_name = command_name
    command = CliCommand(command_name)
    root = pre_root or "."
    helps = {
        CliCommand.Log: LOG_HELP,
        CliCommand.Lint: LINT_HELP,
        CliCommand.Search: SEARCH_HELP,
    }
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
        # The two call sites cast to the named request types
        # the dispatch tables pair, stating the pairing in
        # type form.
        request = cast(_Request, parsers[command](root, rest))
    except _UsageFault as fault:
        _emit_stderr(fault.line + "\n")
        return map_exit(command, Outcome.UsageOrRefusal).value
    context.root = request.root
    if request.help:
        context.code = ExitCode.Success.value
        _emit_stdout(helps[command])
        return ExitCode.Success.value
    try:
        runner = cast(Callable[[_Request], int], runners[command])
        return runner(request)
    except KeyboardInterrupt:
        _emit_stderr(
            f"error: {escape_value(request.root)}: {command_name}: internal failure\n"
        )
        return map_exit(command, Outcome.InternalFailure).value
    except BrokenPipeError:
        # A closed pipe is not an internal failure; where
        # printing breaks the runner returns its verdict, and
        # any other broken pipe reaches the main wrapper,
        # which silences stdout and returns the standing code.
        raise
    except _OutputFailure:
        # A failed sink is not an internal failure of the
        # runner; the main wrapper writes the one error line
        # and returns the failure code.
        raise
    except Exception:  # the internal failure boundary of the exit table: it writes one error line and returns the mapped exit code, and never prints a traceback
        _emit_stderr(
            f"error: {escape_value(request.root)}: {command_name}: internal failure\n"
        )
        return map_exit(command, Outcome.InternalFailure).value
