"""Log contract tests, Step 13.

Slice: S-05 (log). Acceptance row: AC-12, log contract. Written by
brainstew-build-02, Write tests member 2.

Covered, from brief sections 5.4, 5.5, and 11 (OP-5, OP-8) and plan
section 2.2 row AC-12: the last N entries in file order; the op
filter over the three values only; equal dates returned in file
order, including a same date entry appended in the OP-5 append
form standing last; blank lines between entries accepted; the
empty log case and the empty log with pages listed case, each
returning the header only at exit 0; the pipe in a title rejection;
content outside an entry; the malformed cases at exit 1 (bad
heading, impossible date, content outside an entry), with no
partial view returned; the single append byte case under OP-5
(hashes before and after differ only in one entry added at the
end, no earlier byte changed); the minus n 0 header only case;
the refusal forms for the log command (a symlinked log file and a
missing tying file, each at exit 2 with the root named); and the
read back case, in which an append dropped by a test only
substitute is found missing on read back, so the sitting does not
close. Entry order in the output is file order, whatever order the
index entries stand in.

The log form fixture family stands inside this file as
generate_log_family, over the recorded seed list 1401, 1402, 1403
of tests/fixture-seeds.md (plan section 2.2). No other seed is used
in this file.

These tests run the product through its command line only. At
Step 13 no product code exists, so every test here fails on the
missing product and on nothing else.
"""

import hashlib
import os
import random
import subprocess
import sys
from pathlib import Path

BUILD_ROOT = Path(__file__).resolve().parents[1]
FAMILY_SEEDS = (1401, 1402, 1403)
OPERATIONS = ("ingest", "query", "lint")


# ----------------------------------------------------------------
# Log form fixture family (seeds 1401, 1402, 1403 only)
# ----------------------------------------------------------------

FAMILY_TITLES = (
    "Ferry crossing noted", "Harbour watch kept", "Lantern lit early",
    "Meadow survey done", "Quarry stone counted", "Jetty repaired",
)


def generate_log_family(seed):
    """Return a list of entries for one recorded family seed.

    Each entry is a dict with date, op, title, body_lines. Dates are
    non-decreasing in list order, with equal dates standing in list
    order, as the brief section 5.4 grammar requires.
    """
    if seed not in FAMILY_SEEDS:
        raise ValueError("seed %r is not in the recorded log form list" % (seed,))
    rng = random.Random(seed)
    entries = []
    day = 1
    for index in range(6):
        if index and index % 2 == 0:
            day += rng.randrange(0, 3)
        entries.append({
            "date": "2026-02-%02d" % day,
            "op": OPERATIONS[index % len(OPERATIONS)],
            "title": FAMILY_TITLES[index % len(FAMILY_TITLES)],
            "body_lines": ["- Entry body line %d." % index],
        })
    return entries


def entry_text(entry):
    lines = ["## [%s] %s | %s" % (entry["date"], entry["op"], entry["title"])]
    lines.extend(entry["body_lines"])
    return "\n".join(lines) + "\n"


def log_text_of(entries, blank_lines=False):
    separator = "\n" if blank_lines else ""
    return separator.join(entry_text(entry) for entry in entries)


# ----------------------------------------------------------------
# Fixture building and the command line
# ----------------------------------------------------------------

def make_wiki(root, log_text, name="Log Wiki", index_pages=()):
    wiki = root / "wiki"
    for folder in ("sources", "entities", "concepts", "synthesis"):
        (wiki / folder).mkdir(parents=True, exist_ok=True)
    (root / "AGENTS.md").write_text("# %s\n" % name, encoding="utf-8")
    lines = ["# %s" % name, "", "## Sources", ""]
    for slug in index_pages:
        lines.append("- [[%s]] - A listed page." % slug)
    lines.extend(["", "## Entities", "", "## Concepts", "", "## Synthesis", ""])
    (wiki / "index.md").write_text("\n".join(lines), encoding="utf-8")
    (wiki / "log.md").write_text(log_text, encoding="utf-8")
    return root


def run_log(root, *extra):
    argv = [sys.executable, "-m", "brainstew", "log",
            "--root", str(root)] + list(extra)
    return subprocess.run(argv, cwd=str(BUILD_ROOT), capture_output=True,
                          text=True, timeout=30)


def parse_header(output):
    header = {}
    for line in output.splitlines():
        if ": " not in line:
            break
        key, _, value = line.partition(": ")
        if key in ("root", "command", "returned", "filter"):
            header[key] = value
        else:
            break
    return header


