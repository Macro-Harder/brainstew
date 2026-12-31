"""Slice S-10 / S-06 test file: tests/test_cli.py.

AC rows pinned here:
- AC-3, exit table conformance at the CLI level: every row of the brief
  section 5.5 exit table for lint, search, and log, the two brief
  section 5.2 tying file cases, the valid empty wiki case, the double
  position --root case, and the internal failure row produced by a test
  only substitute page loader. The search --limit 0 case stands under
  AC-3 only and in this file only.
- AC-5, root reporting: every command output, on success, failure, and
  refusal paths, names the wiki root it operated on.

The suite stands RED at Step 13 by design: the product package
brainstew does not exist yet, and every failure in this file is
attributable to that missing product and to nothing else. The run
helper therefore refuses to accept a run in which the product module
was not found, so a case whose expected exit code coincides with the
interpreter failure code cannot pass spuriously.
"""

import subprocess
import sys
from pathlib import Path

import pytest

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

LONELY_PAGE = """---
title: Lonely Entity
type: entity
summary: The lonely page draws on the alpha source page.
sources: [alpha-source]
updated: 2026-01-02
---

The lonely page draws on [[alpha-source]] for its facts.
"""

INDEX_HEAD = "# Alpha Wiki\n\n## Sources\n- [[alpha-source]] - Alpha facts stand in one short source page.\n\n## Entities\n"
INDEX_TAIL = "\n## Concepts\n\n## Synthesis\n"

LOG_TEXT = """## [2026-01-02] ingest | Alpha pages created
- Created alpha-source from raw/alpha.txt.
- Created alpha-entity and updated wiki/index.md.
"""


def make_wiki(root, extra_pages=(), log_text=LOG_TEXT, index_entries=None):
    root = Path(root)
    (root / "wiki" / "sources").mkdir(parents=True)
    (root / "wiki" / "entities").mkdir(parents=True)
    (root / "wiki" / "concepts").mkdir(parents=True)
    (root / "wiki" / "synthesis").mkdir(parents=True)
    (root / "raw").mkdir(parents=True)
    (root / "AGENTS.md").write_text("# Alpha Wiki\n", encoding="utf-8")
    (root / "raw" / "alpha.txt").write_text(
        "Alpha facts, kept short and plain.\n", encoding="utf-8"
    )
    (root / "wiki" / "sources" / "alpha-source.md").write_text(
        SOURCE_PAGE, encoding="utf-8"
    )
    (root / "wiki" / "entities" / "alpha-entity.md").write_text(
        ENTITY_PAGE, encoding="utf-8"
    )
    entries = "- [[alpha-entity]] - The entity page draws on the alpha source page.\n"
    for slug, folder, text, summary in extra_pages:
        (root / "wiki" / folder / (slug + ".md")).write_text(text, encoding="utf-8")
        entries += "- [[" + slug + "]] - " + summary + "\n"
    if index_entries is not None:
        entries = index_entries
    (root / "wiki" / "index.md").write_text(
        INDEX_HEAD + entries + INDEX_TAIL, encoding="utf-8"
    )
    (root / "wiki" / "log.md").write_text(log_text, encoding="utf-8")
    return root


def make_empty_wiki(root):
    root = Path(root)
    (root / "wiki").mkdir(parents=True)
    (root / "AGENTS.md").write_text("# Alpha Wiki\n", encoding="utf-8")
    (root / "wiki" / "index.md").write_text(
        "# Alpha Wiki\n\n## Sources\n\n## Entities\n\n## Concepts\n\n## Synthesis\n",
        encoding="utf-8",
    )
    (root / "wiki" / "log.md").write_text("", encoding="utf-8")
    return root


def run_cli(args, root=None):
    argv = [sys.executable, "-m", "brainstew"]
    if root is not None:
        argv += ["--root", str(root)]
    argv += list(args)
    result = subprocess.run(
        argv, capture_output=True, text=True, cwd=str(REPO_ROOT)
    )
    assert "No module named" not in result.stderr, (
        "the product package did not run: " + result.stderr
    )
    assert "Traceback" not in result.stderr, (
        "no case in this file prints a traceback: " + result.stderr
    )
    return result


def combined(result):
    return result.stdout + result.stderr


