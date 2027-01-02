"""Regression: a directory standing in place of a tying file.

A directory standing
in place of wiki/log.md was reported as a missing tying file by
the log command and by lint. The fault that stands is that the
tying path is not a regular file, which stands as a
refusal ground in its not a regular file form: the refusal names
the file and the ground.
"""

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def make_wiki(root):
    root = Path(root)
    (root / "wiki").mkdir(parents=True)
    (root / "AGENTS.md").write_text("# Alpha Wiki\n", encoding="utf-8")
    (root / "wiki" / "index.md").write_text("# Alpha Wiki\n", encoding="utf-8")
    (root / "wiki" / "log.md").mkdir()
    return root


def run_cli(args, root):
    return subprocess.run(
        [sys.executable, "-m", "brainstew"] + list(args) + ["--root", str(root)],
        capture_output=True, text=True, cwd=str(REPO_ROOT),
    )


def test_directory_at_log_path_is_refused_as_not_a_regular_file(tmp_path):
    from brainstew.pages import resolve_root

    root = make_wiki(tmp_path / "w")
    result = resolve_root(root)
    assert type(result).__name__ == "Refused", result
    assert result.reason.value == "log file is not a regular file", result.reason


def test_directory_at_log_path_log_command_reports_the_standing_fault(tmp_path):
    root = make_wiki(tmp_path / "w")
    result = run_cli(["log"], root)
    assert result.returncode == 2, result.stdout + result.stderr
    assert "log file is not a regular file" in result.stderr
    assert "missing tying file" not in result.stderr


def test_directory_at_log_path_lint_reports_the_standing_fault(tmp_path):
    root = make_wiki(tmp_path / "w")
    result = run_cli(["lint"], root)
    assert result.returncode == 2, result.stdout + result.stderr
    assert "log file is not a regular file" in result.stderr
    assert "missing tying file" not in result.stdout + result.stderr
