"""Header block grammar for Brainstew wiki pages.

A page opens with a small block of key and value rows fenced by
marker rows. This module reads that block, checks each value
against the value rules for its key, and reports the outcome as a
result value. Grammar trouble never raises out of the public
entry point; it comes back inside the faulted result variant.
"""

import dataclasses
import datetime
import enum
import re

MAX_PAGE_BYTES = 1000000

FIELD_SET = ("sources", "summary", "tags", "title", "type", "updated")
REQUIRED_FIELDS = ("title", "type", "summary", "sources", "updated")
# The stated field order: the required fields in their order,
# then the optional tags field last.
FIELD_ORDER = REQUIRED_FIELDS + ("tags",)
PAGE_TYPE_VALUES = ("source", "entity", "concept", "synthesis")

_DATE_SHAPE = re.compile(r"[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]")
_LINE_BREAKS = re.compile(r"\r\n|\r")


class CheckCode(enum.Enum):
    FM01 = "FM01"
    FM02 = "FM02"
    TY01 = "TY01"
    DU01 = "DU01"
    SY01 = "SY01"
    LK01 = "LK01"
    OR01 = "OR01"
    IX01 = "IX01"
    IX02 = "IX02"
    IX03 = "IX03"
    LG01 = "LG01"
    LG02 = "LG02"
    LG03 = "LG03"
    SR01 = "SR01"
    SL01 = "SL01"
    AS01 = "AS01"
    SD01 = "SD01"
    LO01 = "LO01"
    DP01 = "DP01"
    CV01 = "CV01"


class Severity(enum.Enum):
    Error = "error"
    Warning = "warning"


@dataclasses.dataclass(frozen=True)
class PageLocation:
    slug: str


@dataclasses.dataclass(frozen=True)
class WikiLocation:
    pass


@dataclasses.dataclass(frozen=True)
class Finding:
    code: CheckCode
    severity: Severity
    location: PageLocation | WikiLocation
    fault_text: str


class _ValueProblem(Exception):
    """Internal signal carrying the wording for one bad value."""


def validate_date(value: object) -> datetime.date | None:
    """Give back a datetime.date when value names a genuine day.

    The accepted shape is four digits, a dash, two digits, a dash,
    two digits, and the day must exist on the calendar. Anything
    else yields None. This validator is the shared one for the
    whole product.
    """
    if not isinstance(value, str):
        return None
    if _DATE_SHAPE.fullmatch(value) is None:
        return None
    try:
        return datetime.date.fromisoformat(value)
    except ValueError:
        return None


def is_slug(value: object) -> bool:
    """Tell whether value fits the slug shape used for page names.

    The stated form is lower case letters, digits, and hyphens
    in the plain ASCII form: the name opens with a lower case
    letter, closes with a lower case letter or a digit, and
    holds no other character. A Unicode letter or digit form
    stands outside the stated form, so such a page draws SL01
    at the door instead of passing here and failing only the
    log naming scan, which reads the same ASCII form.
    """
    if not isinstance(value, str) or value == "":
        return False
    if not ("a" <= value[0] <= "z"):
        return False
    tail = value[-1]
    if not (("a" <= tail <= "z") or ("0" <= tail <= "9")):
        return False
    return all(
        ("a" <= symbol <= "z") or ("0" <= symbol <= "9") or symbol == "-"
        for symbol in value
    )


def is_raw_path(value: object) -> bool:
    """Tell whether value points at one raw folder leaf file."""
    if not isinstance(value, str):
        return False
    head, separator, leaf = value.partition("/")
    if head != "raw" or separator == "" or leaf == "":
        return False
    if any(mark in leaf for mark in ("/", " ", ",")):
        return False
    if not (leaf[0].isascii() and leaf[0].isalnum()):
        return False
    return all(
        (symbol.isascii() and symbol.isalnum()) or symbol in "._-" for symbol in leaf
    )


def is_tag(value: object) -> bool:
    """Tell whether value fits the permitted tag character shape."""
    if not isinstance(value, str) or value == "":
        return False
    if not ("a" <= value[0] <= "z"):
        return False
    return all(
        ("a" <= symbol <= "z") or ("0" <= symbol <= "9") or symbol == "-"
        for symbol in value[1:]
    )


