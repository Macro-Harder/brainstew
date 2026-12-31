---
name: wiki-query
description: Answer a question from the wiki, and file the answer when the filing test is met.
---

# Query workflow

Invocation: the commands in this workflow are run in module form, python3 -m brainstew, from any working directory after the kit install step stands done, with --root naming the wiki root. The console form wiki takes the same arguments. Lint in strict form is python3 -m brainstew lint --strict --root ROOT, search is python3 -m brainstew search QUERY --limit N --root ROOT, and the log tail is python3 -m brainstew log -n N --root ROOT.

1. Lint first duty: run the lint command in strict form before answering, so an index disagreement that stands between operation closings is reported at the start of this sitting and not left unreported. Address a standing finding under the lint workflow before the answer is given, or report it with the answer.
2. Search the wiki. Read the selected pages in full.
3. Synthesis freshness statement: where the answer is built from a synthesis page, compare the updated values of the pages in that page sources field against the synthesis page updated value, and state in the answer, beside its as of display, any source that stands newer than the synthesis page.
4. Answer with citations to pages read in full. Citation placement: a citation stands inside the sentence it supports, before the closing full stop of that sentence. The pair below shows the two forms on one claim. The form that counts: "The first crossing of the day leaves the north bank at six in the morning, as [[crossing-schedule]] records." The form that does not count: "The first crossing of the day leaves the north bank at six in the morning. [[crossing-schedule]]" In the second form the link stands after the full stop, and the claim counts as uncited.
5. Filing test: file the answer as a synthesis page in the four section form, Question, Answer, Evidence, Open questions, when the answer is durable, fully cited, and likely to be asked again or built on. Otherwise give the answer without filing, and write nothing.
6. Where filing: run the root confirmation duty from AGENTS.md before the first write. Create the synthesis page following the write protocol and the change hash check, citing every claim, with one link per section as AGENTS.md states. Add one incoming body link to the filed page from one of the pages its Evidence section lists, in that page body, unless that page already links to it, so the filed page does not stand as an orphan at closing. Run the claim support spot check before the log append, so the query entry can record it. Update wiki/index.md, append the query entry to wiki/log.md under the log append date duty, read the log tail back, run the filing test in its sharp form, and run lint to strict clean before closing. The staleness review duty applies to a page this workflow updates, with the record in the filing log entry. Do the closing copy duty before the operation reports closed.
7. Standing record appends: appending a new snapshot to a standing record page is filed as an ingest, the new snapshot material named as the source, the standing page updated, and the log entry taking the ingest form naming the snapshot. No other log operation value is used for such an append.

Worked log entry for this workflow, in its exact form:

```markdown
## [2026-12-30] query | A question answered and filed
- Searched the wiki and read the selected pages in full.
- Filed the answer as a synthesis page and updated wiki/index.md.
- Spot check recorded in this entry for each page the filing created or updated.
- Closing strict lint: exit 0, 0 errors, 0 warnings.
```
