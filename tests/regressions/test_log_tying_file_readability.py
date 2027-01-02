"""Log fails closed over a tying file it cannot read.

The index and log files tie the wiki together, and a log
read over a wiki whose index file stands present but
unreadable must not present entries as a whole read. Log
names the fault on one stderr line at exit 1, with no
header and no entry printed, in the same tying fault form
the other commands use, index named before log where both
stand unreadable. The zero count form takes the same
tying fault, as the limit 0 search form does. A deleted
tying file keeps its missing form at exit 2, an unreadable
log file keeps its named form at exit 1, and readable
tying files leave log unchanged. Log reads no index
content by this rule: it checks that the index file can
be opened through the guarded open and closes it without
parsing, so malformed index content does not block a log
read.
"""

import os

import pytest


def make_wiki(root):
    for folder in ("sources", "entities", "concepts", "synthesis"):
        (root / "wiki" / folder).mkdir(parents=True)
    (root / "raw").mkdir(parents=True)
    (root / "AGENTS.md").write_text("# Alpha Wiki\n", encoding="utf-8")
    (root / "wiki" / "concepts" / "river.md").write_text(
        "---\ntitle: River\ntype: concept\nsummary: River note.\n"
        "sources: []\nupdated: 2026-01-02\n---\nRiver flows.\n",
        encoding="utf-8",
    )
    (root / "wiki" / "index.md").write_text(
        "# Alpha Wiki\n\n## Sources\n\n## Entities\n\n"
        "## Concepts\n\n- [[river]] - River note.\n\n## Synthesis\n",
        encoding="utf-8",
    )
    (root / "wiki" / "log.md").write_text(
        "## [2026-01-02] lint | Checked the wiki\n"
        "- river named.\n",
        encoding="utf-8",
    )
    return root


def run_log(root, capsys, extra=()):
    from brainstew.cli import main

    code = main(["log", "--root", str(root), *extra])
    return code, capsys.readouterr()


def make_unreadable(tying):
    os.chmod(tying, 0)
    if os.access(tying, os.R_OK):
        os.chmod(tying, 0o644)
        pytest.skip("mode 000 file stays readable for this user")


def unreadable_line(root, label, tying):
    return (
        "error: " + str(root) + ": log: the " + label
        + " file could not be read: " + str(tying)
        + ": Permission denied\n"
    )


def test_log_over_unreadable_index_file_fails_closed(tmp_path, capsys):
    root = make_wiki(tmp_path / "w")
    tying = root / "wiki" / "index.md"
    make_unreadable(tying)
    try:
        code, captured = run_log(root, capsys)
    finally:
        os.chmod(tying, 0o644)
    assert code == 1, captured.out + captured.err
    assert captured.out == "", captured.out
    assert captured.err == unreadable_line(root, "index", tying)


def test_log_over_unreadable_log_file_keeps_named_form(
    tmp_path, capsys
):
    root = make_wiki(tmp_path / "w")
    tying = root / "wiki" / "log.md"
    make_unreadable(tying)
    try:
        code, captured = run_log(root, capsys)
    finally:
        os.chmod(tying, 0o644)
    assert code == 1, captured.out + captured.err
    assert captured.out == "", captured.out
    assert captured.err == unreadable_line(root, "log", tying)


def test_log_over_both_unreadable_names_index_first(tmp_path, capsys):
    root = make_wiki(tmp_path / "w")
    index = root / "wiki" / "index.md"
    log = root / "wiki" / "log.md"
    make_unreadable(index)
    try:
        make_unreadable(log)
        try:
            code, captured = run_log(root, capsys)
        finally:
            os.chmod(log, 0o644)
    finally:
        os.chmod(index, 0o644)
    assert code == 1, captured.out + captured.err
    assert captured.out == "", captured.out
    assert captured.err == unreadable_line(root, "index", index)


def test_zero_count_log_over_unreadable_index_fails_closed(
    tmp_path, capsys
):
    root = make_wiki(tmp_path / "w")
    tying = root / "wiki" / "index.md"
    make_unreadable(tying)
    try:
        code, captured = run_log(root, capsys, extra=("-n", "0"))
    finally:
        os.chmod(tying, 0o644)
    assert code == 1, captured.out + captured.err
    assert captured.out == "", captured.out
    assert captured.err == unreadable_line(root, "index", tying)


def test_zero_count_log_over_unreadable_log_fails_closed(
    tmp_path, capsys
):
    root = make_wiki(tmp_path / "w")
    tying = root / "wiki" / "log.md"
    make_unreadable(tying)
    try:
        code, captured = run_log(root, capsys, extra=("-n", "0"))
    finally:
        os.chmod(tying, 0o644)
    assert code == 1, captured.out + captured.err
    assert captured.out == "", captured.out
    assert captured.err == unreadable_line(root, "log", tying)


def test_filtered_log_over_unreadable_index_fails_closed(
    tmp_path, capsys
):
    root = make_wiki(tmp_path / "w")
    tying = root / "wiki" / "index.md"
    make_unreadable(tying)
    try:
        code, captured = run_log(
            root, capsys, extra=("--op", "lint")
        )
    finally:
        os.chmod(tying, 0o644)
    assert code == 1, captured.out + captured.err
    assert captured.out == "", captured.out
    assert captured.err == unreadable_line(root, "index", tying)


def test_log_over_deleted_index_file_keeps_missing_form(
    tmp_path, capsys
):
    root = make_wiki(tmp_path / "w")
    tying = root / "wiki" / "index.md"
    tying.unlink()
    code, captured = run_log(root, capsys)
    assert code == 2, captured.out + captured.err
    assert captured.out == "", captured.out
    assert captured.err == (
        "error: " + str(root) + ": log: missing tying file: "
        + str(tying) + "\n"
    ), captured.err


def test_log_over_deleted_log_file_keeps_missing_form(
    tmp_path, capsys
):
    root = make_wiki(tmp_path / "w")
    tying = root / "wiki" / "log.md"
    tying.unlink()
    code, captured = run_log(root, capsys)
    assert code == 2, captured.out + captured.err
    assert captured.out == "", captured.out
    assert captured.err == (
        "error: " + str(root) + ": log: missing tying file: "
        + str(tying) + "\n"
    ), captured.err


def test_log_over_readable_tying_files_is_unchanged(tmp_path, capsys):
    root = make_wiki(tmp_path / "w")
    code, captured = run_log(root, capsys)
    assert code == 0, captured.out + captured.err
    assert "returned: 1" in captured.out, captured.out
    assert "Checked the wiki" in captured.out, captured.out
    assert captured.err == "", captured.err


def test_log_over_malformed_index_content_is_unchanged(
    tmp_path, capsys
):
    root = make_wiki(tmp_path / "w")
    (root / "wiki" / "index.md").write_text(
        "not an index at all\n", encoding="utf-8"
    )
    code, captured = run_log(root, capsys)
    assert code == 0, captured.out + captured.err
    assert "returned: 1" in captured.out, captured.out
    assert captured.err == "", captured.err
