"""Page discovery, loading, and index parsing for Brainstew.

Owns page discovery, the one page loader,
slug and duplicate slug data in the page set, link extraction,
index parsing, root resolution, and the shared symlink refusal
rule. Discovery and root resolution are two separate
constructions in this module: discovery skips a symlinked page
file or page folder and records the skip, while root resolution
refuses a symlinked root component, wiki directory, index file,
or log file.
"""

import dataclasses
import datetime
import enum
import errno
import hashlib
import os
import pathlib
import re
import stat

from brainstew.frontmatter import (
    MAX_PAGE_BYTES,
    Faulted,
    Finding,
    is_slug,
    parse_frontmatter,
    validate_date,
)

FOLDER_ORDER = ("sources", "entities", "concepts", "synthesis")

# The most of an offending index line that parse_index holds in a
# fault value: a fixed prefix long enough to identify the
# line, with a truncation mark, independent of the line length.
FAULT_LINE_LIMIT = 200


class PageType(enum.Enum):
    Source = "source"
    Entity = "entity"
    Concept = "concept"
    Synthesis = "synthesis"


TYPE_BY_VALUE: dict[str, PageType] = {
    "source": PageType.Source,
    "entity": PageType.Entity,
    "concept": PageType.Concept,
    "synthesis": PageType.Synthesis,
}
TYPE_BY_FOLDER: dict[str, PageType] = {
    "sources": PageType.Source,
    "entities": PageType.Entity,
    "concepts": PageType.Concept,
    "synthesis": PageType.Synthesis,
}
FOLDER_BY_TYPE: dict[PageType, str] = {
    PageType.Source: "sources",
    PageType.Entity: "entities",
    PageType.Concept: "concepts",
    PageType.Synthesis: "synthesis",
}


class IndexSection(enum.Enum):
    Sources = "Sources"
    Entities = "Entities"
    Concepts = "Concepts"
    Synthesis = "Synthesis"


SECTION_BY_HEADING: dict[str, IndexSection] = {
    "Sources": IndexSection.Sources,
    "Entities": IndexSection.Entities,
    "Concepts": IndexSection.Concepts,
    "Synthesis": IndexSection.Synthesis,
}


class RefusalReason(enum.Enum):
    SymlinkedRootComponent = "symlinked root component"
    SymlinkedWikiDirectory = "symlinked wiki directory"
    SymlinkedIndexFile = "symlinked index file"
    SymlinkedLogFile = "symlinked log file"
    NoWikiDirectory = "no wiki directory"
    IndexFileNotRegular = "index file is not a regular file"
    LogFileNotRegular = "log file is not a regular file"


@dataclasses.dataclass(frozen=True)
class Read:
    pass


@dataclasses.dataclass(frozen=True)
class Unreadable:
    reason: str


@dataclasses.dataclass(frozen=True)
class Oversize:
    size: int

    @property
    def size_bytes(self) -> int:
        return self.size


@dataclasses.dataclass(frozen=True)
class FrontmatterFaulted:
    findings: tuple[Finding, ...]


ReadState = Read | Unreadable | Oversize | FrontmatterFaulted


@dataclasses.dataclass(frozen=True)
class PageRecord:
    slug: str
    path: str
    page_type: PageType
    folder_type: PageType
    title: str
    summary: str
    sources: tuple[str, ...]
    updated: datetime.date
    tags: tuple[str, ...]
    body: str
    links: tuple[str, ...]
    link_sections: tuple[int, ...]
    as_of_dates: tuple[datetime.date, ...]
    invalid_as_of_texts: tuple[str, ...]
    read_state: ReadState


@dataclasses.dataclass(frozen=True)
class FaultedPage:
    slug: str
    path: str
    page_type: PageType
    declared_type: PageType | None
    read_state: ReadState


PageValue = PageRecord | FaultedPage


@dataclasses.dataclass(frozen=True)
class PageSet:
    pages: tuple[PageValue, ...]
    skipped: tuple[str, ...]
    stray: tuple[str, ...]
    stray_markdown_count: int
    stray_other_count: int
    unreadable_count: int
    skipped_count: int
    schema_name: str
    schema_failure: str | None = None
    file_states: tuple[tuple[str, int, int], ...] = ()
    discovery_failures: tuple[str, ...] = ()
    unlistable_folders: tuple[str, ...] = ()
    load_failure: str | None = None
    root: str = ""
    state_snapshot: tuple = ()


