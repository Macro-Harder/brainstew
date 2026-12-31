---
name: wiki-lint
description: Run the lint command in strict form and fix what it reports until clean.
---

# Lint workflow

Invocation: the commands in this workflow are run in module form, python3 -m brainstew, from any working directory after the kit install step stands done, with --root naming the wiki root. The console form wiki takes the same arguments. Lint in strict form is python3 -m brainstew lint --strict --root ROOT.

The lint command reports only and fixes nothing. This workflow fixes, by editing pages, adding links, or updating the index and log. Lint proves structure and citation presence only, never citation support or claim truth.

1. Run the root confirmation duty from AGENTS.md before this workflow writes anything.
2. Run the lint command in strict form. Address every issue it reports, following the write protocol and the change hash check in AGENTS.md for every write.
3. Each fix pass ends in this order: a lint run, then one log entry for the pass under the op lint stating that run error and warning counts, and whether they fell, held, or rose. Log appends follow the log append date duty and the readback duty in AGENTS.md.
4. After the last pass entry, run one closing strict lint. That closing run is a closing check, not a fix pass. The workflow stops only when it stands at exit 0 with zero errors and zero warnings.

Worked log entry for this workflow, in its exact form:

```markdown
## [2026-12-30] lint | A fix pass recorded
- Ran strict lint and addressed the findings it reported.
- That run stood at 1 error and 0 warnings before the pass, and the counts fell.
```

## Teaching case: the faulty fixture repair

A teaching fixture wiki stands in the test fixtures holding exactly three faults: a claim on its source page that is wider than its raw source supports, one page that links the same page twice within one section, and a log whose entry dates stand out of order. The repair walks the faults in this order. First, run the claim support spot check on the source page, find the wider claim against its raw source, and correct that claim to what the raw source supports, in place, because this repair sitting is the operation that holds the fault and no earlier operation closing stands over this fixture copy. Second, join or restate the two claims in the one section so the page is linked once in that section, which clears the duplicate link finding. Third, reorder the log entries to restore non decreasing date order under the log repair exception below, because the log fault is one of the codes that exception names. Each fix pass ends with a lint run and one log entry for the pass, and the repair ends only when a closing strict lint stands at exit 0 with zero errors and zero warnings.

## Log repair exception

Where lint reports LG01, LG02, or LO01 against wiki/log.md, this workflow may make the smallest edit to the faulty entry heading or date, or reorder entries to restore non decreasing date order, that makes the log pass those checks. Where the faulty heading or date cannot be read from the file, the repaired date is not taken from any file timestamp and is not supplied by the agent: the operator supplies the true date at the repair sitting, and the recording entry states that the date was operator supplied and quotes the faulty heading as it stood. Where the operator cannot supply the true date, no repair is made, the stop of the log append date duty stands, and the blockage is reported to the operator as its owner, with no operation closing over it. The same exception, with the same operator confirmation and operator supplied date, covers a last standing entry whose date is later than the operation date and which the operator confirms is a wrong date: that one date may be corrected to the supplied true date, and no other entry is touched. No entry body is changed, no entry is removed, and no new entry content is added by the repair itself. After the repair, the next entry appended to the log is a lint entry recording the fault code, the entry heading before and after the repair or the order change made, and the repair date. Until that entry stands and strict lint is clean, no operation closes. This exception is the only case in which a workflow changes an existing log entry.

## Corrections and page end of life

Corrections after closing and page end of life acts are done under this workflow, in the forms AGENTS.md states. The page end of life form in AGENTS.md covers only a rename the agent performs inside a sitting, in the order that form states. A rename performed outside a sitting is not covered by it and is detected at the next lint under the broken link and index checks.

## Limit lines for this workflow

- Every log read parses the whole log file, a tail read included. One malformed entry anywhere in the file blocks every log read at exit 1 until the log repair exception above cures it. The log has no rotation, archive, or second segment form in this version.
- The citation coverage figure measures citation presence only. A clean figure and a clean lint are never proof of claim truth, citation support, or page quality.
