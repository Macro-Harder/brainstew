"""Link-like text outside the stated form draws LK01.

The stated link form is a slug inside double brackets. An
alias form, a heading form, a path form, and a trailing space
form are not that form, and strict lint must not stand clean
over them, whether or not the name inside them stands as a
page. No alias or heading resolution stands in this form.
"""


def make_wiki(root, alpha_body):
    for folder in ("sources", "entities", "concepts", "synthesis"):
        (root / "wiki" / folder).mkdir(parents=True)
    (root / "raw").mkdir(parents=True)
    (root / "raw" / "alpha.txt").write_text("alpha\n", encoding="utf-8")
    (root / "AGENTS.md").write_text("# Alpha Wiki\n", encoding="utf-8")
    (root / "wiki" / "sources" / "alpha.md").write_text(
        "---\ntitle: Alpha\ntype: source\nsummary: Alpha summary.\n"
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


def test_alias_link_form_draws_lk01(tmp_path, capsys):
    root = make_wiki(
        tmp_path / "w",
        "See [[beta]] and [[no-such|alias]] here.\n",
    )
    code, out = lint_strict(root, capsys)
    assert code == 1, out
    assert "LK01" in out and "no-such" in out and "alias" in out, out


def test_heading_link_form_draws_lk01(tmp_path, capsys):
    root = make_wiki(
        tmp_path / "w", "See [[beta]] and [[beta#part]] here.\n"
    )
    code, out = lint_strict(root, capsys)
    assert code == 1, out
    assert "LK01" in out and "beta#part" in out, out


def test_path_link_form_draws_lk01(tmp_path, capsys):
    root = make_wiki(
        tmp_path / "w",
        "See [[beta]] and [[entities/beta]] here.\n",
    )
    code, out = lint_strict(root, capsys)
    assert code == 1, out
    assert "LK01" in out and "entities/beta" in out, out


def test_trailing_space_link_form_draws_lk01(tmp_path, capsys):
    root = make_wiki(
        tmp_path / "w", "See [[beta]] and [[beta ]] here.\n"
    )
    code, out = lint_strict(root, capsys)
    assert code == 1, out
    assert "LK01" in out, out


def test_link_like_text_in_code_stands_as_example(tmp_path, capsys):
    root = make_wiki(
        tmp_path / "w",
        "See [[beta]] here and the form `[[beta|alias]]` stands "
        "as example text.\n",
    )
    code, out = lint_strict(root, capsys)
    assert "LK01" not in out, out
    assert code == 0, out
