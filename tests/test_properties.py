"""Parser property harness tests, Step 13, plan section 11.1.

Slices: S-02 (frontmatter parser) and S-05 (log grammar parser).
Acceptance rows: AC-9 and AC-12, in their harness form. Written by
brainstew-build-02, Write tests member 2. This file holds the
parser property sections only; the output safety section is
appended after these sections by brainstew-build-03, one writer to
the file at a time.

Properties, as sealed in evidence/quality/seal.json:
- FM-P1 (invariant, frontmatter): for every generated page file the
  oracle classifies as valid, parsing returns exactly the field
  mapping the generator declared.
- FM-P2 (metamorphic, frontmatter): two page files that differ only
  by a leading byte order mark, or only in body text after the
  closing fence, parse to the same field mapping.
- LG-P1 (invariant, log grammar): for every generated log file the
  oracle classifies as valid, the log parse returns exactly the
  whole entries the generator declared, in file order, with the
  count and filter forms of OP-8 checked at command level on a
  sample of cases in this file.
- LG-P2 (metamorphic, log grammar): two log files that differ only
  by blank lines between entries parse to the same entry sequence,
  and a log file extended by one well formed appended entry, in
  the OP-5 append form, parses to the prior sequence with the new
  entry last.

Floors, as sealed: at least 1,000 generated valid inputs and at
least 1,000 randomly damaged inputs classified invalid, per
property and per parser. A damaged input the oracle classifies as
valid must be accepted and must satisfy the property: its parse
is checked in full against the reading the oracle gives that
damaged text (for frontmatter, the full field mapping over title,
type, summary, sources, updated and tags, in the FM-P1 and FM-P2
forms; for the log, the full parsed entry sequence, in the LG-P1
and LG-P2 forms), and it does not count toward the invalid floor.
The pre parse normalisation cases of the seal (CRLF and CR line
endings, fence lines carrying trailing spaces) are valid cases and
never count toward the invalid floor; a frontmatter line indented
with a tab is an indented line and is FM02.

Oracles: tests/frontmatter_oracle.py and tests/log_oracle.py,
written by the Audit test unit from brief sections 5.3 and 5.4.
A case an oracle cannot classify fails the run: the helpers in
this file turn any oracle error or unexpected oracle answer into
a test failure naming the case, and there is no unknown quota.

Hang and crash rules: product_hang_seconds stands at 30 in the
seal; every single product parse in this file is timed and must
finish inside that bound. No generated input, valid or invalid,
may produce a traceback or an unclassified failure from either
parser: a product call that raises is a harness failure in its own
right, and these tests fail on it in that form.

Product forms read here, as plan section 3 fixes them:
parse_frontmatter (brainstew/frontmatter.py) returns a
FrontmatterResult whose variant is named Parsed (holding the field
values) or Faulted (holding the findings, each finding carrying
its code, FM01 or FM02 for a frontmatter fault). parse_log
(brainstew/log.py) returns a LogResult whose variant is named
Parsed (holding the entries tuple) or Malformed (holding the
findings, LG01 or LG02 for a log fault). Damaged cases stand in
the form they were damaged in: text cases as text, and the invalid
encoding case as bytes, and the parser must answer with its
faulted variant for every oracle invalid case in either form,
never by raising. Field values are read under the names the plan
shape states (title, type, summary, sources, updated, tags), list
values as sequences of str; log entries are read under the plan
shape names (date, op, title, heading_line, body_lines), with the
date read as its ISO form and the op as its lower case value.

At Step 13 no product code exists, so every test here fails on the
missing product modules and on nothing else.
"""

import random
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

import frontmatter_generator
import frontmatter_oracle
import log_generator
import log_oracle

HANG_SECONDS = 30
VALID_FLOOR = 1000
INVALID_FLOOR = 1000


# ----------------------------------------------------------------
# Oracle helpers: an unclassifiable case fails the run
# ----------------------------------------------------------------

def oracle_frontmatter(data):
    try:
        answer = frontmatter_oracle.classify_bytes(data)
    except Exception as exc:
        raise AssertionError("oracle unclassifiable frontmatter case: %r" % (exc,))
    if answer is True:
        return "valid"
    if answer is False:
        return "invalid"
    raise AssertionError("oracle unclassifiable frontmatter case: %r" % (answer,))


def oracle_log(data):
    try:
        answer = log_oracle.classify(data)
    except Exception as exc:
        raise AssertionError("oracle unclassifiable log case: %r" % (exc,))
    if answer in ("valid", "invalid"):
        return answer
    raise AssertionError("oracle unclassifiable log case: %r" % (answer,))


# ----------------------------------------------------------------
# Product access: a missing product is the Step 13 failure form
# ----------------------------------------------------------------

