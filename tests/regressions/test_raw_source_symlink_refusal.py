"""A raw source reached through a symlink draws SR01.

The raw folder is read only source material. A sources entry
that names a file through a symlinked raw file, or through a
symlinked raw folder, reaches outside the wiki, so strict lint
must not stand clean over it.
"""

import os


def make_wiki(root, source_entry):
    for folder in ("sources", "entities", "concepts", "synthesis"):
        (root / "wiki" / folder).mkdir(parents=True)
    (root / "AGENTS.md").write_text("# Alpha Wiki\n", encoding="utf-8")
    (root / "wiki" / "sources" / "alpha.md").write_text(
        "---\ntitle: Alpha\ntype: source\nsummary: Alpha summary.\n"
        "sources: [" + source_entry + "]\nupdated: 2026-01-02\n"
        "tags: [example]\n---\n"
        "Alpha facts stand in " + source_entry + " here. "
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


def test_symlinked_raw_file_draws_sr01(tmp_path, capsys):
    from brainstew.cli import main

    root = make_wiki(tmp_path / "w", "raw/escape.txt")
    (root / "raw").mkdir()
    outside = tmp_path / "outside.txt"
    outside.write_text("outside\n", encoding="utf-8")
    os.symlink(outside, root / "raw" / "escape.txt")
    code = main(["lint", "--strict", "--root", str(root)])
    captured = capsys.readouterr()
    assert code == 1, captured.out + captured.err
    assert "SR01" in captured.out, captured.out
    assert "symlink" in captured.out, captured.out


def test_symlinked_raw_folder_draws_sr01(tmp_path, capsys):
    from brainstew.cli import main

    root = make_wiki(tmp_path / "w", "raw/hostname")
    outside_dir = tmp_path / "outside-dir"
    outside_dir.mkdir()
    (outside_dir / "hostname").write_text("outside\n", encoding="utf-8")
    os.symlink(outside_dir, root / "raw")
    code = main(["lint", "--strict", "--root", str(root)])
    captured = capsys.readouterr()
    assert code == 1, captured.out + captured.err
    assert "SR01" in captured.out, captured.out
    assert "symlink" in captured.out, captured.out


def test_plain_raw_file_stands_clean(tmp_path, capsys):
    from brainstew.cli import main

    root = make_wiki(tmp_path / "w", "raw/alpha.txt")
    (root / "raw").mkdir()
    (root / "raw" / "alpha.txt").write_text("alpha\n", encoding="utf-8")
    code = main(["lint", "--strict", "--root", str(root)])
    captured = capsys.readouterr()
    assert code == 0, captured.out + captured.err
    assert "SR01" not in captured.out, captured.out
