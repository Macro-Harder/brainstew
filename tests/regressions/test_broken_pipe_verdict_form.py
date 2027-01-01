"""Broken pipe form: a pipe that breaks during printing
returns the run own verdict code. A successful large search
previewed through a closing pipe does not exit as no hits,
and no exception report stands on stderr.
"""

import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

PAGE = """---
title: Ferry Page {number}
type: concept
summary: {summary}
sources: [ferry-source]
updated: 2026-01-02
---

The ferry page body stands here.
"""


def make_many_hit_wiki(root, count=800):
    root = Path(root)
    for folder in ("sources", "entities", "concepts", "synthesis"):
        (root / "wiki" / folder).mkdir(parents=True)
    (root / "raw").mkdir(parents=True)
    (root / "AGENTS.md").write_text("# Ferry Wiki\n", encoding="utf-8")
    (root / "raw" / "ferry.txt").write_text("Ferry.\n", encoding="utf-8")
    summary = "ferry " * 40
    for number in range(count):
        page = PAGE.format(number=number, summary=summary.strip())
        name = f"ferry-page-{number:04d}.md"
        (root / "wiki" / "concepts" / name).write_text(page, encoding="utf-8")
    (root / "wiki" / "index.md").write_text("# Ferry Wiki\n", encoding="utf-8")
    log_lines = []
    for number in range(3000):
        log_lines.append(f"## [2026-01-02] ingest | Ferry entry {number}")
        log_lines.append(f"- Created ferry-page-{number:04d} from raw/ferry.txt.")
        log_lines.append("")
    (root / "wiki" / "log.md").write_text("\n".join(log_lines), encoding="utf-8")
    return root


def run_through_closing_pipe(args, env_extra=None):
    env = dict(os.environ)
    if env_extra:
        env.update(env_extra)
    proc = subprocess.Popen(
        [sys.executable, "-m", "brainstew"] + list(args),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd=str(REPO_ROOT),
        env=env,
    )
    assert proc.stdout is not None
    proc.stdout.close()
    assert proc.stderr is not None
    stderr = proc.stderr.read().decode("utf-8")
    code = proc.wait()
    return code, "", stderr


def test_large_search_broken_pipe_returns_success_verdict(tmp_path):
    root = make_many_hit_wiki(tmp_path / "w")
    code, first, stderr = run_through_closing_pipe(
        ["search", "ferry", "--limit", "800", "--root", str(root)]
    )
    assert code == 0, stderr
    assert stderr == ""


def test_large_log_broken_pipe_returns_success_verdict(tmp_path):
    root = make_many_hit_wiki(tmp_path / "w")
    code, first, stderr = run_through_closing_pipe(
        ["log", "-n", "3000", "--root", str(root)]
    )
    assert code == 0, stderr
    assert stderr == ""


def test_help_broken_pipe_returns_success_verdict():
    code, first, stderr = run_through_closing_pipe(
        ["--help"], env_extra={"PYTHONUNBUFFERED": "1"}
    )
    assert code == 0, stderr
    assert "Traceback" not in stderr
    assert "Exception ignored" not in stderr
