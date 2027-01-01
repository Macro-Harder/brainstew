"""Regression: F17-03, an interrupt signal during a lint run.

Step 17 fix register item F17-03, from records/STEP-17-testing-01.md
case T-01, break B-01, triaged in records/STEP-17-audit-29.md and
independently reproduced in records/STEP-17-audit-31.md section 5.1.
An interrupt signal (SIGINT) sent 0.02 seconds into a lint run over
the 604 page test input ended the process by the signal, with a raw
traceback on stderr, in 3 of 3 trials. The README exit table and
brief section 5.5 state the form for an unexpected internal failure:
one error line, no traceback, exit code 1, and the exit mapping is
0, 1, 2 only. This test builds the same form of input as the testing
log load case (604 pages in total, a log of 30,000 lines) in its own
temporary space, drives the shipped CLI as a subprocess, sends the
interrupt signal 0.02 seconds after start, and holds the run to
that form in three trials.
"""

import signal
import subprocess
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

FOLDERS = (
    ("sources", "source"),
    ("entities", "entity"),
    ("concepts", "concept"),
    ("synthesis", "synthesis"),
)
PAGES_PER_FOLDER = 151


def make_large_wiki(root):
    root = Path(root)
    for folder, _kind in FOLDERS:
        (root / "wiki" / folder).mkdir(parents=True)
    (root / "raw").mkdir(parents=True)
    (root / "AGENTS.md").write_text("# Generated Wiki\n", encoding="utf-8")
    (root / "raw" / "alpha.txt").write_text(
        "Alpha facts, kept short and plain.\n", encoding="utf-8"
    )
    slugs = []
    entries = {folder: [] for folder, _kind in FOLDERS}
    for folder, kind in FOLDERS:
        for number in range(PAGES_PER_FOLDER):
            slug = f"gen-{kind}-{number:03d}"
            slugs.append(slug)
            summary = f"Generated {kind} page number {number} for the load input."
            if kind == "source":
                sources = "[raw/alpha.txt]"
            else:
                sources = "[gen-source-000]"
            text = (
                "---\n"
                f"title: Generated {kind} {number}\n"
                f"type: {kind}\n"
                f"summary: {summary}\n"
                f"sources: {sources}\n"
                "updated: 2026-01-02\n"
                "---\n"
                "\n"
                f"The generated {kind} page number {number} stands as a load "
                "input page, as [[gen-source-000]] records.\n"
            )
            (root / "wiki" / folder / (slug + ".md")).write_text(text, encoding="utf-8")
            entries[folder].append(f"- [[{slug}]] - {summary}\n")
    index_parts = ["# Generated Wiki\n"]
    for (folder, _kind), heading in zip(
        FOLDERS, ("Sources", "Entities", "Concepts", "Synthesis"), strict=True
    ):
        index_parts.append(f"\n## {heading}\n")
        index_parts.extend(entries[folder])
    (root / "wiki" / "index.md").write_text("".join(index_parts), encoding="utf-8")
    lines = []
    named = 0
    while len(lines) < 30000:
        lines.append("## [2026-01-02] ingest | Generated pages created\n")
        for _ in range(49):
            if len(lines) >= 30000:
                break
            slug = slugs[named % len(slugs)]
            named += 1
            lines.append(f"- Created {slug} and updated wiki/index.md.\n")
    (root / "wiki" / "log.md").write_text("".join(lines), encoding="utf-8")
    return root


def test_interrupt_signal_during_lint_takes_internal_failure_form(tmp_path):
    root = make_large_wiki(tmp_path / "w")
    for _trial in range(3):
        proc = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "brainstew",
                "lint",
                "--strict",
                "--root",
                str(root),
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            cwd=str(REPO_ROOT),
        )
        time.sleep(0.02)
        proc.send_signal(signal.SIGINT)
        _stdout, stderr = proc.communicate(timeout=60)
        assert proc.returncode == 1, (
            f"exit code stands at {proc.returncode}, not 1: {stderr}"
        )
        assert "Traceback" not in stderr, "no traceback stands on stderr: " + stderr
        error_lines = [line for line in stderr.splitlines() if line.strip()]
        assert len(error_lines) == 1, (
            f"one error line stands on stderr, not {len(error_lines)}: {stderr}"
        )
        assert error_lines[0].startswith("error: "), error_lines[0]
        assert "internal failure" in error_lines[0], error_lines[0]
