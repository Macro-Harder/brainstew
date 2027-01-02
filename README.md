# Brainstew

Brainstew is a starter kit for a file based wiki that an agent maintains and a person reads. Source material stands in `raw/` and is read only. The maintained pages stand in `wiki/` as plain markdown files, with an index at `wiki/index.md` and an append only log at `wiki/log.md`. A schema file, `AGENTS.md`, states the page forms and the duties that keep the wiki consistent, and three workflow files under `.agents/skills/` state how the agent ingests a source, answers a question from the wiki, and fixes what lint reports.

The kit also ships a small command line tool, in the Python package `brainstew`, with three read and check commands. The tool reports and searches. It never writes to the wiki. All writing is done by the agent, following the schema and the workflows.

## What is in the kit

- `AGENTS.md`: the schema, meaning the page forms, the shared duties, and the limit lines.
- `.agents/skills/wiki-ingest/SKILL.md`: the ingest workflow.
- `.agents/skills/wiki-query/SKILL.md`: the query workflow.
- `.agents/skills/wiki-lint/SKILL.md`: the lint workflow.
- `brainstew/`: the tool code, with the commands `lint`, `search`, and `log`.
- `raw/` and `wiki/`: a worked example, the River Ferry Wiki, described below.
- `WALKTHROUGH.md`: the worked example walked end to end, from raw source to filed answer.
- `tests/`: the test suite for the tool.
- `LICENSE`: the Apache License, Version 2.0.

## Install

You need Python 3.10 or later and pip. The 3.10 floor is stated and derived from the code, and the install is proved on Python 3.14.4; running on Python 3.10 itself has not been execution tested. From the kit root, run:

```sh
pip install -e .
```

That install needs network access or a pip cache that already holds the setuptools build backend named in `pyproject.toml`, because pip builds the package from this source tree and no wheel ships in the tree. In a fresh environment with neither network access nor that cache, the install cannot build the backend and stops before the `wiki` command stands. That one step installs the package and a console command named `wiki`. Every command can also be run in module form as `python3 -m brainstew`, with the same arguments. The two forms are used interchangeably below.

To run the tests, install pytest as well and run the primary test command from the kit root:

```sh
pip install pytest
python3 -m pytest tests/
```

## Use the commands

Each command takes a `--root` option naming the wiki root. The default root is the current directory, so running a command from the wrong directory operates on that directory as the wiki root. The tool names the root in its output, but it does not check that the root is the wiki you meant, and it asks for no confirmation before reading it. Check the named root when the result looks wrong. The option is accepted before or after the subcommand, and where it stands in both positions, the value after the subcommand wins. A valued option given more than once in one position is refused at exit 2, and the error line names the option and the repeated value; the `--root` in both positions is not a repetition. Every command output names the root it operated on.

Check the wiki structure and citation presence:

```sh
wiki lint --root .
wiki lint --strict --root .
```

With `--strict`, warnings count as errors for the report counts and the exit code. The lint report gives a citation coverage figure per page and as a wiki total, then any findings grouped by check code, then a final count line. Lint reports only. It fixes nothing.

Search the pages:

```sh
wiki search ferry --limit 10 --root .
```

A page matches when any query term matches, case insensitively, as a substring of its title, summary, tags, or body. Hits are scored, with title matches weighing most, and each hit line shows the page slug, its type, its score, its summary, and its updated date. The search header names the root and the command, then gives `hits`, `matched`, and `limit` lines. On a search that returns hit lines, `hits` is the number of hit lines returned and `matched` is the full number of pages that matched. The default limit is 10. When `matched` stands above `hits`, more pages matched than are shown, and a larger `--limit` returns more of them. `--limit 0` returns the header only, with the full matched page count in the header. `--limit 0` with at least one match exits 0, and `--limit 0` with no match exits 1, the same exit codes as a search that returns hits or finds none. Search does not read the index or log content, but a tying file that stands present and unreadable fails the search at exit 1 with the fault named and no header or hits printed, and a missing tying file stands at exit 2.

