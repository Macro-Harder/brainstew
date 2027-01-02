"""An unlistable page folder is named for what it is.

A page folder that cannot be listed was skipped in discovery
because listing failed, not because it was a symlink. The lint
report must name that condition on the skipped line itself,
beside the discovery failure line that carries the true
reason, and must not call the folder symlinked. A folder that
really is a symlink keeps the symlinked wording.
"""

import os

import pytest


def make_wiki(root):
    for folder in ("sources", "entities", "concepts", "synthesis"):
        (root / "wiki" / folder).mkdir(parents=True)
    (root / "raw").mkdir(parents=True)
    (root / "raw" / "alpha.txt").write_text("alpha\n", encoding="utf-8")
    (root / "AGENTS.md").write_text("# Alpha Wiki\n", encoding="utf-8")
    (root / "wiki" / "sources" / "alpha.md").write_text(
        "---\ntitle: Alpha\ntype: source\nsummary: Alpha summary.\n"
        "sources: [raw/alpha.txt]\nupdated: 2026-01-02\n"
        "tags: [example]\n---\n"
        "Alpha facts stand in raw/alpha.txt here. "
        "See [[beta]] for the rest.\n",
        encoding="utf-8",
    )
    (root / "wiki" / "entities" / "beta.md").write_text(
        "---\ntitle: Beta\ntype: entity\nsummary: Beta summary.\n"
        "sources: [alpha]\nupdated: 2026-01-02\ntags: [example]\n---\n"
        "Beta stands beside [[alpha]] here.\n",
        encoding="utf-8",
    )
    (root / "wiki" / "index.md").write_text(
        "# Alpha Wiki\n\n## Sources\n- [[alpha]] - Alpha summary.\n\n"
        "## Entities\n- [[beta]] - Beta summary.\n\n"
        "## Concepts\n\n## Synthesis\n",
        encoding="utf-8",
    )
    (root / "wiki" / "log.md").write_text(
        "## [2026-01-02] ingest | Alpha filed\n"
        "- Filed alpha and beta in the wiki.\n",
        encoding="utf-8",
    )
    return root


def test_unlistable_folder_is_not_called_symlinked(tmp_path, capsys):
    from brainstew.cli import main

    root = make_wiki(tmp_path / "w")
    folder = root / "wiki" / "concepts"
    os.chmod(folder, 0)
    try:
        if os.access(folder, os.R_OK | os.X_OK):
            pytest.skip("mode 000 folder stays listable for this user")
        code = main(["lint", "--root", str(root)])
        captured = capsys.readouterr()
    finally:
        os.chmod(folder, 0o755)
    assert "skipped: 1" in captured.out, captured.out
    discovery = [
        line for line in captured.out.splitlines()
        if "discovery failure:" in line
    ]
    assert len(discovery) == 1, captured.out
    assert "could not be listed" in discovery[0], captured.out
    assert str(folder) in discovery[0], captured.out
    assert "symlinked" not in captured.out, captured.out
    skipped_lines = [
        line for line in captured.out.splitlines()
        if "SY01" in line and str(folder) in line
    ]
    assert len(skipped_lines) == 1, captured.out
    assert "could not be listed" in skipped_lines[0], captured.out
    assert code == 0, captured.out + captured.err


def test_symlinked_folder_keeps_symlinked_wording(tmp_path, capsys):
    from brainstew.cli import main

    root = make_wiki(tmp_path / "w")
    outside = tmp_path / "outside-concepts"
    outside.mkdir()
    folder = root / "wiki" / "concepts"
    folder.rmdir()
    os.symlink(outside, folder)
    code = main(["lint", "--root", str(root)])
    captured = capsys.readouterr()
    assert "skipped: 1" in captured.out, captured.out
    skipped_lines = [
        line for line in captured.out.splitlines()
        if "SY01" in line and str(folder) in line
    ]
    assert len(skipped_lines) == 1, captured.out
    assert "symlinked" in skipped_lines[0], captured.out
    assert "discovery failure:" not in captured.out, captured.out
    assert code == 0, captured.out + captured.err
