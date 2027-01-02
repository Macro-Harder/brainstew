"""Regression tests: a recorded schema identity is never discarded.

Where the schema identity stands recorded from the state snapshot
and the schema file is swapped in the window, the read refuses by
name even where a fresh link state read fails. Where the schema
file stands unchanged, a failing link state read does not block
the read, because the guarded open checks the recorded identity
against the opened file itself.
"""

import os
import pathlib


def make_schema(root, title):
    root.mkdir(parents=True, exist_ok=True)
    schema = root / "AGENTS.md"
    schema.write_text("# " + title + "\n", encoding="utf-8")
    return schema


def fail_lstat_for(monkeypatch, schema):
    original_lstat = os.lstat

    def patched_lstat(path, *args, **kwargs):
        if pathlib.Path(path) == schema:
            raise PermissionError(13, "Permission denied", str(schema))
        return original_lstat(path, *args, **kwargs)

    monkeypatch.setattr(os, "lstat", patched_lstat)


def test_swapped_schema_refused_where_lstat_fails(tmp_path, monkeypatch):
    from brainstew.pages import _schema_name_read, identity_of

    root = tmp_path / "kit"
    schema = make_schema(root, "Recorded Name")
    recorded = identity_of(schema)
    assert recorded is not None
    outside = tmp_path / "outside-schema.md"
    outside.write_text("# Outside Name\n", encoding="utf-8")
    schema.unlink()
    os.link(outside, schema)
    fail_lstat_for(monkeypatch, schema)

    name, failure, state = _schema_name_read(root, recorded)

    assert name == ""
    assert failure is not None
    assert "changed between check and read" in failure
    assert state is None


def test_unchanged_schema_reads_where_lstat_fails(tmp_path, monkeypatch):
    from brainstew.pages import _schema_name_read, identity_of

    root = tmp_path / "kit"
    schema = make_schema(root, "Recorded Name")
    recorded = identity_of(schema)
    assert recorded is not None
    fail_lstat_for(monkeypatch, schema)

    name, failure, state = _schema_name_read(root, recorded)

    assert name == "Recorded Name"
    assert failure is None
    assert state is not None
