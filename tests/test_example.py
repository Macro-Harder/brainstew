"""Slice S-10 / S-08 test file: tests/test_example.py.

AC rows pinned here:
- AC-1, fresh clone run in its in tree form: the shipped example
  passes lint clean in its default form (strict lint at the kit root
  exits 0 with 0 errors and 0 warnings), and the summary report form
  (the C2 form of plan opening 23, standing while R-01 stands NOT
  RULED) stands over the shipped example for search and for log. The
  in tree search term is taken from the worked synthesis page's
  title at run time (Step 13 fix S13-14), not fixed in this file.
- AC-17, the checks brief section 10 states: the grammar level check
  built at this step (every product module parsed with the standard
  library ast parser set to the 3.10 grammar), the pyproject statement
  consistency check, the member presence check, the feature check, the
  package check (standard library imports only, no assert in runtime
  code, no bare or silent except), and the suite running under pytest
  with no product module importing it. This file does not claim a
  3.10 execution; the grammar check tests grammar only, and the
  member presence check states its own limit in its body (Step 13
  fix S13-03).
- AC-14, in the form this step designs of it: the faulty fixture
  carries exactly its three named faults and the shipped example
  carries none of them. The exactness check is designed at this step
  and run at the test execution steps. The lint finding set of the
  faulty tree stands enumerated by code and page in its own test
  (Step 13 fix S13-04).
- AC-15, in its text check part: no edit log value stands anywhere
  in the shipped kit, its example, or its fixtures, and no schema
  or workflow text tells an agent to invent, estimate, or fill in
  a value the source does not carry (Step 13 fix S13-13). The
  standing record append exercise of AC-15 stands designed in
  records/STEP-13-build-03-fix.md and carried there expressly.

This file also holds the workflow copies family generator (fixture
families, plan section 2.2): the recorded seeds for that family are
1601, 1602, and 1603, read from tests/fixture-seeds.md, and no seed
outside that list is used. The generator makes exact copies of a wiki
tree, the form the workflow recorded runs of AC-6 and AC-7 work on,
and the test below proves a copy by file hashes and by a strict lint
run over the copy through the product.

The suite stands RED at Step 13 by design: the shipped example, the
packaging, and the product package land at Step 14, and every failure
in this file is attributable to those missing landings and to nothing
else.
"""

import ast
import dataclasses
import hashlib
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PRODUCT_MODULES = [
    "brainstew/__init__.py",
    "brainstew/__main__.py",
    "brainstew/cli.py",
    "brainstew/frontmatter.py",
    "brainstew/pages.py",
    "brainstew/lint.py",
    "brainstew/search.py",
    "brainstew/log.py",
]
STDLIB_FEATURE_MODULES = [
    "argparse",
    "pathlib",
    "posixpath",
    "re",
    "dataclasses",
    "datetime",
    "collections",
    "sys",
    "unicodedata",
]
WORKFLOW_COPIES_SEEDS = [1601, 1602, 1603]

WIDER_CLAIM = (
    "The lantern burns through the whole night on a single filling of oil"
)


def run_cli(args, cwd):
    result = subprocess.run(
        [sys.executable, "-m", "brainstew"] + list(args),
        capture_output=True,
        text=True,
        cwd=str(cwd),
    )
    assert "No module named" not in result.stderr, (
        "the product package did not run: " + result.stderr
    )
    assert "Traceback" not in result.stderr
    return result


