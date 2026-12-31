---
name: wiki-ingest
description: Ingest one named raw source into the wiki.
---

# Ingest workflow

Invocation: the commands in this workflow are run in module form, python3 -m brainstew, from any working directory after the kit install step stands done, with --root naming the wiki root. The console form wiki takes the same arguments. Lint in strict form is python3 -m brainstew lint --strict --root ROOT, and search is python3 -m brainstew search QUERY --limit N --root ROOT.

1. Check the named raw file itself. If it is a symlink, resolves outside raw/, or is not a regular file, stop and report before any read and before any write, naming the file and the ground, and ingest nothing from it.
2. Raw path pre-check: before any page is written, test every raw path this sitting would cite against the raw path form of the schema: raw/<name>, one file name in one path step, made of letters, digits, hyphens, underscores, and dots, beginning with a letter or a digit, with no space and no comma. A path that fails that form stops the sitting before any write, with the refusal and the failing path recorded in the sitting record. Do not rename raw material, because raw files are read only. The material must be supplied again under a name that stands in that form before the ingest can proceed.
3. Raw read ceiling: a raw file over 1,000,000 bytes, stated as a read ceiling for one file and not as a supported size, or a raw file that does not decode as UTF-8, stops the sitting before any write, with the file and the reason recorded. No partial read of a raw file is ingested.
4. Run the root confirmation duty from AGENTS.md before the first write.
5. Read the named raw file in full. Search the wiki for existing pages on its entities and concepts.
6. Run the lint command in strict form as a baseline before the first write. Record the result in the operation working notes, and name any pre-existing findings as pre-existing in the ingest log entry. Where the baseline run cannot run because the wiki directory is missing or refused, the exit 2 cases govern and nothing is written.
7. Create or update the source page and the needed entity and concept pages, citing every new claim. Citation placement: a citation stands inside the sentence it supports, before the closing full stop of that sentence. The pair below shows the two forms on one claim. The form that counts: "The ferry crosses between the north bank and the south bank, as [[river-ferry]] records." The form that does not count: "The ferry crosses between the north bank and the south bank. [[river-ferry]]" In the second form the link stands after the full stop, and the claim counts as uncited. Set the updated field of each created or changed page to the date of the operation, under the updated date stop form in AGENTS.md. Follow the write protocol and the change hash check in AGENTS.md for every page write. Keep one link per section: within one section, link a given page at most once, because two claims in one section that each link the same page raise DP01. No ingest receipt stands in this version.
8. Re-ingest correction form: on a re-ingest of changed raw material, work the source page for that raw file claim by claim. Claims the new text still supports stand unchanged, claims it supports in changed form are corrected to it, new supported claims are added, and a claim the new text no longer supports moves into a dated correction section on that page under the correction form in AGENTS.md, rather than being removed without a record. Where the earlier operation has closed, a change to a filed claim follows the correction form rather than a quiet edit. A re-ingest that changes no page closes with one log entry naming the raw file read and stating that no page was created or updated, with no page updated value moved, and with the spot check and the closing strict lint recorded in that entry.
9. Run the staleness review duty from AGENTS.md for each page this operation updates.
10. Run the claim support spot check from AGENTS.md now, before the log append, so the ingest entry can record the checked claims by page and claim opening words.
11. Update wiki/index.md through the write protocol, after the change hash check passes on the index.
12. Append the ingest entry to wiki/log.md under the log append date duty, naming the pages created or updated, the spot check claims, and any pre-existing findings. Read the log tail back before closing, and do not close if the appended entry does not stand in the log in the form written.
13. Run the filing test from AGENTS.md in its sharp form, then run lint, fix under the lint workflow, and re-run until strict lint is clean, then do the closing copy duty, before the operation closes.

Worked log entry for this workflow, in its exact form:

```markdown
## [2026-12-30] ingest | River Ferry example ingested
- Read raw/river-ferry.txt in full.
- Created river-ferry, river-ferry-entity, crossing-schedule, and river-ferry-overview.
- Updated wiki/index.md and appended this entry to wiki/log.md.
- Spot check: river-ferry on "The ferry crosses", river-ferry-entity on "The ferry boat", crossing-schedule on "The first crossing", river-ferry-overview on "The ferry links".
- Baseline strict lint before the first write: exit 0, 0 errors, 0 warnings, no pre-existing findings.
- Closing strict lint: exit 0, 0 errors, 0 warnings.
```

Ceiling split duty: where a page this sitting maintains approaches the per file read ceiling, split it before it reaches the ceiling, into two pages joined by links, with the index and log duties of the sitting done for both pages.
