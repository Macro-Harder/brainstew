"""Slice S-02, page discovery. AC-4 in part: the discovery and
symlink-skip part, with the discovery form of DESIGN-BRIEF.md
sections 5.4 and 5.7 and DESIGN-PLAN.md section 3.3, opening 20, and
opening 21.

Discovery walks the four page folders in the order sources, entities,
concepts, synthesis, files in ascending file name order, non-recursive,
.md files only. A symlinked page file or page folder is skipped in
discovery and recorded in the PageSet skipped list, never refused at
that level and never followed. Root resolution is the separate
construction of opening 21: resolve_root refuses, as a Refused result,
a symlinked root component, wiki directory, index file, or log file,
and does not refuse for a symlinked ancestor above the root.

Product modules are imported inside test bodies, never at module
level, so this file collects cleanly while the product does not exist
and every failure is attributable to the missing product alone.
"""

import dataclasses
import os

import pytest


PAGE = """---
title: {title}
type: {kind}
summary: {summary}
sources: {sources}
updated: 2026-01-15
---
{body}
"""

FOLDERS = (
    ("sources", "source"),
    ("entities", "entity"),
    ("concepts", "concept"),
    ("synthesis", "synthesis"),
)


def write_page(folder, slug, kind=None, title=None, body="A claim.\n"):
    folder.mkdir(parents=True, exist_ok=True)
    kind = kind or dict(FOLDERS)[folder.name]
    sources = "[raw/river.txt]" if kind == "source" else "[]"
    if kind == "synthesis":
        sources = "[river-source]"
    text = PAGE.format(
        title=title or slug.replace("-", " ").title(),
        kind=kind,
        summary="Summary of " + slug,
        sources=sources,
        body=body,
    )
    path = folder / (slug + ".md")
    path.write_text(text, encoding="utf-8")
    return path


def make_wiki(root, pages=()):
    """pages: tuples of (folder name, slug). Returns the root path."""
    wiki = root / "wiki"
    wiki.mkdir(parents=True, exist_ok=True)
    (root / "AGENTS.md").write_text("# Test Wiki\n", encoding="utf-8")
    (wiki / "index.md").write_text("# Test Wiki\n", encoding="utf-8")
    (wiki / "log.md").write_text("", encoding="utf-8")
    for folder_name, slug in pages:
        write_page(wiki / folder_name, slug)
    return root


def fields_of(value):
    if dataclasses.is_dataclass(value):
        return {f.name: getattr(value, f.name) for f in dataclasses.fields(value)}
    return {}


def get_named(value, names, what):
    data = fields_of(value)
    for name in names:
        if name in data:
            return data[name]
    raise AssertionError(what + " not reachable under any planned name: " + repr(names))


def pages_of(page_set):
    return list(get_named(page_set, ("pages", "records", "page_records"), "page list"))


def skipped_of(page_set):
    return list(
        get_named(page_set, ("skipped", "skipped_paths", "skipped_files"), "skipped list")
    )


def skipped_count_of(page_set):
    data = fields_of(page_set)
    if "skipped_count" in data:
        return data["skipped_count"]
    return len(skipped_of(page_set))


def unreadable_count_of(page_set):
    data = fields_of(page_set)
    for name in ("unreadable_count", "unreadable"):
        if name in data and isinstance(data[name], int):
            return data[name]
    raise AssertionError("unreadable count not reachable on the page set")


def stray_of(page_set):
    return list(get_named(page_set, ("stray", "strays", "stray_list"), "stray list"))


def stray_counts_of(page_set):
    data = fields_of(page_set)
    md = None
    other = None
    for name in ("stray_markdown_count", "stray_markdown", "markdown_stray_count"):
        if name in data and isinstance(data[name], int):
            md = data[name]
    for name in ("stray_other_count", "stray_other", "other_stray_count"):
        if name in data and isinstance(data[name], int):
            other = data[name]
    if md is None or other is None:
        strays = stray_of(page_set)
        md = sum(1 for p in strays if str(p).endswith(".md"))
        other = len(strays) - md
    return md, other