Read the log:

```sh
wiki log -n 10 --root .
wiki log -n 5 --op ingest --root .
```

Entries come back in file order, newest last. The `--op` option filters to one operation: `ingest`, `query`, or `lint`. A value of `-n 0` returns the header only, at exit 0, reads and parses no entries, and a malformed log does not block it; every other log read parses the whole log file. Log does not read the index content, but a tying file that stands present and unreadable fails the log read at exit 1 with the fault named and no header or entries printed, the `-n 0` form included, and a missing tying file stands at exit 2.

Exit codes follow one table for the three commands. Exit 0 means success: lint found no errors, search returned at least one hit, or log returned its entries or a valid empty result under the filter. A log filter that matches no entries is a valid empty result and stands at exit 0. Exit 1 means a command specific failure: lint found one or more errors, search found no hits, or the log file could not be read as log entries. A search with no hits stands at exit 1 under this table. It is not a fault in the wiki and it is not an internal failure. Exit 1 also covers an unexpected internal failure, which prints one error line and no traceback. Exit 2 means a usage fault or a refused root, such as a root reached through a symlink.


## Check codes

Lint findings carry one of these codes. The list below is the full set the tool can print, in the order the lint report groups them.

- `FM01`: a required frontmatter field is missing.
- `FM02`: a frontmatter field value is not valid, including a sources entry or raw path in the wrong form, and a page that cannot be read.
- `TY01`: the page type does not match the folder the page stands in.
- `DU01`: two pages share one slug, compared without regard to letter case.
- `SY01`: a symlinked page file or page folder was skipped in discovery, or a page folder could not be listed and was skipped. This code is a warning.
- `LK01`: a double bracket link names a slug that no page carries.
- `OR01`: no other page links to this page, and it is not listed as a source page for a raw file. This code is a warning.
- `IX01`: the index does not list every page exactly once under its type heading. The same code covers a missing index file, a missing index title line, and a disagreement between the index title line and the schema title line.
- `IX02`: an index entry names a slug that no page carries.
- `IX03`: the index headings do not stand in the stated order.
- `LG01`: a log heading does not match the log heading form. In a lint report the same code covers a missing log file.
- `LG02`: a log entry date is not a real calendar date.
- `LG03`: a page stands in the page set and in the index, and no log entry body names it by its slug or by its file path.
- `SR01`: a sources entry resolves to nothing, or a page names itself as its own source.
- `SL01`: a page file name is not a lawful slug, in lower case letters, digits, and hyphens.
- `AS01`: an as of stamp in a page body carries a date that is not a real calendar date.
- `SD01`: the summary in the index entry differs from the summary in the page frontmatter.
- `LO01`: a log entry date is earlier than the date of the entry before it.
- `DP01`: the same slug is linked more than once within one section of one page body. This code is a warning.
- `CV01`: a page carries a claim with no citation, as the citation coverage figure reports. This code is a warning.

## Named commands

- Primary test command: `python3 -m pytest tests/`
- First run: `python3 -m brainstew lint --strict --root .`
- Reject run: `python3 -m brainstew lint --root no-such-wiki`

The reject run names a root that does not stand, so it shows the refusal form: one error line on standard error and exit 2, with nothing on standard output.

## Use the workflows

Give the kit to an agent that reads `AGENTS.md` and the workflow files, and name the operation you want:

- To add a source, place the file in `raw/` and ask for an ingest of that file, following `.agents/skills/wiki-ingest/SKILL.md`.
- To ask a question, put the question to the agent, following `.agents/skills/wiki-query/SKILL.md`. An answer that is durable, fully cited, and likely to be asked again is filed as a synthesis page. Any other answer is given without filing, and nothing is written.
- To check and repair the wiki, ask for a lint pass, following `.agents/skills/wiki-lint/SKILL.md`.

`WALKTHROUGH.md` shows all three operations on the shipped example, with the exact commands and files at each stage.

## The shipped example