@dataclasses.dataclass(frozen=True)
class IndexEntry:
    slug: str
    summary_text: str
    section: IndexSection


@dataclasses.dataclass(frozen=True)
class IndexParse:
    wiki_name: str
    headings: tuple[tuple[int, str], ...]
    entries: tuple[IndexEntry, ...]
    faults: tuple[str, ...]


@dataclasses.dataclass(frozen=True)
class Resolved:
    root: str
    root_identity: tuple[int, int] | None = None
    wiki_identity: tuple[int, int] | None = None
    index_identity: tuple[int, int, int, int] | None = None
    log_identity: tuple[int, int, int, int] | None = None


@dataclasses.dataclass(frozen=True)
class Refused:
    root: str
    reason: RefusalReason


@dataclasses.dataclass(frozen=True)
class MissingTying:
    root: str
    missing: str


RootResult = Resolved | Refused | MissingTying

_HEADING_LINE = re.compile(r"^\s{0,3}#{1,6}(\s|$)")
_INDEX_ENTRY = re.compile(r"^- \[\[([^\]]+)\]\] - (.*)$")
# The stamp words are matched case-insensitively, by case folding
# of the phrase: a stamp that opens a sentence is written As of,
# and no governing text states a case-sensitive stamp form.
_AS_OF = re.compile(r"(?i:as of) ([0-9]{4}-[0-9]{2}-[0-9]{2})")
_LINK = re.compile(r"\[\[([^\]]*)\]\]")


def _strip_code_spans(line: str) -> str:
    out: list[str] = []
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


def _scan_body(
    body: str,
) -> tuple[
    tuple[str, ...], tuple[int, ...], tuple[datetime.date, ...], tuple[str, ...]
]:
    """Return links, link sections, valid as-of dates, invalid texts.

    Code fence lines toggle the fenced state, and code span text on
    a line is removed before scanning, so example text inside code
    stands as no link and no stamp.
    """
    links: list[str] = []
    sections: list[int] = []
    valid: list[datetime.date] = []
    invalid: list[str] = []
    section = 0
    in_fence = False
    for raw_line in body.split("\n"):
        stripped = raw_line.lstrip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if _HEADING_LINE.match(raw_line):
            section += 1
        line = _strip_code_spans(raw_line)
        for match in _LINK.finditer(line):
            target = match.group(1)
            if is_slug(target.lower()):
                links.append(target)
                sections.append(section)
        for match in _AS_OF.finditer(line):
            stamp_text = match.group(1)
            stamp = validate_date(stamp_text)
            if stamp is None:
                invalid.append(stamp_text)
            else:
                valid.append(stamp)
    return tuple(links), tuple(sections), tuple(valid), tuple(invalid)


def extract_links(body: str) -> tuple[str, ...]:
    """Return the body links in order, duplicates kept, code excluded."""
    links, _sections, _valid, _invalid = _scan_body(body)
    return links


def extract_as_of(body: str) -> tuple[tuple[datetime.date, ...], tuple[str, ...]]:
    """Return the valid as-of stamps and the invalid stamp texts."""
    _links, _sections, valid, invalid = _scan_body(body)
    return (valid, invalid)


def parse_index_lines(lines) -> IndexParse:
    """Parse index lines incrementally into an IndexParse value.

    Lines are read one at a time, as str or bytes lines, and
    no whole file text or whole line list stands in memory.
    The entries and the bounded fault lines stand retained,
    as the lint checks require. No size ceiling value stands
    in this form.
    """
    wiki_name = ""
    headings: list[tuple[int, str]] = []
    entries: list[IndexEntry] = []
    faults: list[str] = []
    current_section: IndexSection | None = None
    position = -1
    for item in lines:
        if isinstance(item, bytes):
            try:
                item = item.decode("utf-8")
            except UnicodeDecodeError as exc:
                return IndexParse(
                    wiki_name="",
                    headings=(),
                    entries=(),
                    faults=("the index text is not valid UTF-8: " + str(exc),),
                )
        for line in item.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
            position += 1
            if position == 0:
                line = line.removeprefix("\ufeff")
            if line.strip() == "":
                continue
            if position == 0 and line.startswith("# "):
                wiki_name = line[2:].strip()
                continue
            if line.startswith("#"):
                level = 0
                for char in line:
                    if char == "#":
                        level += 1
                    else:
                        break
                heading_text = line[level:].strip()
                headings.append((level, heading_text))
                current_section = SECTION_BY_HEADING.get(heading_text)
                continue
            match = _INDEX_ENTRY.match(line)
            if match is not None and current_section is not None:
                entries.append(
                    IndexEntry(
                        slug=match.group(1),
                        summary_text=match.group(2),
                        section=current_section,
                    )
                )
                continue
            faults.append(
                line[:FAULT_LINE_LIMIT] + "..."
                if len(line) > FAULT_LINE_LIMIT
                else line
            )
    return IndexParse(
        wiki_name=wiki_name,
        headings=tuple(headings),
        entries=tuple(entries),
        faults=tuple(faults),
    )


