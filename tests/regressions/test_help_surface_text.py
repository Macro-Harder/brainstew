"""Help surface text: the four help outputs document the
help flags themselves and the accepted equals, attached,
and option before positional forms, so the usage lines map
the real surface. No version flag stands in the help.
"""

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def help_output(args):
    result = subprocess.run(
        [sys.executable, "-m", "brainstew"] + list(args),
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return result.stdout


def test_general_help_documents_help_flag_and_equals_form():
    text = help_output(["--help"])
    assert "-h, --help" in text
    assert "--root=ROOT" in text
    assert "escape for a root" in text
    assert "junk standing with a help" in text


def test_log_help_documents_attached_and_equals_forms():
    text = help_output(["log", "--help"])
    assert "-h, --help" in text
    assert "-nN" in text
    assert "-n=N" in text
    assert "--op=OP" in text
    assert "--root=ROOT" in text
    assert "any order" in text


def test_lint_help_documents_help_flag_and_equals_form():
    text = help_output(["lint", "--help"])
    assert "-h, --help" in text
    assert "--root=ROOT" in text


def test_search_help_documents_option_before_positional():
    text = help_output(["search", "--help"])
    assert "-h, --help" in text
    assert "--limit=N" in text
    assert "--root=ROOT" in text
    assert "before or after QUERY" in text


def test_no_version_flag_stands_in_help():
    for args in (["--help"], ["log", "--help"], ["lint", "--help"],
                 ["search", "--help"]):
        assert "--version" not in help_output(args)
