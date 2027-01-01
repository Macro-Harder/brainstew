"""Lint raises the state changed line over the wiki scope.

A page added, an index replaced, a log entry appended, and
a page edited during lint each raise the line, so a closing
lint never certifies a wiki that changed under it in silence.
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


def lint(root, capsys):
    from brainstew.cli import main

    code = main(["lint", "--root", str(root)])
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def mutate_during_lint(monkeypatch, mutate):
    import brainstew.cli as cli_module

    real_run_lint = cli_module.run_lint

    def mutating_run_lint(*positional, **keyword):
        result = real_run_lint(*positional, **keyword)
        mutate()
        return result

    monkeypatch.setattr(cli_module, "run_lint", mutating_run_lint)


def test_page_added_during_lint_raises_state_line(
    tmp_path, capsys, monkeypatch
):
    root = make_wiki(tmp_path / "w")

    def add_page():
        (root / "wiki" / "concepts" / "gamma.md").write_text(
            "---\ntitle: Gamma\ntype: concept\nsummary: Gamma.\n"
            "sources: [alpha]\nupdated: 2026-01-02\n"
            "tags: [example]\n---\nGamma stands beside [[alpha]].\n",
            encoding="utf-8",
        )

    mutate_during_lint(monkeypatch, add_page)
    _code, out, _err = lint(root, capsys)
    assert "state changed during run" in out, out


def test_index_replaced_during_lint_raises_state_line(
    tmp_path, capsys, monkeypatch
):
    root = make_wiki(tmp_path / "w")

    def replace_index():
        replacement = tmp_path / "replacement-index.md"
        replacement.write_text(
            "# Alpha Wiki\n\n## Sources\n\n## Entities\n\n"
            "## Concepts\n\n## Synthesis\n",
            encoding="utf-8",
        )
        os.rename(replacement, root / "wiki" / "index.md")

    mutate_during_lint(monkeypatch, replace_index)
    _code, out, _err = lint(root, capsys)
    assert "state changed during run" in out, out


def test_log_appended_during_lint_raises_state_line(
    tmp_path, capsys, monkeypatch
):
    root = make_wiki(tmp_path / "w")

    def append_log():
        with open(root / "wiki" / "log.md", "a", encoding="utf-8") as fh:
            fh.write(
                "\n## [2026-01-03] lint | Checked\n"
                "- Checked alpha and beta.\n"
            )

    mutate_during_lint(monkeypatch, append_log)
    _code, out, _err = lint(root, capsys)
    assert "state changed during run" in out, out


def test_page_edited_same_size_during_lint_raises_state_line(
    tmp_path, capsys, monkeypatch
):
    root = make_wiki(tmp_path / "w")
    page = root / "wiki" / "entities" / "beta.md"
    before = page.stat()

    def edit_page():
        text = page.read_text(encoding="utf-8")
        page.write_text(text.replace("Beta", "Zeta"), encoding="utf-8")
        os.utime(
            page, ns=(before.st_atime_ns, before.st_mtime_ns)
        )

    mutate_during_lint(monkeypatch, edit_page)
    _code, out, _err = lint(root, capsys)
    assert "state changed during run" in out, out


def test_index_replaced_after_discovery_signals_state(
    tmp_path, capsys, monkeypatch
):
    import brainstew.cli as cli_module

    root = make_wiki(tmp_path / "w")
    real_discover = cli_module.discover_pages

    def replacing_discover(path):
        page_set = real_discover(path)
        replacement = tmp_path / "replacement-index.md"
        replacement.write_text("# Outside Wiki\n", encoding="utf-8")
        os.rename(replacement, root / "wiki" / "index.md")
        return page_set

    monkeypatch.setattr(cli_module, "discover_pages", replacing_discover)
    code, out, err = lint(root, capsys)
    assert code == 1, out + err
    assert "state changed during run" in out, out
    assert "Outside" not in out, out


def test_quiet_lint_raises_no_state_line(tmp_path, capsys):
    root = make_wiki(tmp_path / "w")
    code, out, _err = lint(root, capsys)
    assert code == 0, out
    assert "state changed during run" not in out, out
