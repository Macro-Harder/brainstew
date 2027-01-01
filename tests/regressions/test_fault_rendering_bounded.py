"""Fault rendering stands bounded, however large the damage.

An index entry naming a slug of half a million characters
makes one bounded finding line, with the truncation stated.
A page carrying tens of thousands of invalid tags is reported
in a bounded stated form: the first findings stand, the rest
stand counted in a truncation line, and the header counts
still state the whole number.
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
    (root / "wiki" / "log.md").write_text(
        "## [2026-01-02] ingest | Alpha filed\n"
        "- Filed alpha and beta in the wiki.\n",
        encoding="utf-8",
    )
    return root


def write_index(root, extra=""):
    (root / "wiki" / "index.md").write_text(
        "# Alpha Wiki\n\n## Sources\n- [[alpha]] - Alpha summary.\n\n"
        "## Entities\n- [[beta]] - Beta summary.\n\n"
        "## Concepts\n" + extra + "\n## Synthesis\n",
        encoding="utf-8",
    )


def lint(root, capsys):
    from brainstew.cli import main

    code = main(["lint", "--root", str(root)])
    captured = capsys.readouterr()
    return code, captured.out


def test_long_index_slug_makes_a_bounded_line(tmp_path, capsys):
    root = make_wiki(tmp_path / "w")
    write_index(root, "- [[" + "z" * 500000 + "]] - Long slug.\n")
    code, out = lint(root, capsys)
    assert code == 1, out[:500]
    ix02 = [line for line in out.splitlines() if line.startswith("IX02")]
    assert len(ix02) == 1, out[:500]
    assert len(ix02[0]) < 400, len(ix02[0])
    assert "truncated" in ix02[0], ix02[0]
    assert len(out) < 10000, len(out)


def test_many_findings_report_in_bounded_stated_form(tmp_path, capsys):
    root = make_wiki(tmp_path / "w")
    write_index(root)
    tags = ", ".join("Tag" + str(number) for number in range(30000))
    alpha = root / "wiki" / "sources" / "alpha.md"
    alpha.write_text(
        "---\ntitle: Alpha\ntype: source\nsummary: Alpha summary.\n"
        "sources: [raw/alpha.txt]\nupdated: 2026-01-02\n"
        "tags: [" + tags + "]\n---\n"
        "Alpha facts stand in raw/alpha.txt here. "
        "See [[beta]] for the rest.\n",
        encoding="utf-8",
    )
    code, out = lint(root, capsys)
    assert code == 1, out[:500]
    assert len(out) < 100000, len(out)
    assert "findings truncated:" in out, out[-500:]
    assert "more findings not shown" in out, out[-500:]
    header = [
        line for line in out.splitlines() if line.startswith("errors: ")
    ]
    assert header and int(header[0].split()[1]) >= 30000, header