def assert_header_root(result, root):
    lines = result.stdout.splitlines()
    assert lines, "the header is printed on every command path"
    assert lines[0].startswith("root: ")
    assert str(root) in lines[0]


# Success rows of the exit table.


def test_lint_success_exit_0(tmp_path):
    root = make_wiki(tmp_path / "w")
    result = run_cli(["lint"], root)
    assert result.returncode == 0
    assert_header_root(result, root)
    assert "command: lint" in result.stdout
    assert "lint: 0 errors, 0 warnings" in result.stdout


def test_lint_strict_success_exit_0(tmp_path):
    root = make_wiki(tmp_path / "w")
    result = run_cli(["lint", "--strict"], root)
    assert result.returncode == 0
    assert "lint: 0 errors, 0 warnings" in result.stdout


def test_search_hit_exit_0(tmp_path):
    root = make_wiki(tmp_path / "w")
    result = run_cli(["search", "alpha"], root)
    assert result.returncode == 0
    assert_header_root(result, root)
    assert "hits: 2" in result.stdout
    assert "alpha-source" in result.stdout
    assert "alpha-entity" in result.stdout


def test_log_entries_exit_0(tmp_path):
    root = make_wiki(tmp_path / "w")
    result = run_cli(["log"], root)
    assert result.returncode == 0
    assert_header_root(result, root)
    assert "returned: 1" in result.stdout
    assert "filter: all" in result.stdout
    assert "Alpha pages created" in result.stdout


def test_log_filter_with_no_matching_entries_exit_0(tmp_path):
    root = make_wiki(tmp_path / "w")
    result = run_cli(["log", "--op", "query"], root)
    assert result.returncode == 0
    assert "returned: 0" in result.stdout
    assert "filter: query" in result.stdout


def test_log_minus_n_zero_header_only_exit_0(tmp_path):
    root = make_wiki(tmp_path / "w")
    result = run_cli(["log", "-n", "0"], root)
    assert result.returncode == 0
    assert "returned: 0" in result.stdout
    assert "Alpha pages created" not in result.stdout


# Command specific failure rows, exit 1.


def test_lint_warning_not_strict_exit_0(tmp_path):
    extra = [(
        "lonely-entity", "entities", LONELY_PAGE,
        "The lonely page draws on the alpha source page.",
    )]
    log = LOG_TEXT + "- Created lonely-entity.\n"
    root = make_wiki(tmp_path / "w", extra_pages=extra, log_text=log)
    result = run_cli(["lint"], root)
    assert result.returncode == 0
    assert "OR01" in result.stdout
    assert "lint: 0 errors, 1 warnings" in result.stdout


def test_lint_warning_strict_exit_1(tmp_path):
    extra = [(
        "lonely-entity", "entities", LONELY_PAGE,
        "The lonely page draws on the alpha source page.",
    )]
    log = LOG_TEXT + "- Created lonely-entity.\n"
    root = make_wiki(tmp_path / "w", extra_pages=extra, log_text=log)
    result = run_cli(["lint", "--strict"], root)
    assert result.returncode == 1
    assert_header_root(result, root)
    assert "OR01" in result.stdout


def test_lint_error_finding_exit_1(tmp_path):
    root = make_wiki(tmp_path / "w")
    page = root / "wiki" / "entities" / "alpha-entity.md"
    text = page.read_text(encoding="utf-8")
    page.write_text(
        text + "\nA missing page stands at [[missing-page]].\n", encoding="utf-8"
    )
    result = run_cli(["lint"], root)
    assert result.returncode == 1
    assert_header_root(result, root)
    assert "LK01" in result.stdout


def test_search_no_hits_exit_1_with_header(tmp_path):
    root = make_wiki(tmp_path / "w")
    result = run_cli(["search", "zebra"], root)
    assert result.returncode == 1
    assert_header_root(result, root)
    assert "hits: 0" in result.stdout


def test_search_limit_zero_with_matches_exit_0(tmp_path):
    # The limit 0 case stands under AC-3 only and in this file only.
    root = make_wiki(tmp_path / "w")
    result = run_cli(["search", "alpha", "--limit", "0"], root)
    assert result.returncode == 0
    assert_header_root(result, root)
    assert "hits: 2" in result.stdout
    assert "limit: 0" in result.stdout
    assert " | score:" not in result.stdout


