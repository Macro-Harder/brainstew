"""The empty query fault line shows the rejected query.

A query holding no term is a usage fault at exit 2. The fault
line renders the query in quoted form, so an empty query, a
whitespace only query, and a punctuation only query are each
visible instead of standing as padding. Escaping still holds:
no raw control character reaches the output.
"""

import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]


def make_wiki(root):
    (root / "wiki").mkdir(parents=True)
    (root / "AGENTS.md").write_text("# Alpha Wiki\n", encoding="utf-8")
    (root / "wiki" / "index.md").write_text(
        "# Alpha Wiki\n\n## Sources\n\n## Entities\n"
        "\n## Concepts\n\n## Synthesis\n",
        encoding="utf-8",
    )
    (root / "wiki" / "log.md").write_text("", encoding="utf-8")
    return root


@pytest.mark.parametrize(
    "query,shown",
    [("", "''"), ("   ", "'   '"), ("...", "'...'"), ("\n", "'\\n'")],
    ids=["empty", "whitespace", "punctuation", "newline"],
)
def test_empty_query_is_rendered_legibly(tmp_path, query, shown):
    root = make_wiki(tmp_path / "w")
    result = subprocess.run(
        [sys.executable, "-m", "brainstew", "--root", str(root),
         "search", query],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
    )
    assert result.returncode == 2, result.stdout + result.stderr
    assert "query " + shown + " holds no term" in result.stderr, result.stderr
    assert len(result.stderr.splitlines()) == 1, result.stderr