def discover(root):
    from brainstew.pages import discover_pages

    return discover_pages(root)


def slugs(page_set):
    return [getattr(p, "slug", None) for p in pages_of(page_set)]


# ---------------------------------------------------------------------
# Discovery form
# ---------------------------------------------------------------------


def test_discovery_finds_pages_in_folder_order_then_file_name_order(tmp_path):
    root = make_wiki(
        tmp_path,
        pages=(
            ("concepts", "zebra-concept"),
            ("sources", "river-source"),
            ("sources", "alpha-source"),
            ("entities", "ferry-entity"),
            ("synthesis", "overview"),
        ),
    )
    page_set = discover(root)
    assert slugs(page_set) == [
        "alpha-source",
        "river-source",
        "ferry-entity",
        "zebra-concept",
        "overview",
    ]


def test_discovery_records_page_shape_fields(tmp_path):
    root = make_wiki(tmp_path, pages=(("sources", "river-source"),))
    (page,) = pages_of(discover(root))
    assert page.slug == "river-source"
    assert str(page.path).endswith("river-source.md")
    assert getattr(page.page_type, "name", str(page.page_type)) in ("Source", "source")
    assert page.title == "River Source"
    assert page.summary == "Summary of river-source"
    assert tuple(page.sources) == ("raw/river.txt",)
    assert page.updated.isoformat() == "2026-01-15"
    assert page.body.rstrip().endswith("A claim.")


def test_discovery_is_non_recursive_and_markdown_only(tmp_path):
    root = make_wiki(tmp_path, pages=(("sources", "river-source"),))
    nested = tmp_path / "wiki" / "sources" / "nested"
    nested.mkdir()
    write_page(nested, "nested-page", kind="source")
    (tmp_path / "wiki" / "sources" / "notes.txt").write_text(
        "not a page\n", encoding="utf-8"
    )
    page_set = discover(root)
    assert slugs(page_set) == ["river-source"]


def test_absent_page_folders_are_treated_as_empty(tmp_path):
    root = make_wiki(tmp_path, pages=(("sources", "river-source"),))
    page_set = discover(root)
    assert slugs(page_set) == ["river-source"]
    assert skipped_count_of(page_set) == 0


def test_stray_files_are_recorded_and_counted_split(tmp_path):
    root = make_wiki(tmp_path, pages=(("sources", "river-source"),))
    nested = tmp_path / "wiki" / "sources" / "nested"
    nested.mkdir()
    write_page(nested, "nested-page", kind="source")
    (tmp_path / "wiki" / "loose.md").write_text("# Loose\n", encoding="utf-8")
    (tmp_path / "wiki" / "sources" / "notes.txt").write_text(
        "not a page\n", encoding="utf-8"
    )
    page_set = discover(root)
    md_count, other_count = stray_counts_of(page_set)
    assert md_count == 2
    assert other_count == 1
    # A stray file stands in no part of the skipped figure.
    assert skipped_count_of(page_set) == 0


def test_clean_wiki_has_no_strays_and_no_skips(tmp_path):
    root = make_wiki(tmp_path, pages=(("sources", "river-source"),))
    page_set = discover(root)
    assert stray_counts_of(page_set) == (0, 0)
    assert skipped_count_of(page_set) == 0
    assert unreadable_count_of(page_set) == 0


def test_schema_name_is_carried_on_the_page_set(tmp_path):
    root = make_wiki(tmp_path, pages=(("sources", "river-source"),))
    page_set = discover(root)
    assert get_named(page_set, ("schema_name",), "schema name") == "Test Wiki"


# ---------------------------------------------------------------------
# Read bounds as discovery outcomes (brief section 5.7)
# ---------------------------------------------------------------------


