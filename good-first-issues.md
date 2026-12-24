# Good first issues

Seeded issues for new contributors. File each one on GitHub with
the `good first issue` and `help wanted` labels.

## 1. Flag open issues with no status

Title: Warn on open issues with a blank status

Description: When a Status column is present, an
open issue with a blank status sits outside every
workflow state, so board views hide it while list
views still count it, and the by-status table
quietly files it under "(no status)". The audit
flags Done and Canceled statuses with no matching
date and dates that contradict an open status, but
not the blank case. Add a `missing-status` warning
for open issues with a blank status when the column
exists, matching how missing created dates are
already reported. Closed issues with a blank status
are history and stay unflagged, and files without
the column report exactly as before.

Difficulty: Easy

Acceptance criteria: a fixture with a Status column
flags the open blank-status issue as a warning and
leaves the closed blank-status issue alone; files
without the column report exactly as before; the
three bundled examples report exactly as before;
tests cover the open, closed, and absent-column
cases.

## 2. Add a second-file diff mode

Title: Add a diff mode comparing two issue exports

Description: Add a `--diff OLD.csv` flag that
compares two exports by issue id and reports issues
added, issues removed, and issues whose assignee,
status, estimate, priority, cycle, or due date
changed since the old export. A weekly backlog clean
then answers "what got done, what went stale, and
what did the cleanup actually close" without a
spreadsheet VLOOKUP session. The normal audit of the
new file still runs.

Difficulty: Medium

Acceptance criteria: diffing the sample against the
clean file lists the added and removed issue ids; an
assignee or status change on a shared id is reported
with old and new values; JSON gains a `diff` block;
running without `--diff` is byte-identical to today;
tests cover added, removed, changed and unchanged.

## 3. Report hygiene by team and by project

Title: Break stale, overdue and unassigned counts down by team and project

Description: The summary counts issues by status,
team, project, and priority, and counts stale,
overdue, and unassigned issues overall, but not
where they live, so one neglected project or one
rotting team backlog hides inside the total. Report
per team and per project: open issues, stale,
overdue, unassigned, and unestimated, in the text and
JSON reports. That is the table that decides which
team or project owner to fix first.

Difficulty: Easy

Acceptance criteria: a fixture with two projects
reports the exact per-project counts; files without
the columns report exactly as before; JSON gains
`by_team_hygiene` and `by_project_hygiene` blocks
only when the columns exist; tests cover the
two-project fixture and the absent columns.

## 4. Make the estimate outlier range configurable

Title: Add an --estimate-max flag for wider estimate scales

Description: The estimate outlier warning uses the
common 1 to 21 point Fibonacci range, so a team on a
wider scale (for example 1 to 40, or hours-based
estimates) gets warnings on its largest legitimate
issues. Add an `--estimate-max N` flag that sets the
top of the accepted range, defaulting to 21 so
today's reports do not change, and mention the flag
in the warning message when a non-default value is
in use. Zero stays an outlier at any setting, because
a zero estimate is a placeholder on every scale.

Difficulty: Easy

Acceptance criteria: a fixture with a 55 point open
issue warns by default and is clean with
`--estimate-max 60`; a zero estimate warns at both
settings; a negative `--estimate-max` exits 2; the
three bundled examples report exactly as before;
tests cover the default, the raised limit, zero, and
the invalid flag value.