def _unquote(value_text: str) -> str:
    body = value_text[1:-1] if len(value_text) >= 2 else None
    if body is None or not value_text.endswith('"'):
        raise _ValueProblem("quoted value lacks its closing mark")
    pieces = []
    cursor = 0
    while cursor < len(body):
        symbol = body[cursor]
        following = body[cursor + 1] if cursor + 1 < len(body) else ""
        if symbol == '"':
            raise _ValueProblem("quoted value carries an unescaped quote mark")
        if symbol != "\\":
            pieces.append(symbol)
            cursor += 1
            continue
        if following == "":
            raise _ValueProblem("quoted value stops right after an escape mark")
        if following == '"':
            pieces.append('"')
        elif following == "\\":
            pieces.append("\\")
        else:
            raise _ValueProblem("quoted value uses an escape the grammar bars")
        cursor += 2
    return "".join(pieces)


def _read_single_value(value_text: str) -> str:
    if value_text == "":
        return ""
    opening = value_text[0]
    if opening == '"':
        return _unquote(value_text)
    if opening == "[":
        raise _ValueProblem("bracketed list appears where a single value belongs")
    if ": " in value_text:
        raise _ValueProblem("colon plus blank pair is barred inside unquoted values")
    if opening == " " or value_text.endswith(" "):
        raise _ValueProblem("unquoted value may not begin or finish with a blank")
    return value_text


def _chunks_of_list_body(body_text: str) -> list[str]:
    chunks: list[str] = []
    current: list[str] = []
    quoted_open = False
    position = 0
    total = len(body_text)
    while position < total:
        symbol = body_text[position]
        step = 1
        if quoted_open and symbol == "\\" and position + 1 < total:
            current.append(symbol)
            current.append(body_text[position + 1])
            step = 2
        elif symbol == '"':
            quoted_open = not quoted_open
            current.append(symbol)
        elif symbol == "," and not quoted_open:
            chunks.append("".join(current))
            current = []
        else:
            current.append(symbol)
        position += step
    if quoted_open:
        raise _ValueProblem("a quote inside the list never closes")
    chunks.append("".join(current))
    return chunks


def _read_bracket_value(value_text: str) -> list[tuple[str, bool]]:
    if not (value_text.startswith("[") and value_text.endswith("]")):
        raise _ValueProblem("value should be written inside square brackets")
    body = value_text[1:-1]
    if body == "":
        return []
    if body.strip() == "":
        raise _ValueProblem("bracketed list holds nothing but blanks")
    readings: list[tuple[str, bool]] = []
    for chunk in _chunks_of_list_body(body):
        trimmed = chunk.strip()
        if trimmed == "":
            raise _ValueProblem("bracketed list holds an empty entry")
        quoted = trimmed.startswith('"')
        if (
            chunk != trimmed
            and not quoted
            and (chunk.startswith("  ") or chunk.endswith("  "))
        ):
            raise _ValueProblem(
                "unquoted list entry may not begin or finish with a blank"
            )
        readings.append((_read_single_value(trimmed), quoted))
    return readings


@dataclasses.dataclass(frozen=True)
class Parsed:
    title: str
    type: str
    summary: str
    sources: tuple[str, ...]
    updated: datetime.date
    tags: tuple[str, ...]
    body: str
    tags_present: bool = False

    @property
    def fields(self) -> dict[str, str | tuple[str, ...] | datetime.date]:
        mapping: dict[str, str | tuple[str, ...] | datetime.date] = {
            "title": self.title,
            "type": self.type,
            "summary": self.summary,
            "sources": self.sources,
            "updated": self.updated,
        }
        if self.tags_present:
            mapping["tags"] = self.tags
        return mapping


@dataclasses.dataclass(frozen=True)
class Faulted:
    findings: tuple[Finding, ...]
    declared_type: str | None = None


FrontmatterResult = Parsed | Faulted


# The most of one fault wording that a finding holds: the same
# fixed prefix bound the index parser carries for a fault line,
# with a truncation mark, independent of the damage length.
FAULT_TEXT_LIMIT = 200


def _make_finding(code: CheckCode, wording: str) -> Finding:
    if len(wording) > FAULT_TEXT_LIMIT:
        wording = wording[:FAULT_TEXT_LIMIT] + "..."
    return Finding(
        code=code,
        severity=Severity.Error,
        location=WikiLocation(),
        fault_text=wording,
    )


