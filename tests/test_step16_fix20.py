"""Console entry point and exit form tests.

- The console entry point main, called with no argument as an
installed console script calls it, runs the product as the module
form does.
- A no hit search exits 1 with the header printed, as the
exit code table states, while a log filter returning
zero entries exits 0.
- A repeated valued option is refused with a usage error at
exit 2, on the two measured cases, --op and --limit.
- A lint run over a wiki with one short page names that page
on its coverage line.
- A search at --limit 0 prints a header whose hit count
counts the hit rows the run prints, so the count and the rows
agree.
- A mistyped subcommand is refused at exit 2 with an error
that names the available subcommands.
"""

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

SOURCE_PAGE = """---
title: Alpha Source
type: source
summary: Alpha facts stand in one short source page.
sources: [raw/alpha.txt]
updated: 2026-01-02
---

The alpha facts are recorded in raw/alpha.txt for checking. The page that draws on them stands at [[alpha-entity]].
"""

ENTITY_PAGE = """---
title: Alpha Entity
type: entity
summary: The entity page draws on the alpha source page.
sources: [alpha-source]
updated: 2026-01-02
---

The entity draws on [[alpha-source]] for its facts.
"""

LOG_TEXT = """## [2026-01-02] ingest | Alpha pages created
- Created alpha-source from raw/alpha.txt.
- Created alpha-entity and updated wiki/index.md.
"""


def make_wiki(root):
    root = Path(root)
    (root / "wiki" / "sources").mkdir(parents=True)
    (root / "wiki" / "entities").mkdir(parents=True)
    (root / "wiki" / "concepts").mkdir(parents=True)
    (root / "wiki" / "synthesis").mkdir(parents=True)
    (root / "raw").mkdir(parents=True)
    (root / "AGENTS.md").write_text("# Alpha Wiki\n", encoding="utf-8")
    (root / "raw" / "alpha.txt").write_text("Alpha facts.\n", encoding="utf-8")
    (root / "wiki" / "sources" / "alpha-source.md").write_text(SOURCE_PAGE, encoding="utf-8")
    (root / "wiki" / "entities" / "alpha-entity.md").write_text(ENTITY_PAGE, encoding="utf-8")
    index = "# Alpha Wiki\n\n## Sources\n- [[alpha-source]] - Alpha facts stand in one short source page.\n\n## Entities\n- [[alpha-entity]] - The entity page draws on the alpha source page.\n\n## Concepts\n\n## Synthesis\n"
    (root / "wiki" / "index.md").write_text(index, encoding="utf-8")
    (root / "wiki" / "log.md").write_text(LOG_TEXT, encoding="utf-8")
    return root


def run_cli(args, root):
    argv = [sys.executable, "-m", "brainstew"] + list(args) + ["--root", str(root)]
    return subprocess.run(argv, capture_output=True, text=True, cwd=str(REPO_ROOT))


def test_console_entry_point_no_argument_runs_lint(tmp_path, monkeypatch, capsys):
    root = make_wiki(tmp_path / "w")
    monkeypatch.setattr(sys, "argv", ["wiki", "lint", "--strict", "--root", str(root)])
    from brainstew.cli import main
    code = main()
    out = capsys.readouterr().out
    assert code == 0
    assert "command: lint" in out
    assert "lint: 0 errors, 0 warnings" in out


def test_search_no_hits_exit_1_with_header(tmp_path):
    root = make_wiki(tmp_path / "w")
    result = run_cli(["search", "zebra"], root)
    assert result.returncode == 1
    assert "hits: 0" in result.stdout


def test_log_filter_no_entries_exit_0(tmp_path):
    root = make_wiki(tmp_path / "w")
    result = run_cli(["log", "--op", "query"], root)
    assert result.returncode == 0
    assert "returned: 0" in result.stdout


def test_repeated_op_refused_exit_2(tmp_path):
    root = make_wiki(tmp_path / "w")
    result = run_cli(["log", "--op", "ingest", "--op", "lint"], root)
    assert result.returncode == 2
    assert "--op given more than once: lint" in result.stderr


def test_repeated_limit_refused_exit_2(tmp_path):
    root = make_wiki(tmp_path / "w")
    result = run_cli(["search", "alpha", "--limit", "1", "--limit", "2"], root)
    assert result.returncode == 2
    assert "--limit given more than once: 2" in result.stderr


def test_repeated_count_names_repeated_value_exit_2(tmp_path):
    root = make_wiki(tmp_path / "w")
    result = run_cli(["log", "-n", "1", "-n=2"], root)
    assert result.returncode == 2
    assert "-n given more than once: 2" in result.stderr


def test_repeated_root_same_position_names_value_exit_2(tmp_path):
    root = make_wiki(tmp_path / "w")
    result = run_cli(["--root", "first", "--root=second", "lint"], root)
    assert result.returncode == 2
    assert "--root given more than once: second" in result.stderr


SHORT_PAGE = """---
title: Short Page
type: concept
summary: A short page holding one uncited claim.
sources: [alpha-source]
updated: 2026-01-02
---

A short claim stands here with no citation.
"""


def test_lint_coverage_line_names_short_page(tmp_path, capsys):
    root = make_wiki(tmp_path / "w")
    (root / "wiki" / "concepts" / "short-page.md").write_text(SHORT_PAGE, encoding="utf-8")
    index_path = root / "wiki" / "index.md"
    index = index_path.read_text(encoding="utf-8")
    index_lines = index.splitlines()
    pos = index_lines.index("## Concepts")
    index_lines.insert(pos + 1, "- [[short-page]] - A short page holding one uncited claim.")
    index_path.write_text(chr(10).join(index_lines) + chr(10), encoding="utf-8")
    from brainstew.cli import main
    main(["lint", "--root", str(root)])
    out = capsys.readouterr().out
    coverage_lines = [line for line in out.splitlines() if line.startswith("coverage:")]
    assert any("short-page" in line and "0 of 1" in line for line in coverage_lines), coverage_lines


def test_search_limit_zero_header_counts_matches(tmp_path):
    root = make_wiki(tmp_path / "w")
    result = run_cli(["search", "alpha", "--limit", "0"], root)
    assert result.returncode == 0
    header = {}
    for line in result.stdout.splitlines():
        if ": " in line:
            key, _, value = line.partition(": ")
            header[key] = value
    rows = [line for line in result.stdout.splitlines() if " | score:" in line]
    assert header["limit"] == "0"
    assert int(header["hits"]) == 2, result.stdout
    assert rows == [], result.stdout


def test_mistyped_subcommand_names_available_commands(tmp_path):
    root = make_wiki(tmp_path / "w")
    result = run_cli(["serach", "alpha"], root)
    assert result.returncode == 2
    for name in ("lint", "search", "log"):
        assert name in result.stderr, result.stderr
