"""Regression: F16-01, TY01 on a faulted page, from declared type.

Step 16 fix register item F16-01, DQ-TY01 Route A form 1. A
faulted page lost its declared type, so TY01 could not fire on
it. The cured form carries declared_type onto the FaultedPage
form and lint compares it against the folder type.
Broken revision output: 1 failed at pre cure 61d2e7f; a faulted page lost its declared type, so TY01 could not fire on it.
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


FAULTED_PAGE = """---
title: River Source
type: entity
summary: Summary of river-source.
sources: [raw/river.txt]
updated: 2026-01-02
---

See [[alpha-entity]] for the entity.
"""


def test_ty01_fires_on_a_faulted_page(tmp_path):
    root = make_wiki(tmp_path / "w")
    (root / "wiki" / "sources" / "river-source.md").write_text(FAULTED_PAGE, encoding="utf-8")
    result = run_cli(["lint"], root)
    assert "TY01" in result.stdout, result.stdout + result.stderr