def parse_entries(output):
    entries = []
    current = None
    for line in output.splitlines():
        if line.startswith("## ["):
            current = {"heading": line, "body": []}
            entries.append(current)
        elif current is not None and line.startswith("- "):
            current["body"].append(line)
    return entries


def headings_of(output):
    return [entry["heading"] for entry in parse_entries(output)]


def assert_malformed(result, root):
    # A malformed log fails the whole read at exit 1, returns no
    # entry as a whole entry, names the root it operated on (the
    # root reporting duty of AC-5, on failure paths as on success
    # paths), and prints no traceback.
    assert result.returncode == 1, result.stdout + result.stderr
    assert parse_entries(result.stdout) == []
    assert str(root) in (result.stdout + result.stderr)
    assert "Traceback" not in result.stderr


SAMPLE = [
    {"date": "2026-01-01", "op": "ingest", "title": "First crossing",
     "body_lines": ["- Read the raw file."]},
    {"date": "2026-01-03", "op": "query", "title": "A question answered",
     "body_lines": ["- Answered from the ferry page."]},
    {"date": "2026-01-03", "op": "lint", "title": "Harbour checked",
     "body_lines": ["- Lint ran clean."]},
    {"date": "2026-01-05", "op": "ingest", "title": "Second crossing",
     "body_lines": ["- Read another raw file."]},
]


# ----------------------------------------------------------------
# Tail, filter, and orderings
# ----------------------------------------------------------------

def test_last_n_in_file_order(tmp_path):
    root = make_wiki(tmp_path, log_text_of(SAMPLE))
    result = run_log(root, "-n", "2")
    assert result.returncode == 0, result.stdout + result.stderr
    header = parse_header(result.stdout)
    assert header["returned"] == "2"
    assert header["filter"] == "all"
    assert headings_of(result.stdout) == [
        entry_text(entry).splitlines()[0] for entry in SAMPLE[2:]
    ]


def test_default_tail_is_the_last_ten_in_file_order(tmp_path):
    entries = generate_log_family(1401) + generate_log_family(1402)
    # Dates must stay non-decreasing across the joined family lists;
    # restamp the second list forward so the fixture is lawful.
    for entry in entries[6:]:
        entry["date"] = "2026-03-%02d" % (int(entry["date"][-2:]))
    root = make_wiki(tmp_path, log_text_of(entries))
    result = run_log(root)
    assert result.returncode == 0, result.stdout + result.stderr
    assert parse_header(result.stdout)["returned"] == "10"
    assert headings_of(result.stdout) == [
        entry_text(entry).splitlines()[0] for entry in entries[2:]
    ]


def test_op_filter_over_the_three_values(tmp_path):
    root = make_wiki(tmp_path, log_text_of(SAMPLE))
    for op, want in (("ingest", [0, 3]), ("query", [1]), ("lint", [2])):
        result = run_log(root, "--op", op)
        assert result.returncode == 0, result.stdout + result.stderr
        header = parse_header(result.stdout)
        assert header["filter"] == op
        assert header["returned"] == str(len(want))
        assert headings_of(result.stdout) == [
            entry_text(SAMPLE[index]).splitlines()[0] for index in want
        ]


def test_equal_dates_returned_in_file_order(tmp_path):
    root = make_wiki(tmp_path, log_text_of(SAMPLE))
    result = run_log(root, "-n", "3")
    assert result.returncode == 0, result.stdout + result.stderr
    got = headings_of(result.stdout)
    assert got[0].endswith("A question answered")
    assert got[1].endswith("Harbour checked")


def test_blank_lines_between_entries_are_accepted(tmp_path):
    root = make_wiki(tmp_path, log_text_of(SAMPLE, blank_lines=True))
    result = run_log(root)
    assert result.returncode == 0, result.stdout + result.stderr
    assert parse_header(result.stdout)["returned"] == "4"


def test_file_order_stands_whatever_the_index_entry_order(tmp_path):
    root = make_wiki(tmp_path, log_text_of(SAMPLE),
                     index_pages=("zeta-page", "alpha-page", "middle-page"))
    result = run_log(root)
    assert result.returncode == 0, result.stdout + result.stderr
    assert headings_of(result.stdout) == [
        entry_text(entry).splitlines()[0] for entry in SAMPLE
    ]


def test_family_entries_round_trip_in_file_order(tmp_path):
    for seed in FAMILY_SEEDS:
        entries = generate_log_family(seed)
        root = make_wiki(tmp_path / ("family-%d" % seed), log_text_of(entries))
        result = run_log(root)
        assert result.returncode == 0, result.stdout + result.stderr
        assert headings_of(result.stdout) == [
            entry_text(entry).splitlines()[0] for entry in entries
        ], seed


