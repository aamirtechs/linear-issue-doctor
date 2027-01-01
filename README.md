# linear-issue-doctor

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/aamirtechs/linear-issue-doctor/blob/main/LICENSE) [![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://github.com/aamirtechs/linear-issue-doctor/issues)

A zero-dependency Python CLI that audits a Linear
issue CSV export offline. Linear will happily keep an
Urgent issue untouched for two weeks, an issue open in
a cycle that ended last month, the same title filed
twice in one project, labels spelled `Bug` and `bug`
as if they were two labels, a Done status with no
Completed date, and one person quietly holding most
of the overdue list, and nobody notices until the
sprint review, the migration, or the backlog report
stops adding up. Linear's own views chart the data as
recorded. This tool audits the export itself for the
contradictions: duplicate issue ids and titles, stale,
very old, unassigned, unestimated, and no-priority
open work, overdue and urgent-stale issues, past-cycle
leftovers, breached SLAs, and status and date
contradictions.

It runs on your own machine, in CI, or inside a
cleanup script, with no account, no API token and no
network. No backlog data leaves the machine, which
matters when the file is the whole backlog.

## Try it in your browser

No install needed:
[aamirtechs.github.io/linear-issue-doctor](https://aamirtechs.github.io/linear-issue-doctor/)
runs the same audit 100% in your browser, with the
bundled sample loaded. Nothing is uploaded.

## Install

Requires Python 3.9 or newer. No dependencies beyond
the standard library.

```bash
pip install linear-issue-doctor
```

Or run it straight from the source checkout:

```bash
python3 linear_issue_doctor.py examples/sample.csv --as-of 2026-12-24
```

## Input

One issue per row, as Linear exports issues to CSV
(Settings, Administration, Import Export, or an issue
view export). The only required column is `ID` or
`Title`; a file with neither is rejected with exit 2
and the aliases tried are listed. Optional columns
the checks use when present, using Linear's official
column names: `Team`, `Description`, `Status`,
`Estimate`, `Priority`, `Project ID`, `Project`,
`Creator`, `Assignee`, `Labels`, `Cycle Number`,
`Cycle Name`, `Cycle Start`, `Cycle End`, `Created`,
`Updated`, `Started`, `Triaged`, `Completed`,
`Canceled`, `Archived`, `Due Date`, `Parent issue`,
`Initiatives`, `Project Milestone`, and
`SLA Status`. Extra columns are ignored, so a full
export works as-is. An optional column that is absent
entirely switches its checks off instead of flagging
every row.

Header matching is case-insensitive, and underscores,
hyphens, slashes, and parentheses fold to spaces, so
`Due Date`, `due_date`, and `DUE-DATE` all match.
Aliases cover re-saved export variants: `Identifier`
or `Issue ID` for the id, `Name` or `Summary` for the
title, `State` for the status, `Points` for the
estimate, `Assigned To`, `Tags` for labels, `Sprint`
for the cycle, `Deadline`, `Created At`, `Updated At`,
and `Parent` for the parent issue.

`Labels` are comma joined in one cell. `Parent issue`
holds the parent identifier, for example `ENG-101`,
and is matched against issue ids in the file, or
titles in re-saved variants that carry titles instead.

Statuses are classified by the words they carry,
because workflow status names are custom: Done,
Completed, Shipped, and similar read as done;
Canceled, Cancelled, and Duplicate read as canceled;
Triage, Backlog, Todo, In Progress, and In Review
read as open. A status matching none of these is
skipped by the status checks, never guessed at.

Priority accepts the word form Linear exports (No
priority, Urgent, High, Medium, Low) and the numeric
form some re-saved files carry (0 is no priority, 1
is Urgent, 2 is High, 3 is Medium, 4 is Low).

Dates accept ISO 8601 with or without a timezone and
the forms spreadsheet round trips produce, such as
`Dec 24, 2026`, `24 Dec 2026`, and `24/12/2026`.

Staleness and overdue are judged as of now by
default. `--as-of YYYY-MM-DD` pins the audit date,
which is how the bundled examples are run below so
their numbers never drift.

## Usage

```bash
# Audit an issue export (exit 1 if any error is found)
python3 linear_issue_doctor.py issues-export.csv

# CI gate: fail on warnings too
python3 linear_issue_doctor.py export.csv --strict

# A 14 day stale window instead of the default 30
python3 linear_issue_doctor.py export.csv --stale-days 14

# Machine-readable findings for a fixing spreadsheet
python3 linear_issue_doctor.py export.csv --format csv --out findings.csv
python3 linear_issue_doctor.py export.csv --json

# Read from stdin
cat export.csv | python3 linear_issue_doctor.py -
```

| Flag | Default | Meaning |
| --- | --- | --- |
| `csv_file` | required | Linear issue CSV path, or `-` for stdin |
| `--format text\|json\|csv` | `text` | Report format; csv is one finding per row |
| `--json` | off | Shortcut for `--format json` |
| `--check` | off | CI gate: exit 1 when any error is found |
| `--strict` | off | Exit 1 on warnings as well as errors |
| `--fail-on error\|warning\|never` | `error` | Fail level; `--strict` and `--check` override it |
| `--stale-days DAYS` | `30` | Days with no update before an open issue is stale; exactly this many counts |
| `--estimate-max N` | `21` | Highest accepted estimate for open issues. `N` must be a non-negative integer. A zero estimate always warns. |
| `--as-of YYYY-MM-DD` | now | Judge overdue, staleness, cycle, and future dates as of this date |
| `--verbose` | off | Show every finding, not just examples |
| `--max-examples N` | `5` | Example findings per check code in text mode |
| `--out FILE` | stdout | Write the report to a file |

Exit codes: 0 clean at the fail level, 1 findings at
or above the fail level, 2 file or usage error
(missing file, or no ID or Title column, so the file
is not a Linear issue export).

## Example

Real output from the bundled messy sample
(`examples/sample.csv`, 35 data rows, one of them
malformed, so 34 issues), first 45 lines:

```text
linear-issue-doctor 1.0.0
Issues: 34  Open: 26  Completed: 5  Canceled: 3
Audit date: 2026-12-24 00:00  Stale limit: 30 days
Health score: 10/100
Errors: 26  Warnings: 24
Overdue: 6  Unassigned open: 1  Unestimated open: 1  No priority open: 1
Stale open: 2  Completed late: 1
Median cycle time: 10 days
Busiest assignee: Ana Ruiz with 7 open issues

By status:
  Todo: 16
  In Progress: 12
  Done: 3
  Canceled: 2
  Triage: 1

By team:
  Engineering: 34

By project:
  Website: 30
  Mobile: 3
  (no project): 1

By priority:
  High: 31
  Urgent: 2
  No priority: 1
Overdue aging:
  1-7 days: 1
  8-30 days: 3
  31-90 days: 2
  over 90 days: 0

Open issues per assignee:
assignee              open overdue errors warnings
Ana Ruiz                 7       4      6        3
Sara Kim                 7       2      6        2
Tom Reed                 6       0      4        5
Maya Chen                5       0      3        3
(unassigned)             1       0      0        4

Per-issue health table (riskiest first):
issue        title                        state     status         assignee         errors warnings score risk  
```

Every finding then prints grouped by code, with the
issue id and what is wrong. The sample exits 1. Its
26 errors and 24 warnings cover most checks in the
tool: six overdue open issues with one assignee
holding four of them, a duplicate and an empty issue
id, an empty title, an invalid estimate, invalid and
future dates, completed, updated, started, triaged,
and canceled dates before the created date, an issue
completed before it started, a cycle ending before it
starts, Completed and Canceled dates on issues whose
status still reads open, a canceled issue also
carrying a Completed date, a parent closed over an
open sub-issue, a self-parent issue, a breached SLA
on open work, and a malformed row, plus warnings for
stale, very old, urgent-stale, and blocked-stale
work, an old triage issue, unassigned, unestimated,
no-priority, and project-less open work, estimate
outliers, a duplicate open title, label spellings
differing only by case, open issues in past cycles, a
late completion that also landed after its cycle
ended, Done and Canceled statuses with no matching
date, an archived issue whose status reads open, a
parent issue missing from the file, and a due date
before the created date.

The other bundled examples:

* `examples/clean.csv`: 10 issues, 0 errors, 0
  warnings, health 100/100, exit 0. It covers a
  sub-issue with an open parent, a fresh triage
  issue, an Urgent issue updated yesterday, and Done
  issues completed on time inside their cycles.
* `examples/warnings-only.csv`: 12 issues, 0 errors,
  20 warnings (a stale and very old issue, unassigned,
  unestimated, no-priority, and project-less open
  work, a duplicate open title, label case variants,
  urgent-stale and blocked-stale issues, an open
  issue in a past cycle, an old triage issue,
  estimate outliers of 0 and 55, a missing created
  date, a late completion after its cycle ended, and
  Done and Canceled statuses with no matching date),
  health 67/100, exit 0 by default and exit 1 with
  `--strict`.

## What it checks

Errors:

* `overdue-open`: due date passed and the issue is
  still open, with the days overdue. Due exactly on
  the audit date is not overdue.
* `duplicate-issue-id`: the same issue id exported
  twice, the classic merged export duplication.
  Compared case-insensitively.
* `empty-issue-id`: a row with no issue id, reported
  by its row number.
* `empty-title`: an empty title or a bare placeholder
  such as TBD, so the issue cannot be searched or
  triaged by title.
* `invalid-estimate`: an estimate that is not a
  non-negative number, so capacity math will skip or
  misread the issue.
* `invalid-date`, `future-date`: a date that does not
  parse, or a created, updated, started, triaged,
  completed, canceled, or archived date after the
  audit date. A future due or cycle date is a plan,
  never flagged.
* `completed-before-created`,
  `updated-before-created`, `started-before-created`,
  `triaged-before-created`,
  `canceled-before-created`,
  `completed-before-started`: dates that read
  backwards.
* `cycle-end-before-start`: a cycle window that reads
  backwards.
* `completed-date-open-status`,
  `canceled-date-open-status`: a Completed or
  Canceled date on an issue whose status still reads
  open, so open reports and closed reports both
  claim it.
* `canceled-with-completed-date`: canceled but also
  carrying a Completed date, so it counts as both
  shipped and dropped.
* `parent-closed-subissue-open`: the parent issue is
  closed but this sub-issue is still open, so the
  parent was closed over live work.
* `self-parent`: an issue naming itself as its
  parent issue, so it rolls up into itself.
* `sla-breached`: an SLA Status that reads as
  breached on an issue that is still open. On closed
  work the same code is a warning, history worth
  counting.
* `malformed-row`: more or fewer cells than the
  header, the sign of an unquoted comma shifting the
  columns. The row is skipped and reported.

Warnings:

* `missing-status`: an open issue has a blank Status.
  Not checked when the export omits the column.
* `stale-open`: open and not updated for at least
  `--stale-days` (default 30, exactly 30 counts).
  Falls back to the created date when there is no
  updated date.
* `very-old-open`: open and created at least 90 days
  before the audit date, even if it was touched
  recently.
* `urgent-stale`: an Urgent issue silent for at least
  7 days, even when the general stale limit is
  longer.
* `blocked-stale`: carrying a blocked label and
  silent for at least `--stale-days`, so the blocker
  is rotting unchased.
* `triage-old`: still in Triage at least 7 days after
  creation, so nobody has accepted or rejected it.
* `unassigned-open`: open with no assignee, so nobody
  owns the next step.
* `unestimated-open`: open with no estimate, so cycle
  capacity planning cannot count it.
* `no-priority-open`: open with no priority set, so
  it sorts with everything undecided.
* `unknown-priority`: a priority value that is not a
  Linear priority, in word or numeric form.
* `missing-project-open`: open and belonging to no
  project, so project progress reports never count it.
* `estimate-outlier`: an open issue has an estimate
  of 0 or more than `--estimate-max` (default 21).
  The warning names the flag and its value when the
  limit differs from 21.
* `duplicate-title-open`: the same normalized title
  on another open issue in the same team and project,
  so the backlog carries the same work twice. The
  first open issue is the original; later ones are
  flagged against it. Closed duplicates are history,
  often recurring work, and never flagged.
* `label-case-variants`: one label spelled with
  different cases across the file, such as `Bug` and
  `bug`, so label filters split one label into
  several. One whole-file finding per label.
* `duplicate-label`: the same label twice on one
  issue, by case.
* `open-in-past-cycle`: open in a cycle whose Cycle
  End has passed, so it was carried over or forgotten
  at cycle close.
* `completed-late`: completed after the due date,
  with the lateness in days. Completed on the due
  date is on time, judged by calendar day.
* `completed-after-cycle-end`: completed after its
  cycle ended, so the cycle report counted work that
  landed late.
* `done-no-completed-date`, `canceled-no-date`: a
  Done or Canceled status with no matching date, so
  cycle time and drop dates cannot be measured.
* `archived-open-status`: archived but the status
  still reads open.
* `parent-not-in-file`: a parent issue matching no
  issue id in this export. A partial export can cause
  this, so it warns rather than errors.
* `overdue-concentration`: one assignee holding more
  than half of at least four overdue issues, at least
  three of them, so one person is the bottleneck for
  late work.
* `open-load-concentration`: one assignee holding
  more than half of at least eight open issues, at
  least five of them, so the backlog load is
  imbalanced.
* `missing-created-date`, `due-before-created`,
  `started-after-due`: an issue whose age cannot be
  judged, a due date before the issue was created,
  or work that started already late.

The summary also prints open, completed, and canceled
counts, overdue, unassigned, unestimated,
no-priority, stale, and completed late counts, median
cycle time for completed issues, the busiest
assignee, by-status, by-team, by-project, and
by-priority breakdowns, overdue aging buckets (1-7,
8-30, 31-90, and over 90 days), an
open-issues-per-assignee table with overdue counts, a
per-issue health table ranked riskiest first (risk
score 10 per error and 3 per warning; HIGH at 20 or
more, MEDIUM at 6 or more), and findings by code.

## Health score

```text
health = max(0, 100 - (100 * errors + 20 * warnings) // issues)
```

One error per issue scores 0. A clean file scores
100. The score is a triage number for comparing
exports over time, not a grade.

## Judgment calls

* Closed state reads every signal: a Completed or
  Canceled date, an Archived date, or a Done or
  Canceled status all read as closed, so a
  contradictory issue draws its contradiction finding
  and not a pile of open-work warnings on top.
* Statuses are classified by their words, not matched
  against one workflow layout. A status the tool
  cannot read is skipped by the status checks,
  because guessing whether "Frobnicate" means done
  would invent findings.
* Missing-field warnings judge open issues only. A
  completed issue with no assignee, estimate,
  priority, or project is history; flagging it would
  bury the open work that still needs decisions.
* Duplicate titles are a warning, not an error, and
  only among open issues in the same team and
  project. Recurring work can share a title on
  purpose, so the merge decision is a human one.
* A parent issue outside the export warns rather than
  errors, because a partial export can make a real
  parent look missing. A parent closed over an open
  sub-issue errors, because both rows are in the file
  and they contradict each other.
* The default estimate limit follows the common
  Fibonacci scale. For a wider scale, use for example
  `--estimate-max 60` to accept estimates up to and
  including 60 points.
* Completed late and past-cycle checks are judged by
  calendar day. An issue completed on its due date,
  or on the last day of its cycle, is on time.
* Thresholds are inclusive: exactly 30 days silent is
  stale, exactly 90 days old is very old, exactly 7
  days silent makes an Urgent issue urgent-stale. The
  stale limit is configurable with `--stale-days`.
* Optional columns that are absent entirely switch
  their checks off: no Assignee column means no
  unassigned findings, and likewise for estimate,
  priority, project, labels, parent, SLA, and the
  rest.
* The audit date defaults to now, and `--as-of` pins
  it, so a scheduled export can be re-audited later
  with the same answer.

## Development

```bash
python3 -m unittest discover -s tests
```

152 tests, zero dependencies. Examples live in
`examples/` and are covered by the test suite, so the
numbers in this README cannot drift silently.

## License

MIT. Copyright (c) 2026 Amir Hussain.
