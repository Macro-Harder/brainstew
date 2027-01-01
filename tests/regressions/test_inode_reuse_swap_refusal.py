"""A swap reusing the deleted file inode is refused by name.

The harder swap form deletes the checked file first, then
creates an outside file and hard links it into place. Where the
filesystem hands the new file the deleted file inode number, a
device and inode pair alone cannot tell the two apart, so the
recorded identity of a regular file also carries its change
time and link count. The outside content is never read, the
refusal names the file, and a file that stands hard linked from
the start still reads, because its recorded identity carries
the link count it stands with.
"""

import os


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


def delete_create_hardlink(target, outside, text):
    """The harder swap: delete first, then create, then link in."""
    target.unlink()
    outside.write_text(text, encoding="utf-8")
    os.link(outside, target)


def test_regular_file_identity_changes_when_a_hard_link_is_made(tmp_path):
    from brainstew.pages import identity_of

    target = tmp_path / "alpha.md"
    target.write_text("alpha\n", encoding="utf-8")
    before = identity_of(target)
    os.link(target, tmp_path / "alpha-link.md")
    after = identity_of(target)
    assert before is not None and after is not None
    assert before[:2] == after[:2]
    assert before != after


def test_directory_identity_stands_through_unrelated_churn(tmp_path):
    from brainstew.pages import identity_of

    folder = tmp_path / "wiki"
    folder.mkdir()
    before = identity_of(folder)
    (folder / "unrelated.txt").write_text("churn\n", encoding="utf-8")
    (folder / "unrelated.txt").unlink()
    assert identity_of(folder) == before


def test_page_delete_create_hardlink_swap_is_refused(tmp_path, monkeypatch):
    import brainstew.pages as pages_module

    root = make_wiki(tmp_path / "w")
    target = root / "wiki" / "sources" / "alpha.md"
    outside = tmp_path / "outside-alpha.md"
    real_snapshot = pages_module.wiki_state_snapshot
    swapped = []

    def swapping_snapshot(path, defer_page_digests=False):
        snapshot = real_snapshot(path, defer_page_digests=defer_page_digests)
        if not swapped:
            swapped.append(True)
            delete_create_hardlink(
                target,
                outside,
                "---\ntitle: Alpha\ntype: source\n"
                "summary: Outside summary marker.\n"
                "sources: [raw/alpha.txt]\nupdated: 2026-01-02\n---\n"
                "Outside body.\n",
            )
        return snapshot

    monkeypatch.setattr(
        pages_module, "wiki_state_snapshot", swapping_snapshot
    )
    page_set = pages_module.discover_pages(root)
    summaries = [getattr(page, "summary", "") for page in page_set.pages]
    assert "Outside summary marker." not in summaries
    reasons = [
        getattr(getattr(page, "read_state", None), "reason", "")
        for page in page_set.pages
        if page.slug == "alpha"
    ]
    assert reasons and "swapped" in reasons[0], reasons


def test_schema_delete_create_hardlink_swap_is_refused(
    tmp_path, monkeypatch
):
    import brainstew.pages as pages_module

    root = make_wiki(tmp_path / "w")
    target = root / "AGENTS.md"
    outside = tmp_path / "outside-agents.md"
    real_snapshot = pages_module.wiki_state_snapshot
    swapped = []

    def swapping_snapshot(path, defer_page_digests=False):
        snapshot = real_snapshot(path, defer_page_digests=defer_page_digests)
        if not swapped:
            swapped.append(True)
            delete_create_hardlink(target, outside, "# Outside Wiki\n")
        return snapshot

    monkeypatch.setattr(
        pages_module, "wiki_state_snapshot", swapping_snapshot
    )
    page_set = pages_module.discover_pages(root)
    assert page_set.schema_name != "Outside Wiki"
    assert page_set.schema_failure is not None
    assert "schema" in page_set.schema_failure


def test_log_delete_create_hardlink_swap_is_refused(
    tmp_path, capsys, monkeypatch
):
    import brainstew.cli as cli_module

    root = make_wiki(tmp_path / "w")
    target = root / "wiki" / "log.md"
    outside = tmp_path / "outside-log.md"
    real_snapshot = cli_module.file_state_snapshot
    swapped = []

    def swapping_snapshot(path):
        snapshot = real_snapshot(path)
        if not swapped:
            swapped.append(True)
            delete_create_hardlink(
                target,
                outside,
                "## [2026-01-03] lint | Outside entry marker\n"
                "- Outside body.\n",
            )
        return snapshot

    monkeypatch.setattr(
        cli_module, "file_state_snapshot", swapping_snapshot
    )
    code = cli_module.main(["log", "--root", str(root), "-n", "5"])
    captured = capsys.readouterr()
    assert code == 1, captured.out + captured.err
    assert "Outside entry marker" not in captured.out
    assert "log" in captured.err and "swapped" in captured.err


def test_index_delete_create_hardlink_swap_is_refused(
    tmp_path, capsys, monkeypatch
):
    import brainstew.cli as cli_module

    root = make_wiki(tmp_path / "w")
    target = root / "wiki" / "index.md"
    outside = tmp_path / "outside-index.md"
    real_discover = cli_module.discover_pages

    def swapping_discover(path):
        page_set = real_discover(path)
        delete_create_hardlink(target, outside, "# Outside Wiki\n")
        return page_set

    monkeypatch.setattr(cli_module, "discover_pages", swapping_discover)
    code = cli_module.main(["lint", "--root", str(root)])
    captured = capsys.readouterr()
    assert code == 1, captured.out + captured.err
    assert "Outside Wiki" not in captured.out
    assert "index" in captured.err and "swapped" in captured.err
    assert "state changed during run" in captured.out


def test_page_hard_linked_from_the_start_still_reads(tmp_path):
    import brainstew.pages as pages_module

    root = make_wiki(tmp_path / "w")
    target = root / "wiki" / "sources" / "alpha.md"
    os.link(target, tmp_path / "alpha-link.md")
    page_set = pages_module.discover_pages(root)
    summaries = [getattr(page, "summary", "") for page in page_set.pages]
    assert "Alpha summary." in summaries