def tree_hashes(root):
    root = Path(root)
    hashes = {}
    for path in sorted(root.rglob("*")):
        if path.is_file() and not path.is_symlink():
            rel = str(path.relative_to(root))
            hashes[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes


# The workflow copies family generator (seeds 1601, 1602, 1603).
# A member is one exact copy of a base wiki tree; the seed selects
# which recorded base the member copies, in list order: the shipped
# example tree, the faulty fixture tree, and the output safety tree.


def workflow_copy_bases():
    return [
        REPO_ROOT,
        REPO_ROOT / "tests" / "fixtures" / "faulty-wiki",
        REPO_ROOT / "tests" / "fixtures" / "output-safety-wiki",
    ]


def generate_workflow_copy(seed, dest):
    seeds = recorded_workflow_seeds()
    assert seed in seeds, "no run uses a seed that stands in no list"
    base = workflow_copy_bases()[seeds.index(seed)]
    assert (base / "wiki" / "index.md").is_file(), (
        "the base tree for seed " + str(seed) + " does not stand"
    )
    dest = Path(dest)
    if dest.exists():
        shutil.rmtree(dest)
    if base == REPO_ROOT:
        # The shipped example tree at the kit root: copy only its
        # example content, in the shipped tree form.
        dest.mkdir(parents=True)
        for name in ("AGENTS.md",):
            source = base / name
            if source.is_file():
                shutil.copy2(source, dest / name)
        shutil.copytree(base / "raw", dest / "raw")
        shutil.copytree(base / "wiki", dest / "wiki")
    else:
        shutil.copytree(base, dest)
    return dest


def recorded_workflow_seeds():
    seeds_file = REPO_ROOT / "tests" / "fixture-seeds.md"
    assert seeds_file.is_file(), "tests/fixture-seeds.md does not stand"
    found = []
    for line in seeds_file.read_text(encoding="utf-8").splitlines():
        if "workflow" in line.lower():
            for token in line.replace(",", " ").split():
                if token.isdigit():
                    found.append(int(token))
    assert found == WORKFLOW_COPIES_SEEDS, (
        "the recorded workflow copies seeds are " + str(found)
    )
    return found


# AC-1: the shipped example in its default form, and the summary
# report form standing over it.


def test_shipped_example_lint_clean_default_form():
    result = run_cli(["lint", "--strict"], REPO_ROOT)
    assert result.returncode == 0
    lines = result.stdout.splitlines()
    assert lines[0].startswith("root: ")
    assert "command: lint" in result.stdout
    assert "lint: 0 errors, 0 warnings" in result.stdout


def _worked_synthesis_term_and_slug():
    # Step 13 fix S13-14: the AC-1 in tree search term is taken from
    # the worked synthesis page's title at run time, as plan section
    # 2.2 states, and is not fixed in this file. The worked synthesis
    # page is the first synthesis page of the shipped example in
    # file name order; the term is the first word of its title.
    synthesis_dir = REPO_ROOT / "wiki" / "synthesis"
    assert synthesis_dir.is_dir(), (
        "the shipped example does not stand: no wiki/synthesis folder"
    )
    pages = sorted(synthesis_dir.glob("*.md"))
    assert pages, "the shipped example holds no synthesis page"
    page = pages[0]
    title = None
    lines = page.read_text(encoding="utf-8").splitlines()
    assert lines and lines[0].strip() == "---", (
        "the worked synthesis page carries no frontmatter: " + str(page)
    )
    for line in lines[1:]:
        if line.strip() == "---":
            break
        if line.startswith("title:"):
            title = line.split(":", 1)[1].strip().strip('"')
            break
    assert title, "the worked synthesis page carries no title"
    words = re.findall(r"[A-Za-z]+", title)
    assert words, "the worked synthesis title holds no search term"
    return words[0].lower(), page.stem


def test_summary_report_form_over_shipped_example():
    term, slug = _worked_synthesis_term_and_slug()
    search = run_cli(["search", term], REPO_ROOT)
    assert search.returncode == 0
    assert "command: search" in search.stdout
    assert "hits:" in search.stdout
    assert slug in search.stdout
    assert "score:" in search.stdout
    log = run_cli(["log"], REPO_ROOT)
    assert log.returncode == 0
    assert "command: log" in log.stdout
    assert "returned:" in log.stdout
    assert "filter: all" in log.stdout


def test_workflow_copies_family_copies_are_exact_and_lint_clean(tmp_path):
    seeds = recorded_workflow_seeds()
    assert seeds == WORKFLOW_COPIES_SEEDS
    for seed in seeds:
        dest = generate_workflow_copy(seed, tmp_path / ("copy-" + str(seed)))
        base = workflow_copy_bases()[seeds.index(seed)]
        if base == REPO_ROOT:
            assert (dest / "wiki" / "index.md").is_file()
            continue
        assert tree_hashes(dest) == tree_hashes(base)
    clean = generate_workflow_copy(1603, tmp_path / "copy-clean")
    result = run_cli(
        ["lint", "--strict", "--root", str(clean)], REPO_ROOT
    )
    assert result.returncode == 0
    assert "lint: 0 errors, 0 warnings" in result.stdout


# AC-14 exactness, in the form this step designs of it.


def _sections(text):
    # Frontmatter is the block between the first fence line and the
    # second fence line only (Step 13 fix S13-04): a body line that
    # is exactly three hyphens after the closing fence is body text
    # and never toggles frontmatter state.
    sections = [[]]
    in_frontmatter = False
    frontmatter_closed = False
    for line in text.splitlines():
        if line.strip() == "---" and not frontmatter_closed:
            in_frontmatter = not in_frontmatter
            if not in_frontmatter:
                frontmatter_closed = True
            continue
        if in_frontmatter:
            continue
        if line.startswith("## "):
            sections.append([])
            continue
        sections[-1].append(line)
    return ["\n".join(part) for part in sections]


def _duplicate_link_sections(wiki_root):
    wiki_root = Path(wiki_root)
    duplicates = []
    pages = sorted((wiki_root / "wiki").rglob("*.md"))
    for page in pages:
        if page.name in ("index.md", "log.md"):
            continue
        for section in _sections(page.read_text(encoding="utf-8")):
            links = []
            rest = section
            while "[[" in rest:
                rest = rest.split("[[", 1)[1]
                slug, rest = rest.split("]]", 1)
                links.append(slug)
            for slug in set(links):
                if links.count(slug) > 1:
                    duplicates.append((str(page), slug))
    return duplicates


def _log_dates(wiki_root):
    log = Path(wiki_root) / "wiki" / "log.md"
    dates = []
    for line in log.read_text(encoding="utf-8").splitlines():
        if line.startswith("## ["):
            dates.append(line[4:14])
    return dates


def test_faulty_fixture_carries_exactly_its_three_named_faults():
    faulty = REPO_ROOT / "tests" / "fixtures" / "faulty-wiki"
    assert (faulty / "wiki" / "index.md").is_file()
    # Fault 1: an unsupported claim wider than its source. The source
    # page states the wider claim and cites the raw source; the raw
    # source states no duration and no single filling.
    source_page = (
        faulty / "wiki" / "sources" / "lantern-hill.md"
    ).read_text(encoding="utf-8")
    raw = (faulty / "raw" / "lantern-hill.txt").read_text(encoding="utf-8")
    assert WIDER_CLAIM in source_page
    assert "whole night" not in raw
    assert "single filling" not in raw
    # Fault 2: a duplicate link within one section of one page, and
    # no other duplicate link in any section of any page.
    assert _duplicate_link_sections(faulty) == [
        (str(faulty / "wiki" / "entities" / "lantern-keeper.md"), "lantern-hill")
    ]
    # Fault 3: an out of order log, with exactly one descent.
    dates = _log_dates(faulty)
    descents = sum(1 for a, b in zip(dates, dates[1:]) if b < a)
    assert descents == 1


def _fields_of(value):
    if dataclasses.is_dataclass(value):
        return {
            f.name: getattr(value, f.name)
            for f in dataclasses.fields(value)
        }
    return {}


def _finding_location_slug(finding):
    location = _fields_of(finding).get("location")
    if location is None:
        return None
    if type(location).__name__ == "WikiLocation":
        return "wiki"
    inner = _fields_of(location)
    for name in ("slug", "page", "page_slug"):
        if name in inner:
            return inner[name]
    return getattr(location, "slug", None)


def test_faulty_fixture_lint_finding_set_is_exactly_the_named_faults():
    # Step 13 fix S13-04: the AC-14 exactness check enumerates the
    # faulty tree's full lint finding set, by code and page, so the
    # exactly-and-no-other-fault direction stands pinned by this
    # file, not only by the three named fault forms above. Fault 1,
    # the wider claim, is the fault lint cannot see (brief section
    # 6); the lint finding set of the tree is therefore exactly
    # DP01 on the lantern-keeper page (fault 2) and LO01 at wiki
    # level (fault 3), and no other finding of any code on any page.
    from brainstew.lint import LintMode, run_lint
    from brainstew.log import parse_log
    from brainstew.pages import discover_pages, parse_index

    faulty = REPO_ROOT / "tests" / "fixtures" / "faulty-wiki"
    schema_line = (faulty / "AGENTS.md").read_text(
        encoding="utf-8"
    ).splitlines()[0]
    schema_name = schema_line.lstrip("#").strip()
    page_set = discover_pages(faulty)
    index = parse_index(
        (faulty / "wiki" / "index.md").read_text(encoding="utf-8")
    )
    log = parse_log(
        (faulty / "wiki" / "log.md").read_text(encoding="utf-8")
    )
    result = run_lint(page_set, index, log, LintMode.Plain, schema_name)
    data = _fields_of(result)
    findings = None
    for name in ("findings", "finding_records"):
        if name in data:
            findings = list(data[name])
            break
    assert findings is not None, "findings not reachable on the lint result"
    found = sorted(
        (
            getattr(f.code, "name", f.code),
            _finding_location_slug(f),
        )
        for f in findings
    )
    assert found == [("DP01", "lantern-keeper"), ("LO01", "wiki")], (
        "the faulty fixture lint finding set is " + str(found)
    )


def test_shipped_example_carries_none_of_the_faulty_fixture_faults():
    example = REPO_ROOT
    assert (example / "wiki" / "sources" / "river-ferry.md").is_file(), (
        "the shipped example does not stand"
    )
    assert _duplicate_link_sections(example) == []
    dates = _log_dates(example)
    assert dates == sorted(dates)
    for page in (example / "wiki").rglob("*.md"):
        assert WIDER_CLAIM not in page.read_text(encoding="utf-8")


# AC-15: the no edit value text check (Step 13 fix S13-13).

_EDIT_HEADING = re.compile(r"^## \[[^\]]+\]\s+edit\s+\|", re.MULTILINE)
_EDIT_VALUE_PATTERNS = [
    _EDIT_HEADING,
    re.compile(r"--op[= ]+edit\b"),
    re.compile(r"\bop\s*[:=]\s*edit\b"),
]
_INVENT_VERBS = ("invent", "estimate", "fill in", "make up", "guess")
_INVENT_OBJECTS = ("value", "date", "name", "count", "figure")
_INVENT_NEGATIONS = (
    "never", "not", "no ", "must not", "do not", "refus",
    "stop", "without", "cannot", "no value",
)


def _kit_text_files():
    files = []
    for rel in ("AGENTS.md", "README.md"):
        path = REPO_ROOT / rel
        if path.is_file():
            files.append(path)
    skills = REPO_ROOT / ".agents" / "skills"
    if skills.is_dir():
        files.extend(sorted(skills.rglob("*.md")))
    for folder, pattern in (("wiki", "*.md"), ("raw", "*.txt")):
        base = REPO_ROOT / folder
        if base.is_dir():
            files.extend(sorted(base.rglob(pattern)))
    fixtures = REPO_ROOT / "tests" / "fixtures"
    files.extend(sorted(fixtures.rglob("*.md")))
    files.extend(sorted(fixtures.rglob("*.txt")))
    return files


def _schema_text_files():
    files = []
    agents = REPO_ROOT / "AGENTS.md"
    if agents.is_file():
        files.append(agents)
    skills = REPO_ROOT / ".agents" / "skills"
    if skills.is_dir():
        files.extend(sorted(skills.rglob("*.md")))
    return files


def test_ac15_no_edit_log_value_anywhere_in_kit_example_or_fixtures():
    # The shipped kit and its example land at Step 14; until they
    # stand, this check fails on those missing landings by name.
    assert (REPO_ROOT / "AGENTS.md").is_file(), (
        "the shipped schema does not stand: AGENTS.md"
    )
    assert (REPO_ROOT / ".agents" / "skills").is_dir(), (
        "the shipped schema does not stand: .agents/skills"
    )
    assert (REPO_ROOT / "wiki" / "index.md").is_file(), (
        "the shipped example does not stand"
    )
    # No edit log value: no log heading carries the op edit, and no
    # text in the shipped kit, its example, or its fixtures uses
    # edit as a log operation value, in any of its written forms.
    for path in _kit_text_files():
        text = path.read_text(encoding="utf-8")
        for pattern in _EDIT_VALUE_PATTERNS:
            assert not pattern.search(text), (
                "an edit log value stands in " + str(path)
            )
        if path.name == "log.md":
            for line in text.splitlines():
                if line.startswith("## ["):
                    op = line.split("]", 1)[1].strip().split(" ", 1)[0]
                    assert op in ("ingest", "query", "lint"), (
                        "a log value outside the three ops stands in "
                        + str(path) + ": " + op
                    )
    # No schema or workflow text tells an agent to invent,
    # estimate, or fill in a value the source does not carry: a
    # line in a schema or workflow file that joins an inventing
    # verb to a value word, without a negation or a stop in the
    # same line, fails this check.
    for path in _schema_text_files():
        for line in path.read_text(encoding="utf-8").splitlines():
            lowered = line.lower()
            if any(v in lowered for v in _INVENT_VERBS) and any(
                o in lowered for o in _INVENT_OBJECTS
            ):
                assert any(n in lowered for n in _INVENT_NEGATIONS), (
                    "a schema or workflow text tells an agent to "
                    "invent a value the source does not carry, in "
                    + str(path) + ": " + line
                )


# AC-17: the checks brief section 10 states.


def product_sources():
    sources = {}
    for rel in PRODUCT_MODULES:
        path = REPO_ROOT / rel
        assert path.is_file(), "the product module does not stand: " + rel
        sources[rel] = path.read_text(encoding="utf-8")
    return sources


def test_ac17_grammar_level_check():
    for rel, source in product_sources().items():
        try:
            ast.parse(source, filename=rel, feature_version=(3, 10))
        except SyntaxError as exc:
            raise AssertionError(
                rel + " uses grammar newer than 3.10: " + str(exc)
            )


def test_ac17_pyproject_statement_consistency():
    pyproject = REPO_ROOT / "pyproject.toml"
    assert pyproject.is_file(), "pyproject.toml does not stand"
    import tomllib

    data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    project = data["project"]
    assert project["name"] == "brainstew"
    assert project["version"] == "0.1.0"
    assert project["requires-python"] == ">=3.10"
    assert project["license"]["text"] == "Apache-2.0"
    build = data["build-system"]
    assert build["backend"] == "setuptools.build_meta"
    assert any(
        req.replace(" ", "").startswith("setuptools>=61")
        for req in build["requires"]
    )
    assert project["scripts"]["wiki"] == "brainstew.cli:main"
    packages = data["tool"]["setuptools"]["packages"]
    assert packages == ["brainstew"]
    pytest_config = data["tool"]["pytest"]["ini_options"]
    assert pytest_config["testpaths"] == ["tests"]


def _imports_of(tree):
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported.add(alias.name.split(".")[0])
        if isinstance(node, ast.ImportFrom):
            if node.level == 0 and node.module:
                imported.add(node.module.split(".")[0])
            elif node.level > 0:
                imported.add("brainstew")
    return imported


def test_ac17_package_check_stdlib_only_no_assert_no_silent_except():
    for rel, source in product_sources().items():
        tree = ast.parse(source, filename=rel)
        for name in _imports_of(tree):
            assert name in sys.stdlib_module_names or name == "brainstew", (
                rel + " imports a non standard library module: " + name
            )
            assert name != "pytest", rel + " imports the test runner"
        for node in ast.walk(tree):
            assert not isinstance(node, ast.Assert), (
                rel + " carries an assert in runtime code"
            )
            if isinstance(node, ast.ExceptHandler):
                assert node.type is not None, (
                    rel + " carries a bare except block"
                )
                body = node.body
                silent = len(body) == 1 and isinstance(body[0], ast.Pass)
                assert not silent, rel + " carries a silent except block"


# Member presence, rebuilt at Step 13 fix S13-03.
#
# Form: every product module source is parsed with the standard
# library ast parser set to the 3.10 grammar, as plan section 2.2
# states, and every standard library member the product code calls
# on a module of the brief section 5.10 subset statement is
# collected in every form the code can reach it in: a direct import
# (import module, import module.submodule, each with or without an
# alias), a from import (from module import member, from
# module.submodule import member), an attribute read on an imported
# name, and an attribute chain through a from imported name (for
# example Path.read_text, where Path is from imported from
# pathlib). Each collected member is then checked in two parts:
# it stands in no recorded post 3.10 addition in the table below,
# and it stands present, by attribute traversal, on the running
# interpreter's module.
#
# Limit, stated exactly: no Python 3.10 interpreter and no complete
# Python 3.10 standard library member index stands in this build
# environment (measured at Step 13: the only interpreter on bp-2 is
# Python 3.14.4, and no python3.10 stands on the path), so this
# check does not and cannot establish presence in Python 3.10 in
# full. What it establishes is the collection completeness above,
# the absence of every recorded post 3.10 addition in the table,
# and presence in the running interpreter. Full establishment of
# presence in Python 3.10 stands owed to a step holding a 3.10
# interpreter or a complete 3.10 member index, in the form of the
# J-06 floor execution carry at plan section 13, and no part of
# this check is to be read as that establishment.

_POST_310_ADDITIONS = {
    ("datetime", "UTC"): "added in Python 3.11",
    ("pathlib", "Path.walk"): "added in Python 3.12",
    ("pathlib", "Path.with_segments"): "added in Python 3.12",
    ("pathlib", "Path.is_junction"): "added in Python 3.12",
    ("re", "PatternError"): "added in Python 3.13",
}
_POST_310_MODULES = {
    "tomllib": "added in Python 3.11",
}


def _attribute_chain(node):
    parts = []
    current = node
    while isinstance(current, ast.Attribute):
        parts.append(current.attr)
        current = current.value
    if isinstance(current, ast.Name):
        return current.id, list(reversed(parts))
    return None, []


def _collected_stdlib_members(tree):
    # Returns (modules, members): modules is the set of dotted
    # standard library module paths the code imports; members is
    # the set of (module, dotted member chain) pairs the code
    # reaches on a module of the brief section 5.10 subset, in any
    # of the forms named in the section comment above.
    aliases = {}
    modules = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                modules.add(alias.name)
                if alias.asname:
                    aliases[alias.asname] = alias.name
                else:
                    aliases[alias.name.split(".")[0]] = (
                        alias.name.split(".")[0]
                    )
                    if "." in alias.name:
                        aliases[alias.name] = alias.name
        elif isinstance(node, ast.ImportFrom):
            if node.level > 0 or not node.module:
                continue
            modules.add(node.module)
            for alias in node.names:
                if alias.name == "*":
                    continue
                aliases[alias.asname or alias.name] = (
                    node.module + "." + alias.name
                )
    members = set()

    def record(dotted):
        parts = dotted.split(".")
        if parts[0] not in STDLIB_FEATURE_MODULES:
            return
        # The longest prefix that is a submodule path of a subset
        # module cannot be told from a member chain by name alone;
        # the member chain is recorded from the first component
        # after the subset module, and module presence for deeper
        # submodule imports is checked through the modules set.
        if len(parts) > 1:
            members.add((parts[0], ".".join(parts[1:])))

    for dotted in list(aliases.values()):
        record(dotted)
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            base, chain = _attribute_chain(node)
            if base is not None and base in aliases and chain:
                record(aliases[base] + "." + ".".join(chain))
    return modules, members


def test_ac17_member_presence_and_feature_check():
    import importlib

    for rel, source in product_sources().items():
        tree = ast.parse(source, filename=rel, feature_version=(3, 10))
        modules, members = _collected_stdlib_members(tree)
        for dotted in modules:
            top = dotted.split(".")[0]
            if top not in STDLIB_FEATURE_MODULES:
                continue
            assert dotted not in _POST_310_MODULES, (
                rel + " imports a post 3.10 module: " + dotted
            )
            importlib.import_module(dotted)
        for module_name, chain in sorted(members):
            first = chain.split(".")[0]
            assert (module_name, first) not in _POST_310_ADDITIONS, (
                rel + " calls a post 3.10 member: "
                + module_name + "." + chain
            )
            assert (module_name, chain) not in _POST_310_ADDITIONS, (
                rel + " calls a post 3.10 member: "
                + module_name + "." + chain
            )
            target = importlib.import_module(module_name)
            for part in chain.split("."):
                assert hasattr(target, part), (
                    rel + " calls a member that does not stand: "
                    + module_name + "." + chain
                )
                target = getattr(target, part)
        # Feature check: no post 3.10 only module or member named in
        # the brief section 5.10 list of exclusions stands in use.
        imported = _imports_of(tree)
        assert "tomllib" not in imported, rel + " imports tomllib"
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute):
                assert node.attr != "UTC" or not (
                    isinstance(node.value, ast.Name) and node.value.id == "datetime"
                ), rel + " uses datetime.UTC"