def test_search_limit_zero_no_matches_exit_1(tmp_path):
    root = make_wiki(tmp_path / "w")
    result = run_cli(["search", "zebra", "--limit", "0"], root)
    assert result.returncode == 1
    assert "hits: 0" in result.stdout


@pytest.mark.parametrize(
    "log_text",
    [
        "## [2026-01-02] ingest | Alpha | extra pipe\n- Created alpha-source.\n",
        "## [2026-02-30] ingest | Alpha pages created\n- Created alpha-source.\n",
        "A line before the first heading.\n\n## [2026-01-02] ingest | Alpha pages created\n- Created alpha-source.\n",
    ],
    ids=["second-pipe", "impossible-date", "content-outside-entry"],
)
def test_log_malformed_exit_1(tmp_path, log_text):
    root = make_wiki(tmp_path / "w", log_text=log_text)
    result = run_cli(["log"], root)
    assert result.returncode == 1
    assert_header_root(result, root)


# Usage error and refusal rows, exit 2.


def test_search_negative_limit_exit_2(tmp_path):
    root = make_wiki(tmp_path / "w")
    result = run_cli(["search", "alpha", "--limit", "-1"], root)
    assert result.returncode == 2
    assert str(root) in combined(result)


def test_log_negative_n_exit_2(tmp_path):
    root = make_wiki(tmp_path / "w")
    result = run_cli(["log", "-n", "-1"], root)
    assert result.returncode == 2
    assert str(root) in combined(result)


def test_log_bad_op_exit_2(tmp_path):
    root = make_wiki(tmp_path / "w")
    result = run_cli(["log", "--op", "edit"], root)
    assert result.returncode == 2
    assert str(root) in combined(result)


@pytest.mark.parametrize("query", ["", "   "], ids=["empty", "whitespace"])
def test_search_empty_query_exit_2(tmp_path, query):
    root = make_wiki(tmp_path / "w")
    result = run_cli(["search", query], root)
    assert result.returncode == 2
    assert str(root) in combined(result)
    assert " | score:" not in result.stdout


def test_unknown_argument_exit_2(tmp_path):
    root = make_wiki(tmp_path / "w")
    result = run_cli(["lint", "--bogus"], root)
    assert result.returncode == 2
    assert str(root) in combined(result)


@pytest.mark.parametrize(
    "args",
    [["lint"], ["search", "alpha"], ["log"]],
    ids=["lint", "search", "log"],
)
def test_missing_wiki_directory_exit_2_root_named(tmp_path, args):
    root = tmp_path / "nowhere"
    root.mkdir()
    result = run_cli(args, root)
    assert result.returncode == 2
    assert str(root) in combined(result)


@pytest.mark.parametrize(
    "args",
    [["lint"], ["search", "alpha"], ["log"]],
    ids=["lint", "search", "log"],
)
def test_non_wiki_root_exit_2_root_named(tmp_path, args):
    root = tmp_path / "plain"
    root.mkdir()
    (root / "notes.txt").write_text("Not a wiki.\n", encoding="utf-8")
    result = run_cli(args, root)
    assert result.returncode == 2
    assert str(root) in combined(result)


def _symlink_or_skip(link, target, is_dir=False):
    try:
        link.symlink_to(target, target_is_directory=is_dir)
    except OSError as exc:
        pytest.skip("symlinks unavailable: " + str(exc))


@pytest.mark.parametrize(
    "args",
    [["lint"], ["search", "alpha"], ["log"]],
    ids=["lint", "search", "log"],
)
def test_symlinked_root_exit_2(tmp_path, args):
    real = make_wiki(tmp_path / "real")
    link = tmp_path / "linkroot"
    _symlink_or_skip(link, real, is_dir=True)
    result = run_cli(args, link)
    assert result.returncode == 2
    assert str(link) in combined(result)


@pytest.mark.parametrize(
    "args",
    [["lint"], ["search", "alpha"], ["log"]],
    ids=["lint", "search", "log"],
)
def test_symlinked_wiki_directory_exit_2(tmp_path, args):
    real = make_wiki(tmp_path / "real")
    root = tmp_path / "w"
    root.mkdir()
    (root / "AGENTS.md").write_text("# Alpha Wiki\n", encoding="utf-8")
    _symlink_or_skip(root / "wiki", real / "wiki", is_dir=True)
    result = run_cli(args, root)
    assert result.returncode == 2
    assert str(root) in combined(result)


