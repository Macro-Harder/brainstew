"""Regression: R15-13, a byte order mark stands accepted.

Step 15 fix register item R15-13. A BOM broke the log grammar
and the schema title reading, though pages and the index accept
a BOM. The cured form accepts a BOM in both places.
Broken revision output: 2 failed at pre cure 31d761f; a BOM broke the log grammar and the schema title reading.
"""

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

SOURCE_PAGE = """---
title: Alpha Source
type: source
summary: Alpha facts stand in one short source page.
sources: [raw/alpha.txt]
updated: 2026-01-02
---

The alpha facts are recorded in raw/alpha.txt for checking. The page that draws on them stands at [[alpha-entity]].
"""

ENTITY_PAGE = """---
title: Alpha Entity
type: entity
summary: The entity page draws on the alpha source page.
sources: [alpha-source]
updated: 2026-01-02
---

The entity draws on [[alpha-source]] for its facts.
"""

LOG_TEXT = """## [2026-01-02] ingest | Alpha pages created
- Created alpha-source from raw/alpha.txt.
- Created alpha-entity and updated wiki/index.md.
"""


def make_wiki(root, log_text=LOG_TEXT):
    root = Path(root)
    for folder in ("sources", "entities", "concepts", "synthesis"):
        (root / "wiki" / folder).mkdir(parents=True)
    (root / "raw").mkdir(parents=True)
    (root / "AGENTS.md").write_text("# Alpha Wiki\n", encoding="utf-8")
    (root / "raw" / "alpha.txt").write_text("Alpha facts.\n", encoding="utf-8")
    (root / "wiki" / "sources" / "alpha-source.md").write_text(SOURCE_PAGE, encoding="utf-8")
    (root / "wiki" / "entities" / "alpha-entity.md").write_text(ENTITY_PAGE, encoding="utf-8")
    index = "# Alpha Wiki\n\n## Sources\n- [[alpha-source]] - Alpha facts stand in one short source page.\n\n## Entities\n- [[alpha-entity]] - The entity page draws on the alpha source page.\n\n## Concepts\n\n## Synthesis\n"
    (root / "wiki" / "index.md").write_text(index, encoding="utf-8")
    (root / "wiki" / "log.md").write_text(log_text, encoding="utf-8")
    return root


def run_cli(args, root):
    return subprocess.run(
        [sys.executable, "-m", "brainstew"] + list(args) + ["--root", str(root)],
        capture_output=True, text=True, cwd=str(REPO_ROOT),
    )


def test_bom_log_returns_its_entries(tmp_path):
    root = make_wiki(tmp_path / "w")
    (root / "wiki" / "log.md").write_bytes(b"\xef\xbb\xbf" + LOG_TEXT.encode("utf-8"))
    result = run_cli(["log"], root)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "returned: 1" in result.stdout


def test_bom_schema_title_reads_as_its_plain_form(tmp_path):
    from brainstew.pages import discover_pages

    root = make_wiki(tmp_path / "w")
    (root / "AGENTS.md").write_bytes(b"\xef\xbb\xbf# Alpha Wiki\n")
    page_set = discover_pages(root)
    assert page_set.schema_name == "Alpha Wiki"
    assert page_set.schema_failure is None
