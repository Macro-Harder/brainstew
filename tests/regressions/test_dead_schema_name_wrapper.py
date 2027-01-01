"""Page discovery carries no dead schema name wrapper.

The schema name read returns the name and a failure text
together. A second helper that drops the failure text and has
no caller is dead code and a second home for the same fact.
Discovery must keep reporting the schema name through the one
live read.
"""

import ast
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_no_dead_schema_name_wrapper_stands():
    tree = ast.parse(
        (REPO_ROOT / "brainstew" / "pages.py").read_text(encoding="utf-8")
    )
    defined = {
        node.name
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef)
    }
    assert "_schema_name" not in defined
    assert "_schema_name_read" in defined


def test_discovery_still_reports_the_schema_name(tmp_path):
    from brainstew.pages import discover_pages

    for folder in ("sources", "entities", "concepts", "synthesis"):
        (tmp_path / "wiki" / folder).mkdir(parents=True)
    (tmp_path / "AGENTS.md").write_text("# Alpha Wiki\n", encoding="utf-8")
    page_set = discover_pages(tmp_path)
    assert page_set.schema_name == "Alpha Wiki"
    assert page_set.schema_failure is None