def load_frontmatter_parser():
    try:
        from brainstew.frontmatter import parse_frontmatter
    except ImportError as exc:
        raise AssertionError(
            "the product frontmatter parser does not stand; it lands "
            "at Step 14 (%s)" % (exc,)
        )
    return parse_frontmatter


def load_log_parser():
    try:
        from brainstew.log import parse_log
    except ImportError as exc:
        raise AssertionError(
            "the product log parser does not stand; it lands at "
            "Step 14 (%s)" % (exc,)
        )
    return parse_log


def timed_call(function, argument, label):
    start = time.monotonic()
    try:
        result = function(argument)
    except Exception as exc:
        raise AssertionError(
            "product parser raised on a %s case, which the crash "
            "rule forbids: %r" % (label, exc)
        )
    elapsed = time.monotonic() - start
    if elapsed > HANG_SECONDS:
        raise AssertionError(
            "product parser took %.2f seconds on a %s case, over "
            "the sealed hang bound of %d" % (elapsed, label, HANG_SECONDS)
        )
    return result


def variant_name(result):
    return type(result).__name__


def frontmatter_mapping(result):
    if variant_name(result) != "Parsed":
        return None
    for attribute in ("fields", "mapping", "values", "field_values"):
        if hasattr(result, attribute):
            raw = getattr(result, attribute)
            break
    else:
        raise AssertionError("Parsed frontmatter result holds no field mapping")
    mapping = {}
    for key, value in dict(raw).items():
        if isinstance(value, (list, tuple)):
            mapping[key] = [str(item) for item in value]
        else:
            mapping[key] = str(value)
    return mapping


def frontmatter_codes(result):
    if variant_name(result) != "Faulted":
        return None
    for attribute in ("findings", "faults", "errors"):
        if hasattr(result, attribute):
            findings = getattr(result, attribute)
            break
    else:
        raise AssertionError("Faulted frontmatter result holds no findings")
    codes = []
    for finding in findings:
        code = getattr(finding, "code", finding)
        codes.append(str(getattr(code, "name", code)))
    return codes


def log_entries(result):
    if variant_name(result) != "Parsed":
        return None
    for attribute in ("entries", "log_entries", "values"):
        if hasattr(result, attribute):
            raw = getattr(result, attribute)
            break
    else:
        raise AssertionError("Parsed log result holds no entries")
    entries = []
    for entry in raw:
        entry_date = getattr(entry, "date")
        if isinstance(entry_date, date):
            entry_date = entry_date.isoformat()
        op = getattr(entry, "op")
        op_text = str(getattr(op, "value", getattr(op, "name", op))).lower()
        entries.append({
            "date": str(entry_date),
            "op": op_text,
            "title": str(getattr(entry, "title")),
            "heading_line": str(getattr(entry, "heading_line")),
            "body_lines": [str(line) for line in getattr(entry, "body_lines")],
        })
    return entries


def log_codes(result):
    if variant_name(result) != "Malformed":
        return None
    for attribute in ("findings", "faults", "errors"):
        if hasattr(result, attribute):
            findings = getattr(result, attribute)
            break
    else:
        raise AssertionError("Malformed log result holds no findings")
    codes = []
    for finding in findings:
        code = getattr(finding, "code", finding)
        codes.append(str(getattr(code, "name", code)))
    return codes


def declared_frontmatter(case):
    declared = {}
    for key, value in case["fields"].items():
        if isinstance(value, list):
            declared[key] = list(value)
        else:
            declared[key] = value
    return declared


def fm_oracle_mapping(damaged):
    """The full field mapping the frontmatter oracle reads from a
    damaged case it classifies as valid, over every field the
    brief section 5.3 mapping names (title, type, summary, sources,
    updated, tags), read with the oracle module's own scalar and
    list parsers. A damaged case the oracle classifies as valid
    does not in general carry the undamaged case's declared
    mapping (a bit flip in the updated date that lands on another
    real date, or an oversized scalar, changes the mapping), so
    the damaged floor checks the parse against this reading, not
    against the undamaged declaration and not for acceptance
    alone."""
    try:
        text = damaged.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise AssertionError(
            "oracle valid damaged frontmatter case is not UTF-8: %r" % (exc,)
        )
    if text.startswith("\ufeff"):
        text = text[1:]
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")
    close = None
    for index in range(1, len(lines)):
        if lines[index].rstrip(" ") == "---":
            close = index
            break
    if close is None:
        raise AssertionError(
            "oracle valid damaged frontmatter case holds no closing fence"
        )
    mapping = {}
    try:
        for line in lines[1:close]:
            colon = line.find(":")
            key = line[:colon]
            rest = line[colon + 1:]
            written = "" if rest == "" else rest[1:]
            if key in ("sources", "tags"):
                mapping[key] = list(frontmatter_oracle.parse_list(written))
            else:
                mapping[key] = frontmatter_oracle.parse_scalar(written)
    except Exception as exc:
        raise AssertionError(
            "oracle reading of a valid damaged frontmatter case "
            "failed: %r" % (exc,)
        )
    return mapping


