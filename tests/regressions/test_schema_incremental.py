"""Regression tests: the schema name read is bounded in memory
by the title line, not by the whole schema file. A large schema
with its title on the first line reads its name without holding
the whole file and its whole text in memory at once. No size
ceiling value is stated or enforced here."""

import tracemalloc


def make_root(root):
    wiki = root / "wiki"
    wiki.mkdir(parents=True, exist_ok=True)
    (wiki / "index.md").write_text("# Test Wiki\n", encoding="utf-8")
    (wiki / "log.md").write_text("", encoding="utf-8")
    return root


def test_large_schema_reads_name_without_holding_whole_file(tmp_path):
    from brainstew.pages import discover_pages

    root = make_root(tmp_path / "kit")
    junk_line = "junk that is not the title line at all\n"
    with open(root / "AGENTS.md", "w", encoding="utf-8") as handle:
        handle.write("# Test Wiki\n")
        for _ in range(200000):
            handle.write(junk_line)
    tracemalloc.start()
    try:
        page_set = discover_pages(root)
        _current, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert page_set.schema_name == "Test Wiki"
    assert page_set.schema_failure is None
    assert peak < 1000000


def test_schema_title_forms_still_read(tmp_path):
    from brainstew.pages import discover_pages

    root = make_root(tmp_path / "kit")
    (root / "AGENTS.md").write_bytes(b"\xef\xbb\xbf# Test Wiki\r\nBody.\r\n")
    page_set = discover_pages(root)
    assert page_set.schema_name == "Test Wiki"
    assert page_set.schema_failure is None
    (root / "AGENTS.md").write_text("# Only Line", encoding="utf-8")
    page_set = discover_pages(root)
    assert page_set.schema_name == "Only Line"
    (root / "AGENTS.md").write_text("", encoding="utf-8")
    page_set = discover_pages(root)
    assert page_set.schema_name == ""
    assert page_set.schema_failure is None


def test_schema_state_stands_from_the_read_file(tmp_path):
    from brainstew.pages import discover_pages, state_changed_during_run

    root = make_root(tmp_path / "kit")
    (root / "AGENTS.md").write_text("# Test Wiki\n", encoding="utf-8")
    page_set = discover_pages(root)
    assert any(
        str(entry[0]).endswith("AGENTS.md") for entry in page_set.file_states
    )
    assert state_changed_during_run(page_set) is False
    with open(root / "AGENTS.md", "a", encoding="utf-8") as handle:
        handle.write("A later line.\n")
    assert state_changed_during_run(page_set) is True
