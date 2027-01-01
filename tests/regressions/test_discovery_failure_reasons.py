"""Discovery records the reason when a read step fails.

A page folder that cannot be listed and a schema file whose
state cannot be read are failures with a cause. Discovery must
record that cause in a named failure form on the page set, not
drop it and leave only a bare skipped path or a silent gap in
the recorded file states.
"""

import os
import pathlib


def make_wiki(root):
    for folder in ("sources", "entities", "concepts", "synthesis"):
        (root / "wiki" / folder).mkdir(parents=True)
    (root / "AGENTS.md").write_text("# Alpha Wiki\n", encoding="utf-8")
    return root


def test_unlistable_page_folder_records_its_reason(tmp_path, monkeypatch):
    from brainstew.pages import discover_pages

    root = make_wiki(tmp_path)
    real_iterdir = pathlib.Path.iterdir

    def failing_iterdir(self):
        if self.name == "entities":
            raise PermissionError("listing denied for the test")
        return real_iterdir(self)

    monkeypatch.setattr(pathlib.Path, "iterdir", failing_iterdir)
    page_set = discover_pages(root)
    assert any("entities" in item for item in page_set.skipped)
    failures = page_set.discovery_failures
    assert len(failures) == 1
    assert "entities" in failures[0]
    assert "could not be listed" in failures[0]
    assert "listing denied for the test" in failures[0]


def test_unstatable_schema_file_records_its_reason(tmp_path, monkeypatch):
    from brainstew.pages import discover_pages

    root = make_wiki(tmp_path)
    real_open = os.open

    def failing_open(path, flags, *args, **kwargs):
        if pathlib.Path(path).name == "AGENTS.md":
            raise OSError("state denied for the test")
        return real_open(path, flags, *args, **kwargs)

    monkeypatch.setattr(os, "open", failing_open)
    page_set = discover_pages(root)
    # The name and the recorded state now come from the one
    # guarded open, so a schema that cannot be opened stands
    # with no name and its reason recorded, never a silent gap.
    assert page_set.schema_name == ""
    assert page_set.schema_failure
    assert "state denied for the test" in page_set.schema_failure
    failures = page_set.discovery_failures
    assert len(failures) == 1
    assert "AGENTS.md" in failures[0]
    assert "state denied for the test" in failures[0]
