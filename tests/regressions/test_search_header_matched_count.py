"""The search header states matched beside returned hits.

On the default path the header counts returned hits, so a
reader cannot tell a full match set from a truncated one
unless the matched count stands in the header too. The
existing header lines stand, with the matched line added.
"""


def make_wiki(root, count=19):
    for folder in ("sources", "entities", "concepts", "synthesis"):
        (root / "wiki" / folder).mkdir(parents=True)
    (root / "raw").mkdir(parents=True)
    (root / "raw" / "alpha.txt").write_text("alpha\n", encoding="utf-8")
    (root / "AGENTS.md").write_text("# Alpha Wiki\n", encoding="utf-8")
    entries = []
    for number in range(count):
        slug = "ferry-" + str(number)
        (root / "wiki" / "concepts" / (slug + ".md")).write_text(
            "---\ntitle: Ferry " + str(number) + "\ntype: concept\n"
            "summary: Ferry summary " + str(number) + ".\n"
            "sources: []\nupdated: 2026-01-02\ntags: [example]\n---\n"
            "The ferry stands here.\n",
            encoding="utf-8",
        )
        entries.append(
            "- [[" + slug + "]] - Ferry summary " + str(number) + "."
        )
    (root / "wiki" / "index.md").write_text(
        "# Alpha Wiki\n\n## Sources\n\n## Entities\n\n## Concepts\n"
        + "\n".join(entries)
        + "\n\n## Synthesis\n",
        encoding="utf-8",
    )
    (root / "wiki" / "log.md").write_text(
        "## [2026-01-02] ingest | Ferry pages filed\n"
        "- Filed the ferry pages in the wiki.\n",
        encoding="utf-8",
    )
    return root


def search(root, capsys, *extra):
    from brainstew.cli import main

    code = main(["search", "ferry", "--root", str(root)] + list(extra))
    captured = capsys.readouterr()
    return code, captured.out


def test_default_limit_header_discloses_truncation(tmp_path, capsys):
    root = make_wiki(tmp_path / "w")
    code, out = search(root, capsys)
    assert code == 0, out
    assert "hits: 10\n" in out, out
    assert "matched: 19\n" in out, out
    assert "limit: 10\n" in out, out


def test_limit_zero_header_states_matched(tmp_path, capsys):
    root = make_wiki(tmp_path / "w")
    code, out = search(root, capsys, "--limit", "0")
    assert code == 0, out
    assert "hits: 19\n" in out, out
    assert "matched: 19\n" in out, out
    assert "limit: 0\n" in out, out


def test_untruncated_header_states_matched(tmp_path, capsys):
    root = make_wiki(tmp_path / "w", count=3)
    code, out = search(root, capsys)
    assert code == 0, out
    assert "hits: 3\n" in out, out
    assert "matched: 3\n" in out, out
