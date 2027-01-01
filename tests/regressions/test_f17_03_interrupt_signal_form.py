"""Regression: an interrupt signal during a lint run.

An interrupt signal (SIGINT) sent 0.02 seconds into a lint run over
the 604 page test input ended the process by the signal, with a raw
traceback on stderr, in 3 of 3 trials. The README exit table and
the stated exit form for an unexpected internal failure:
one error line, no traceback, exit code 1, and the exit mapping is
0, 1, 2 only. This test builds the same form of input as the load
case (604 pages in total, a log of 30,000 lines) in its own
temporary space, drives the shipped CLI as a subprocess, and
holds the run to that form in three trials. The signal is sent
only after a readiness marker written from inside the lint run,
at the start of the lint checks, once the entry point and its
failure form stand established: a signal landing during
interpreter start up, or in the wrapper before the entry point,
is outside the form this test holds the product to, and a fixed
delay after process start cannot tell the cases apart under load.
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


_READY_WRAPPER = """
import sys

import brainstew.cli as cli

_real_run_lint = cli.run_lint


def _run_lint_with_marker(*args):
    with open(sys.argv[1], "w", encoding="utf-8") as marker:
        marker.write("ready\\n")
    return _real_run_lint(*args)


cli.run_lint = _run_lint_with_marker
sys.exit(cli.main(["lint", "--strict", "--root", sys.argv[2]]))
"""


def _launch_lint_after_readiness(root, marker_path):
    """Start the lint run and return once the product stands ready.

    The child enters the product entry point and writes the
    readiness marker from inside the lint run, at the start of
    the lint checks. The parent waits for the marker content, so
    the interrupt that follows lands inside the run, with the
    failure form established, never in interpreter start up and
    never in the wrapper before the entry point, however heavy
    the machine load stands.
    """
    proc = subprocess.Popen(
        [sys.executable, "-c", _READY_WRAPPER, str(marker_path), str(root)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        cwd=str(REPO_ROOT),
    )
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        if marker_path.is_file() and marker_path.read_text(
            encoding="utf-8"
        ) == "ready\n":
            return proc
        if proc.poll() is not None:
            _stdout, stderr = proc.communicate(timeout=60)
            raise AssertionError(
                f"lint child exited {proc.returncode} before readiness: {stderr}"
            )
        time.sleep(0.001)
    proc.kill()
    proc.communicate(timeout=60)
    raise AssertionError("lint child wrote no readiness marker in 60 seconds")


def test_interrupt_signal_during_lint_takes_internal_failure_form(tmp_path):
    root = make_large_wiki(tmp_path / "w")
    for trial in range(3):
        proc = _launch_lint_after_readiness(root, tmp_path / f"ready-{trial}")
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


def test_readiness_marker_stands_inside_the_lint_run():
    # Form pin: the marker must be written from inside the lint
    # run, after the entry point stands established, not before
    # it. A marker written before the entry point leaves a
    # window where the signal lands in the wrapper itself, with
    # no failure form established, and a traceback follows.
    wrapper = _READY_WRAPPER
    marker_write = wrapper.index("marker.write")
    assert "def " in wrapper, "no in-run marker function stands"
    assert wrapper.index("def ") < marker_write
    assert "run_lint" in wrapper
