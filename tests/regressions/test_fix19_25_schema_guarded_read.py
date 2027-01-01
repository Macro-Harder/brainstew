"""Regression tests: the schema file is read only through a
guarded read. A symlinked schema, a FIFO schema, and a schema
that is not a regular file each stand as a named schema failure,
never followed, never read, and never hung on."""

import os
import pathlib
import subprocess
import sys


def make_root(root):
    wiki = root / "wiki"
    wiki.mkdir(parents=True, exist_ok=True)
    (wiki / "index.md").write_text("# Test Wiki\n", encoding="utf-8")
    (wiki / "log.md").write_text("", encoding="utf-8")
    return root


def discover_in_subprocess(root):
    code = (
        "import sys\n"
        "from brainstew.pages import discover_pages\n"
        "page_set = discover_pages(sys.argv[1])\n"
        "print('name:', repr(page_set.schema_name))\n"
        "print('failure:', repr(page_set.schema_failure))\n"
    )
    env = dict(os.environ)
    build_root = str(pathlib.Path(__file__).resolve().parents[2])
    env["PYTHONPATH"] = build_root + os.pathsep + env.get("PYTHONPATH", "")
    try:
        return subprocess.run(
            [sys.executable, "-c", code, str(root)],
            capture_output=True,
            text=True,
            timeout=10,
            env=env,
        )
    except subprocess.TimeoutExpired:
        raise AssertionError("discovery hung on the schema file")


def test_symlinked_schema_to_outside_file_is_refused(tmp_path):
    from brainstew.pages import discover_pages

    root = make_root(tmp_path / "kit")
    outside = tmp_path / "outside.md"
    outside.write_text("# Outside Name\n", encoding="utf-8")
    os.symlink(outside, root / "AGENTS.md")
    page_set = discover_pages(root)
    assert page_set.schema_name == ""
    assert page_set.schema_failure
    assert "symlink" in page_set.schema_failure


def test_symlinked_schema_to_dev_zero_does_not_hang(tmp_path):
    root = make_root(tmp_path / "kit")
    os.symlink("/dev/zero", root / "AGENTS.md")
    run = discover_in_subprocess(root)
    assert run.returncode == 0, run.stderr
    assert "name: ''" in run.stdout
    assert "symlink" in run.stdout


def test_fifo_schema_does_not_hang(tmp_path):
    root = make_root(tmp_path / "kit")
    os.mkfifo(root / "AGENTS.md")
    run = discover_in_subprocess(root)
    assert run.returncode == 0, run.stderr
    assert "name: ''" in run.stdout
    assert "regular file" in run.stdout


def test_directory_schema_is_refused_by_name(tmp_path):
    from brainstew.pages import discover_pages

    root = make_root(tmp_path / "kit")
    (root / "AGENTS.md").mkdir()
    page_set = discover_pages(root)
    assert page_set.schema_name == ""
    assert page_set.schema_failure
    assert "regular file" in page_set.schema_failure


def test_plain_schema_still_reads(tmp_path):
    from brainstew.pages import discover_pages

    root = make_root(tmp_path / "kit")
    (root / "AGENTS.md").write_text("# Test Wiki\n\nBody.\n", encoding="utf-8")
    page_set = discover_pages(root)
    assert page_set.schema_name == "Test Wiki"
    assert page_set.schema_failure is None
