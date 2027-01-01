"""Regression tests: the symlink refusal stands at the point of
use. A page swapped for a symlink, a FIFO, an outside regular
file, or an oversize file between the discovery check and the
read is refused or faulted by name, never read and never hung
on. The swap is interleaved deterministically at the regular
file check, the last check before the read."""

import os
import pathlib
import subprocess
import sys

PAGE = (
    "---\ntitle: Alpha\ntype: concept\nsummary: Inside summary\n"
    "sources: []\nupdated: 2026-01-15\n---\nInside body.\n"
)
OUTSIDE_PAGE = PAGE.replace("Inside summary", "Outside summary").replace(
    "Inside body.", "Outside body."
)


def make_root(root):
    wiki = root / "wiki"
    (wiki / "concepts").mkdir(parents=True, exist_ok=True)
    (root / "AGENTS.md").write_text("# Test Wiki\n", encoding="utf-8")
    (wiki / "index.md").write_text("# Test Wiki\n", encoding="utf-8")
    (wiki / "log.md").write_text("", encoding="utf-8")
    target = wiki / "concepts" / "alpha.md"
    target.write_text(PAGE, encoding="utf-8")
    return root, target


def swap_at_check(monkeypatch, target, swap):
    original = pathlib.Path.is_file
    done = []

    def patched(self, *args, **kwargs):
        result = original(self, *args, **kwargs)
        if self == target and result and not done:
            done.append(True)
            swap()
        return result

    monkeypatch.setattr(pathlib.Path, "is_file", patched)


def summaries(page_set):
    return [getattr(page, "summary", "") for page in page_set.pages]


def test_page_swapped_for_outside_regular_file_is_refused(
    tmp_path, monkeypatch
):
    from brainstew.pages import discover_pages

    root, target = make_root(tmp_path / "kit")
    outside = tmp_path / "outside.md"
    outside.write_text(OUTSIDE_PAGE, encoding="utf-8")

    def swap():
        target.unlink()
        os.link(outside, target)

    swap_at_check(monkeypatch, target, swap)
    page_set = discover_pages(root)
    assert "Outside summary" not in summaries(page_set)
    page = page_set.pages[0]
    assert type(page).__name__ == "FaultedPage"
    assert "changed between check and read" in page.read_state.reason


def test_page_swapped_for_symlink_to_outside_is_refused(
    tmp_path, monkeypatch
):
    from brainstew.pages import discover_pages

    root, target = make_root(tmp_path / "kit")
    outside = tmp_path / "outside.md"
    outside.write_text(OUTSIDE_PAGE, encoding="utf-8")

    def swap():
        target.unlink()
        os.symlink(outside, target)

    swap_at_check(monkeypatch, target, swap)
    page_set = discover_pages(root)
    assert "Outside summary" not in summaries(page_set)
    page = page_set.pages[0]
    assert type(page).__name__ == "FaultedPage"
    assert "symlink" in page.read_state.reason


def test_page_swapped_for_oversize_file_is_faulted_by_name(
    tmp_path, monkeypatch
):
    from brainstew.pages import discover_pages

    root, target = make_root(tmp_path / "kit")

    def swap():
        target.write_bytes(b"x" * 1000001)

    swap_at_check(monkeypatch, target, swap)
    page_set = discover_pages(root)
    page = page_set.pages[0]
    assert type(page).__name__ == "FaultedPage"
    assert type(page.read_state).__name__ in ("Oversize", "Unreadable")


def discover_with_swap_in_subprocess(root, target, mode):
    code = (
        "import os, pathlib, sys\n"
        "root = pathlib.Path(sys.argv[1])\n"
        "target = pathlib.Path(sys.argv[2])\n"
        "mode = sys.argv[3]\n"
        "original = pathlib.Path.is_file\n"
        "done = []\n"
        "def patched(self, *args, **kwargs):\n"
        "    result = original(self, *args, **kwargs)\n"
        "    if self == target and result and not done:\n"
        "        done.append(True)\n"
        "        target.unlink()\n"
        "        if mode == 'fifo':\n"
        "            os.mkfifo(target)\n"
        "        else:\n"
        "            os.symlink('/dev/zero', target)\n"
        "    return result\n"
        "pathlib.Path.is_file = patched\n"
        "from brainstew.pages import discover_pages\n"
        "page_set = discover_pages(root)\n"
        "for page in page_set.pages:\n"
        "    print(page.slug, type(page).__name__, "
        "type(page.read_state).__name__)\n"
        "    print(getattr(page.read_state, 'reason', ''))\n"
    )
    env = dict(os.environ)
    build_root = str(pathlib.Path(__file__).resolve().parents[2])
    env["PYTHONPATH"] = build_root + os.pathsep + env.get("PYTHONPATH", "")
    try:
        return subprocess.run(
            [sys.executable, "-c", code, str(root), str(target), mode],
            capture_output=True,
            text=True,
            timeout=10,
            env=env,
        )
    except subprocess.TimeoutExpired:
        raise AssertionError("discovery hung on a swapped page file")


def test_page_swapped_for_fifo_does_not_hang(tmp_path):
    root, target = make_root(tmp_path / "kit")
    run = discover_with_swap_in_subprocess(root, target, "fifo")
    assert run.returncode == 0, run.stderr
    assert "alpha FaultedPage Unreadable" in run.stdout
    assert "regular file" in run.stdout


def test_page_swapped_for_dev_zero_symlink_does_not_hang(tmp_path):
    root, target = make_root(tmp_path / "kit")
    run = discover_with_swap_in_subprocess(root, target, "zero")
    assert run.returncode == 0, run.stderr
    assert "alpha FaultedPage Unreadable" in run.stdout
    assert "symlink" in run.stdout


def test_schema_swapped_after_identity_check_is_refused(
    tmp_path, monkeypatch
):
    from brainstew.pages import discover_pages

    root, _target = make_root(tmp_path / "kit")
    schema = root / "AGENTS.md"
    outside = tmp_path / "outside-schema.md"
    outside.write_text("# Outside Name\n", encoding="utf-8")
    original_lstat = os.lstat
    done = []

    def patched_lstat(path, *args, **kwargs):
        result = original_lstat(path, *args, **kwargs)
        if pathlib.Path(path) == schema and not done:
            done.append(True)
            schema.unlink()
            os.link(outside, schema)
        return result

    monkeypatch.setattr(os, "lstat", patched_lstat)
    page_set = discover_pages(root)
    assert page_set.schema_name == ""
    assert page_set.schema_failure
    assert "changed between check and read" in page_set.schema_failure