def parse_index(text: str | bytes) -> IndexParse:
    """Parse one index text into an IndexParse value.

    The line form, parse_index_lines, is the incremental form
    the commands read an index file through.
    """
    if isinstance(text, bytes):
        try:
            text = text.decode("utf-8")
        except UnicodeDecodeError as exc:
            return IndexParse(
                wiki_name="",
                headings=(),
                entries=(),
                faults=("the index text is not valid UTF-8: " + str(exc),),
            )
    return parse_index_lines(text.split("\n"))

def resolve_root(path: pathlib.Path) -> RootResult:
    """Resolve one wiki root, refusing a symlinked root.

    This construction walks only the root itself and the parts at
    or below it that the run traverses: the wiki directory, the
    index file, and the log file. A symlinked ancestor above the
    root is not a refusal ground.
    """
    root = pathlib.Path(path)
    root_text = str(root)
    if os.path.islink(root):
        return Refused(root=root_text, reason=RefusalReason.SymlinkedRootComponent)
    wiki = root / "wiki"
    if os.path.islink(wiki):
        return Refused(root=root_text, reason=RefusalReason.SymlinkedWikiDirectory)
    if not wiki.is_dir():
        return Refused(root=root_text, reason=RefusalReason.NoWikiDirectory)
    index_file = wiki / "index.md"
    log_file = wiki / "log.md"
    if os.path.islink(index_file):
        return Refused(root=root_text, reason=RefusalReason.SymlinkedIndexFile)
    if os.path.islink(log_file):
        return Refused(root=root_text, reason=RefusalReason.SymlinkedLogFile)
    if not index_file.is_file():
        if index_file.exists():
            return Refused(root=root_text, reason=RefusalReason.IndexFileNotRegular)
        return MissingTying(root=root_text, missing=str(index_file))
    if not log_file.is_file():
        if log_file.exists():
            return Refused(root=root_text, reason=RefusalReason.LogFileNotRegular)
        return MissingTying(root=root_text, missing=str(log_file))
    return Resolved(
        root=root_text,
        root_identity=identity_of(root),
        wiki_identity=identity_of(wiki),
        index_identity=identity_of(index_file),
        log_identity=identity_of(log_file),
    )


def _identity_from_state(state: os.stat_result) -> tuple[int, ...]:
    """The recorded identity of one stated path.

    A regular file carries its device, inode, change time, and
    link count. The change time and link count stand in the
    record because a deleted file inode number can be handed
    to a newly created file, and a device and inode pair alone
    would then read the new file as the checked one: the
    recreated file stands with a later change time, and a hard
    link made to bring it into place raises its link count
    above the count the checked file stood with. Every other
    kind, a directory among them, carries the device and inode
    pair alone, so unrelated churn inside a folder never
    changes the folder identity the run recorded.
    """
    if stat.S_ISREG(state.st_mode):
        return (
            state.st_dev,
            state.st_ino,
            state.st_ctime_ns,
            state.st_nlink,
        )
    return (state.st_dev, state.st_ino)


def identity_of(path: pathlib.Path) -> tuple[int, ...] | None:
    """The recorded identity of a path, or None.

    The identity stands from a link state read that follows
    no symlink, so a path swapped for another file carries a
    different identity and a missing path carries none. A
    regular file identity carries the change time and link
    count beside the device and inode pair, in the form
    _identity_from_state states.
    """
    try:
        state = os.lstat(path)
    except OSError:
        return None
    return _identity_from_state(state)


class _GuardedReadProblem(Exception):
    """Internal signal carrying the named refusal for one read."""


