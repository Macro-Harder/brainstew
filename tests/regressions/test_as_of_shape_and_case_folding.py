"""As-of stamps in a non-exact shape draw AS01, and search
case matching case-folds both sides.

A stamp written with single digit fields, or with digits from
another digit set, is not the stated YYYY-MM-DD form and must
not evade AS01. A page titled with a sharp s matches a search
written with a double s, in either letter case.
"""


def make_wiki(root, alpha_body, alpha_title="Alpha"):
    for folder in ("sources", "entities", "concepts", "synthesis"):
        (root / "wiki" / folder).mkdir(parents=True)
    (root / "raw").mkdir(parents=True)
    (root / "raw" / "alpha.txt").write_text("alpha\n", encoding="utf-8")
    (root / "AGENTS.md").write_text("# Alpha Wiki\n", encoding="utf-8")
    (root / "wiki" / "sources" / "alpha.md").write_text(
        "---\ntitle: " + alpha_title + "\ntype: source\n"
        "summary: Alpha summary.\n"
        "sources: [raw/alpha.txt]\nupdated: 2026-01-02\n"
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


def lint_strict(root, capsys):
    from brainstew.cli import main

    code = main(["lint", "--strict", "--root", str(root)])
    captured = capsys.readouterr()
    return code, captured.out


def test_single_digit_as_of_stamp_draws_as01(tmp_path, capsys):
    root = make_wiki(
        tmp_path / "w",
        "The count stands as of 2026-2-3 beside [[beta]].\n",
    )
    code, out = lint_strict(root, capsys)
    assert code == 1, out
    assert "AS01" in out and "2026-2-3" in out, out


def test_arabic_indic_digit_as_of_stamp_draws_as01(tmp_path, capsys):
    stamp = "٢٠٢٦-٠٢-٠٣"
    root = make_wiki(
        tmp_path / "w",
        "The count stands as of " + stamp + " beside [[beta]].\n",
    )
    code, out = lint_strict(root, capsys)
    assert code == 1, out
    assert "AS01" in out, out


def test_exact_as_of_stamp_stands_clean(tmp_path, capsys):
    root = make_wiki(
        tmp_path / "w",
        "The count stands as of 2026-02-03 beside [[beta]].\n",
    )
    code, out = lint_strict(root, capsys)
    assert "AS01" not in out, out
    assert code == 0, out


def test_search_case_folds_sharp_s(tmp_path, capsys):
    from brainstew.cli import main

    root = make_wiki(
        tmp_path / "w",
        "Alpha facts stand in raw/alpha.txt here. "
        "See [[beta]] for the rest.\n",
        alpha_title="Straße",
    )
    for query in ("strasse", "STRASSE", "straße"):
        code = main(["search", query, "--root", str(root)])
        captured = capsys.readouterr()
        assert code == 0, (query, captured.out, captured.err)
        assert "alpha" in captured.out, (query, captured.out)
