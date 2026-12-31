"""Regression: R15-05, OR01 tests both limbs of its definition.

Step 15 fix register item R15-05. OR01 fired on a page standing
in the sources lists of other pages while its text asserted it
was not so listed, a condition the code never tested. The cured
form tests the sources limb as well as the link limb.
Broken revision output: 1 failed at pre cure 2005475; OR01 did not fire on the sources limb of its definition.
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


def _page(title, kind, sources, body):
    return (
        "---\ntitle: " + title + "\ntype: " + kind + "\nsummary: Summary of "
        + title + ".\nsources: " + sources + "\nupdated: 2026-01-02\n---\n\n"
        + body
    )


def test_or01_does_not_fire_on_a_page_listed_in_sources(tmp_path):
    from brainstew.lint import LintMode, run_lint
    from brainstew.log import parse_log
    from brainstew.pages import discover_pages, parse_index

    root = make_wiki(tmp_path / "w")
    crossing = _page("Crossing Schedule", "concept", "[]", "A claim [[alpha-source]] stands.\n")
    (root / "wiki" / "concepts" / "crossing-schedule.md").write_text(crossing, encoding="utf-8")
    ferry = _page("Ferry Entity", "entity", "[crossing-schedule]", "See [[alpha-source]] for the source.\n")
    (root / "wiki" / "entities" / "ferry-entity.md").write_text(ferry, encoding="utf-8")
    lonely = _page("Lonely Page", "concept", "[]", "A claim [[alpha-source]] stands.\n")
    (root / "wiki" / "concepts" / "lonely-page.md").write_text(lonely, encoding="utf-8")
    index = (root / "wiki" / "index.md").read_text(encoding="utf-8")
    index = index.replace("## Concepts\n", "## Concepts\n- [[crossing-schedule]] - Summary of Crossing Schedule.\n- [[lonely-page]] - Summary of Lonely Page.\n")
    index = index.replace("## Entities\n", "## Entities\n- [[ferry-entity]] - Summary of Ferry Entity.\n")
    (root / "wiki" / "index.md").write_text(index, encoding="utf-8")
    page_set = discover_pages(root)
    parsed_index = parse_index((root / "wiki" / "index.md").read_bytes())
    parsed_log = parse_log((root / "wiki" / "log.md").read_bytes())
    result = run_lint(page_set, parsed_index, parsed_log, LintMode.Plain, "Alpha Wiki")
    or01_locations = []
    for finding in result.findings:
        if getattr(finding.code, "name", str(finding.code)) == "OR01":
            location = finding.location
            or01_locations.append(str(getattr(location, "slug", location)))
    assert "crossing-schedule" not in or01_locations, or01_locations
    assert "lonely-page" in or01_locations, or01_locations
