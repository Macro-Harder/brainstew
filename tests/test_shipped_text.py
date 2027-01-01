"""Shipped text contract checks."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def readme():
    return (ROOT / "README.md").read_text(encoding="utf-8")


def test_readme_search_limit_zero_exit_codes():
    text = readme()
    assert "--limit 0` with at least one match exits 0" in text
    assert "--limit 0` with no match exits 1" in text


def test_readme_search_header_discloses_truncation():
    text = readme()
    assert "The search header names the root and the command" in text
    assert "then gives `hits`, `matched`, and `limit` lines" in text
    assert "`hits` is the number of hit lines returned" in text
    assert "`matched` is the full number of pages that matched" in text
    assert "The default limit is 10" in text
    assert "When `matched` stands above `hits`" in text
    assert "more pages matched than are shown" in text
    assert "a larger `--limit` returns more of them" in text


def test_readme_default_root_wrong_wiki_limit():
    text = readme()
    default = text.index("The default root is the current directory")
    limit = text.index("does not check that the root is the wiki you meant")
    if not default < limit < default + 600:
        raise AssertionError("wrong-wiki limit must stand beside the default root statement")


def test_readme_python_floor_qualified():
    text = readme()
    assert "Python 3.10 or later" in text
    assert "proved on Python 3.14.4" in text
    assert "running on Python 3.10 itself has not been execution tested" in text


def test_log_zero_count_precedence_documented():
    cli = (ROOT / "brainstew/cli.py").read_text(encoding="utf-8")
    cli_flat = " ".join(cli.split())
    readme_flat = " ".join(readme().split())
    for flat in (cli_flat, readme_flat):
        assert "malformed log does not block it" in flat
        assert "every other log read parses the whole log file" in flat.lower()


def test_upgrade_limit_documented():
    walk = (ROOT / "WALKTHROUGH.md").read_text(encoding="utf-8")
    for flat in (" ".join(readme().split()).lower(), " ".join(walk.split()).lower()):
        assert "no upgrade path and no conversion duty" in flat
        assert "read only" in flat
        assert "pip install -e ." in flat
        assert "before and after" in flat


def test_example_log_no_builder_provenance():
    log = (ROOT / "wiki/log.md").read_text(encoding="utf-8")
    for phrase in ("new landing", "originality review", "this seat",
                   "written for this build"):
        assert phrase not in log
    assert log.count("## [") == 5


def test_creation_history_reconciled():
    log = (ROOT / "wiki/log.md").read_text(encoding="utf-8")
    agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    walk = (ROOT / "WALKTHROUGH.md").read_text(encoding="utf-8")
    skill = (ROOT / ".agents/skills/wiki-ingest/SKILL.md").read_text(encoding="utf-8")
    created = "- Created river-ferry, river-ferry-entity, and crossing-schedule."
    assert created in log
    assert created in agents
    assert created in skill
    assert "crossing-schedule, and river-ferry-overview" not in log
    assert "crossing-schedule, and river-ferry-overview" not in agents
    assert "crossing-schedule, and river-ferry-overview" not in skill
    spot = (
        '- Spot check: river-ferry on "The ferry crosses", '
        'river-ferry-entity on "Kingfisher carries", '
        'crossing-schedule on "The first crossing".'
    )
    assert spot in log
    assert spot in agents
    assert spot in skill
    assert '"The ferry boat"' not in skill
    assert '"The ferry links"' not in skill
    assert "## [2026-12-30] query | A question answered and filed" in log
    assert "Filed the answer as river-ferry-overview" in log
    assert "Filed the answer as river-ferry-overview" in agents
    assert "The pages this ingest created are:" in walk


def test_walkthrough_log_tail_sentence():
    walk = (ROOT / "WALKTHROUGH.md").read_text(encoding="utf-8")
    flat = " ".join(walk.split())
    assert "the three most recent entries, the 2026-12-31 lint entries" in flat
    assert "including the entries that record this example" not in flat


def test_ci_and_build_pins():
    ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert "ubuntu-latest" not in ci
    assert ci.count("runs-on: ubuntu-24.04") == 3
    assert ci.count("actions/checkout@11d5960a326750d5838078e36cf38b85af677262") == 3
    assert ci.count("actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065") == 3
    assert "@v4" not in ci and "@v5" not in ci
    assert "pip==25.1.1" in ci
    assert "pytest==9.2.0" in ci
    assert "mypy==2.4.1" in ci
    assert "ruff==0.17.6" in ci
    assert "--upgrade pip" not in ci
    assert "setuptools>=61,<79" in pyproject
    assert "      - name: Run aplus-check\n        run: aplus-check" in ci


def test_install_network_and_recovery_reinstall_documented():
    flat = " ".join(readme().split())
    assert "network access or a pip cache" in flat
    assert "setuptools build backend" in flat
    assert "leaves no wiki command" in flat
    assert "plain recovery reinstall" in flat