def _guarded_open(
    path: pathlib.Path | str,
    expected: tuple[int, ...] | None,
    label: str,
    dir_fd: int | None = None,
) -> tuple[int, os.stat_result]:
    """Open one file at the point of use, refusing a swapped file.

    The open itself refuses a symlink, so a file swapped for a
    symlink after any earlier check is never followed. The open
    does not block, and the opened file must stand as a regular
    file, so a FIFO form is refused by name instead of hanging
    the run. Where the caller recorded the identity of the file
    it checked, the opened file must carry that same recorded
    identity, change time and link count included for a regular
    file, so a file swapped for an outside regular file between
    check and read is refused by name and
    its content never enters the run. Returns the open file
    descriptor and its state; the caller closes the descriptor.
    """
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    try:
        descriptor = os.open(path, flags, dir_fd=dir_fd)
    except OSError as exc:
        if exc.errno == errno.ELOOP:
            raise _GuardedReadProblem(
                "the " + label + " file is a symlink and is refused"
            ) from exc
        else:
            raise
    try:
        state = os.fstat(descriptor)
    except OSError:
        os.close(descriptor)
        raise
    if not stat.S_ISREG(state.st_mode):
        os.close(descriptor)
        raise _GuardedReadProblem(
            "the " + label + " file is not a regular file"
        )
    if expected is not None and _identity_from_state(state) != expected:
        os.close(descriptor)
        raise _GuardedReadProblem(
            "the " + label + " file changed between check and read "
            "and the swapped file is refused"
        )
    return descriptor, state


class TyingReadProblem(Exception):
    """One named tying file read fault, carrying its detail."""

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


def guarded_tying_open(path, expected, label):
    """Open one tying file at the point of use, guarded.

    The open refuses a symlink, does not block on a FIFO form,
    requires a regular file, and, where the caller recorded
    the identity resolution checked, requires that same
    identity, so a file swapped between check and read is
    refused by name and its content never enters the run.
    Every failure stands as a TyingReadProblem naming the
    file and the reason. Returns a binary handle the caller
    closes and reads line by line.
    """
    try:
        descriptor, _state = _guarded_open(path, expected, label)
    except _GuardedReadProblem as exc:
        raise TyingReadProblem(str(exc) + ": " + str(path)) from exc
    except OSError as exc:
        raise TyingReadProblem(
            "the "
            + label
            + " file could not be read: "
            + str(path)
            + ": "
            + (exc.strerror or str(exc))
        ) from exc
    return os.fdopen(descriptor, "rb")


def _read_bounded(descriptor: int, limit: int) -> bytes:
    """Read at most limit bytes from an open descriptor.

    The read stops one byte past the page ceiling, so a file
    that grows or is swapped for an unbounded form after its
    state was checked is never read whole into memory.
    """
    chunks: list[bytes] = []
    total = 0
    while total <= limit:
        chunk = os.read(descriptor, min(65536, limit + 1 - total))
        if not chunk:
            break
        chunks.append(chunk)
        total += len(chunk)
    return b"".join(chunks)


def _schema_name_read(
    root: pathlib.Path,
    expected_identity: tuple[int, ...] | None = None,
) -> tuple[str, str | None, tuple[str, int, int] | None]:
    """Return the schema name, a failure text, and the file state.

    The failure text stands as None where the schema title line
    reads, whether or not it names a schema. Where the read
    fails, the name stands empty and the failure text names the
    error, so the caller can record the failure instead of
    letting an empty name pass as a read name. The schema file
    is read only through the guarded open: a symlinked schema,
    a schema that is not a regular file, and a schema swapped
    for another file between the identity check and the read
    are each refused by name and never read. Only the title
    line is read, in chunks, so memory stands bounded by that
    line and never by the whole schema file; no size ceiling
    value is stated or enforced here. The recorded file state
    comes from the opened file itself, the same file the title
    line was read from.
    """
    schema_file = root / "AGENTS.md"
    if expected_identity is not None:
        expected = expected_identity
    else:
        expected = identity_of(schema_file)
    try:
        descriptor, state = _guarded_open(schema_file, expected, "schema")
    except _GuardedReadProblem as exc:
        return "", "the schema file could not be read: " + str(exc), None
    except OSError as exc:
        return "", "the schema file could not be read: " + str(exc), None
    file_state = (str(schema_file), state.st_size, state.st_mtime_ns)
    try:
        chunks: list[bytes] = []
        while True:
            chunk = os.read(descriptor, 8192)
            if not chunk:
                break
            newline = chunk.find(b"\n")
            if newline >= 0:
                chunks.append(chunk[:newline])
                break
            chunks.append(chunk)
        raw = b"".join(chunks)
    except MemoryError:
        return "", (
            "the schema file could not be read: "
            "out of memory while loading pages"
        ), file_state
    except OSError as exc:
        return "", "the schema file could not be read: " + str(exc), file_state
    finally:
        os.close(descriptor)
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        return "", "the schema file could not be read: " + str(exc), file_state
    text = text.removesuffix("\r").removeprefix("\ufeff")
    if text.startswith("# "):
        return text[2:].strip(), None, file_state
    return "", None, file_state

