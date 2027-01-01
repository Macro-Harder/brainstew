"""A zero count log read states that it parsed nothing.

The zero count form returns the header at exit 0 and reads no
entries, even where the log file is malformed. Its output must
say so plainly, so it cannot be read as a health check that
parsed the whole file. A nonzero read over the same malformed
log still reports the fault at exit 1.
"""

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def make_wiki(root):
    (root / "wiki").mkdir(parents=True)
    (root / "AGENTS.md").write_text("# Alpha Wiki\n", encoding="utf-8")
    (root / "wiki" / "index.md").write_text(
        "# Alpha Wiki\n\n## Sources\n\n## Entities\n"
        "\n## Concepts\n\n## Synthesis\n",
        encoding="utf-8",
    )
    (root / "wiki" / "log.md").write_text(
        "## not a valid log heading\n- Broken entry.\n",
        encoding="utf-8",
    )
    return root


def run_log(root, *args):
    return subprocess.run(
        [sys.executable, "-m", "brainstew", "--root", str(root), "log"]
        + list(args),
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
    )


def test_zero_count_states_no_entries_were_read_or_parsed(tmp_path):
    root = make_wiki(tmp_path / "w")
    result = run_log(root, "-n", "0")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "returned: 0" in result.stdout
    assert (
        "log: -n 0 reads and parses no entries; "
        "the whole log file was not parsed" in result.stdout
    ), result.stdout


def test_nonzero_count_over_same_malformed_log_still_fails(tmp_path):
    root = make_wiki(tmp_path / "w")
    result = run_log(root, "-n", "2")
    assert result.returncode == 1, result.stdout + result.stderr
    assert "LG01" in result.stdout