@pytest.mark.parametrize(
    "tying",
    ["index.md", "log.md"],
    ids=["index", "log"],
)
@pytest.mark.parametrize(
    "args",
    [["lint"], ["search", "alpha"], ["log"]],
    ids=["lint", "search", "log"],
)
def test_symlinked_tying_file_exit_2(tmp_path, args, tying):
    root = make_wiki(tmp_path / "w")
    target = tmp_path / ("target-" + tying)
    target.write_text((root / "wiki" / tying).read_text(encoding="utf-8"), encoding="utf-8")
    (root / "wiki" / tying).unlink()
    _symlink_or_skip(root / "wiki" / tying, target)
    result = run_cli(args, root)
    assert result.returncode == 2
    assert str(root) in combined(result)


# The two brief section 5.2 tying file cases.


def test_missing_index_lint_exit_1_search_log_exit_2(tmp_path):
    root = make_wiki(tmp_path / "w")
    (root / "wiki" / "index.md").unlink()
    lint = run_cli(["lint"], root)
    assert lint.returncode == 1
    assert_header_root(lint, root)
    assert "IX01" in lint.stdout
    for args in (["search", "alpha"], ["log"]):
        result = run_cli(args, root)
        assert result.returncode == 2
        assert str(root) in combined(result)
        assert "index.md" in combined(result)


def test_missing_log_lint_exit_1_search_log_exit_2(tmp_path):
    root = make_wiki(tmp_path / "w")
    (root / "wiki" / "log.md").unlink()
    lint = run_cli(["lint"], root)
    assert lint.returncode == 1
    assert_header_root(lint, root)
    assert "LG01" in lint.stdout
    for args in (["search", "alpha"], ["log"]):
        result = run_cli(args, root)
        assert result.returncode == 2
        assert str(root) in combined(result)
        assert "log.md" in combined(result)


# The valid empty wiki case.


def test_valid_empty_wiki_all_commands(tmp_path):
    root = make_empty_wiki(tmp_path / "w")
    lint = run_cli(["lint"], root)
    assert lint.returncode == 0
    assert "lint: 0 errors, 0 warnings" in lint.stdout
    search = run_cli(["search", "alpha"], root)
    assert search.returncode == 1
    assert "hits: 0" in search.stdout
    log = run_cli(["log"], root)
    assert log.returncode == 0
    assert "returned: 0" in log.stdout


# --root in both positions: the value after the subcommand wins.


def test_root_in_both_positions_post_subcommand_wins(tmp_path):
    good = make_wiki(tmp_path / "good")
    bad = tmp_path / "bad"
    bad.mkdir()
    argv = [
        sys.executable, "-m", "brainstew",
        "--root", str(bad), "lint", "--root", str(good),
    ]
    result = subprocess.run(argv, capture_output=True, text=True, cwd=str(REPO_ROOT))
    assert "No module named" not in result.stderr
    assert result.returncode == 0
    assert_header_root(result, good)


def test_root_before_subcommand_only(tmp_path):
    root = make_wiki(tmp_path / "w")
    result = run_cli(["lint"], root)
    assert result.returncode == 0
    assert_header_root(result, root)


# The internal failure row, by a test only substitute page loader.
# No shipped code carries the substitute; it stands in this file only.


@pytest.mark.parametrize(
    "args,command",
    [
        (["lint"], "lint"),
        (["search", "alpha"], "search"),
        (["log"], "log"),
    ],
    ids=["lint", "search", "log"],
)
def test_internal_failure_substitute_loader(tmp_path, monkeypatch, capsys, args, command):
    import brainstew.cli as cli_module
    import brainstew.pages as pages_module

    root = make_wiki(tmp_path / "w")

    def boom(*positional, **keyword):
        raise RuntimeError("substitute loader failure")

    for module in (pages_module, cli_module):
        for name in ("discover_pages", "resolve_root"):
            if hasattr(module, name):
                monkeypatch.setattr(module, name, boom)
    code = cli_module.main(["--root", str(root)] + args)
    captured = capsys.readouterr()
    assert code == 1
    expected = "error: " + str(root) + ": " + command + ": internal failure"
    assert captured.err.strip() == expected
    assert "Traceback" not in captured.out + captured.err