def test_oversize_page_stands_as_a_faulted_page_with_the_size(tmp_path):
    root = make_wiki(tmp_path, pages=(("sources", "river-source"),))
    big = tmp_path / "wiki" / "sources" / "big-page.md"
    big.write_bytes(b"x" * 1_000_001)
    page_set = discover(root)
    by_slug = {p.slug: p for p in pages_of(page_set)}
    assert "big-page" in by_slug
    faulted = by_slug["big-page"]
    assert type(faulted).__name__ == "FaultedPage"
    assert not hasattr(faulted, "body")
    state = faulted.read_state
    assert type(state).__name__ == "Oversize"
    size = get_named(state, ("size", "size_bytes", "bytes"), "oversize size")
    assert size == 1_000_001
    assert unreadable_count_of(page_set) >= 1


def test_undecodable_page_stands_as_a_faulted_page(tmp_path):
    root = make_wiki(tmp_path, pages=(("sources", "river-source"),))
    bad = tmp_path / "wiki" / "sources" / "bad-bytes.md"
    bad.write_bytes(b"\xff\xfe\x00 not utf-8")
    page_set = discover(root)
    by_slug = {p.slug: p for p in pages_of(page_set)}
    assert type(by_slug["bad-bytes"]).__name__ == "FaultedPage"
    assert type(by_slug["bad-bytes"].read_state).__name__ == "Unreadable"
    assert unreadable_count_of(page_set) >= 1


def test_frontmatter_faulted_page_carries_no_content_fields(tmp_path):
    root = make_wiki(tmp_path, pages=(("sources", "river-source"),))
    broken = tmp_path / "wiki" / "sources" / "broken-page.md"
    broken.write_text("no fence at all\n", encoding="utf-8")
    page_set = discover(root)
    by_slug = {p.slug: p for p in pages_of(page_set)}
    faulted = by_slug["broken-page"]
    assert type(faulted).__name__ == "FaultedPage"
    assert type(faulted.read_state).__name__ == "FrontmatterFaulted"
    assert not hasattr(faulted, "body")


# ---------------------------------------------------------------------
# Symlink skip in discovery (AC-4 discovery part, opening 21):
# a symlinked page file or page folder is skipped and recorded,
# never followed and never a refusal at this level.
# ---------------------------------------------------------------------


def test_symlinked_page_file_is_skipped_and_recorded(tmp_path):
    root = make_wiki(tmp_path, pages=(("sources", "river-source"),))
    outside = tmp_path / "outside.md"
    outside.write_text("outside\n", encoding="utf-8")
    os.symlink(outside, tmp_path / "wiki" / "sources" / "linked-page.md")
    page_set = discover(root)
    assert slugs(page_set) == ["river-source"]
    assert skipped_count_of(page_set) == 1
    assert any("linked-page" in str(p) for p in skipped_of(page_set))


def test_symlinked_page_folder_is_skipped_and_recorded(tmp_path):
    root = make_wiki(tmp_path, pages=(("sources", "river-source"),))
    outside_dir = tmp_path / "outside-pages"
    outside_dir.mkdir()
    write_page(outside_dir, "outside-page", kind="entity")
    os.symlink(outside_dir, tmp_path / "wiki" / "entities", target_is_directory=True)
    page_set = discover(root)
    assert slugs(page_set) == ["river-source"]
    assert skipped_count_of(page_set) == 1
    assert any("entities" in str(p) for p in skipped_of(page_set))


def test_symlinked_page_is_not_counted_as_a_stray(tmp_path):
    root = make_wiki(tmp_path, pages=(("sources", "river-source"),))
    outside = tmp_path / "outside.md"
    outside.write_text("outside\n", encoding="utf-8")
    os.symlink(outside, tmp_path / "wiki" / "sources" / "linked-page.md")
    page_set = discover(root)
    assert stray_counts_of(page_set) == (0, 0)


