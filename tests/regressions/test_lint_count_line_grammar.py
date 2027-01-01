"""The final lint count line uses singular and plural forms.

One error reads as one error and one warning as one warning.
Zero and larger counts keep the plural form, and the counts
themselves do not change.
"""

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_count_line_forms():
    from brainstew.lint import count_line

    assert count_line(0, 0) == "lint: 0 errors, 0 warnings"
    assert count_line(1, 1) == "lint: 1 error, 1 warning"
    assert count_line(1, 0) == "lint: 1 error, 0 warnings"
    assert count_line(0, 1) == "lint: 0 errors, 1 warning"
    assert count_line(2, 3) == "lint: 2 errors, 3 warnings"


def test_count_line_singular_in_cli_output(tmp_path):
    root = tmp_path / "w"
    (root / "wiki").mkdir(parents=True)
    (root / "AGENTS.md").write_text("# Alpha Wiki\n", encoding="utf-8")
    (root / "wiki" / "log.md").write_text("", encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "-m", "brainstew", "--root", str(root), "lint"],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
    )
    assert result.returncode == 1, result.stdout + result.stderr
    assert "lint: 1 error, 0 warnings" in result.stdout, result.stdout
