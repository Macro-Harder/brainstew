"""Index and log parse incrementally, line by line.

A tail read of a large log retains only the entries it
returns, while the whole file still stands validated. Lint
over blank padded tying files holds neither whole file nor
its whole line list in memory. No size ceiling value stands
in this form.
"""

import tracemalloc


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


def test_line_parsers_take_a_generator():
    from brainstew.log import Parsed, parse_log_lines
    from brainstew.pages import parse_index_lines

    log_result = parse_log_lines(
        iter(
            [
                "## [2026-01-02] ingest | Alpha filed\n",
                "- Filed alpha in the wiki.\n",
            ]
        )
    )
    assert isinstance(log_result, Parsed), log_result
    assert len(log_result.entries) == 1
    index = parse_index_lines(
        iter(["# Alpha Wiki\n", "\n", "## Sources\n"])
    )
    assert index.wiki_name == "Alpha Wiki"


def test_log_tail_retains_only_returned_entries(tmp_path, capsys):
    from brainstew.cli import main

    root = make_wiki(tmp_path / "w")
    with open(root / "wiki" / "log.md", "w", encoding="utf-8") as handle:
        for number in range(120000):
            handle.write(
                "## [2026-01-02] ingest | Entry " + str(number) + "\n"
            )
            handle.write("- Filed alpha and beta in the wiki.\n")
    tracemalloc.start()
    try:
        code = main(["log", "-n", "1", "--root", str(root)])
        _current, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    captured = capsys.readouterr()
    assert code == 0, captured.out + captured.err
    assert "Entry 119999" in captured.out, captured.out
    assert peak < 12 * 1024 * 1024, peak


def test_lint_over_padded_tying_files_stays_bounded(tmp_path, capsys):
    from brainstew.cli import main

    root = make_wiki(tmp_path / "w")
    index_text = (root / "wiki" / "index.md").read_text(encoding="utf-8")
    log_text = (root / "wiki" / "log.md").read_text(encoding="utf-8")
    title, _sep, rest = index_text.partition("\n")
    (root / "wiki" / "index.md").write_text(
        title + "\n" + "\n" * 2000000 + rest, encoding="utf-8"
    )
    (root / "wiki" / "log.md").write_text(
        "\n" * 2000000 + log_text, encoding="utf-8"
    )
    tracemalloc.start()
    try:
        code = main(["lint", "--strict", "--root", str(root)])
        _current, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    captured = capsys.readouterr()
    assert code == 0, captured.out + captured.err
    assert peak < 12 * 1024 * 1024, peak
