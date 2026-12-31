"""Regression: R15-10, a FIFO in a page folder does not hang.

Step 15 fix register item R15-10. A FIFO in a page folder hung
lint and search indefinitely with no output. The cured form
treats a non regular file in the recorded skipped or unreadable
form the brief provides, and no command hangs on it.
Broken revision output: 1 failed in 10.08s at pre cure 95df743, the test timeout form of the hang; a FIFO in a page folder hung lint and search with no output.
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


def test_fifo_in_a_page_folder_is_reported_not_hung(tmp_path):
    import os

    root = make_wiki(tmp_path / "w")
    os.mkfifo(root / "wiki" / "concepts" / "zz-fifo.md")
    code = (
        "import sys\n"
        "from brainstew.pages import discover_pages\n"
        "page_set = discover_pages(sys.argv[1])\n"
        "for page in page_set.pages:\n"
        "    print(page.slug, type(page.read_state).__name__)\n"
        "print('unreadable:', page_set.unreadable_count)\n"
    )
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO_ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    try:
        run = subprocess.run(
            [sys.executable, "-c", code, str(root)],
            capture_output=True, text=True, timeout=10, env=env,
        )
    except subprocess.TimeoutExpired:
        raise AssertionError("discovery hung on a FIFO page file")
    assert run.returncode == 0, run.stderr
    assert "zz-fifo" in run.stdout
    assert "unreadable: 1" in run.stdout
