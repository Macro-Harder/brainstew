"""Search fails closed over a tying file it cannot read.

The index and log files tie the wiki together, and a search
over a wiki whose tying file stands present but unreadable
must not present hits as a whole read. Search names the fault
on one stderr line at exit 1, with no header and no hit
printed, in the same tying fault form the other commands use.
A deleted tying file keeps its missing form at exit 2, and a
readable tying file leaves search unchanged. Search reads no
tying file content by this rule: it checks that each tying
file can be opened, and parses neither.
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


def run_search(root, capsys, query="river", extra=()):
    from brainstew.cli import main

    code = main(["search", query, "--root", str(root), *extra])
    return code, capsys.readouterr()


def make_unreadable(tying):
    os.chmod(tying, 0)
    if os.access(tying, os.R_OK):
        os.chmod(tying, 0o644)
        pytest.skip("mode 000 file stays readable for this user")


def unreadable_line(root, label, tying):
    return (
        "error: " + str(root) + ": search: the " + label
        + " file could not be read: " + str(tying)
        + ": Permission denied\n"
    )


def test_search_over_unreadable_index_file_fails_closed(
    tmp_path, capsys
):
    root = make_wiki(tmp_path / "w")
    tying = root / "wiki" / "index.md"
    make_unreadable(tying)
    try:
        code, captured = run_search(root, capsys)
    finally:
        os.chmod(tying, 0o644)
    assert code == 1, captured.out + captured.err
    assert captured.out == "", captured.out
    assert captured.err == unreadable_line(root, "index", tying)


def test_search_over_unreadable_log_file_fails_closed(
    tmp_path, capsys
):
    root = make_wiki(tmp_path / "w")
    tying = root / "wiki" / "log.md"
    make_unreadable(tying)
    try:
        code, captured = run_search(root, capsys)
    finally:
        os.chmod(tying, 0o644)
    assert code == 1, captured.out + captured.err
    assert captured.out == "", captured.out
    assert captured.err == unreadable_line(root, "log", tying)


def test_search_over_both_unreadable_names_index_first(
    tmp_path, capsys
):
    root = make_wiki(tmp_path / "w")
    index = root / "wiki" / "index.md"
    log = root / "wiki" / "log.md"
    make_unreadable(index)
    try:
        make_unreadable(log)
        try:
            code, captured = run_search(root, capsys)
        finally:
            os.chmod(log, 0o644)
    finally:
        os.chmod(index, 0o644)
    assert code == 1, captured.out + captured.err
    assert captured.out == "", captured.out
    assert captured.err == unreadable_line(root, "index", index)


def test_no_hit_search_over_unreadable_index_fails_closed(
    tmp_path, capsys
):
    root = make_wiki(tmp_path / "w")
    tying = root / "wiki" / "index.md"
    make_unreadable(tying)
    try:
        code, captured = run_search(root, capsys, query="zzzz")
    finally:
        os.chmod(tying, 0o644)
    assert code == 1, captured.out + captured.err
    assert captured.out == "", captured.out
    assert captured.err == unreadable_line(root, "index", tying)


def test_limit_zero_search_over_unreadable_log_fails_closed(
    tmp_path, capsys
):
    root = make_wiki(tmp_path / "w")
    tying = root / "wiki" / "log.md"
    make_unreadable(tying)
    try:
        code, captured = run_search(
            root, capsys, extra=("--limit", "0")
        )
    finally:
        os.chmod(tying, 0o644)
    assert code == 1, captured.out + captured.err
    assert captured.out == "", captured.out
    assert captured.err == unreadable_line(root, "log", tying)


def test_search_over_deleted_index_file_keeps_missing_form(
    tmp_path, capsys
):
    root = make_wiki(tmp_path / "w")
    tying = root / "wiki" / "index.md"
    tying.unlink()
    code, captured = run_search(root, capsys)
    assert code == 2, captured.out + captured.err
    assert captured.out == "", captured.out
    assert captured.err == (
        "error: " + str(root) + ": search: missing tying file: "
        + str(tying) + "\n"
    ), captured.err


def test_search_over_deleted_log_file_keeps_missing_form(
    tmp_path, capsys
):
    root = make_wiki(tmp_path / "w")
    tying = root / "wiki" / "log.md"
    tying.unlink()
    code, captured = run_search(root, capsys)
    assert code == 2, captured.out + captured.err
    assert captured.out == "", captured.out
    assert captured.err == (
        "error: " + str(root) + ": search: missing tying file: "
        + str(tying) + "\n"
    ), captured.err


def test_search_over_readable_tying_files_is_unchanged(
    tmp_path, capsys
):
    root = make_wiki(tmp_path / "w")
    code, captured = run_search(root, capsys)
    assert code == 0, captured.out + captured.err
    assert "hits: 1" in captured.out, captured.out
    assert "river | concept |" in captured.out, captured.out
    assert captured.err == "", captured.err


def test_no_hit_search_over_unreadable_log_fails_closed(
    tmp_path, capsys
):
    root = make_wiki(tmp_path / "w")
    tying = root / "wiki" / "log.md"
    make_unreadable(tying)
    try:
        code, captured = run_search(root, capsys, query="zzzz")
    finally:
        os.chmod(tying, 0o644)
    assert code == 1, captured.out + captured.err
    assert captured.out == "", captured.out
    assert captured.err == unreadable_line(root, "log", tying)


def test_limit_zero_search_over_unreadable_index_fails_closed(
    tmp_path, capsys
):
    root = make_wiki(tmp_path / "w")
    tying = root / "wiki" / "index.md"
    make_unreadable(tying)
    try:
        code, captured = run_search(
            root, capsys, extra=("--limit", "0")
        )
    finally:
        os.chmod(tying, 0o644)
    assert code == 1, captured.out + captured.err
    assert captured.out == "", captured.out
    assert captured.err == unreadable_line(root, "index", tying)


def test_no_hit_search_over_readable_tying_files_is_unchanged(
    tmp_path, capsys
):
    root = make_wiki(tmp_path / "w")
    code, captured = run_search(root, capsys, query="zzzz")
    assert code == 1, captured.out + captured.err
    assert "hits: 0" in captured.out, captured.out
    assert captured.err == "", captured.err