def _is_protocol_temp(path: pathlib.Path) -> bool:
    name = path.name
    return name.startswith(".") and name.endswith(".tmp")


StateEntry = tuple[str, str, int, int, "tuple[int, ...] | None", str]


def _digest_file(path: pathlib.Path, identity) -> str:
    """The streaming digest of one regular file, or a marker.

    The file is opened through the guarded point of use read
    with the identity its state read recorded, and read in
    chunks, so memory stands bounded by the chunk and never
    by the file. A file that cannot be read in that form
    stands as a marker naming the failure kind.
    """
    try:
        descriptor, _state = _guarded_open(path, identity, "state")
    except _GuardedReadProblem:
        return "changed"
    except MemoryError:
        return "unreadable:memory"
    except OSError as exc:
        return "unreadable:" + str(exc.errno)
    digest = hashlib.sha256()
    try:
        while True:
            chunk = os.read(descriptor, 65536)
            if not chunk:
                break
            digest.update(chunk)
    except MemoryError:
        return "unreadable:memory"
    except OSError as exc:
        return "unreadable:" + str(exc.errno)
    finally:
        os.close(descriptor)
    return digest.hexdigest()


def _state_entry(
    root: pathlib.Path,
    path: pathlib.Path,
    defer_page_digest: bool = False,
) -> StateEntry:
    """One wiki scope state entry for a path under the root."""
    try:
        relative = path.relative_to(root).as_posix()
    except ValueError:
        relative = str(path)
    try:
        state = os.lstat(path)
    except OSError:
        return (relative, "missing", 0, 0, None, "")
    identity = _identity_from_state(state)
    if stat.S_ISLNK(state.st_mode):
        try:
            target = os.readlink(path)
        except OSError:
            target = ""
        return (
            relative,
            "symlink",
            state.st_size,
            state.st_mtime_ns,
            identity,
            target,
        )
    if stat.S_ISDIR(state.st_mode):
        return (
            relative,
            "dir",
            state.st_size,
            state.st_mtime_ns,
            identity,
            "",
        )
    if not stat.S_ISREG(state.st_mode):
        return (
            relative,
            "other",
            state.st_size,
            state.st_mtime_ns,
            identity,
            "",
        )
    parts = relative.split("/")
    digest_wanted = relative in (
        "AGENTS.md",
        "wiki/index.md",
        "wiki/log.md",
    ) or (
        not defer_page_digest
        and len(parts) == 3
        and parts[0] == "wiki"
        and parts[1] in FOLDER_ORDER
        and parts[2].endswith(".md")
        and state.st_size <= MAX_PAGE_BYTES
    )
    digest = _digest_file(path, identity) if digest_wanted else ""
    return (
        relative,
        "file",
        state.st_size,
        state.st_mtime_ns,
        identity,
        digest,
    )