# ---------------------------------------------------------------------
# Link extraction (brief section 5.3, plan section 3.5 opening 3):
# extract_links returns the [[slug]] links of a body as a tuple of
# str, in document order, duplicates kept, with code fence and code
# span text excluded, which is example text and not a link.
# ---------------------------------------------------------------------


def links(body):
    from brainstew.pages import extract_links

    return extract_links(body)


def test_extract_links_returns_links_in_document_order():
    body = "See [[river-source]] first, then [[ferry-entity]].\n"
    assert links(body) == ("river-source", "ferry-entity")


def test_extract_links_keeps_duplicate_links():
    body = "[[river-source]] and [[ferry-entity]] and [[river-source]] again.\n"
    assert links(body) == ("river-source", "ferry-entity", "river-source")


def test_extract_links_accepts_the_slug_form():
    body = "[[a]] [[a1]] [[x-2-y]] [[river-source]]\n"
    assert links(body) == ("a", "a1", "x-2-y", "river-source")


def test_extract_links_finds_no_link_in_plain_text():
    assert links("No links stand in this body.\n") == ()


def test_extract_links_ignores_markdown_links_and_image_syntax():
    body = "A [River](river-source) link and a ![Ferry](ferry.png) image.\n"
    assert links(body) == ()


def test_extract_links_excludes_code_span_text():
    body = "The form `[[code-span-slug]]` is an example; [[river-source]] is a link.\n"
    assert links(body) == ("river-source",)


def test_extract_links_excludes_fenced_code_block_text():
    body = "Before.\n```\n[[fenced-slug]]\n```\nAfter [[river-source]].\n"
    assert links(body) == ("river-source",)


def test_extract_links_excludes_a_fenced_block_with_a_language_marker():
    body = "```markdown\n[[fenced-slug]]\n```\n[[river-source]]\n"
    assert links(body) == ("river-source",)


def test_extract_links_unterminated_bracket_pair_is_plain_text():
    assert links("An [[open pair with no closing brackets\n") == ()


def test_extract_links_target_with_whitespace_is_not_a_link():
    body = "[[river source]] is not a link; [[river-source]] is.\n"
    assert links(body) == ("river-source",)


def test_extract_links_empty_target_is_not_a_link():
    body = "An [[]] pair is not a link; [[river-source]] is.\n"
    assert links(body) == ("river-source",)


def test_extract_links_scheme_target_is_not_a_wiki_link():
    assert links("See [[https://example.com/river-source]] here.\n") == ()


def test_extract_links_fragment_target_is_not_a_wiki_link():
    assert links("See [[#crossing]] here.\n") == ()


def test_extract_links_absolute_path_target_is_not_a_wiki_link():
    assert links("See [[/wiki/river-source]] here.\n") == ()


def test_extract_links_relative_path_target_is_not_a_wiki_link():
    body = "See [[folder/river-source]] and [[../river-source]] here.\n"
    assert links(body) == ()


# ---------------------------------------------------------------------
# Root resolution (opening 21 and section 3.3): the Refused variant
# for symlink cases at or below the root, the MissingTying variant
# for a missing tying file, and no refusal for an ancestor symlink.
# ---------------------------------------------------------------------


def resolve(root):
    from brainstew.pages import resolve_root

    return resolve_root(root)


def test_resolve_root_accepts_a_plain_wiki(tmp_path):
    root = make_wiki(tmp_path, pages=(("sources", "river-source"),))
    result = resolve(root)
    assert type(result).__name__ == "Resolved"


def test_resolve_root_refuses_a_symlinked_root(tmp_path):
    real = tmp_path / "real"
    make_wiki(real, pages=(("sources", "river-source"),))
    link = tmp_path / "link"
    os.symlink(real, link, target_is_directory=True)
    result = resolve(link)
    assert type(result).__name__ == "Refused"


