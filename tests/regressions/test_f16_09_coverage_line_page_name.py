"""Regression: F16-09, the coverage line names its page.

Step 16 fix register item F16-09. The per page coverage lines
in the lint report carried no page name, so a short page could
not be identified from the report. The cured form names the
page on its coverage line.
Broken revision output: 1 failed at pre cure 10c56cb; the per page coverage lines in the lint report carried no page name.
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


SHORT_PAGE = """---
title: Short Page
type: concept
summary: A short page holding one uncited claim.
sources: [alpha-source]
updated: 2026-01-02
---

A short claim stands here with no citation.
"""


def test_lint_coverage_line_names_short_page(tmp_path, capsys):
    root = make_wiki(tmp_path / "w")
    (root / "wiki" / "concepts" / "short-page.md").write_text(SHORT_PAGE, encoding="utf-8")
    index_path = root / "wiki" / "index.md"
    index = index_path.read_text(encoding="utf-8")
    index = index.replace("## Concepts\n", "## Concepts\n- [[short-page]] - A short page holding one uncited claim.\n")
    index_path.write_text(index, encoding="utf-8")
    from brainstew.cli import main

    main(["lint", "--root", str(root)])
    out = capsys.readouterr().out
    coverage_lines = [line for line in out.splitlines() if line.startswith("coverage:")]
    assert any("short-page" in line and "0 of 1" in line for line in coverage_lines), coverage_lines
