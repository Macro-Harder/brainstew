"""Only the root schema file is suppressed from SY01.

A symlinked file named AGENTS.md inside a page folder is a
skipped symlinked page file like any other name, and draws
SY01. The schema file at the root stands in its own form and
draws no SY01.
"""

import os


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


def test_symlinked_agents_inside_page_folder_draws_sy01(tmp_path, capsys):
    from brainstew.cli import main

    root = make_wiki(tmp_path / "w")
    outside = tmp_path / "outside.txt"
    outside.write_text("outside\n", encoding="utf-8")
    os.symlink(outside, root / "wiki" / "concepts" / "AGENTS.md")
    code = main(["lint", "--strict", "--root", str(root)])
    captured = capsys.readouterr()
    assert "skipped: 1" in captured.out, captured.out
    assert "SY01" in captured.out, captured.out
    assert code == 1, captured.out + captured.err


def test_root_schema_symlink_draws_no_sy01(tmp_path, capsys):
    from brainstew.cli import main

    root = make_wiki(tmp_path / "w")
    (root / "AGENTS.md").unlink()
    outside = tmp_path / "outside.md"
    outside.write_text("# Outside Wiki\n", encoding="utf-8")
    os.symlink(outside, root / "AGENTS.md")
    code = main(["lint", "--strict", "--root", str(root)])
    captured = capsys.readouterr()
    assert "SY01" not in captured.out, captured.out
    assert code == 1, captured.out + captured.err