def test_resolve_root_refuses_a_symlinked_wiki_directory(tmp_path):
    root = make_wiki(tmp_path, pages=(("sources", "river-source"),))
    real_wiki = tmp_path / "real-wiki"
    (tmp_path / "wiki").rename(real_wiki)
    os.symlink(real_wiki, tmp_path / "wiki", target_is_directory=True)
    result = resolve(root)
    assert type(result).__name__ == "Refused"


def test_resolve_root_refuses_a_symlinked_index_file(tmp_path):
    root = make_wiki(tmp_path, pages=(("sources", "river-source"),))
    outside = tmp_path / "outside-index.md"
    outside.write_text("# Test Wiki\n", encoding="utf-8")
    (tmp_path / "wiki" / "index.md").unlink()
    os.symlink(outside, tmp_path / "wiki" / "index.md")
    result = resolve(root)
    assert type(result).__name__ == "Refused"


def test_resolve_root_refuses_a_symlinked_log_file(tmp_path):
    root = make_wiki(tmp_path, pages=(("sources", "river-source"),))
    outside = tmp_path / "outside-log.md"
    outside.write_text("", encoding="utf-8")
    (tmp_path / "wiki" / "log.md").unlink()
    os.symlink(outside, tmp_path / "wiki" / "log.md")
    result = resolve(root)
    assert type(result).__name__ == "Refused"


def test_resolve_root_refuses_where_there_is_no_wiki_directory(tmp_path):
    result = resolve(tmp_path)
    assert type(result).__name__ == "Refused"


def test_resolve_root_reports_a_missing_tying_file_as_missing_tying(tmp_path):
    root = make_wiki(tmp_path, pages=(("sources", "river-source"),))
    (tmp_path / "wiki" / "log.md").unlink()
    result = resolve(root)
    assert type(result).__name__ == "MissingTying"
    held = fields_of(result)
    assert any("log.md" in str(v) for v in held.values())


def test_resolve_root_reports_a_missing_index_file_as_missing_tying(tmp_path):
    root = make_wiki(tmp_path, pages=(("sources", "river-source"),))
    (tmp_path / "wiki" / "index.md").unlink()
    result = resolve(root)
    assert type(result).__name__ == "MissingTying"
    held = fields_of(result)
    assert any("index.md" in str(v) for v in held.values())


def test_resolve_root_does_not_refuse_for_a_symlinked_ancestor(tmp_path):
    real_parent = tmp_path / "real-parent"
    real_parent.mkdir()
    root = make_wiki(real_parent / "kit", pages=(("sources", "river-source"),))
    link_parent = tmp_path / "link-parent"
    os.symlink(real_parent, link_parent, target_is_directory=True)
    result = resolve(link_parent / "kit")
    assert type(result).__name__ == "Resolved"


# ---------------------------------------------------------------------
# Step 15 round 1 cures, brainstew-fix-15. Each test below pins one
# register item and fails on the product as it stood at the round
# opening (build head 48148a9).
# ---------------------------------------------------------------------

import pathlib
import subprocess
import sys


def schema_failure_of(page_set):
    return get_named(
        page_set,
        ("schema_failure", "schema_error", "schema_read_failure"),
        "schema failure",
    )


def test_r15_03_missing_schema_file_is_not_a_skipped_symlink(tmp_path):
    root = make_wiki(tmp_path, pages=(("sources", "river-source"),))
    (root / "AGENTS.md").unlink()
    page_set = discover(root)
    assert not any("AGENTS.md" in str(p) for p in skipped_of(page_set))
    assert skipped_count_of(page_set) == 0
    failure = schema_failure_of(page_set)
    assert failure
    assert "could not be read" in str(failure)


