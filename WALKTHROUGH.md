# Walkthrough: the River Ferry example, from raw source to filed answer

This walkthrough follows one raw source through the whole kit, in the order the work was done. It names the exact files and commands at each stage, and it points to the workflow step that governs each stage rather than restating that step. The shipped example in this tree is the result of this walk. To replay the walk yourself, work on a copy of the tree, so the shipped example stays as it stands.

## Stage 1: install and look at the starting point

Install the kit from the kit root:

```sh
pip install -e .
```

If you are reinstalling over a standing wiki rather than starting fresh, the same install form applies, `pip install -e .` from the kit root. This version promises no upgrade path and no conversion duty for a wiki started from this kit, the tool is read only and never writes to the wiki, and the compatibility check this version offers is strict lint before and after the reinstall, with the results compared. Nothing beyond what `AGENTS.md` states is promised.

The starting files are:

- `raw/river-ferry.txt`, the one raw source. Raw files are read only.
- `wiki/index.md` and `wiki/log.md`, the index and the log of the wiki.
- `AGENTS.md`, the schema, and the three workflow files under `.agents/skills/`.

Every command below runs from the kit root, so the root argument is `.` throughout.

## Stage 2: ingest the raw source

The governing text is the ingest workflow in `.agents/skills/wiki-ingest/SKILL.md`. Its steps 1 to 3 check the raw file itself, its path form, and the read ceiling before anything is written. Its step 4 runs the root confirmation duty from `AGENTS.md`. Its step 5 reads the raw file in full and searches the wiki for pages that already stand on its subjects. Its step 6 runs a baseline strict lint before the first write:

```sh
python3 -m brainstew search ferry --limit 10 --root .
python3 -m brainstew lint --strict --root .
```

Step 7 of the ingest workflow creates the pages the source supports, and steps 9 to 13 run the remaining duties of the operation: the staleness review, the claim support spot check, the index update, the log append and its readback, the filing test, and the closing strict lint. The pages this ingest created are:

- `wiki/sources/river-ferry.md`, the source page for `raw/river-ferry.txt`.
- `wiki/entities/river-ferry-entity.md`, the entity page for the boat Kingfisher.
- `wiki/concepts/crossing-schedule.md`, the concept page for the crossing schedule.

The ingest updated `wiki/index.md` with one entry per page and appended the entry headed `## [2026-12-30] ingest | River Ferry example ingested` to `wiki/log.md`. That entry records the spot check claims and the closing strict lint result for the ingest: exit 0, 0 errors, 0 warnings.

## Stage 3: ask a question and file the answer

The governing text is the query workflow in `.agents/skills/wiki-query/SKILL.md`. Its step 1 runs strict lint before answering. Its step 2 searches the wiki and reads the selected pages in full:

```sh
python3 -m brainstew search ferry --limit 10 --root .
```

The question asked in this walk is the one the filed page carries in its Question section: how do the boat, its schedule, and the two landings stand together for a crossing? Steps 3 and 4 of the query workflow govern the freshness statement and the cited answer. Step 5 is the filing test, and this answer met it, so step 6 filed the answer as a synthesis page:

- `wiki/synthesis/river-ferry-overview.md`, carrying the four sections Question, Answer, Evidence, and Open questions, in that order. Its Evidence section lists `river-ferry`, `river-ferry-entity`, and `crossing-schedule`.

Filing follows step 6 of the query workflow: the index update, the query entry appended to `wiki/log.md`, the log readback, the filing test in its sharp form, and strict lint clean before closing. The filed page also carries a dated correction section, added later under the correction form in `AGENTS.md`, which shows how a claim found wrong after its operation closed is corrected without rewriting the superseded text.

## Stage 4: the final strict lint

The governing text is the lint workflow in `.agents/skills/wiki-lint/SKILL.md`, whose step 4 names the closing strict lint as a check that stands after the last fix pass. Run it at the kit root:

```sh
python3 -m brainstew lint --strict --root .
```

On the shipped example this run stands at exit 0. When a lint run does report findings, each finding line carries a check code, and the README section named Check codes lists every code the tool can print and what each one means. Its report header names the root and the command, its counts stand at 0 errors and 0 warnings, and its coverage total stands at 28 of 28 claims cited. Read the log back with:

```sh
python3 -m brainstew log -n 3 --root .
```

That command returns the three most recent entries, the 2026-12-31 lint entries that record the correction and the two later amendments, in file order, newest last. The ingest and query entries that record this example stand earlier in the log, before those three. The walk is complete: one raw source read in full, three pages created by ingest, one cited answer filed as a synthesis page, and a closing strict lint standing clean over the whole wiki.
