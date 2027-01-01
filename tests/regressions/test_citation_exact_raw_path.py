"""A citation counts only in its exact stated form.

A raw citation counts only as the exact raw path standing at a
word boundary, so a longer name that merely contains the path
does not count. A body link that names no page does not count
its claim as cited either.
"""


def make_wiki(root, alpha_body):
    for folder in ("sources", "entities", "concepts", "synthesis"):
        (root / "wiki" / folder).mkdir(parents=True)
    (root / "raw").mkdir(parents=True)
    (root / "raw" / "data.txt").write_text("data\n", encoding="utf-8")
    (root / "AGENTS.md").write_text("# Alpha Wiki\n", encoding="utf-8")
    (root / "wiki" / "sources" / "alpha.md").write_text(
        "---\ntitle: Alpha\ntype: source\nsummary: Alpha summary.\n"
        "sources: [raw/data.txt]\nupdated: 2026-01-02\n"
        "tags: [example]\n---\n" + alpha_body,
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


def coverage_line(root, capsys):
    from brainstew.cli import main

    code = main(["lint", "--root", str(root)])
    captured = capsys.readouterr()
    lines = [
        line for line in captured.out.splitlines()
        if line.endswith(": alpha")
    ]
    return code, captured.out, lines


def test_prefixed_raw_path_does_not_count_as_cited(tmp_path, capsys):
    root = make_wiki(
        tmp_path / "w", "See xraw/data.txt here for the claim.\n"
    )
    _code, out, lines = coverage_line(root, capsys)
    assert lines == ["coverage: 0 of 1 claims cited: alpha"], out
    assert "CV01" in out, out


def test_suffixed_raw_path_does_not_count_as_cited(tmp_path, capsys):
    root = make_wiki(
        tmp_path / "w", "See raw/data.txt.bak here for the claim.\n"
    )
    _code, out, lines = coverage_line(root, capsys)
    assert lines == ["coverage: 0 of 1 claims cited: alpha"], out
    assert "CV01" in out, out


def test_broken_link_does_not_count_as_cited(tmp_path, capsys):
    root = make_wiki(
        tmp_path / "w", "The claim rests on [[no-such]] here.\n"
    )
    _code, out, lines = coverage_line(root, capsys)
    assert lines == ["coverage: 0 of 1 claims cited: alpha"], out
    assert "LK01" in out, out


def test_exact_raw_path_and_real_link_count_as_cited(tmp_path, capsys):
    root = make_wiki(
        tmp_path / "w",
        "See raw/data.txt here. The rest stands in [[beta]].\n",
    )
    _code, out, lines = coverage_line(root, capsys)
    assert lines == ["coverage: 2 of 2 claims cited: alpha"], out
