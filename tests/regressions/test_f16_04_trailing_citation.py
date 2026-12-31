"""Regression: F16-04, a citation after the full stop does not count.

Step 16 fix register item F16-04. A citation placed after the
full stop was counted as cited, against the schema teaching
that this form does not count. The cured form reports the
citation finding and counts the claim as uncited.
Broken revision output: 1 failed at pre cure 0499f65; a citation placed after the full stop was counted as cited.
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


MARKET_PAGE = """---
title: Market Note
type: concept
summary: Summary of market-note.
sources: [alpha-source]
updated: 2026-01-02
---

The harbor market sells flowers. [[alpha-source]]
"""


def test_trailing_citation_does_not_count(tmp_path):
    from brainstew.lint import LintMode, run_lint
    from brainstew.log import parse_log
    from brainstew.pages import discover_pages, parse_index

    root = make_wiki(tmp_path / "w")
    (root / "wiki" / "concepts" / "market-note.md").write_text(MARKET_PAGE, encoding="utf-8")
    page_set = discover_pages(root)
    parsed_index = parse_index((root / "wiki" / "index.md").read_bytes())
    parsed_log = parse_log((root / "wiki" / "log.md").read_bytes())
    result = run_lint(page_set, parsed_index, parsed_log, LintMode.Plain, "Alpha Wiki")
    per_page = {entry.slug: (entry.cited, entry.counted) for entry in result.coverage.per_page}
    assert per_page["market-note"] == (0, 1), per_page
    codes = [getattr(f.code, "name", str(f.code)) for f in result.findings]
    assert "CV01" in codes, codes
