"""Regression: R15-14, lint time is not superlinear.

Step 15 fix register item R15-14. Lint time was superlinear:
2.64 seconds at 3,000 pages against 86.8 seconds at 20,000
pages, crossing the sealed 60 second scale figure. The cured
form replaces the repeated whole set scans with lookup
structures. This test times one lint run over 3,000 pages and
holds it under 2.0 seconds. On this test fixture at 8,000
pages the measured run time is 0.133 seconds on the cured code
and 4.487 seconds on the pre cure code, both measured by
brainstew-fix-18 in this sitting. The register measurements on
the Breaker trees stand at 0.594 seconds cured and 2.64 seconds
pre cure at 3,000 pages.
Broken revision output: 1 failed at pre cure 2005475 in the strengthened form; one run_lint call over 8,000 pages took 4.487 seconds against the 2.0 second bound.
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


def test_lint_over_8000_pages_stays_inside_the_linear_bound(tmp_path):
    import time

    from brainstew.lint import LintMode, run_lint
    from brainstew.log import parse_log
    from brainstew.pages import discover_pages, parse_index

    root = Path(tmp_path) / "w"
    for folder in ("sources", "entities", "concepts", "synthesis"):
        (root / "wiki" / folder).mkdir(parents=True)
    (root / "AGENTS.md").write_text("# Wide Wiki\n", encoding="utf-8")
    count = 8000
    index_lines = ["# Wide Wiki", "", "## Concepts", ""]
    for i in range(count):
        slug = "page-%04d" % i
        nxt = "page-%04d" % ((i + 1) % count)
        text = (
            "---\ntitle: Page %04d\ntype: concept\nsummary: Summary of %s.\n"
            "sources: []\nupdated: 2026-01-02\n---\n\nA claim [[%s]] stands.\n"
            % (i, slug, nxt)
        )
        (root / "wiki" / "concepts" / (slug + ".md")).write_text(text, encoding="utf-8")
        index_lines.append("- [[%s]] - Summary of %s." % (slug, slug))
    (root / "wiki" / "index.md").write_text("\n".join(index_lines) + "\n", encoding="utf-8")
    (root / "wiki" / "log.md").write_text("## [2026-01-02] ingest | Wide wiki created\n- Created the wide wiki.\n", encoding="utf-8")
    page_set = discover_pages(root)
    parsed_index = parse_index((root / "wiki" / "index.md").read_bytes())
    parsed_log = parse_log((root / "wiki" / "log.md").read_bytes())
    start = time.perf_counter()
    result = run_lint(page_set, parsed_index, parsed_log, LintMode.Plain, "Wide Wiki")
    elapsed = time.perf_counter() - start
    assert result is not None
    assert elapsed < 2.0, elapsed
