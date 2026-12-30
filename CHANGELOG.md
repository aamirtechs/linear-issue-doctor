# Changelog

## Unreleased

* Warn about open issues with a blank status when the
  export includes a status column.

## 1.0.0 - 2026-12-24

Initial release.

* Offline audit of one Linear issue CSV export, one
  issue per row, using Linear's official columns (ID,
  Team, Title, Description, Status, Estimate,
  Priority, Project ID, Project, Creator, Assignee,
  Labels, Cycle Number, Cycle Name, Cycle Start,
  Cycle End, Created, Updated, Started, Triaged,
  Completed, Canceled, Archived, Due Date, Parent
  issue, Initiatives, Project Milestone, SLA Status).
  Only the ID or Title column is required; a file with
  neither is rejected with exit 2 and the aliases
  tried are listed. Header matching is
  case-insensitive and folds underscores, hyphens,
  slashes, and parentheses to spaces, so due_date and
  DUE-DATE match. Aliases cover re-saved export
  variants such as Identifier, State, Points, Tags,
  Sprint, and Deadline. Absent optional columns switch
  their checks off. Extra columns are ignored.
* Labels are comma joined in one cell. Parent issue
  holds the parent identifier and is matched against
  issue ids in the file, or titles in re-saved
  variants. Priority accepts the word form (No
  priority, Urgent, High, Medium, Low) and the numeric
  form (0 to 4). Closed state reads every signal: a
  Completed or Canceled date, an Archived date, or a
  Done or Canceled status all read as closed.
* Statuses are classified by the words they carry
  (Done, Completed, Shipped read as done; Canceled,
  Cancelled, Duplicate read as canceled; Triage,
  Backlog, Todo, In Progress, In Review read as
  open), because workflow status names are custom. An
  unrecognised status is skipped by the status
  checks, never guessed at.
* Errors: overdue open issues with days overdue,
  duplicate and empty issue ids, empty or placeholder
  titles, invalid estimates, invalid dates, future
  created, updated, started, triaged, completed,
  canceled, or archived dates (future due and cycle
  dates are plans, never flagged), completed,
  updated, started, triaged, or canceled dates before
  the created date, completed before started, cycle
  end before cycle start, Completed or Canceled dates
  on open-status issues, canceled issues carrying a
  Completed date, parents closed over open
  sub-issues, self-parent issues, breached SLAs on
  open work, malformed rows.
* Warnings: stale open issues (not updated for at
  least `--stale-days`, default 30, exactly 30
  counts), very old open issues (created at least 90
  days ago), urgent-stale issues (Urgent and silent
  at least 7 days), blocked-stale issues, old triage
  issues (in Triage at least 7 days), unassigned,
  unestimated, no-priority, and project-less open
  issues, unknown priority values, estimate outliers
  (0 or above 21 points), duplicate open titles in
  the same team and project, label case variants
  across the file, duplicate labels on one issue,
  open issues in past cycles, completed late with
  lateness in days, completed after cycle end, Done
  and Canceled statuses with no matching date,
  archived issues with open statuses, parent issues
  missing from the file, breached SLAs on closed
  work, one assignee holding more than half of the
  overdue work, one assignee holding more than half
  of the open work, missing created dates, due dates
  before created dates, issues started after their
  due date.
* Dates accept ISO 8601 with or without a timezone
  and the forms spreadsheet round trips produce, such
  as Dec 24, 2026 and 24/12/2026.
* Report: issues, open, completed, and canceled
  counts, health score (100 minus (100 times errors
  plus 20 times warnings) divided by issues, floored
  at 0), audit date and stale limit, overdue,
  unassigned, unestimated, no-priority, stale, and
  completed late counts, median cycle time, busiest
  assignee, by-status, by-team, by-project, and
  by-priority breakdowns, overdue aging buckets, open
  issues per assignee with overdue counts, per-issue
  health table ranked riskiest first, findings by
  code, findings grouped by code.
* Flags: `--format text|json|csv`, `--json`,
  `--check`, `--strict`, `--fail-on error|warning|never`,
  `--stale-days`, `--as-of`, `--verbose`,
  `--max-examples`, `--out`. Exit codes 0 clean at the
  fail level, 1 findings at or above it, 2 file or
  usage error.
* Examples: `examples/clean.csv` (10 issues, health
  100, exit 0), `examples/warnings-only.csv` (12
  issues, 0 errors, 20 warnings, health 67, exit 0 by
  default and 1 with `--strict`), `examples/sample.csv`
  (35 data rows, one malformed, 34 issues, 26 errors,
  24 warnings, health 10, exit 1), all run with
  `--as-of 2026-12-24`.
* Judgment calls: closed state reads dates and status
  together; statuses classified by their words, never
  guessed; missing-field warnings judge open issues
  only; duplicate titles warn and only among open
  issues in the same team and project; a parent issue
  outside the export warns because a partial export
  can cause it, a parent closed over an open
  sub-issue errors; estimate outliers use the 1 to 21
  point range and warn rather than error; completed
  late and past-cycle checks judged by calendar day.
* No browser demo is included in this release. The
  browser demo is seeded as good first issue 1, so no
  demo parity claim is made.
* Zero dependencies, Python 3.9 or newer. 145 tests.
