"""A synthesis page carries its four sections in order.

Question, Answer, Evidence, and Open questions stand as
sections in that order, and Evidence lists each supporting
page once. A missing or misordered section draws a named
finding for that section.
"""


def make_wiki(root, synthesis_body):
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
        "See [[overview]] for the rest.\n",
        encoding="utf-8",
    )
    (root / "wiki" / "synthesis" / "overview.md").write_text(
        "---\ntitle: Overview\ntype: synthesis\n"
        "summary: Overview summary.\n"
        "sources: [alpha]\nupdated: 2026-01-02\ntags: [example]\n---\n"
        + synthesis_body,
        encoding="utf-8",
    )
    (root / "wiki" / "index.md").write_text(
        "# Alpha Wiki\n\n## Sources\n- [[alpha]] - Alpha summary.\n\n"
        "## Entities\n\n## Concepts\n\n## Synthesis\n"
        "- [[overview]] - Overview summary.\n",
        encoding="utf-8",
    )
    (root / "wiki" / "log.md").write_text(
        "## [2026-01-02] ingest | Alpha filed\n"
        "- Filed alpha and overview in the wiki.\n",
        encoding="utf-8",
    )
    return root


GOOD_BODY = (
    "## Question\n\nHow does alpha stand, as [[alpha]] sets out?\n\n"
    "## Answer\n\nAlpha stands as [[alpha]] records.\n\n"
    "## Evidence\n\n- [[alpha]]\n\n"
    "## Open questions\n\nNo open question stands beside [[alpha]].\n"
)


def lint_strict(root, capsys):
    from brainstew.cli import main

    code = main(["lint", "--strict", "--root", str(root)])
    captured = capsys.readouterr()
    return code, captured.out


def test_sectionless_synthesis_draws_named_findings(tmp_path, capsys):
    root = make_wiki(
        tmp_path / "w", "One sentence stands beside [[alpha]].\n"
    )
    code, out = lint_strict(root, capsys)
    assert code == 1, out
    for section in ("Question", "Answer", "Evidence", "Open questions"):
        assert section in out, out
    assert out.count("TY01") >= 4, out


def test_misordered_synthesis_sections_draw_findings(tmp_path, capsys):
    body = (
        "## Answer\n\nAlpha stands as [[alpha]] records.\n\n"
        "## Question\n\nHow does alpha stand, as [[alpha]] sets out?\n\n"
        "## Evidence\n\n- [[alpha]]\n\n"
        "## Open questions\n\nNo open question stands beside "
        "[[alpha]].\n"
    )
    root = make_wiki(tmp_path / "w", body)
    code, out = lint_strict(root, capsys)
    assert code == 1, out
    assert "TY01" in out and "order" in out, out


def test_evidence_listing_a_page_twice_draws_finding(tmp_path, capsys):
    body = GOOD_BODY.replace("- [[alpha]]\n", "- [[alpha]]\n- [[alpha]]\n")
    root = make_wiki(tmp_path / "w", body)
    code, out = lint_strict(root, capsys)
    assert code == 1, out
    assert "Evidence" in out and "once" in out, out


def test_evidence_missing_a_supporting_page_draws_finding(
    tmp_path, capsys
):
    body = GOOD_BODY.replace("- [[alpha]]\n", "- No page listed here.\n")
    root = make_wiki(tmp_path / "w", body)
    code, out = lint_strict(root, capsys)
    assert code == 1, out
    assert "Evidence" in out and "alpha" in out, out


def test_well_formed_synthesis_stands_clean(tmp_path, capsys):
    root = make_wiki(tmp_path / "w", GOOD_BODY)
    code, out = lint_strict(root, capsys)
    assert code == 0, out
    assert "TY01" not in out, out
