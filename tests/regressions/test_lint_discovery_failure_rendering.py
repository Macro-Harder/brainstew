"""Lint renders the discovery failures the page set carries.

When a page folder cannot be listed, discovery records the named
reason, with its path, on the page set. The lint report must
render that reason in its output, not leave it in the data form
only while the report shows a bare skipped count.
"""

import pathlib


def make_wiki(root):
    for folder in ("sources", "entities", "concepts", "synthesis"):
        (root / "wiki" / folder).mkdir(parents=True)
    (root / "raw").mkdir(parents=True)
    (root / "AGENTS.md").write_text("# Alpha Wiki\n", encoding="utf-8")
    (root / "raw" / "alpha.txt").write_text("Alpha facts.\n", encoding="utf-8")
    (root / "wiki" / "index.md").write_text(
        "# Alpha Wiki\n\n## Sources\n\n## Entities\n\n"
        "## Concepts\n\n## Synthesis\n",
        encoding="utf-8",
    )
    (root / "wiki" / "log.md").write_text(
        "## [2026-01-02] lint | Checked the wiki\n"
        "- Ran lint over the wiki.\n",
        encoding="utf-8",
    )
    return root


def test_unlistable_folder_reason_renders_in_lint_output(
    tmp_path, monkeypatch, capsys
):
    from brainstew.cli import main

    root = make_wiki(tmp_path)
    real_iterdir = pathlib.Path.iterdir

    def failing_iterdir(self):
        if self.name == "entities":
            raise PermissionError("listing denied for the test")
        return real_iterdir(self)

    monkeypatch.setattr(pathlib.Path, "iterdir", failing_iterdir)
    code = main(["lint", "--root", str(root)])
    captured = capsys.readouterr()
    lines = captured.out.splitlines()
    rendered = [line for line in lines if "discovery failure:" in line]
    assert len(rendered) == 1, captured.out
    assert "could not be listed" in rendered[0]
    assert str(root / "wiki" / "entities") in rendered[0]
    assert "listing denied for the test" in rendered[0]
    assert lines[-1].startswith("lint: ")
    assert code in (0, 1)


def test_discovery_failure_lines_form():
    from brainstew.lint import discovery_failure_lines
    from brainstew.pages import PageSet

    page_set = PageSet(
        pages=(),
        skipped=(),
        stray=(),
        stray_markdown_count=0,
        stray_other_count=0,
        unreadable_count=0,
        skipped_count=0,
        schema_name="Alpha Wiki",
        discovery_failures=(
            "the schema file state could not be read: "
            "/wiki/AGENTS.md: state denied for the test",
        ),
    )
    assert discovery_failure_lines(page_set) == (
        "discovery failure: the schema file state could not be "
        "read: /wiki/AGENTS.md: state denied for the test",
    )


def test_no_discovery_failure_no_line(tmp_path, capsys):
    from brainstew.cli import main

    root = make_wiki(tmp_path)
    main(["lint", "--root", str(root)])
    captured = capsys.readouterr()
    assert "discovery failure:" not in captured.out
