"""A page load failure takes a clean named failure form.

When loading a page fails for want of memory, discovery must
not die with no report. The page that failed stands as a
faulted page naming the load failure, later pages stand as
faulted pages that were not loaded, and the page set carries
the named load failure. A lint run over the same wiki prints
its header and the finding, and exits as a command failure.
"""

import os
import pathlib


def page_text(title, kind, sources):
    return (
        "---\n"
        "title: " + title + "\n"
        "type: " + kind + "\n"
        "summary: " + title + " summary stands here.\n"
        "sources: [" + sources + "]\n"
        "updated: 2026-01-02\n"
        "---\n\n"
        + title + " body text stands here.\n"
    )


def make_wiki(root):
    for folder in ("sources", "entities", "concepts", "synthesis"):
        (root / "wiki" / folder).mkdir(parents=True)
    (root / "raw").mkdir(parents=True)
    (root / "raw" / "alpha.txt").write_text("Alpha facts.\n", encoding="utf-8")
    (root / "AGENTS.md").write_text("# Alpha Wiki\n", encoding="utf-8")
    (root / "wiki" / "sources" / "a-page.md").write_text(
        page_text("A Page", "source", "raw/alpha.txt"), encoding="utf-8"
    )
    (root / "wiki" / "sources" / "b-page.md").write_text(
        page_text("B Page", "source", "raw/alpha.txt"), encoding="utf-8"
    )
    (root / "wiki" / "entities" / "c-page.md").write_text(
        page_text("C Page", "entity", "a-page"), encoding="utf-8"
    )
    index = (
        "# Alpha Wiki\n\n## Sources\n"
        "- [[a-page]] - A Page summary stands here.\n"
        "- [[b-page]] - B Page summary stands here.\n\n"
        "## Entities\n- [[c-page]] - C Page summary stands here.\n\n"
        "## Concepts\n\n## Synthesis\n"
    )
    (root / "wiki" / "index.md").write_text(index, encoding="utf-8")
    log = (
        "## [2026-01-02] ingest | Alpha pages created\n"
        "- Created a-page, b-page, and c-page.\n"
    )
    (root / "wiki" / "log.md").write_text(log, encoding="utf-8")
    return root


def fail_b_page_load(monkeypatch, reads):
    # The page read stands behind a guarded open, so the load
    # failure is simulated at the descriptor read for b-page.
    real_open = os.open
    real_read = os.read
    failing_descriptors = set()

    def recording_open(path, flags, *args, **kwargs):
        descriptor = real_open(path, flags, *args, **kwargs)
        name = pathlib.Path(path).name
        if name.endswith(".md"):
            reads.append(name)
        if name == "b-page.md":
            failing_descriptors.add(descriptor)
        return descriptor

    def failing_read(descriptor, count):
        if descriptor in failing_descriptors:
            raise MemoryError("simulated load failure")
        return real_read(descriptor, count)

    monkeypatch.setattr(os, "open", recording_open)
    monkeypatch.setattr(os, "read", failing_read)


def test_load_failure_stands_as_named_faulted_pages(tmp_path, monkeypatch):
    from brainstew.pages import FaultedPage, Read, Unreadable, discover_pages

    root = make_wiki(tmp_path)
    reads = []
    fail_b_page_load(monkeypatch, reads)
    page_set = discover_pages(root)
    by_slug = {page.slug: page for page in page_set.pages}
    assert isinstance(by_slug["a-page"].read_state, Read)
    failed = by_slug["b-page"]
    assert isinstance(failed, FaultedPage)
    assert isinstance(failed.read_state, Unreadable)
    assert "page load failed" in failed.read_state.reason
    assert "out of memory" in failed.read_state.reason
    later = by_slug["c-page"]
    assert isinstance(later, FaultedPage)
    assert isinstance(later.read_state, Unreadable)
    assert "was not loaded" in later.read_state.reason
    assert "c-page.md" not in reads
    assert page_set.load_failure is not None
    assert "page load failed" in page_set.load_failure
    assert page_set.unreadable_count == 2


def test_lint_over_load_failure_prints_header_and_finding(
    tmp_path, monkeypatch, capsys
):
    from brainstew.cli import main

    root = make_wiki(tmp_path)
    fail_b_page_load(monkeypatch, [])
    code = main(["lint", "--root", str(root)])
    captured = capsys.readouterr()
    assert code == 1
    assert "lint" in captured.out.splitlines()[0]
    assert "page load failed" in captured.out
    assert "Traceback" not in captured.out
    assert "Traceback" not in captured.err
