"""Page discovery, loading, and index parsing for Brainstew.

Owns page discovery under brief section 5.4, the one page loader,
slug and duplicate slug data in the page set, link extraction,
index parsing, root resolution, and the shared symlink refusal
rule, in the forms plan section 3 and openings 3, 7, 8, 10, 20,
and 21 fix. Discovery and root resolution are two separate
constructions in this module: discovery skips a symlinked page
file or page folder and records the skip, while root resolution
refuses a symlinked root component, wiki directory, index file,
or log file.
"""

import dataclasses
import datetime
import enum
import os
import pathlib
import re

from brainstew.frontmatter import MAX_PAGE_BYTES, Faulted, is_slug, parse_frontmatter, validate_date

FOLDER_ORDER = ("sources", "entities", "concepts", "synthesis")


class PageType(enum.Enum):
    Source = "source"
    Entity = "entity"
    Concept = "concept"
    Synthesis = "synthesis"


TYPE_BY_VALUE = {
    "source": PageType.Source,
    "entity": PageType.Entity,
    "concept": PageType.Concept,
    "synthesis": PageType.Synthesis,
}
TYPE_BY_FOLDER = {
    "sources": PageType.Source,
    "entities": PageType.Entity,
    "concepts": PageType.Concept,
    "synthesis": PageType.Synthesis,
}
FOLDER_BY_TYPE = {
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


SECTION_BY_HEADING = {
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
    def size_bytes(self):
        return self.size


@dataclasses.dataclass(frozen=True)
class FrontmatterFaulted:
    findings: tuple


ReadState = Read | Unreadable | Oversize | FrontmatterFaulted


@dataclasses.dataclass(frozen=True)
class PageRecord:
    slug: str
    path: str
    page_type: PageType
    folder_type: PageType
    title: str
    summary: str
    sources: tuple
    updated: datetime.date
    tags: tuple
    body: str
    links: tuple
    link_sections: tuple
    as_of_dates: tuple
    invalid_as_of_texts: tuple
    read_state: ReadState


@dataclasses.dataclass(frozen=True)
class FaultedPage:
    slug: str
    path: str
    page_type: PageType
    read_state: ReadState


PageValue = PageRecord | FaultedPage


@dataclasses.dataclass(frozen=True)
class PageSet:
    pages: tuple
    skipped: tuple
    stray: tuple
    stray_markdown_count: int
    stray_other_count: int
    unreadable_count: int
    skipped_count: int
    schema_name: str


@dataclasses.dataclass(frozen=True)
class IndexEntry:
    slug: str
    summary_text: str
    section: IndexSection


@dataclasses.dataclass(frozen=True)
class IndexParse:
    wiki_name: str
    headings: tuple
    entries: tuple
    faults: tuple


@dataclasses.dataclass(frozen=True)
class Resolved:
    root: str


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
_AS_OF = re.compile(r"as of ([0-9]{4}-[0-9]{2}-[0-9]{2})")
_LINK = re.compile(r"\[\[([^\]]*)\]\]")


def _strip_code_spans(line):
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


def _scan_body(body):
    """Return links, link sections, valid as-of dates, invalid texts.

    Code fence lines toggle the fenced state, and code span text on
    a line is removed before scanning, so example text inside code
    stands as no link and no stamp.
    """
    links = []
    sections = []
    valid = []
    invalid = []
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
            if is_slug(target):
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


def extract_links(body):
    """Return the body links in order, duplicates kept, code excluded."""
    links, _sections, _valid, _invalid = _scan_body(body)
    return links


def extract_as_of(body):
    """Return the valid as-of stamps and the invalid stamp texts."""
    _links, _sections, valid, invalid = _scan_body(body)
    return (valid, invalid)


def parse_index(text):
    """Parse one index text into an IndexParse value."""
    if isinstance(text, bytes):
        try:
            text = text.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError("the index text is not valid UTF-8: " + str(exc)) from exc
    if text.startswith("\ufeff"):
        text = text[1:]
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    wiki_name = ""
    headings = []
    entries = []
    faults = []
    current_section = None
    lines = text.split("\n")
    for position, line in enumerate(lines):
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
        faults.append(line)
    return IndexParse(
        wiki_name=wiki_name,
        headings=tuple(headings),
        entries=tuple(entries),
        faults=tuple(faults),
    )


def resolve_root(path):
    """Resolve one wiki root, refusing in the opening 21 form.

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
        return MissingTying(root=root_text, missing=str(index_file))
    if not log_file.is_file():
        return MissingTying(root=root_text, missing=str(log_file))
    return Resolved(root=root_text)


def _schema_name(root):
    name, _failure = _schema_name_read(root)
    return name


def _schema_name_read(root):
    """Return the schema name and a failure text.

    The failure text stands as None where the schema file reads
    whole, whether or not its title line names a schema. Where the
    read fails, the name stands empty and the failure text names
    the error, so the caller can record the failure instead of
    letting an empty name pass as a read name.
    """
    schema_file = root / "AGENTS.md"
    try:
        text = schema_file.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return "", "the schema file could not be read: " + str(exc)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    first_lines = text.split("\n")
    if first_lines and first_lines[0].startswith("# "):
        return first_lines[0][2:].strip(), None
    return "", None


def _is_protocol_temp(path):
    name = path.name
    return name.startswith(".") and name.endswith(".tmp")


def discover_pages(root):
    """Discover the pages under one wiki root into one PageSet."""
    root = pathlib.Path(root)
    wiki = root / "wiki"
    pages = []
    skipped = []
    taken = set()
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
                entries = sorted(folder.iterdir(), key=lambda item: item.name)
            except OSError:
                skipped.append(str(folder))
                continue
            for entry in entries:
                if os.path.islink(entry):
                    skipped.append(str(entry))
                    continue
                if entry.is_dir():
                    continue
                if not entry.name.endswith(".md"):
                    continue
                slug = entry.name[:-3]
                taken.add(entry)
                try:
                    size = entry.stat().st_size
                except OSError as exc:
                    pages.append(FaultedPage(slug=slug, path=str(entry), page_type=folder_type, read_state=Unreadable(reason="the page file could not be stated: " + str(exc))))
                    continue
                if size > MAX_PAGE_BYTES:
                    pages.append(FaultedPage(slug=slug, path=str(entry), page_type=folder_type, read_state=Oversize(size=size)))
                    continue
                try:
                    data = entry.read_bytes()
                except OSError as exc:
                    pages.append(FaultedPage(slug=slug, path=str(entry), page_type=folder_type, read_state=Unreadable(reason="the page file could not be read: " + str(exc))))
                    continue
                if len(data) > MAX_PAGE_BYTES:
                    pages.append(FaultedPage(slug=slug, path=str(entry), page_type=folder_type, read_state=Oversize(size=len(data))))
                    continue
                try:
                    text = data.decode("utf-8")
                except UnicodeDecodeError as exc:
                    pages.append(FaultedPage(slug=slug, path=str(entry), page_type=folder_type, read_state=Unreadable(reason="the page file is not valid UTF-8: " + str(exc))))
                    continue
                result = parse_frontmatter(text)
                if isinstance(result, Faulted):
                    pages.append(FaultedPage(slug=slug, path=str(entry), page_type=folder_type, read_state=FrontmatterFaulted(findings=result.findings)))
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
    strays = []
    if wiki.is_dir() and not os.path.islink(wiki):
        tying = {wiki / "index.md", wiki / "log.md"}
        for dirpath, dirnames, filenames in os.walk(wiki):
            dirnames[:] = sorted(
                name for name in dirnames if not os.path.islink(pathlib.Path(dirpath) / name)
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
    schema_name, schema_failure = _schema_name_read(root)
    if schema_failure is not None:
        skipped.append(str(root / "AGENTS.md"))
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
    )