def wiki_state_snapshot(
    root: pathlib.Path,
    defer_page_digests: bool = False,
) -> tuple[StateEntry, ...]:
    """Record the state of the wiki scope under one root.

    The wiki scope is the schema file at the root and the
    whole wiki folder tree: the tying files, the page folders
    and their pages, and every other entry standing under
    wiki. Nothing else under the root stands in the scope, so
    churn in raw material, build folders, or version control
    standing beside the wiki never enters the record. Each
    entry carries its kind, size, modification time, and
    identity, and the schema, tying, and page files carry a
    streaming digest, so an edit that restores size and
    modification time still stands recorded. An entry that
    vanishes while the record is taken stands as missing and
    never faults the record.
    """
    root = pathlib.Path(root)
    entries: dict[str, StateEntry] = {}

    def record(path: pathlib.Path) -> None:
        entry = _state_entry(root, path, defer_page_digests)
        entries[entry[0]] = entry

    record(root / "AGENTS.md")
    wiki = root / "wiki"
    record(wiki)
    record(wiki / "index.md")
    record(wiki / "log.md")
    if wiki.is_dir() and not os.path.islink(wiki):
        for dirpath, dirnames, filenames in os.walk(wiki):
            base = pathlib.Path(dirpath)
            kept = []
            for name in sorted(dirnames):
                path = base / name
                record(path)
                if not os.path.islink(path):
                    kept.append(name)
            dirnames[:] = kept
            for name in sorted(filenames):
                record(base / name)
    return tuple(entries[name] for name in sorted(entries))


def file_state_snapshot(path: pathlib.Path) -> StateEntry:
    """Record the state of one tying file for a closing check.

    The entry carries the same form the wiki scope snapshot
    records for the file, digest included, so a log file
    changed during its read stands detected by comparison
    against the record taken before the read.
    """
    path = pathlib.Path(path)
    if path.parent.name == "wiki":
        root = path.parent.parent
    else:
        root = path.parent
    return _state_entry(root, path)


def wiki_state_changed(
    snapshot: tuple[StateEntry, ...], root: pathlib.Path
) -> bool:
    """Tell whether the wiki scope changed since a snapshot.

    An entry whose digest stands empty in the snapshot was
    not read for its digest when the record was taken, so
    that entry stands compared on kind, size, modification
    time, and identity alone.
    """
    current = wiki_state_snapshot(root)
    if len(current) != len(snapshot):
        return True
    for before, after in zip(snapshot, current):
        if before[5] == "":
            after = after[:5] + ("",)
        if before != after:
            return True
    return False


