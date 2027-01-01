"""Output failure form: a full or closed output sink ends in
the exit table, with one error line where a line can stand,
no traceback, and no success exit for a report nobody
received. A usage fault keeps its exit code when the error
line itself cannot stand.
"""

import os
import shlex
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def run_dev_full(args, env_extra=None):
    env = dict(os.environ)
    if env_extra:
        env.update(env_extra)
    with open("/dev/full", "wb") as sink:
        return subprocess.run(
            [sys.executable, "-m", "brainstew"] + list(args),
            stdout=sink,
            stderr=subprocess.PIPE,
            text=True,
            cwd=str(REPO_ROOT),
            env=env,
        )


def run_shell(script):
    return subprocess.run(
        ["/bin/bash", "-c", script],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        cwd=str(REPO_ROOT),
    )


def module_cmd(args):
    parts = [shlex.quote(sys.executable), "-m", "brainstew"]
    parts += [shlex.quote(arg) for arg in args]
    return " ".join(parts)


def assert_one_error_line(result, command):
    lines = result.stderr.splitlines()
    assert lines == [f"error: .: {command}: internal failure"], result.stderr
    assert "Traceback" not in result.stderr
    assert "Exception ignored" not in result.stderr


def test_lint_stdout_dev_full():
    result = run_dev_full(["lint", "--root", "."])
    assert result.returncode == 1, result.stderr
    assert_one_error_line(result, "lint")


def test_search_stdout_dev_full():
    result = run_dev_full(["search", "ferry", "--root", "."])
    assert result.returncode == 1, result.stderr
    assert_one_error_line(result, "search")


def test_log_stdout_dev_full():
    result = run_dev_full(["log", "--root", "."])
    assert result.returncode == 1, result.stderr
    assert_one_error_line(result, "log")


def test_general_help_stdout_dev_full():
    result = run_dev_full(["--help"])
    assert result.returncode == 1, result.stderr
    assert_one_error_line(result, "wiki")


def test_lint_help_stdout_dev_full():
    result = run_dev_full(["lint", "--help"])
    assert result.returncode == 1, result.stderr
    assert_one_error_line(result, "lint")


def test_lint_stdout_dev_full_unbuffered():
    result = run_dev_full(
        ["lint", "--root", "."], env_extra={"PYTHONUNBUFFERED": "1"}
    )
    assert result.returncode == 1, result.stderr
    assert_one_error_line(result, "lint")


def test_lint_stdout_closed():
    result = run_shell("exec " + module_cmd(["lint", "--root", "."]) + " >&-")
    assert result.returncode == 1, result.stderr
    assert_one_error_line(result, "lint")


def test_search_stdout_closed():
    result = run_shell(
        "exec " + module_cmd(["search", "ferry", "--root", "."]) + " >&-"
    )
    assert result.returncode == 1, result.stderr
    assert_one_error_line(result, "search")


def test_help_stdout_closed():
    result = run_shell("exec " + module_cmd(["--help"]) + " >&-")
    assert result.returncode == 1, result.stderr
    assert_one_error_line(result, "wiki")


def test_usage_fault_stderr_closed_keeps_exit_2():
    result = run_shell("exec " + module_cmd(["bogus"]) + " 2>&-")
    assert result.returncode == 2, result.stderr
    assert result.stdout == ""


def test_usage_fault_stderr_dev_full_keeps_exit_2():
    with open("/dev/full", "wb") as sink:
        result = subprocess.run(
            [sys.executable, "-m", "brainstew", "bogus"],
            stdout=subprocess.PIPE,
            stderr=sink,
            text=True,
            cwd=str(REPO_ROOT),
        )
    assert result.returncode == 2
    assert result.stdout == ""


def test_lint_both_streams_closed():
    result = run_shell(
        "exec " + module_cmd(["lint", "--root", "."]) + " >&- 2>&-"
    )
    assert result.returncode == 1
    assert result.stdout == ""
