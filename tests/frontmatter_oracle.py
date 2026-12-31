"""Frontmatter oracle for Brainstew, Step 13, plan section 11.1.

Written from DESIGN-BRIEF.md section 5.3 alone, in this seat's own
structure. It shares no code with any product parser.

Command form: python3 tests/frontmatter_oracle.py <case-file> [...]
Prints exactly one line per supplied case, in argument order:
  valid
  invalid
With no arguments, it reads one case from standard input as bytes and
prints its single classification. A case that cannot be read or decoded
is classified invalid; this program never prints a traceback.
"""

import re
import sys
from datetime import date

FIELD_SET = ("title", "type", "summary", "sources", "updated", "tags")
REQUIRED = ("title", "type", "summary", "sources", "updated")
PAGE_TYPES = ("source", "entity", "concept", "synthesis")
TYPE_FOLDER = {
    "source": "sources",
    "entity": "entities",
    "concept": "concepts",
    "synthesis": "synthesis",
}
MAX_BYTES = 1000000
DATE_FORM = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
RAW_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
TAG_FORM = re.compile(r"^[a-z][a-z0-9-]*$")


class BadCase(Exception):
    """Raised when a case breaks the section 5.3 grammar."""


def is_slug(text):
    if len(text) == 1:
        return text.isalpha() and text.islower()
    if not text[0].isalpha() or not text[0].islower():
        return False
    last = text[-1]
    if not (last.islower() or last.isdigit()):
        return False
    for ch in text:
        if not (ch.islower() or ch.isdigit() or ch == "-"):
            return False
    return True


def is_real_date(text):
    if DATE_FORM.match(text) is None:
        return False
    parts = text.split("-")
    try:
        date(int(parts[0]), int(parts[1]), int(parts[2]))
    except ValueError:
        return False
    return True


def parse_quoted(written):
    # written starts with a double quote; it must end with one as well.
    if len(written) < 2 or written[-1] != '"':
        raise BadCase("unclosed quoted scalar")
    out = []
    i = 1
    last = len(written) - 1
    while i < last:
        ch = written[i]
        if ch == '"':
            raise BadCase("bare quote inside quoted scalar")
        if ch == "\\":
            if i + 1 >= last:
                raise BadCase("escape at end of quoted scalar")
            nxt = written[i + 1]
            if nxt == '"':
                out.append('"')
            elif nxt == "\\":
                out.append("\\")
            else:
                raise BadCase("undefined escape in quoted scalar")
            i += 2
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def parse_scalar(written):
    if written == "":
        return ""
    if written[0] == '"':
        return parse_quoted(written)
    if written[0] == " " or written[-1] == " ":
        raise BadCase("plain scalar begins or ends with a space")
    if ": " in written:
        raise BadCase("plain scalar holds a colon followed by a space")
    if written[0] == "[":
        raise BadCase("list form where a scalar stands")
    return written


def split_list_items(inner):
    items = []
    buf = []
    in_quote = False
    i = 0
    while i < len(inner):
        ch = inner[i]
        if in_quote:
            buf.append(ch)
            if ch == "\\" and i + 1 < len(inner):
                buf.append(inner[i + 1])
                i += 2
                continue
            if ch == '"':
                in_quote = False
            i += 1
            continue
        if ch == '"':
            in_quote = True
            buf.append(ch)
            i += 1
            continue
        if ch == ",":
            items.append("".join(buf))
            buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1
    if in_quote:
        raise BadCase("unclosed quote in list")
    items.append("".join(buf))
    return items


def parse_list(written):
    if len(written) < 2 or written[0] != "[" or written[-1] != "]":
        raise BadCase("value is not an inline list")
    inner = written[1:-1]
    if inner.strip() == "":
        if inner == "":
            return []
        raise BadCase("list holds only spaces")
    raw_items = split_list_items(inner)
    values = []
    for raw in raw_items:
        item = raw.strip()
        if item == "":
            raise BadCase("empty list item")
        # One separating space after a comma is form, not value; a
        # second leading space would mean the item begins with a
        # space and must then be quoted, which strip would hide, so
        # reject a raw item that begins with two spaces or ends with
        # two spaces when it is not quoted.
        if raw != item and not item.startswith('"'):
            if raw.startswith("  ") or raw.endswith("  "):
                raise BadCase("plain list item begins or ends with a space")
        values.append(parse_scalar(item))
    return values


def check_sources(page_type, values):
    if page_type == "source":
        if len(values) == 0:
            raise BadCase("source page names no raw path")
        for entry in values:
            if not entry.startswith("raw/"):
                raise BadCase("source entry is not a raw path")
            name = entry[4:]
            if "/" in name or " " in name or "," in name:
                raise BadCase("raw path is not one file name in one step")
            if RAW_NAME.match(name) is None:
                raise BadCase("raw path name outside its form")
    else:
        if page_type == "synthesis" and len(values) == 0:
            raise BadCase("synthesis page names no slug")
        for entry in values:
            if not is_slug(entry):
                raise BadCase("sources entry is not a slug")


def classify_bytes(data, folder_name=None):
    if len(data) > MAX_BYTES:
        return False
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return False
    if text.startswith("\ufeff"):
        text = text[1:]
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")
    if len(lines) < 2:
        return False
    if lines[0].rstrip(" ") != "---":
        return False
    close_index = None
    for idx in range(1, len(lines)):
        if lines[idx].rstrip(" ") == "---":
            close_index = idx
            break
    if close_index is None:
        return False
    fields = {}
    try:
        for line in lines[1:close_index]:
            if line == "":
                raise BadCase("blank line in frontmatter")
            if line[0] == " " or line[0] == "\t":
                raise BadCase("indented frontmatter line")
            colon = line.find(":")
            if colon < 0:
                raise BadCase("frontmatter line without a colon")
            key = line[:colon]
            if key not in FIELD_SET:
                raise BadCase("unknown key")
            if key in fields:
                raise BadCase("duplicate key")
            rest = line[colon + 1:]
            if rest == "":
                written = ""
            elif rest[0] == " ":
                written = rest[1:]
            else:
                raise BadCase("no space after the colon")
            if key in ("sources", "tags"):
                fields[key] = parse_list(written)
            else:
                fields[key] = parse_scalar(written)
        for name in REQUIRED:
            if name not in fields:
                raise BadCase("required field missing")
        page_type = fields["type"]
        if page_type not in PAGE_TYPES:
            raise BadCase("type outside its set")
        if folder_name is not None and folder_name in TYPE_FOLDER.values():
            if TYPE_FOLDER[page_type] != folder_name:
                raise BadCase("type does not match its folder")
        check_sources(page_type, fields["sources"])
        if not is_real_date(fields["updated"]):
            raise BadCase("updated is not a real calendar date")
        if "tags" in fields:
            for tag in fields["tags"]:
                if TAG_FORM.match(tag) is None:
                    raise BadCase("tag outside its form")
    except BadCase:
        return False
    return True


def classify_path(path):
    try:
        with open(path, "rb") as handle:
            data = handle.read()
    except OSError:
        return False
    parts = path.replace("\\", "/").split("/")
    folder = parts[-2] if len(parts) >= 2 else None
    return classify_bytes(data, folder)


def main(argv):
    if len(argv) <= 1:
        data = sys.stdin.buffer.read()
        print("valid" if classify_bytes(data) else "invalid")
        return 0
    for path in argv[1:]:
        print("valid" if classify_path(path) else "invalid")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
