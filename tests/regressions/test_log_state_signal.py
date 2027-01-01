"""The log command carries the state signal.

A log file changed during the read is signalled with the
state changed line, never presented as a settled record.
No completeness rule for a torn entry stands in this form.
"""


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


def log_command(root, capsys):
    from brainstew.cli import main

    code = main(["log", "--root", str(root)])
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def append_during_read(monkeypatch, root):
    import brainstew.cli as cli_module

    real_parse = cli_module.parse_log_selection

    def appending_parse(handle, op, count):
        result = real_parse(handle, op, count)
        with open(root / "wiki" / "log.md", "a", encoding="utf-8") as fh:
            fh.write(
                "\n## [2026-01-03] lint | Checked\n"
                "- Checked alpha and beta.\n"
            )
        return result

    monkeypatch.setattr(cli_module, "parse_log_selection", appending_parse)


def test_log_changed_during_read_is_signalled(tmp_path, capsys, monkeypatch):
    root = make_wiki(tmp_path / "w")
    append_during_read(monkeypatch, root)
    code, out, err = log_command(root, capsys)
    assert code == 0, out + err
    assert "Alpha filed" in out, out
    assert "state changed during run" in out, out


def test_malformed_log_changed_during_read_is_signalled(
    tmp_path, capsys, monkeypatch
):
    root = make_wiki(tmp_path / "w")
    (root / "wiki" / "log.md").write_text(
        "not a log entry\n", encoding="utf-8"
    )
    append_during_read(monkeypatch, root)
    code, out, err = log_command(root, capsys)
    assert code == 1, out + err
    assert "LG01" in out, out
    assert "state changed during run" in out, out


def test_quiet_log_raises_no_state_line(tmp_path, capsys):
    root = make_wiki(tmp_path / "w")
    code, out, err = log_command(root, capsys)
    assert code == 0, out + err
    assert "state changed during run" not in out, out