def discover_pages(root: pathlib.Path) -> PageSet:
    """Discover the pages under one wiki root into one PageSet."""
    root = pathlib.Path(root)
    wiki = root / "wiki"
    snapshot_entries = list(
        wiki_state_snapshot(root, defer_page_digests=True)
    )
    snapshot_by_path = {entry[0]: entry for entry in snapshot_entries}
    pages: list[PageValue] = []
    skipped: list[str] = []
    folder_strays: list[str] = []
    discovery_failures: list[str] = []
    unlistable_folders: list[str] = []
    load_failure: str | None = None
    file_states: list[tuple[str, int, int]] = []
    taken: set[pathlib.Path] = set()
    if wiki.is_dir() and not os.path.islink(wiki):
        for folder_name in FOLDER_ORDER:
            folder_type = TYPE_BY_FOLDER[folder_name]
            folder = wiki / folder_name
            if os.path.islink(folder):
                skipped.append(str(folder))
                continue
            if not folder.is_dir():
                continue
            try:
                folder_fd = os.open(
                    folder,
                    os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY,
                )
            except OSError as exc:
                skipped.append(str(folder))
                unlistable_folders.append(str(folder))
                discovery_failures.append(
                    "the page folder could not be listed: "
                    + str(folder)
                    + ": "
                    + str(exc)
                )
                continue
            try:
                entries = sorted(folder.iterdir(), key=lambda item: item.name)
            except MemoryError:
                load_failure = (
                    "page load failed: out of memory while listing "
                    + str(folder)
                )
                discovery_failures.append(load_failure)
                os.close(folder_fd)
                continue
            except OSError as exc:
                skipped.append(str(folder))
                unlistable_folders.append(str(folder))
                discovery_failures.append(
                    "the page folder could not be listed: "
                    + str(folder)
                    + ": "
                    + str(exc)
                )
                os.close(folder_fd)
                continue
            for entry in entries:
                try:
                    checked = os.stat(
                        entry.name,
                        dir_fd=folder_fd,
                        follow_symlinks=False,
                    )
                except OSError as exc:
                    if entry.name.endswith(".md"):
                        slug = entry.name[:-3]
                        taken.add(entry)
                        pages.append(
                            FaultedPage(
                                slug=slug,
                                path=str(entry),
                                page_type=folder_type,
                                declared_type=None,
                                read_state=Unreadable(
                                    reason=(
                                        "the page file could not be "
                                        "stated: " + str(exc)
                                    )
                                ),
                            )
                        )
                    continue
                if stat.S_ISLNK(checked.st_mode):
                    skipped.append(str(entry))
                    continue
                if stat.S_ISDIR(checked.st_mode):
                    if entry.name.endswith(".md"):
                        folder_strays.append(str(entry))
                    continue
                if not entry.name.endswith(".md"):
                    continue
                slug = entry.name[:-3]
                taken.add(entry)
                if not stat.S_ISREG(checked.st_mode) or not entry.is_file():
                    pages.append(
                        FaultedPage(
                            slug=slug,
                            path=str(entry),
                            page_type=folder_type,
                            declared_type=None,
                            read_state=Unreadable(
                                reason="the page file is not a regular file"
                            ),
                        )
                    )
                    continue
                snapshot_entry = snapshot_by_path.get(
                    "wiki/" + folder_name + "/" + entry.name
                )
                if (
                    snapshot_entry is not None
                    and snapshot_entry[4] is not None
                    and snapshot_entry[4]
                    != _identity_from_state(checked)
                ):
                    pages.append(
                        FaultedPage(
                            slug=slug,
                            path=str(entry),
                            page_type=folder_type,
                            declared_type=None,
                            read_state=Unreadable(
                                reason=(
                                    "the page file changed "
                                    "between the state check "
                                    "and the read, and the "
                                    "swapped file is refused"
                                )
                            ),
                        )
                    )
                    continue
                if load_failure is not None:
                    pages.append(
                        FaultedPage(
                            slug=slug,
                            path=str(entry),
                            page_type=folder_type,
                            declared_type=None,
                            read_state=Unreadable(
                                reason=(
                                    "page was not loaded after an "
                                    "earlier page load failed: "
                                    "out of memory while loading pages"
                                )
                            ),
                        )
                    )
                    continue
                try:
                    try:
                        descriptor, entry_stat = _guarded_open(
                            entry.name,
                            _identity_from_state(checked),
                            "page",
                            dir_fd=folder_fd,
                        )
                    except (_GuardedReadProblem, OSError) as exc:
                        pages.append(
                            FaultedPage(
                                slug=slug,
                                path=str(entry),
                                page_type=folder_type,
                                declared_type=None,
                                read_state=Unreadable(
                                    reason=(
                                        "the page file could not be "
                                        "read: " + str(exc)
                                    )
                                ),
                            )
                        )
                        continue
                    size = entry_stat.st_size
                    file_states.append(
                        (str(entry), size, entry_stat.st_mtime_ns)
                    )
                    if size > MAX_PAGE_BYTES:
                        os.close(descriptor)
                        pages.append(
                            FaultedPage(
                                slug=slug,
                                path=str(entry),
                                page_type=folder_type,
                                declared_type=None,
                                read_state=Oversize(size=size),
                            )
                        )
                        continue
                    try:
                        data = _read_bounded(descriptor, MAX_PAGE_BYTES)
                    except OSError as exc:
                        pages.append(
                            FaultedPage(
                                slug=slug,
                                path=str(entry),
                                page_type=folder_type,
                                declared_type=None,
                                read_state=Unreadable(
                                    reason=(
                                        "the page file could not be "
                                        "read: " + str(exc)
                                    )
                                ),
                            )
                        )
                        continue
                    finally:
                        os.close(descriptor)
                    if len(data) > MAX_PAGE_BYTES:
                        pages.append(
                            FaultedPage(
                                slug=slug,
                                path=str(entry),
                                page_type=folder_type,
                                declared_type=None,
                                read_state=Oversize(size=len(data)),
                            )
                        )
                        continue
                    page_key = "wiki/" + folder_name + "/" + entry.name
                    page_entry = snapshot_by_path.get(page_key)
                    if page_entry is not None:
                        filled = page_entry[:5] + (
                            hashlib.sha256(data).hexdigest(),
                        )
                        snapshot_by_path[page_key] = filled
                        snapshot_entries[
                            snapshot_entries.index(page_entry)
                        ] = filled
                    try:
                        text = data.decode("utf-8")
                    except UnicodeDecodeError as exc:
                        pages.append(
                            FaultedPage(
                                slug=slug,
                                path=str(entry),
                                page_type=folder_type,
                                declared_type=None,
                                read_state=Unreadable(
                                    reason=(
                                        "the page file is not valid UTF-8: " + str(exc)
                                    )
                                ),
                            )
                        )
                        continue
                    result = parse_frontmatter(text)
                    if isinstance(result, Faulted):
                        pages.append(
                            FaultedPage(
                                slug=slug,
                                path=str(entry),
                                page_type=folder_type,
                                declared_type=(
                                    TYPE_BY_VALUE[result.declared_type]
                                    if result.declared_type is not None
                                    else None
                                ),
                                read_state=FrontmatterFaulted(findings=result.findings),
                            )
                        )
                        continue
                    links, link_sections, valid, invalid = _scan_body(result.body)
                    pages.append(
                        PageRecord(
                            slug=slug,
                            path=str(entry),
                            page_type=TYPE_BY_VALUE[result.type],
                            folder_type=folder_type,
                            title=result.title,
                            summary=result.summary,
                            sources=tuple(result.sources),
                            updated=result.updated,
                            tags=tuple(result.tags),
                            body=result.body,
                            links=links,
                            link_sections=link_sections,
                            as_of_dates=valid,
                            invalid_as_of_texts=invalid,
                            read_state=Read(),
                        )
                    )
                except MemoryError:
                    load_failure = (
                        "page load failed: out of memory while "
                        "loading " + str(entry)
                    )
                    pages.append(
                        FaultedPage(
                            slug=slug,
                            path=str(entry),
                            page_type=folder_type,
                            declared_type=None,
                            read_state=Unreadable(
                                reason=(
                                    "page load failed: out of memory "
                                    "while loading this page"
                                )
                            ),
                        )
                    )
                    continue
            os.close(folder_fd)
    strays: list[str] = list(folder_strays)
    if wiki.is_dir() and not os.path.islink(wiki):
        tying = {wiki / "index.md", wiki / "log.md"}
        for dirpath, dirnames, filenames in os.walk(wiki):
            dirnames[:] = sorted(
                name
                for name in dirnames
                if not os.path.islink(pathlib.Path(dirpath) / name)
            )
            for name in sorted(filenames):
                candidate = pathlib.Path(dirpath) / name
                if candidate in tying:
                    continue
                if candidate in taken:
                    continue
                if os.path.islink(candidate):
                    continue
                if _is_protocol_temp(candidate):
                    continue
                strays.append(str(candidate))
    schema_entry = snapshot_by_path.get("AGENTS.md")
    schema_expected = schema_entry[4] if schema_entry else None
    schema_name, schema_failure, schema_state = _schema_name_read(
        root, schema_expected
    )
    if schema_state is not None:
        file_states.append(schema_state)
    elif schema_failure is not None:
        discovery_failures.append(
            "the schema file state could not be read: "
            + str(root / "AGENTS.md")
            + ": "
            + schema_failure
        )
    stray_markdown = sum(1 for item in strays if item.endswith(".md"))
    unreadable = sum(1 for page in pages if isinstance(page, FaultedPage))
    return PageSet(
        pages=tuple(pages),
        skipped=tuple(skipped),
        stray=tuple(strays),
        stray_markdown_count=stray_markdown,
        stray_other_count=len(strays) - stray_markdown,
        unreadable_count=unreadable,
        skipped_count=len(skipped),
        schema_name=schema_name,
        schema_failure=schema_failure,
        file_states=tuple(file_states),
        discovery_failures=tuple(discovery_failures),
        unlistable_folders=tuple(unlistable_folders),
        load_failure=load_failure,
        root=str(root),
        state_snapshot=tuple(snapshot_entries),
    )


def state_changed_during_run(page_set: PageSet) -> bool:
    """Tell whether the wiki scope changed since discovery.

    Where discovery recorded a wiki scope snapshot, the
    closing record over that same scope stands compared
    against it whole, so a page added, a tying file
    replaced, a log entry appended, and a page edited in
    place each stand detected. A page set standing without a
    snapshot falls back to the recorded file states.
    """
    if page_set.state_snapshot and page_set.root:
        return wiki_state_changed(
            page_set.state_snapshot, pathlib.Path(page_set.root)
        )
    for path, size, mtime_ns in page_set.file_states:
        try:
            current = os.stat(path)
        except OSError:
            return True
        if current.st_size != size or current.st_mtime_ns != mtime_ns:
            return True
    return False
