"""An unreadable, deleted, or renamed tying file is named.

The error line names the file and the reason, in the failure
form of the exit table, and never stands as a bare internal
failure that names neither file nor reason.
"""

import os
import stat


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


def run(root, capsys, *args):
    from brainstew.cli import main

    code = main(list(args) + ["--root", str(root)])
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def test_unreadable_index_names_file_and_reason(tmp_path, capsys):
    root = make_wiki(tmp_path / "w")
    os.chmod(root / "wiki" / "index.md", 0)
    try:
        code, out, err = run(root, capsys, "lint")
    finally:
        os.chmod(root / "wiki" / "index.md", stat.S_IRUSR | stat.S_IWUSR)
    assert code == 1, out + err
    assert "index.md" in err, err
    assert "could not be read" in err, err
    assert "internal failure" not in err, err


def test_unreadable_log_names_file_and_reason(tmp_path, capsys):
    root = make_wiki(tmp_path / "w")
    os.chmod(root / "wiki" / "log.md", 0)
    try:
        code, out, err = run(root, capsys, "lint")
        log_code, log_out, log_err = run(root, capsys, "log")
    finally:
        os.chmod(root / "wiki" / "log.md", stat.S_IRUSR | stat.S_IWUSR)
    assert code == 1 and "log.md" in err, out + err
    assert "internal failure" not in err, err
    assert log_code == 1 and "log.md" in log_err, log_out + log_err
    assert "internal failure" not in log_err, log_err


def test_deleted_index_during_lint_is_named(tmp_path, capsys, monkeypatch):
    import brainstew.cli as cli_module

    root = make_wiki(tmp_path / "w")
    real_discover = cli_module.discover_pages

    def deleting_discover(path):
        page_set = real_discover(path)
        (root / "wiki" / "index.md").unlink()
        return page_set

    monkeypatch.setattr(cli_module, "discover_pages", deleting_discover)
    code, out, err = run(root, capsys, "lint")
    assert code == 1, out + err
    assert "index.md" in err, err
    assert "internal failure" not in err, err


def test_deleted_log_before_log_read_is_named(tmp_path, capsys, monkeypatch):
    import brainstew.cli as cli_module

    root = make_wiki(tmp_path / "w")
    real_resolve = cli_module.resolve_root

    def deleting_resolve(path):
        resolved = real_resolve(path)
        (root / "wiki" / "log.md").unlink()
        return resolved

    monkeypatch.setattr(cli_module, "resolve_root", deleting_resolve)
    code, out, err = run(root, capsys, "log")
    assert code == 1, out + err
    assert "log.md" in err, err
    assert "internal failure" not in err, err


def test_renamed_root_during_lint_is_named(tmp_path, capsys, monkeypatch):
    import brainstew.cli as cli_module

    root = make_wiki(tmp_path / "w")
    real_discover = cli_module.discover_pages

    def renaming_discover(path):
        page_set = real_discover(path)
        os.rename(root, tmp_path / "moved")
        return page_set

    monkeypatch.setattr(cli_module, "discover_pages", renaming_discover)
    code, out, err = run(root, capsys, "lint")
    assert code == 1, out + err
    assert str(root) in err, err
    assert "internal failure" not in err, err


def test_renamed_root_during_search_is_named(tmp_path, capsys, monkeypatch):
    import brainstew.cli as cli_module

    root = make_wiki(tmp_path / "w")
    real_discover = cli_module.discover_pages

    def renaming_discover(path):
        page_set = real_discover(path)
        os.rename(root, tmp_path / "moved")
        return page_set

    monkeypatch.setattr(cli_module, "discover_pages", renaming_discover)
    code, out, err = run(root, capsys, "search", "alpha")
    assert code == 1, out + err
    assert str(root) in err, err
    assert "internal failure" not in err, err