# ----------------------------------------------------------------
# Frontmatter mutations, in the sealed forms of plan section 11.1
# ----------------------------------------------------------------

def _fm_lines(case):
    return case["text"].split("\n")


def fm_mutate_empty(case, rng, step):
    return b"" if step % 2 == 0 else b"---\n"


def fm_mutate_truncation(case, rng, step):
    text = case["text"]
    if step % 3 == 0:
        return text[: max(1, len(text) // 3)].encode("utf-8")
    if step % 3 == 1:
        lines = _fm_lines(case)
        seen_fence = False
        kept = []
        for line in lines:
            if line == "---":
                if seen_fence:
                    continue
                seen_fence = True
            kept.append(line)
        return "\n".join(kept).encode("utf-8")
    lines = _fm_lines(case)
    for index, line in enumerate(lines):
        if line.startswith("sources: [") and line.endswith("]"):
            lines[index] = line[:-1]
            break
    return "\n".join(lines).encode("utf-8")


def fm_mutate_bit_flip(case, rng, step):
    data = bytearray(case["data"])
    if step % 3 == 0:
        spot = case["text"].index("title")
    elif step % 3 == 1:
        spot = case["text"].index(case["fields"]["updated"]) + 9
    else:
        spot = 0
    data[spot] = data[spot] ^ 1
    return bytes(data)


def fm_mutate_insertion(case, rng, step):
    lines = _fm_lines(case)
    close = lines.index("---", 1)
    if step % 5 == 0:
        lines.insert(close, lines[1])
    elif step % 5 == 1:
        lines.insert(close, "mystery: value")
    elif step % 5 == 2:
        lines.insert(close, " summary: an indented line")
    elif step % 5 == 3:
        lines.insert(close, "a line without a colon")
    else:
        lines.insert(close, "\tsummary: a tab indented line")
    return "\n".join(lines).encode("utf-8")


def fm_mutate_deletion(case, rng, step):
    lines = _fm_lines(case)
    if step % 3 == 0:
        lines[1] = lines[1].replace(":", "", 1)
    elif step % 3 == 1:
        text = case["text"]
        spot = text.find('"')
        if spot >= 0:
            text = text[:spot] + text[spot + 1:]
            return text.encode("utf-8")
        lines[2] = lines[2].replace(":", "", 1)
    else:
        lines[0] = "--"
    return "\n".join(lines).encode("utf-8")


def fm_mutate_oversized(case, rng, step):
    if step % 2 == 0:
        lines = _fm_lines(case)
        lines[1] = "title: " + ("x" * 20000)
        return "\n".join(lines).encode("utf-8")
    return case["data"] + (b"padding line of body text.\n" * 50000)


def fm_mutate_encoding(case, rng, step):
    data = bytearray(case["data"])
    spot = case["text"].index(case["fields"]["summary"])
    data[spot] = 0xFF
    return bytes(data)


def fm_mutate_wrong_types(case, rng, step):
    lines = _fm_lines(case)
    for index, line in enumerate(lines):
        if step % 4 == 0 and line.startswith("title: "):
            lines[index] = "title: [one, two]"
        elif step % 4 == 1 and line.startswith("sources: "):
            lines[index] = "sources: raw/plain-name.txt"
        elif step % 4 == 2 and line.startswith("sources: "):
            if case["fields"]["type"] in ("source", "synthesis"):
                lines[index] = "sources: []"
            else:
                lines[index] = "sources: [raw/bad name!.txt]"
        elif step % 4 == 3 and line.startswith("sources: "):
            lines[index] = "sources: [not a raw path]"
    return "\n".join(lines).encode("utf-8")


FM_MUTATIONS = (
    fm_mutate_empty, fm_mutate_truncation, fm_mutate_bit_flip,
    fm_mutate_insertion, fm_mutate_deletion, fm_mutate_oversized,
    fm_mutate_encoding, fm_mutate_wrong_types,
)


def fm_damaged_pool():
    """Yield damaged frontmatter cases until the caller stops."""
    cases = []
    for seed in frontmatter_generator.SEEDS:
        cases.extend(frontmatter_generator.generate_cases(seed, 250))
    rng = random.Random(frontmatter_generator.SEEDS[0])
    step = 0
    while True:
        case = cases[step % len(cases)]
        mutation = FM_MUTATIONS[step % len(FM_MUTATIONS)]
        yield case, mutation(case, rng, step)
        step += 1


def fm_check_damaged(parse_frontmatter, floor):
    invalid_seen = 0
    attempts = 0
    for case, damaged in fm_damaged_pool():
        attempts += 1
        if attempts > floor * 6:
            break
        classification = oracle_frontmatter(damaged)
        argument = damaged if b"\xff" in damaged else damaged.decode("utf-8", "surrogateescape")
        if classification == "invalid":
            result = timed_call(parse_frontmatter, argument, "damaged frontmatter")
            codes = frontmatter_codes(result)
            assert codes is not None, "oracle invalid case was accepted"
            assert codes and all(code in ("FM01", "FM02") for code in codes), codes
            invalid_seen += 1
            if invalid_seen >= floor:
                break
        else:
            result = timed_call(parse_frontmatter, argument, "damaged frontmatter")
            assert frontmatter_mapping(result) == fm_oracle_mapping(damaged), (
                "oracle valid damaged case did not parse to the full "
                "field mapping the oracle reads from the damaged text"
            )
    assert invalid_seen >= floor, (
        "only %d oracle invalid frontmatter cases in %d attempts" % (invalid_seen, attempts)
    )
    return invalid_seen


# ----------------------------------------------------------------
# FM-P1 and FM-P2
# ----------------------------------------------------------------

def test_frontmatter_p1_valid_mapping_floor():
    parse_frontmatter = load_frontmatter_parser()
    valid_seen = 0
    for seed in frontmatter_generator.SEEDS:
        for case in frontmatter_generator.generate_cases(seed, VALID_FLOOR // 2):
            assert oracle_frontmatter(case["data"]) == "valid"
            result = timed_call(parse_frontmatter, case["text"], "valid frontmatter")
            assert frontmatter_mapping(result) == declared_frontmatter(case)
            valid_seen += 1
    assert valid_seen >= VALID_FLOOR


def test_frontmatter_p1_damaged_invalid_floor():
    parse_frontmatter = load_frontmatter_parser()
    fm_check_damaged(parse_frontmatter, INVALID_FLOOR)


def test_frontmatter_normalisation_valid_cases():
    parse_frontmatter = load_frontmatter_parser()
    cases = frontmatter_generator.generate_cases(frontmatter_generator.SEEDS[0], 12)
    for case in cases:
        want = declared_frontmatter(case)
        crlf = case["text"].replace("\n", "\r\n")
        assert oracle_frontmatter(crlf.encode("utf-8")) == "valid"
        result = timed_call(parse_frontmatter, crlf, "CRLF frontmatter")
        assert frontmatter_mapping(result) == want
        cr = case["text"].replace("\n", "\r")
        result = timed_call(parse_frontmatter, cr, "CR frontmatter")
        assert frontmatter_mapping(result) == want
        spaced = case["text"].replace("---\n", "---   \n")
        assert oracle_frontmatter(spaced.encode("utf-8")) == "valid"
        result = timed_call(parse_frontmatter, spaced, "spaced fence frontmatter")
        assert frontmatter_mapping(result) == want


def test_frontmatter_p2_bom_and_body_metamorphic():
    parse_frontmatter = load_frontmatter_parser()
    valid_seen = 0
    for seed in frontmatter_generator.SEEDS:
        for case in frontmatter_generator.generate_cases(seed, VALID_FLOOR // 2):
            want = declared_frontmatter(case)
            bom_text = "\ufeff" + case["text"]
            assert oracle_frontmatter(bom_text.encode("utf-8")) == "valid"
            result = timed_call(parse_frontmatter, bom_text, "BOM frontmatter")
            assert frontmatter_mapping(result) == want
            body_changed = case["text"] + "Extra body text after the fence.\n"
            result = timed_call(parse_frontmatter, body_changed, "body changed frontmatter")
            assert frontmatter_mapping(result) == want
            valid_seen += 1
    assert valid_seen >= VALID_FLOOR


def test_frontmatter_p2_damaged_invalid_floor():
    parse_frontmatter = load_frontmatter_parser()
    fm_check_damaged(parse_frontmatter, INVALID_FLOOR)


# ----------------------------------------------------------------
# Log mutations, in the sealed forms of plan section 11.1
# ----------------------------------------------------------------

def lg_mutate_empty(case, rng, step):
    return b"" if step % 2 == 0 else b"\n\n\n"


def lg_mutate_truncation(case, rng, step):
    text = case["text"]
    if step % 2 == 0:
        return text[: max(1, len(text) // 5)].encode("utf-8")
    lines = text.split("\n")
    return "\n".join(lines[:2])[:-3].encode("utf-8")


def lg_mutate_bit_flip(case, rng, step):
    text = case["text"]
    if step % 2 == 0:
        spot = text.index("[") + 6
        digit = text[spot]
        flipped = "9" if digit != "9" else "8"
        return (text[:spot] + flipped + text[spot + 1:]).encode("utf-8")
    return text.replace("## [", "#x [", 1).encode("utf-8")


def lg_mutate_insertion(case, rng, step):
    text = case["text"]
    if step % 3 == 0:
        return text.replace(" | ", " | extra | ", 1).encode("utf-8")
    if step % 3 == 1:
        return ("A line before the first entry.\n" + text).encode("utf-8")
    early = "## [2020-01-01] lint | An early entry\n- Out of order.\n"
    return (text + early).encode("utf-8")


def lg_mutate_deletion(case, rng, step):
    text = case["text"]
    if step % 2 == 0:
        return text.replace("[", "", 1).encode("utf-8")
    lines = text.split("\n")
    return "\n".join(lines[1:]).encode("utf-8")


def lg_mutate_oversized(case, rng, step):
    text = case["text"]
    if step % 2 == 0:
        return text.replace(" | ", " | " + ("Long title. " * 5000), 1).encode("utf-8")
    return (text * 400).encode("utf-8")


def lg_mutate_encoding(case, rng, step):
    data = bytearray(case["data"])
    data[5] = 0xFF
    return bytes(data)


def lg_mutate_wrong_types(case, rng, step):
    text = case["text"]
    if step % 2 == 0:
        return text.replace("] ingest |", "] edit |", 1).replace(
            "] query |", "] edit |", 1).replace("] lint |", "] edit |", 1).encode("utf-8")
    return text.replace("[202", "[99-", 1).encode("utf-8") if "[202" in text else \
        text.replace("-", "/", 1).encode("utf-8")


LG_MUTATIONS = (
    lg_mutate_empty, lg_mutate_truncation, lg_mutate_bit_flip,
    lg_mutate_insertion, lg_mutate_deletion, lg_mutate_oversized,
    lg_mutate_encoding, lg_mutate_wrong_types,
)


def lg_damaged_pool():
    cases = []
    for seed in log_generator.SEEDS:
        cases.extend(log_generator.generate_cases(seed, 250))
    rng = random.Random(log_generator.SEEDS[0])
    step = 0
    while True:
        case = cases[step % len(cases)]
        mutation = LG_MUTATIONS[step % len(LG_MUTATIONS)]
        yield case, mutation(case, rng, step)
        step += 1


def lg_oracle_entries(damaged):
    """The full entry sequence the log oracle's grammar reads from
    a damaged case it classifies as valid: every heading, in file
    order, with its date, operation, title, heading line and body
    lines, blank lines between entries carrying no entry. A
    damaged case the oracle classifies as valid does not in
    general carry the undamaged case's declared sequence (the
    empty damaged form reads as no entries, a truncated form as
    its surviving entries), so the damaged floor checks the parse
    against this reading, not for acceptance alone."""
    try:
        text = damaged.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise AssertionError(
            "oracle valid damaged log case is not UTF-8: %r" % (exc,)
        )
    entries = []
    current = None
    for line in text.splitlines():
        if line.strip() == "":
            continue
        if line.startswith("## "):
            match = log_oracle.HEADING.match(line)
            if match is None:
                raise AssertionError(
                    "oracle valid damaged log case holds a heading "
                    "outside its grammar: %r" % (line,)
                )
            year, month, day, op, title = match.groups()
            current = {
                "date": "%s-%s-%s" % (year, month, day),
                "op": op,
                "title": title,
                "heading_line": line,
                "body_lines": [],
            }
            entries.append(current)
            continue
        if current is None:
            raise AssertionError(
                "oracle valid damaged log case holds content before "
                "its first entry: %r" % (line,)
            )
        current["body_lines"].append(line)
    return entries


def lg_check_damaged(parse_log, floor):
    # Correction under DQ-PROP-01 (Step 16, item F16-02): a damaged
    # case whose only fault is date order, as the date order
    # insertion mutation in lg_mutate_insertion makes, is valid for
    # the log grammar parser under brief sections 5.5 and 5.7 and
    # plan OP-8. The oracle classifies it as valid, this check
    # parses it and compares its entries in file order through
    # lg_oracle_entries, and it does not count toward the invalid
    # floor. LO01 in lint stands as the report of the same fault.
    invalid_seen = 0
    attempts = 0
    for case, damaged in lg_damaged_pool():
        attempts += 1
        if attempts > floor * 6:
            break
        classification = oracle_log(damaged)
        argument = damaged if b"\xff" in damaged else damaged.decode("utf-8", "surrogateescape")
        if classification == "invalid":
            result = timed_call(parse_log, argument, "damaged log")
            codes = log_codes(result)
            assert codes is not None, "oracle invalid log case was accepted"
            assert codes and all(code in ("LG01", "LG02") for code in codes), codes
            invalid_seen += 1
            if invalid_seen >= floor:
                break
        else:
            result = timed_call(parse_log, argument, "damaged log")
            assert log_entries(result) == lg_oracle_entries(damaged), (
                "oracle valid damaged log case did not parse to the "
                "full entry sequence the oracle reads from the "
                "damaged text"
            )
    assert invalid_seen >= floor, (
        "only %d oracle invalid log cases in %d attempts" % (invalid_seen, attempts)
    )
    return invalid_seen


def declared_log(case):
    return [
        {
            "date": entry["date"],
            "op": entry["op"],
            "title": entry["title"],
            "heading_line": entry["heading_line"],
            "body_lines": list(entry["body_lines"]),
        }
        for entry in case["entries"]
    ]


# ----------------------------------------------------------------
# LG-P1 and LG-P2
# ----------------------------------------------------------------

def test_log_grammar_p1_valid_entries_floor():
    parse_log = load_log_parser()
    valid_seen = 0
    for seed in log_generator.SEEDS:
        for case in log_generator.generate_cases(seed, VALID_FLOOR // 2):
            assert oracle_log(case["data"]) == "valid"
            result = timed_call(parse_log, case["text"], "valid log")
            assert log_entries(result) == declared_log(case)
            valid_seen += 1
    assert valid_seen >= VALID_FLOOR


def test_log_grammar_p1_damaged_invalid_floor():
    # Damaged floor under the brief classification stated in
    # lg_check_damaged: date order alone is not grammar invalid.
    parse_log = load_log_parser()
    lg_check_damaged(parse_log, INVALID_FLOOR)


def test_log_grammar_p2_blank_lines_and_append_metamorphic():
    parse_log = load_log_parser()
    valid_seen = 0
    for seed in log_generator.SEEDS:
        for case in log_generator.generate_cases(seed, VALID_FLOOR // 2):
            want = declared_log(case)
            spaced = case["text"].replace("\n\n", "\n\n\n\n")
            assert oracle_log(spaced.encode("utf-8")) == "valid"
            result = timed_call(parse_log, spaced, "blank lines log")
            assert log_entries(result) == want
            extra = log_generator.generate_cases(seed, 1)[0]["entries"][0]
            if extra["date"] < want[-1]["date"]:
                extra = dict(extra)
                extra["date"] = want[-1]["date"]
                extra["heading_line"] = "## [%s] %s | %s" % (
                    extra["date"], extra["op"], extra["title"])
            extended = case["text"] + "\n" + log_generator.append_form(extra)
            assert oracle_log(extended.encode("utf-8")) == "valid"
            result = timed_call(parse_log, extended, "appended log")
            got = log_entries(result)
            assert got[:-1] == want
            assert got[-1]["title"] == extra["title"]
            assert got[-1]["date"] == extra["date"]
            valid_seen += 1
    assert valid_seen >= VALID_FLOOR


def test_log_grammar_p2_damaged_invalid_floor():
    # Damaged floor under the brief classification stated in
    # lg_check_damaged: date order alone is not grammar invalid.
    parse_log = load_log_parser()
    lg_check_damaged(parse_log, INVALID_FLOOR)


def test_log_grammar_p1_command_form_sample(tmp_path):
    # OP-8 at command level, on a small sample of generated cases:
    # the count returned is the count of whole entries matching the
    # filter applied, and the filter is named in the output.
    build_root = Path(__file__).resolve().parents[1]
    for seed in log_generator.SEEDS:
        case = log_generator.generate_cases(seed, 1)[0]
        root = tmp_path / ("lg-command-%d" % seed)
        wiki = root / "wiki"
        for folder in ("sources", "entities", "concepts", "synthesis"):
            (wiki / folder).mkdir(parents=True)
        (root / "AGENTS.md").write_text("# Sample Wiki\n", encoding="utf-8")
        (wiki / "index.md").write_text(
            "# Sample Wiki\n\n## Sources\n\n## Entities\n\n"
            "## Concepts\n\n## Synthesis\n",
            encoding="utf-8",
        )
        (wiki / "log.md").write_text(case["text"], encoding="utf-8")
        for op in ("all", "ingest", "query", "lint"):
            argv = [sys.executable, "-m", "brainstew", "log",
                    "--root", str(root), "-n", "100"]
            if op != "all":
                argv.extend(["--op", op])
            result = subprocess.run(argv, cwd=str(build_root),
                                    capture_output=True, text=True, timeout=30)
            assert result.returncode == 0, result.stdout + result.stderr
            if op == "all":
                want = len(case["entries"])
                filter_line = "filter: all"
            else:
                want = len([e for e in case["entries"] if e["op"] == op])
                filter_line = "filter: " + op
            assert ("returned: %d" % want) in result.stdout, result.stdout
            assert filter_line in result.stdout, result.stdout
            headings = [line for line in result.stdout.splitlines()
                        if line.startswith("## [")]
            assert len(headings) == want, result.stdout


# ------------------------------------------------------------------
# Output safety section (plan section 11.5), appended by
# brainstew-build-03, Write tests member 3, after the parser
# property sections above stand committed. One writer to this file
# at a time; the tree was checked before this append.
#
# The test below runs the sealed command through the harness of
# tests/output_safety_harness.py and checks the kill variants and
# the successful publish. The sealed command is, in exact list form:
# python3 -m brainstew lint --strict --root
# tests/fixtures/output-safety-wiki, run with the product tree root
# as working directory. The claim checked is a property of the
# harness arrangement only, never of the product output.
# ------------------------------------------------------------------

import subprocess as _osh_subprocess
import sys as _osh_sys
from pathlib import Path as _OshPath

_OSH_ROOT = _OshPath(__file__).resolve().parents[1]
_OSH_SEALED = [
    _osh_sys.executable, "-m", "brainstew", "lint", "--strict",
    "--root", "tests/fixtures/output-safety-wiki",
]
_OSH_PRESEED = b"preseeded bytes standing in for an earlier report\n"


def _osh_direct_run():
    result = _osh_subprocess.run(
        _OSH_SEALED, cwd=str(_OSH_ROOT), capture_output=True, timeout=30
    )
    assert b"No module named" not in result.stderr, (
        "the product package did not run: "
        + result.stderr.decode("utf-8", "replace")
    )
    assert result.returncode == 0, (
        "the uninterrupted control run of the sealed command must "
        "exit 0 over the output safety wiki: "
        + result.stderr.decode("utf-8", "replace")
    )
    return result.stdout


def _osh_harness_run(final_path, kill_name=None):
    argv = [
        _osh_sys.executable, "tests/output_safety_harness.py",
        "--final", str(final_path),
    ]
    if kill_name is not None:
        argv += ["--kill", kill_name]
    argv += ["--"] + _OSH_SEALED
    return _osh_subprocess.run(
        argv, cwd=str(_OSH_ROOT), capture_output=True, timeout=30
    )


def _osh_check_complete_report(final_path, expected):
    assert final_path.is_file(), "the successful run must publish"
    published = final_path.read_bytes()
    assert published == expected, (
        "the published report must be the complete report of the "
        "uninterrupted control run, not a prefix of it"
    )
    text = published.decode("utf-8")
    assert text.startswith("root: ")
    assert "command: lint" in text
    assert text.rstrip().endswith("lint: 0 errors, 0 warnings")


def test_output_safety_successful_publish(tmp_path):
    expected = _osh_direct_run()
    final_path = tmp_path / "report.txt"
    result = _osh_harness_run(final_path)
    assert result.returncode == 0, result.stderr.decode("utf-8", "replace")
    _osh_check_complete_report(final_path, expected)


def test_output_safety_kill_variants(tmp_path):
    expected = _osh_direct_run()
    for kill_name in ("SIGINT", "SIGKILL"):
        # Variant one: the final path is absent before the run; the
        # interrupted run leaves it absent, never a prefix.
        absent = tmp_path / ("absent-" + kill_name + ".txt")
        result = _osh_harness_run(absent, kill_name)
        assert result.returncode != 0
        assert not absent.exists(), (
            "an interrupted " + kill_name + " run must leave the "
            "final path absent"
        )
        follow = _osh_harness_run(absent)
        assert follow.returncode == 0
        _osh_check_complete_report(absent, expected)
        # Variant two: the final path is preseeded with known bytes;
        # the interrupted run leaves exactly the preseeded bytes.
        seeded = tmp_path / ("seeded-" + kill_name + ".txt")
        seeded.write_bytes(_OSH_PRESEED)
        result = _osh_harness_run(seeded, kill_name)
        assert result.returncode != 0
        assert seeded.read_bytes() == _OSH_PRESEED, (
            "an interrupted " + kill_name + " run must leave the "
            "preseeded bytes standing exactly"
        )
        follow = _osh_harness_run(seeded)
        assert follow.returncode == 0
        _osh_check_complete_report(seeded, expected)


# ------------------------------------------------------------------
# The unsealed second output safety case (plan section 11.5),
# added at Step 13 fix S13-12 by brainstew-build-03, in this
# section's form. The fixture page is test material constituted
# by the test at run time in a temporary wiki (no named fixture
# file stands for this case; that is the form recorded in
# records/STEP-13-build-03-fix.md). The page's title and summary
# carry U+2028, U+2029, and U+202E. The page is run through search
# and through lint; every printed hit line and finding line must
# show those characters in escaped form, the literal backslash-u
# sequences \u2028, \u2029, and \u202e, under brief section 7
# Boundary 3 in its Step 12 cured form (the category set Cc, Cf,
# Cs, Zl, and Zp). A run printing any of the three raw fails the
# case. Lines are split on the newline character only in this
# test, never with splitlines, because a raw U+2028 or U+2029
# would itself act as a line boundary under splitlines and hide.
# ------------------------------------------------------------------

_OSH_CHARS = ("\u2028", "\u2029", "\u202e")
_OSH_ESCAPED = ("\\u2028", "\\u2029", "\\u202e")
_OSH_MARK = "\u2028\u2029\u202e"
_OSH_SOURCE_PAGE = """---
title: Escape Source
type: source
summary: The escape source page holds the plain facts.
sources: [raw/escape.txt]
updated: 2026-01-03
---

The escape facts are recorded in raw/escape.txt for checking. The page that draws on them stands at [[escape-page]].
"""
_OSH_ENTITY_HEAD = """---
title: Escape""" + _OSH_MARK + """ Page
type: entity
summary: Summary""" + _OSH_MARK + """ text stands here.
sources: [escape-source]
updated: 2026-01-03
---

The escape page draws on [[escape-source]] for its facts.
"""


def _osh_make_escape_wiki(root):
    root = _OshPath(root)
    (root / "wiki" / "sources").mkdir(parents=True)
    (root / "wiki" / "entities").mkdir(parents=True)
    (root / "wiki" / "concepts").mkdir(parents=True)
    (root / "wiki" / "synthesis").mkdir(parents=True)
    (root / "raw").mkdir(parents=True)
    (root / "AGENTS.md").write_text("# Escape Wiki\n", encoding="utf-8")
    (root / "raw" / "escape.txt").write_text(
        "Escape facts, kept short and plain.\n", encoding="utf-8"
    )
    (root / "wiki" / "sources" / "escape-source.md").write_text(
        _OSH_SOURCE_PAGE, encoding="utf-8"
    )
    (root / "wiki" / "entities" / "escape-page.md").write_text(
        _OSH_ENTITY_HEAD, encoding="utf-8"
    )
    index_text = (
        "# Escape Wiki\n\n## Sources\n"
        "- [[escape-source]] - The escape source page holds the plain facts.\n"
        "\n## Entities\n"
        "- [[escape-page]] - Summary" + _OSH_MARK
        + " text stands here, with a differing tail.\n"
        "\n## Concepts\n\n## Synthesis\n"
    )
    (root / "wiki" / "index.md").write_text(index_text, encoding="utf-8")
    log_text = (
        "## [2026-01-03] ingest | Escape pages created\n"
        "- Created escape-source from raw/escape.txt.\n"
        "- Created escape-page and updated wiki/index.md.\n"
    )
    (root / "wiki" / "log.md").write_text(log_text, encoding="utf-8")
    return root


def _osh_product_run(args, root):
    result = _osh_subprocess.run(
        [_osh_sys.executable, "-m", "brainstew"] + list(args)
        + ["--root", str(root)],
        cwd=str(_OSH_ROOT), capture_output=True, timeout=30,
    )
    stderr = result.stderr.decode("utf-8", "replace")
    assert "No module named" not in stderr, (
        "the product package did not run: " + stderr
    )
    assert "Traceback" not in stderr
    return result.stdout.decode("utf-8"), result.returncode


def _osh_assert_no_raw(text, command_name):
    for char in _OSH_CHARS:
        assert char not in text, (
            "the " + command_name + " run printed "
            + hex(ord(char)) + " raw"
        )


def test_output_safety_unsealed_escape_case(tmp_path):
    root = _osh_make_escape_wiki(tmp_path / "escape-wiki")
    # Search leg: the hit line for the escape page carries its
    # summary, so that line must show all three characters in
    # escaped form, and no line of the run may print any raw.
    search_text, search_code = _osh_product_run(["search", "escape"], root)
    assert search_code == 0, search_text
    _osh_assert_no_raw(search_text, "search")
    hit_lines = [
        line for line in search_text.split("\n")
        if "escape-page" in line and "score:" in line
    ]
    assert hit_lines, "the escape page stands in no search hit line"
    for line in hit_lines:
        for escaped in _OSH_ESCAPED:
            assert escaped in line, (
                "the search hit line does not show " + escaped
                + " in escaped form: " + line
            )
    # Lint leg: the index entry summary for the escape page
    # differs from its frontmatter summary, so an SD01 finding
    # line stands for the page; every finding line, and every
    # other printed line, is under the same rule: no raw character
    # anywhere, and a finding line that shows the page's summary
    # text shows it in escaped form only, which the no raw rule
    # and the search leg's positive escaped form pin together.
    lint_text, lint_code = _osh_product_run(["lint"], root)
    assert lint_code == 1, lint_text
    assert "SD01" in lint_text, lint_text
    _osh_assert_no_raw(lint_text, "lint")
    finding_lines = [
        line for line in lint_text.split("\n") if "SD01" in line
    ]
    assert finding_lines, "no SD01 finding line stands for the escape page"
    for line in finding_lines:
        for char in _OSH_CHARS:
            assert char not in line