def test_r15_03_unreadable_schema_file_is_not_a_skipped_symlink(tmp_path):
    root = make_wiki(tmp_path, pages=(("sources", "river-source"),))
    (root / "AGENTS.md").write_bytes(b"\xff\xfe not utf-8")
    page_set = discover(root)
    assert not any("AGENTS.md" in str(p) for p in skipped_of(page_set))
    assert skipped_count_of(page_set) == 0
    failure = schema_failure_of(page_set)
    assert failure
    assert "could not be read" in str(failure)


def test_r15_04_non_utf8_index_returns_a_fault_value_not_a_raise():
    from brainstew.pages import parse_index

    result = parse_index(b"\xff\xfe not utf-8")
    faults = list(get_named(result, ("faults",), "index faults"))
    assert faults
    assert any("UTF-8" in str(f) for f in faults)


def test_r15_06_index_fault_text_is_bounded():
    from brainstew.pages import parse_index

    line = "x" * 5000
    result = parse_index("# Test Wiki\n\n## Sources\n" + line + "\n")
    faults = list(get_named(result, ("faults",), "index faults"))
    assert len(faults) == 1
    assert len(str(faults[0])) <= 210
    assert str(faults[0]).startswith("x" * 100)


def test_r15_10_fifo_in_a_page_folder_is_reported_not_hung(tmp_path):
    root = make_wiki(tmp_path, pages=(("sources", "river-source"),))
    (root / "wiki" / "concepts").mkdir(parents=True, exist_ok=True)
    os.mkfifo(root / "wiki" / "concepts" / "zz-fifo.md")
    code = (
        "import sys\n"
        "from brainstew.pages import discover_pages\n"
        "page_set = discover_pages(sys.argv[1])\n"
        "for page in page_set.pages:\n"
        "    print(page.slug, type(page.read_state).__name__)\n"
        "print('unreadable:', page_set.unreadable_count)\n"
    )
    env = dict(os.environ)
    build_root = str(pathlib.Path(__file__).resolve().parent.parent)
    env["PYTHONPATH"] = build_root + os.pathsep + env.get("PYTHONPATH", "")
    try:
        run = subprocess.run(
            [sys.executable, "-c", code, str(root)],
            capture_output=True,
            text=True,
            timeout=10,
            env=env,
        )
    except subprocess.TimeoutExpired:
        raise AssertionError("discovery hung on a FIFO page file")
    assert run.returncode == 0, run.stderr
    assert "zz-fifo" in run.stdout
    assert "unreadable: 1" in run.stdout


def test_r15_11_discovery_records_file_states_and_detects_change(tmp_path):
    from brainstew.pages import state_changed_during_run

    root = make_wiki(tmp_path, pages=(("sources", "river-source"),))
    page_set = discover(root)
    states = get_named(
        page_set,
        ("file_states", "read_files", "read_file_states"),
        "recorded file states",
    )
    assert states
    assert any("river-source" in str(entry[0]) for entry in states)
    assert state_changed_during_run(page_set) is False
    page_path = root / "wiki" / "sources" / "river-source.md"
    page_path.write_text(
        page_path.read_text(encoding="utf-8") + "A later line.\n",
        encoding="utf-8",
    )
    assert state_changed_during_run(page_set) is True


def test_r15_13_bom_schema_title_reads_as_its_plain_form(tmp_path):
    root = make_wiki(tmp_path, pages=(("sources", "river-source"),))
    (root / "AGENTS.md").write_bytes(b"\xef\xbb\xbf# Test Wiki\n")
    page_set = discover(root)
    assert get_named(page_set, ("schema_name",), "schema name") == "Test Wiki"
    assert schema_failure_of(page_set) is None


def test_r15_15_page_named_directory_is_counted_as_stray_markdown(tmp_path):
    root = make_wiki(tmp_path, pages=(("sources", "river-source"),))
    (root / "wiki" / "concepts").mkdir(parents=True, exist_ok=True)
    (root / "wiki" / "concepts" / "zz-dir.md").mkdir()
    page_set = discover(root)
    markdown, _other = stray_counts_of(page_set)
    assert markdown >= 1