def _decode_input(payload: object) -> tuple[str | None, Finding | None]:
    """Return a pair of page text and an early fault, one being None."""
    if isinstance(payload, bytes):
        if len(payload) > MAX_PAGE_BYTES:
            return None, _make_finding(
                CheckCode.FM02,
                "input size passes the 1000000 byte ceiling for one page",
            )
        try:
            return payload.decode("utf-8"), None
        except UnicodeDecodeError as exc:
            return None, _make_finding(
                CheckCode.FM02,
                "input bytes cannot be read as UTF-8 text: " + str(exc),
            )
    if not isinstance(payload, str):
        return None, _make_finding(
            CheckCode.FM02, "input must arrive as text or as bytes"
        )
    if any(0xD800 <= ord(symbol) <= 0xDFFF for symbol in payload):
        return None, _make_finding(
            CheckCode.FM02, "input carries undecodable byte remnants"
        )
    if len(payload.encode("utf-8")) > MAX_PAGE_BYTES:
        return None, _make_finding(
            CheckCode.FM02,
            "input size passes the 1000000 byte ceiling for one page",
        )
    return payload, None


def _gather_rows(
    rows: list[str], stop_row: int
) -> tuple[
    dict[str, str | tuple[str, ...]],
    set[str],
    list[Finding],
]:
    collected: dict[str, str | tuple[str, ...]] = {}
    seen_keys: set[str] = set()
    problems: list[Finding] = []
    last_order = -1
    last_key = ""
    for row in rows[1:stop_row]:
        if row == "":
            problems.append(
                _make_finding(CheckCode.FM02, "header contains an empty row")
            )
            continue
        if row[0] in (" ", "\t"):
            problems.append(
                _make_finding(
                    CheckCode.FM02,
                    "header row starts with indentation: " + row.strip(),
                )
            )
            continue
        key, separator, remainder = row.partition(":")
        if separator == "":
            problems.append(
                _make_finding(
                    CheckCode.FM02,
                    "header row lacks a colon separator: " + row,
                )
            )
            continue
        if key not in FIELD_SET:
            problems.append(
                _make_finding(
                    CheckCode.FM02, "header names an unrecognised key: " + key
                )
            )
            continue
        if key in seen_keys:
            problems.append(
                _make_finding(CheckCode.FM02, "header repeats the key: " + key)
            )
            continue
        seen_keys.add(key)
        order = FIELD_ORDER.index(key)
        if order < last_order:
            problems.append(
                _make_finding(
                    CheckCode.FM02,
                    "header fields stand out of the stated order: "
                    + key
                    + " after "
                    + last_key,
                )
            )
        else:
            last_order = order
            last_key = key
        if remainder == "":
            value_text = ""
        elif remainder.startswith(" "):
            value_text = remainder[1:]
        else:
            problems.append(
                _make_finding(
                    CheckCode.FM02,
                    "key " + key + " needs one blank after its colon",
                )
            )
            continue
        try:
            if key == "sources" or key == "tags":
                readings = _read_bracket_value(value_text)
                collected[key] = tuple(item for item, _mark in readings)
            else:
                collected[key] = _read_single_value(value_text)
        except _ValueProblem as exc:
            problems.append(
                _make_finding(
                    CheckCode.FM02,
                    "value under key " + key + " breaks the value rules: " + str(exc),
                )
            )
    return collected, seen_keys, problems


