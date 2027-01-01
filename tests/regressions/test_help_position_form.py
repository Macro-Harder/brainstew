"""Help form: help is one uniform form across commands and
positions. A help flag among otherwise valid arguments
prints the help for that command and runs nothing, in any
position. Junk standing with a help flag is never silently
swallowed: it draws the same usage fault it draws without
the help flag.
"""

import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]


def run_cli(args):
    return subprocess.run(
        [sys.executable, "-m", "brainstew"] + list(args),
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
    )


HELP_CASES = [
    (["--help"], "usage: wiki"),
    (["-h"], "usage: wiki"),
    (["--root", ".", "--help"], "usage: wiki"),
    (["lint", "--help"], "usage: wiki lint"),
    (["lint", "-h"], "usage: wiki lint"),
    (["search", "-h"], "usage: wiki search"),
    (["log", "--help"], "usage: wiki log"),
    (["--root", ".", "lint", "--help"], "usage: wiki lint"),
    (["lint", "--strict", "--help"], "usage: wiki lint"),
    (["lint", "--root", ".", "--help"], "usage: wiki lint"),
    (["lint", "--help", "--strict"], "usage: wiki lint"),
    (["search", "ferry", "--help"], "usage: wiki search"),
    (["search", "--help", "ferry"], "usage: wiki search"),
    (["search", "--limit", "2", "--help"], "usage: wiki search"),
    (["log", "-n", "2", "--help"], "usage: wiki log"),
    (["log", "--help", "--op", "ingest"], "usage: wiki log"),
]

JUNK_CASES = [
    ["--help", "bogus"],
    ["--help", "lint"],
    ["lint", "--help", "--bogus"],
    ["lint", "-h", "extra"],
    ["lint", "--bogus", "--help"],
    ["bogus", "--help"],
    ["search", "ferry", "--help", "extra"],
    ["search", "--help", "ferry", "extra"],
    ["lint", "--root", "--help"],
    ["search", "--limit", "--help"],
    ["log", "--op", "bogus", "--help"],
    ["lint", "--root", ".", "--root", ".", "--help"],
]


@pytest.mark.parametrize("args,usage", HELP_CASES)
def test_help_among_valid_arguments(args, usage):
    result = run_cli(args)
    assert result.returncode == 0, result.stdout + result.stderr
    assert usage in result.stdout
    assert result.stderr == ""


@pytest.mark.parametrize("args", JUNK_CASES)
def test_junk_with_help_is_a_usage_fault(args):
    result = run_cli(args)
    assert result.returncode == 2, result.stdout + result.stderr
    assert result.stdout == ""
    assert len(result.stderr.splitlines()) == 1, result.stderr
