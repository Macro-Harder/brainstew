"""Valued option form: a valued option followed by a flag in
space form is a usage fault naming the missing value. The
equals form stands as the escape for a flag named root, and
a negative number still draws its own fault.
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


def assert_missing_value(args, option):
    result = run_cli(args)
    assert result.returncode == 2, result.stdout + result.stderr
    assert result.stdout == ""
    lines = result.stderr.splitlines()
    assert len(lines) == 1, result.stderr
    assert f"{option} value is missing" in lines[0], lines[0]
    assert "no wiki directory" not in lines[0]


def test_lint_root_followed_by_strict_flag():
    assert_missing_value(["lint", "--root", "--strict"], "--root")


def test_pre_command_root_followed_by_flag():
    assert_missing_value(["--root", "--strict", "lint"], "--root")


def test_search_limit_followed_by_flag():
    assert_missing_value(
        ["search", "ferry", "--limit", "--root", "."], "--limit"
    )


def test_log_count_followed_by_flag():
    assert_missing_value(["log", "-n", "--op", "ingest"], "-n")


def test_log_op_followed_by_flag():
    assert_missing_value(["log", "--op", "--root", "."], "--op")


def test_repeated_root_followed_by_flag_names_missing_value():
    assert_missing_value(
        ["lint", "--root", ".", "--root", "--strict"], "--root"
    )


def test_equals_form_is_escape_for_flag_named_root():
    result = run_cli(["lint", "--root=--strict"])
    assert result.returncode == 2, result.stdout + result.stderr
    assert "--strict" in result.stderr
    assert "value is missing" not in result.stderr


def test_negative_count_keeps_its_own_fault():
    result = run_cli(["log", "-n", "-1", "--root", "."])
    assert result.returncode == 2, result.stdout + result.stderr
    assert "must not be negative" in result.stderr


def test_negative_limit_keeps_its_own_fault():
    result = run_cli(["search", "ferry", "--limit", "-1", "--root", "."])
    assert result.returncode == 2, result.stdout + result.stderr
    assert "must not be negative" in result.stderr
