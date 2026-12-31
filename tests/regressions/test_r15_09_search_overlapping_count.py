"""Regression: R15-09, search counts overlapping occurrences.

Step 15 fix register item R15-09. Search occurrence counting
used a non overlapping string count, so the term aa in the text
aaa counted once per field. The cured form follows the brief
section 5.8 overlapping reading: the measured case scores 12.
Broken revision output: 1 failed at pre cure c16cd75; the term aa in the text aaa counted once per field, not in the overlapping form.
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


OVERLAP_PAGE = """---
title: Plain Title
type: concept
summary: aaa
sources: []
updated: 2026-01-02
---

aaa
"""


def test_overlapping_occurrences_score_twelve(tmp_path):
    root = make_wiki(tmp_path / "w")
    (root / "wiki" / "concepts" / "overlap-page.md").write_text(OVERLAP_PAGE, encoding="utf-8")
    result = run_cli(["search", "aa"], root)
    assert result.returncode == 0, result.stdout + result.stderr
    hit_lines = [line for line in result.stdout.splitlines() if line.startswith("overlap-page |")]
    assert hit_lines, result.stdout
    assert "score: 12" in hit_lines[0], hit_lines