def _later_checks(
    collected: dict[str, str | tuple[str, ...]],
    seen_keys: set[str],
) -> tuple[list[Finding], datetime.date | None]:
    problems: list[Finding] = []
    for name in REQUIRED_FIELDS:
        if name not in seen_keys:
            problems.append(
                _make_finding(
                    CheckCode.FM01,
                    "required key is absent from the header: " + name,
                )
            )
    for name in ("title", "summary"):
        value = collected.get(name)
        if isinstance(value, str) and value.strip() == "":
            problems.append(
                _make_finding(
                    CheckCode.FM02,
                    name + " key carries an empty value",
                )
            )
    for name in ("sources", "tags"):
        list_value = collected.get(name)
        if isinstance(list_value, tuple):
            seen_entries: set[str] = set()
            for entry in list_value:
                if entry in seen_entries:
                    problems.append(
                        _make_finding(
                            CheckCode.FM02,
                            "duplicate " + name + " entry: " + entry,
                        )
                    )
                seen_entries.add(entry)
    kind = collected.get("type")
    if isinstance(kind, str) and kind not in PAGE_TYPE_VALUES:
        problems.append(
            _make_finding(
                CheckCode.FM02,
                "type key carries an unknown page kind: " + str(kind),
            )
        )
    day = None
    if "updated" in collected:
        day = validate_date(collected["updated"])
        if day is None:
            problems.append(
                _make_finding(
                    CheckCode.FM02,
                    "updated key does not hold a genuine calendar date: "
                    + str(collected["updated"]),
                )
            )
    if "sources" in collected and kind is not None:
        sources_value = collected["sources"]
        entries: tuple[str, ...] = (
            sources_value if isinstance(sources_value, tuple) else ()
        )
        if kind == "source":
            if len(entries) == 0:
                problems.append(
                    _make_finding(
                        CheckCode.FM02,
                        "source page must name at least one raw file",
                    )
                )
            for entry in entries:
                if not is_raw_path(entry):
                    problems.append(
                        _make_finding(
                            CheckCode.FM02,
                            "sources item fails the raw file pattern: " + entry,
                        )
                    )
        else:
            if kind == "synthesis" and len(entries) == 0:
                problems.append(
                    _make_finding(
                        CheckCode.FM02,
                        "synthesis page must name at least one page slug",
                    )
                )
            for entry in entries:
                if not is_slug(entry):
                    problems.append(
                        _make_finding(
                            CheckCode.FM02,
                            "sources item fails the slug pattern: " + entry,
                        )
                    )
    if "tags" in collected:
        tags_value = collected["tags"]
        tag_entries: tuple[str, ...] = (
            tags_value if isinstance(tags_value, tuple) else ()
        )
        for entry in tag_entries:
            if not is_tag(entry):
                problems.append(
                    _make_finding(
                        CheckCode.FM02,
                        "tag item fails the tag pattern: " + entry,
                    )
                )
    return problems, day


def parse_frontmatter(text: object) -> FrontmatterResult:
    """Read one page header block and return its result value.

    Bytes are accepted as a damaged input form. The outcome is the
    Parsed variant when every rule holds, otherwise the Faulted
    variant carrying Finding values. Grammar trouble raises
    nothing from here.
    """
    page_text, early = _decode_input(text)
    if early is not None:
        return Faulted((early,))
    if page_text is None:
        return Faulted(
            (_make_finding(CheckCode.FM02, "input must arrive as text or as bytes"),)
        )
    unified = _LINE_BREAKS.sub("\n", page_text.removeprefix("\ufeff"))
    rows = unified.split("\n")
    if rows[0].rstrip(" ") != "---":
        return Faulted(
            (_make_finding(CheckCode.FM01, "page does not open with a fence line"),)
        )
    stop_row = None
    for position in range(1, len(rows)):
        if rows[position].rstrip(" ") == "---":
            stop_row = position
            break
    if stop_row is None:
        return Faulted(
            (
                _make_finding(
                    CheckCode.FM01, "page header never closes with a fence line"
                ),
            )
        )
    collected, seen_keys, problems = _gather_rows(rows, stop_row)
    later, day = _later_checks(collected, seen_keys)
    problems.extend(later)
    if problems:
        kind_value = collected.get("type")
        declared = (
            kind_value
            if isinstance(kind_value, str) and kind_value in PAGE_TYPE_VALUES
            else None
        )
        return Faulted(tuple(problems), declared_type=declared)
    title_value = collected["title"]
    type_value = collected["type"]
    summary_value = collected["summary"]
    sources_value = collected["sources"]
    tags_value = collected.get("tags", ())
    return Parsed(
        title=title_value if isinstance(title_value, str) else "",
        type=type_value if isinstance(type_value, str) else "",
        summary=summary_value if isinstance(summary_value, str) else "",
        sources=sources_value if isinstance(sources_value, tuple) else (),
        updated=day if day is not None else datetime.date.min,
        tags=tags_value if isinstance(tags_value, tuple) else (),
        body="\n".join(rows[stop_row + 1 :]),
        tags_present="tags" in collected,
    )