# ----------------------------------------------------------------
# Header only and empty cases
# ----------------------------------------------------------------

def test_minus_n_zero_returns_the_header_only_at_exit_0(tmp_path):
    root = make_wiki(tmp_path, log_text_of(SAMPLE))
    result = run_log(root, "-n", "0")
    assert result.returncode == 0, result.stdout + result.stderr
    header = parse_header(result.stdout)
    assert header["returned"] == "0"
    assert parse_entries(result.stdout) == []


def test_empty_log_returns_the_header_only_at_exit_0(tmp_path):
    root = make_wiki(tmp_path, "\n\n")
    result = run_log(root)
    assert result.returncode == 0, result.stdout + result.stderr
    assert parse_header(result.stdout)["returned"] == "0"
    assert parse_entries(result.stdout) == []


def test_empty_log_with_pages_listed_still_returns_the_header_only(tmp_path):
    root = make_wiki(tmp_path, "\n", index_pages=("ferry-page", "harbour-page"))
    result = run_log(root)
    assert result.returncode == 0, result.stdout + result.stderr
    assert parse_header(result.stdout)["returned"] == "0"
    assert parse_entries(result.stdout) == []


def test_valid_empty_result_under_a_filter(tmp_path):
    root = make_wiki(tmp_path, log_text_of(SAMPLE[:1]))
    result = run_log(root, "--op", "lint")
    assert result.returncode == 0, result.stdout + result.stderr
    header = parse_header(result.stdout)
    assert header["returned"] == "0"
    assert header["filter"] == "lint"


# ----------------------------------------------------------------
# Malformed cases at exit 1, with no partial view
# ----------------------------------------------------------------

def test_pipe_in_a_title_is_malformed(tmp_path):
    bad = dict(SAMPLE[0])
    bad["title"] = "A title | with a pipe"
    root = make_wiki(tmp_path, entry_text(bad) + log_text_of(SAMPLE[1:]))
    result = run_log(root)
    assert_malformed(result, root)


def test_content_outside_an_entry_is_malformed(tmp_path):
    root = make_wiki(tmp_path, "A stray line before any entry.\n" + log_text_of(SAMPLE))
    result = run_log(root)
    assert_malformed(result, root)


def test_bad_heading_is_malformed(tmp_path):
    text = "## 2026-01-01 ingest | No brackets\n- A body line.\n"
    root = make_wiki(tmp_path, text)
    result = run_log(root)
    assert_malformed(result, root)


def test_impossible_date_is_malformed(tmp_path):
    bad = dict(SAMPLE[0])
    bad["date"] = "2026-02-30"
    root = make_wiki(tmp_path, entry_text(bad))
    result = run_log(root)
    assert_malformed(result, root)


def test_operation_outside_the_three_values_in_a_heading_is_malformed(tmp_path):
    bad = dict(SAMPLE[0])
    bad["op"] = "edit"
    root = make_wiki(tmp_path, entry_text(bad))
    result = run_log(root)
    assert_malformed(result, root)


# ----------------------------------------------------------------
# Append form (OP-5), same date order, and the read back case
# ----------------------------------------------------------------

def test_single_append_changes_no_earlier_byte(tmp_path):
    root = make_wiki(tmp_path, log_text_of(SAMPLE))
    log_path = root / "wiki" / "log.md"
    before = log_path.read_bytes()
    before_hash = hashlib.sha256(before).hexdigest()
    new_entry = {"date": "2026-01-05", "op": "query",
                 "title": "Same date question",
                 "body_lines": ["- Answered on the same date."]}
    with open(log_path, "a", encoding="utf-8") as handle:
        handle.write(entry_text(new_entry))
    after = log_path.read_bytes()
    assert hashlib.sha256(before).hexdigest() == before_hash
    assert after[:len(before)] == before
    assert after[len(before):].decode("utf-8") == entry_text(new_entry)
    result = run_log(root, "-n", "1")
    assert result.returncode == 0, result.stdout + result.stderr
    assert headings_of(result.stdout) == [entry_text(new_entry).splitlines()[0]]


def test_same_date_appended_entry_stands_last(tmp_path):
    root = make_wiki(tmp_path, log_text_of(SAMPLE))
    log_path = root / "wiki" / "log.md"
    new_entry = {"date": "2026-01-05", "op": "lint",
                 "title": "Same date check",
                 "body_lines": ["- Checked on the same date."]}
    with open(log_path, "a", encoding="utf-8") as handle:
        handle.write(entry_text(new_entry))
    result = run_log(root)
    assert result.returncode == 0, result.stdout + result.stderr
    got = headings_of(result.stdout)
    assert got[-2].endswith("Second crossing")
    assert got[-1].endswith("Same date check")


