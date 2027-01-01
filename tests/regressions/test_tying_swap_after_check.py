"""A tying file swapped after the check is refused by name.

The refusal stands at the point of use in every command: an
index or log swapped for a symlink, a FIFO, or an outside
regular file between resolution and read is never read and
never hangs the run, and outside content never enters a
report through the swap.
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


def run(root, capsys, *args):
    from brainstew.cli import main

    code = main(list(args) + ["--root", str(root)])
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def swap_after_discovery(monkeypatch, root, name, make):
    import brainstew.cli as cli_module

    real_discover = cli_module.discover_pages

    def swapping_discover(path):
        page_set = real_discover(path)
        target = root / "wiki" / name
        target.unlink()
        make(target)
        return page_set

    monkeypatch.setattr(cli_module, "discover_pages", swapping_discover)


def test_index_fifo_swap_does_not_hang_lint(tmp_path, capsys, monkeypatch):
    root = make_wiki(tmp_path / "w")
    swap_after_discovery(
        monkeypatch, root, "index.md", lambda target: os.mkfifo(target)
    )
    code, out, err = run(root, capsys, "lint")
    assert code == 1, out + err
    assert "index" in err and "not a regular file" in err, err


def test_index_symlink_swap_refused_in_lint(tmp_path, capsys, monkeypatch):
    root = make_wiki(tmp_path / "w")
    outside = tmp_path / "outside-index.md"
    outside.write_text("# Outside Wiki\n", encoding="utf-8")
    swap_after_discovery(
        monkeypatch,
        root,
        "index.md",
        lambda target: os.symlink(outside, target),
    )
    code, out, err = run(root, capsys, "lint")
    assert code == 1, out + err
    assert "index" in err and "symlink" in err, err
    assert "Outside" not in out, out


def test_index_outside_regular_swap_refused_in_lint(
    tmp_path, capsys, monkeypatch
):
    root = make_wiki(tmp_path / "w")
    outside = tmp_path / "outside-index.md"
    outside.write_text("# Outside Wiki\n", encoding="utf-8")
    swap_after_discovery(
        monkeypatch,
        root,
        "index.md",
        lambda target: os.rename(outside, target),
    )
    code, out, err = run(root, capsys, "lint")
    assert code == 1, out + err
    assert "index" in err and "swapped" in err, err
    assert "Outside" not in out, out


def test_log_symlink_swap_refused_in_log_command(
    tmp_path, capsys, monkeypatch
):
    import brainstew.cli as cli_module

    root = make_wiki(tmp_path / "w")
    outside = tmp_path / "outside-log.md"
    outside.write_text(
        "## [2026-01-03] ingest | Outside entry\n"
        "- Outside content stands here.\n",
        encoding="utf-8",
    )
    real_resolve = cli_module.resolve_root

    def swapping_resolve(path):
        resolved = real_resolve(path)
        target = root / "wiki" / "log.md"
        target.unlink()
        os.symlink(outside, target)
        return resolved

    monkeypatch.setattr(cli_module, "resolve_root", swapping_resolve)
    code, out, err = run(root, capsys, "log")
    assert code == 1, out + err
    assert "log" in err and "symlink" in err, err
    assert "Outside" not in out, out


def test_log_fifo_swap_does_not_hang_log_command(
    tmp_path, capsys, monkeypatch
):
    import brainstew.cli as cli_module

    root = make_wiki(tmp_path / "w")
    real_resolve = cli_module.resolve_root

    def swapping_resolve(path):
        resolved = real_resolve(path)
        target = root / "wiki" / "log.md"
        target.unlink()
        os.mkfifo(target)
        return resolved

    monkeypatch.setattr(cli_module, "resolve_root", swapping_resolve)
    code, out, err = run(root, capsys, "log")
    assert code == 1, out + err
    assert "log" in err and "not a regular file" in err, err


def test_log_symlink_swap_during_search_is_named(
    tmp_path, capsys, monkeypatch
):
    import brainstew.cli as cli_module

    root = make_wiki(tmp_path / "w")
    outside = tmp_path / "outside-log.md"
    outside.write_text("outside\n", encoding="utf-8")
    real_search = cli_module.run_search

    def swapping_search(page_set, query, limit):
        outcome = real_search(page_set, query, limit)
        target = root / "wiki" / "log.md"
        target.unlink()
        os.symlink(outside, target)
        return outcome

    monkeypatch.setattr(cli_module, "run_search", swapping_search)
    code, out, err = run(root, capsys, "search", "alpha")
    assert code == 1, out + err
    assert "log" in err and "symlink" in err, err


def test_index_symlink_swap_during_log_read_is_named(
    tmp_path, capsys, monkeypatch
):
    import brainstew.cli as cli_module

    root = make_wiki(tmp_path / "w")
    outside = tmp_path / "outside-index.md"
    outside.write_text("# Outside Wiki\n", encoding="utf-8")
    real_parse = cli_module.parse_log_selection

    def swapping_parse(handle, op, count):
        result = real_parse(handle, op, count)
        target = root / "wiki" / "index.md"
        target.unlink()
        os.symlink(outside, target)
        return result

    monkeypatch.setattr(
        cli_module, "parse_log_selection", swapping_parse
    )
    code, out, err = run(root, capsys, "log")
    assert code == 1, out + err
    assert "index" in err and "symlink" in err, err
    assert "Outside" not in out, out
