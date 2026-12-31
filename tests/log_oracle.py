"""Log grammar oracle, written from brief section 5.4 alone.

Correction under DQ-PROP-01 (Step 16, item F16-02): date order is
not a log grammar fault. Brief section 5.5 lists the log command
failure cases without date order, brief section 5.7 assigns date
order to LO01 in lint, and plan OP-8 states parse_log returns
entries in file order and builds no finding for a date order
fault. A log whose only fault is date order therefore classifies
as valid here, its entries are read in file order, and LO01 in
lint stands as the report of the same fault.

States the log grammar directly, in an independent structure from any
product parser. Command form: python3 tests/log_oracle.py [CASE ...]
Each supplied case is a file path; the oracle prints one line per case
naming the case and the word valid or invalid. With no case, or with
the single case -, it reads standard input as one case and prints
only valid or invalid.
"""

import datetime
import re
import sys

HEADING = re.compile(
    r"^## \[([0-9]{4})-([0-9]{2})-([0-9]{2})\] ([^ ]+) \| (.*)$"
)
OPERATIONS = ("ingest", "query", "lint")


def _calendar_date(year, month, day):
    try:
        return datetime.date(int(year), int(month), int(day))
    except ValueError:
        return None


def classify(content):
    if isinstance(content, bytes):
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError:
            return "invalid"
    else:
        text = content
    lines = text.splitlines()
    seen_entry = False
    for line in lines:
        if line.strip() == "":
            continue
        if line.startswith("## "):
            match = HEADING.match(line)
            if match is None:
                return "invalid"
            year, month, day, op, title = match.groups()
            if op not in OPERATIONS:
                return "invalid"
            if "|" in title:
                return "invalid"
            if title.strip() == "":
                return "invalid"
            entry_date = _calendar_date(year, month, day)
            if entry_date is None:
                return "invalid"
            seen_entry = True
            continue
        if not seen_entry:
            return "invalid"
        if line.startswith("- "):
            continue
        return "invalid"
    return "valid"


def is_valid(content):
    return classify(content) == "valid"


def main(argv):
    cases = argv[1:]
    if not cases or cases == ["-"]:
        data = sys.stdin.buffer.read() if hasattr(sys.stdin, "buffer") else sys.stdin.read()
        print(classify(data))
        return 0
    for path in cases:
        try:
            with open(path, "rb") as handle:
                data = handle.read()
        except OSError:
            print(path + ": invalid")
            continue
        print(path + ": " + classify(data))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