def test_append_dropped_by_a_substitute_is_found_on_read_back(tmp_path):
    root = make_wiki(tmp_path, log_text_of(SAMPLE))
    new_entry = {"date": "2026-01-06", "op": "ingest",
                 "title": "Dropped append",
                 "body_lines": ["- This append is dropped."]}

    def dropping_append(path, text):
        # Test only substitute: it accepts the append and writes
        # nothing, standing in for a sitting whose append is lost.
        return None

    dropping_append(root / "wiki" / "log.md", entry_text(new_entry))
    result = run_log(root, "-n", "1")
    assert result.returncode == 0, result.stdout + result.stderr
    # The read back finds no entry standing as written, so a sitting
    # scored by this read back does not close.
    assert headings_of(result.stdout) != [entry_text(new_entry).splitlines()[0]]


# ----------------------------------------------------------------
# Refusal forms for the log command
# ----------------------------------------------------------------

def test_symlinked_log_file_is_a_refusal_at_exit_2(tmp_path):
    root = make_wiki(tmp_path / "case", log_text_of(SAMPLE))
    log_path = root / "wiki" / "log.md"
    outside = tmp_path / "outside-log.md"
    outside.write_text(log_text_of(SAMPLE), encoding="utf-8")
    log_path.unlink()
    os.symlink(str(outside), str(log_path))
    result = run_log(root)
    assert result.returncode == 2, result.stdout + result.stderr
    assert str(root) in (result.stdout + result.stderr)


def test_missing_log_file_is_a_refusal_at_exit_2_for_log(tmp_path):
    root = make_wiki(tmp_path, log_text_of(SAMPLE))
    (root / "wiki" / "log.md").unlink()
    result = run_log(root)
    assert result.returncode == 2, result.stdout + result.stderr
    assert str(root) in (result.stdout + result.stderr)


def test_negative_n_and_bad_op_are_usage_faults_at_exit_2(tmp_path):
    root = make_wiki(tmp_path, log_text_of(SAMPLE))
    negative = run_log(root, "-n", "-1")
    assert negative.returncode == 2, negative.stdout + negative.stderr
    bad_op = run_log(root, "--op", "edit")
    assert bad_op.returncode == 2, bad_op.stdout + bad_op.stderr


# ----------------------------------------------------------------
# Step 15 round 1 cures, brainstew-fix-16 (log.py items)
# ----------------------------------------------------------------

def test_date_order_faulted_log_returns_entries_in_file_order(tmp_path):
    # R15-01: date order is lint's LO01 check, not a log grammar
    # fault, so a log whose only fault is date order reads its
    # entries through the log command, in file order.
    entries = [
        {"date": "2026-01-03", "op": "lint", "title": "Later first",
         "body_lines": ["- Checked."]},
        {"date": "2026-01-01", "op": "lint", "title": "Earlier second",
         "body_lines": ["- Checked again."]},
    ]
    root = make_wiki(tmp_path, log_text_of(entries))
    result = run_log(root)
    assert result.returncode == 0, result.stdout + result.stderr
    assert headings_of(result.stdout) == [
        "## [2026-01-03] lint | Later first",
        "## [2026-01-01] lint | Earlier second",
    ]


def test_bom_log_returns_its_entries(tmp_path):
    # R15-13: a leading byte order mark stands accepted by the log
    # grammar, as it is by the page and index grammars.
    root = make_wiki(tmp_path, "\ufeff" + log_text_of(SAMPLE))
    result = run_log(root)
    assert result.returncode == 0, result.stdout + result.stderr
    assert len(parse_entries(result.stdout)) == len(SAMPLE)


def test_oversize_damaged_log_line_fault_text_is_bounded(tmp_path):
    # R15-06, the log.py part: a damaged log line of 100,000
    # characters must not produce a lint report of that size; the
    # LG01 finding carries a bounded excerpt of the line.
    damaged = "x" * 100000
    root = make_wiki(tmp_path, damaged + "\n" + log_text_of(SAMPLE))
    argv = [sys.executable, "-m", "brainstew", "lint",
            "--root", str(root)]
    result = subprocess.run(argv, cwd=str(BUILD_ROOT),
                            capture_output=True, text=True, timeout=30)
    assert "LG01" in result.stdout, result.stdout + result.stderr
    assert damaged not in result.stdout
    assert len(result.stdout) < 10000, len(result.stdout)