The example wiki is the River Ferry Wiki. Its raw source is `raw/river-ferry.txt`. Its pages are `river-ferry` (a source page), `river-ferry-entity` (an entity page), `crossing-schedule` (a concept page), and `river-ferry-overview` (a worked synthesis page). Every shipped example page carries the tag `example`.

### Removing the example pages

To start your own wiki from this kit, remove the example pages in a sitting under the lint workflow, in this order:

1. Update or remove every link, sources entry, and Evidence listing that names a removed page. The four pages to remove are `river-ferry`, `river-ferry-entity`, `crossing-schedule`, and `river-ferry-overview`.
2. Delete the four page files: `wiki/sources/river-ferry.md`, `wiki/entities/river-ferry-entity.md`, `wiki/concepts/crossing-schedule.md`, and `wiki/synthesis/river-ferry-overview.md`.
3. Update `wiki/index.md` to remove each removed page entry.
4. Append an entry to `wiki/log.md` recording the removal.
5. Run strict lint, `wiki lint --strict --root .`, and finish only when it stands clean.

The raw source `raw/river-ferry.txt` stays when the pages are removed. Raw material with no page accounting for it is the starting state the kit exists to work on.

## Limits

- Lint proves structure and citation presence only, never citation support or claim truth. The citation coverage figure measures citation presence in counted body text only. It does not judge support, and it does not cover headings, code, or blockquote lines.
- No tool in this version detects a change in a file under `raw/`. Lint stays clean over a stale or swapped raw copy, and a reviewer comparing hashes is what catches it in practice.
- Upgrading a standing wiki: this version promises no upgrade path and no conversion duty for a wiki started from this kit, as `AGENTS.md` states. The tool is read only and never writes to the wiki, so reinstalling the tool with `pip install -e .` from the kit root changes no wiki page. Before and after a reinstall, run `wiki lint --strict --root .` over the standing wiki and compare the results; that lint check is the compatibility check this version offers, and it promises nothing beyond what the schema states. If a reinstall fails part way and leaves no wiki command, run the plain recovery reinstall, `pip install -e .` from the kit root, and then run the strict lint check again; the recovery reinstall restores the command and touches no wiki content.
- The root confirmation duty compares two identifiers only. It does not detect a wrong wiki, and no command output claims that it does.

## Potential problem causers

These are the known ways this kit can still cause trouble. Read them before you trust a clean result.

- Wrong folder: each command uses the folder you run it from unless you name a root with `--root`. The tool prints the root it used, but it cannot tell whether that root is the wiki you meant. Check the printed root when a result looks wrong.
- A clean lint result is not proof that the pages are right. Lint checks the page structure and whether citations are present. It does not check whether a citation supports the claim beside it, and it does not judge whether a claim is true.
- A changed source file can pass unnoticed. No command in this version notices when a file under `raw/` changes or is swapped, so lint can stay clean over pages built from an older copy. Keep your own copy of source files that matter, and compare them yourself when you need that check.
- There is no upgrade promise. A later version may not convert a wiki started from this kit. Reinstalling the tool changes no wiki page, and the check this version offers is strict lint before and after the reinstall, with the results compared.
- Python 3.10 is stated as the floor, but it is not yet proved by running the kit on Python 3.10 itself. The install is proved on Python 3.14.4. Treat Python 3.10 as not ready until you have run the install and the tests on it yourself.
- The install can stop without network access. It needs network access or a pip cache that already holds the setuptools build backend, and no ready made package file ships in this tree. In a fresh place with neither, the install stops before the `wiki` command exists.
- Two writers at once are not covered. Do not have two people or two agents edit the same wiki at the same time, and take care when a write is stopped part way through. Check the page, the index, and the log after any stopped write, then run strict lint before you rely on the wiki again.
- Removing the example pages takes care. Deleting only the four page files leaves links and index entries pointing at pages that are gone. Follow the removal order above, record the removal in the log, and finish only when strict lint stands clean.

## License

Licensed under the Apache License, Version 2.0. See the `LICENSE` file for the full text.

Copyright 2026 J.P. Picard aka Macro-Harder
