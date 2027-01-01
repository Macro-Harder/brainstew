"""Error line root prefix: the prefix names the root the
user chose, the pre-command --root included, on usage
faults as on every other fault. A fault before any root
stands chosen names the default root.
"""

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def run_cli(args):
    return subprocess.run(
        [sys.executable, "-m", "brainstew"] + list(args),
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
    )


def assert_prefix(args, prefix):
    result = run_cli(args)
    assert result.returncode == 2, result.stdout + result.stderr
    assert result.stdout == ""
    lines = result.stderr.splitlines()
    assert len(lines) == 1, result.stderr
    assert lines[0].startswith(prefix), lines[0]


def test_pre_command_root_prefixes_unknown_command():
    assert_prefix(
        ["--root", "/nonexistent", "bogus"],
        "error: /nonexistent: wiki: usage: unknown command bogus",
    )


def test_pre_command_root_prefixes_repeated_root():
    assert_prefix(
        ["--root", "/chosen", "--root", "/other", "lint"],
        "error: /chosen: wiki: usage: --root given more than once: /other",
    )


def test_pre_command_root_prefixes_missing_value():
    assert_prefix(
        ["--root", "/chosen", "--root", "--strict", "lint"],
        "error: /chosen: wiki: usage: --root value is missing",
    )


def test_pre_command_root_prefixes_command_usage_fault():
    assert_prefix(
        ["--root", "/chosen", "lint", "--bogus"],
        "error: /chosen: lint: usage: unexpected argument --bogus",
    )


def test_pre_command_root_prefixes_no_command():
    assert_prefix(
        ["--root", "/chosen"],
        "error: /chosen: wiki: usage: no command given",
    )


def test_post_command_root_prefixes_later_fault():
    assert_prefix(
        ["--root", "/chosen", "lint", "--root", "/later", "--bogus"],
        "error: /later: lint: usage: unexpected argument --bogus",
    )


def test_default_root_prefixes_fault_before_any_root():
    assert_prefix(
        ["lint", "--bogus"],
        "error: .: lint: usage: unexpected argument --bogus",
    )
