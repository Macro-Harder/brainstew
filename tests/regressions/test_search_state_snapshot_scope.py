"""Search snapshots the wiki scope only.

Unrelated churn under the root neither fails search nor
raises the state changed line, and a vanishing unrelated
file is not a fault. A change inside the wiki scope still
raises the line.
"""

import os
import pathlib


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


def search(root, capsys):
    from brainstew.cli import main

    code = main(["search", "alpha", "--root", str(root)])
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def mutate_during_search(monkeypatch, mutate):
    import brainstew.cli as cli_module

    real_search = cli_module.run_search

    def mutating_search(page_set, query, limit):
        outcome = real_search(page_set, query, limit)
        mutate()
        return outcome

    monkeypatch.setattr(cli_module, "run_search", mutating_search)


def test_unrelated_churn_raises_no_state_line(tmp_path, capsys, monkeypatch):
    root = make_wiki(tmp_path / "w")
    unrelated = root / "build-output"
    unrelated.mkdir()
    for number in range(200):
        (unrelated / ("file-" + str(number) + ".txt")).write_text(
            "churn\n", encoding="utf-8"
        )

    def churn():
        for number in range(200):
            path = unrelated / ("file-" + str(number) + ".txt")
            if number % 2:
                path.unlink()
            else:
                path.write_text("changed churn\n", encoding="utf-8")
        (root / "raw" / "alpha.txt").write_text(
            "changed raw\n", encoding="utf-8"
        )

    mutate_during_search(monkeypatch, churn)
    code, out, err = search(root, capsys)
    assert code == 0, out + err
    assert "state changed during run" not in out, out
    assert "internal failure" not in err, err


def test_vanishing_unrelated_file_is_not_a_fault(
    tmp_path, capsys, monkeypatch
):
    root = make_wiki(tmp_path / "w")
    unrelated = root / "notes.txt"
    unrelated.write_text("notes\n", encoding="utf-8")
    mutate_during_search(monkeypatch, unrelated.unlink)
    code, out, err = search(root, capsys)
    assert code == 0, out + err
    assert "state changed during run" not in out, out


def test_many_unrelated_files_are_not_walked(tmp_path, capsys, monkeypatch):
    root = make_wiki(tmp_path / "w")
    unrelated = root / "vendor"
    unrelated.mkdir()
    for number in range(20000):
        (unrelated / ("file-" + str(number) + ".txt")).write_text(
            "vendor\n", encoding="utf-8"
        )

    def forbidden_rglob(self, pattern):
        raise AssertionError("search walked the whole root")

    monkeypatch.setattr(pathlib.Path, "rglob", forbidden_rglob)
    code, out, err = search(root, capsys)
    assert code == 0, out + err
    assert "alpha" in out, out


def test_wiki_change_during_search_raises_state_line(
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

    mutate_during_search(monkeypatch, add_page)
    code, out, err = search(root, capsys)
    assert code == 0, out + err
    assert "state changed during run" in out, out
