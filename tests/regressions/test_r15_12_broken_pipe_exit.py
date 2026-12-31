"""Regression: R15-12, closing stdout early gives no exception.

Step 15 fix register item R15-12. Closing stdout early returned
exit 120 with a BrokenPipeError exception report on stderr, for
all three commands, against the brief exit table of 0, 1, 2 only.
The cured form produces no exception report and an exit code
from the brief table.
Broken revision output: 1 failed at pre cure 37a3070; closing stdout early returned exit 120 with a BrokenPipeError exception report on stderr, for all three commands.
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


def test_broken_pipe_no_exception_report(tmp_path):
    root = make_wiki(tmp_path / "w")
    proc = subprocess.Popen(
        [sys.executable, "-m", "brainstew", "--root", str(root), "lint"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=str(REPO_ROOT),
    )
    assert proc.stdout is not None
    proc.stdout.close()
    assert proc.stderr is not None
    stderr = proc.stderr.read().decode("utf-8")
    code = proc.wait()
    assert code in (0, 1, 2), code
    assert "BrokenPipeError" not in stderr
    assert "Exception ignored" not in stderr
    assert "Traceback" not in stderr
