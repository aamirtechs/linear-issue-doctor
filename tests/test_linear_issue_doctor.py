"""Tests for linear_issue_doctor."""

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import linear_issue_doctor as doctor

AS_OF = datetime(2026, 12, 24, tzinfo=timezone.utc)
EXAMPLES = os.path.join(os.path.dirname(__file__), "..", "examples")

HEADER = ["ID", "Team", "Title", "Description", "Status",
          "Estimate", "Priority", "Project", "Creator",
          "Assignee", "Labels", "Cycle Number", "Cycle Name",
          "Cycle Start", "Cycle End", "Created", "Updated",
          "Started", "Triaged", "Completed", "Canceled",
          "Archived", "Due Date", "Parent issue", "SLA Status"]
HEADER_LINE = ",".join(HEADER)


def make_row(**overrides):
    """One clean open issue row, with field overrides."""
    row = {
        "id": "ENG-101", "team": "Engineering",
        "title": "Fix login redirect",
        "desc": "Users land on the home page.",
        "status": "In Progress", "estimate": "3",
        "priority": "High", "project": "Website",
        "creator": "Ana Ruiz", "assignee": "Sara Kim",
        "labels": "bug", "cycle_no": "12",
        "cycle_name": "Cycle 12",
        "cycle_start": "2026-12-14",
        "cycle_end": "2026-12-28",
        "created": "2026-12-15", "updated": "2026-12-22",
        "started": "2026-12-16", "triaged": "2026-12-15",
        "completed": "", "canceled": "", "archived": "",
        "due": "2026-12-30", "parent": "", "sla": "",
    }
    row.update(overrides)
    cells = [row[key] for key in (
        "id", "team", "title", "desc", "status", "estimate",
        "priority", "project", "creator", "assignee",
        "labels", "cycle_no", "cycle_name", "cycle_start",
        "cycle_end", "created", "updated", "started",
        "triaged", "completed", "canceled", "archived",
        "due", "parent", "sla")]
    out = []
    for value in cells:
        value = str(value)
        if "," in value or '"' in value:
            value = '"%s"' % value.replace('"', '""')
        out.append(value)
    return ",".join(out)


def audit_text(text, **opt_overrides):
    opts = doctor.default_opts()
    opts.update(opt_overrides)
    issues, findings = doctor.parse_csv_text(text, AS_OF)
    findings.extend(doctor.audit(issues, AS_OF, opts))
    return issues, findings


def audit_rows(rows, **opt_overrides):
    return audit_text(HEADER_LINE + "\n" + "\n".join(rows) + "\n",
                      **opt_overrides)


def codes(findings):
    return [item.code for item in findings]


class TestParsingHelpers(unittest.TestCase):
    def test_parse_timestamp_iso_z(self):
        parsed = doctor.parse_timestamp("2026-12-12T09:30:00Z")
        self.assertEqual(parsed.hour, 9)
        self.assertEqual(parsed.tzinfo, timezone.utc)

    def test_parse_timestamp_iso_offset(self):
        parsed = doctor.parse_timestamp("2026-12-12T09:30:00+02:00")
        self.assertEqual(parsed.utcoffset().total_seconds(), 7200)

    def test_parse_timestamp_space_form(self):
        parsed = doctor.parse_timestamp("2026-12-12 09:30")
        self.assertEqual((parsed.day, parsed.minute), (12, 30))

    def test_parse_timestamp_date_only(self):
        self.assertEqual(doctor.parse_timestamp("2026-12-12").hour, 0)

    def test_parse_timestamp_us_long_form(self):
        parsed = doctor.parse_timestamp("Dec 24, 2026")
        self.assertEqual((parsed.month, parsed.day), (12, 24))

    def test_parse_timestamp_full_month(self):
        parsed = doctor.parse_timestamp("December 24, 2026")
        self.assertEqual((parsed.month, parsed.day), (12, 24))

    def test_parse_timestamp_day_month_year(self):
        parsed = doctor.parse_timestamp("24 Dec 2026")
        self.assertEqual((parsed.month, parsed.day), (12, 24))

    def test_parse_timestamp_slash_day_first(self):
        parsed = doctor.parse_timestamp("24/12/2026")
        self.assertEqual((parsed.month, parsed.day), (12, 24))

    def test_parse_timestamp_slash_month_first(self):
        parsed = doctor.parse_timestamp("12/24/2026")
        self.assertEqual((parsed.month, parsed.day), (12, 24))

    def test_parse_timestamp_invalid(self):
        self.assertIsNone(doctor.parse_timestamp("not-a-date"))
        self.assertIsNone(doctor.parse_timestamp(""))
        self.assertIsNone(doctor.parse_timestamp(None))

    def test_normalize_header(self):
        self.assertEqual(doctor.normalize_header("Due Date"),
                         "due date")
        self.assertEqual(doctor.normalize_header("DUE-DATE"),
                         "due date")
        self.assertEqual(doctor.normalize_header("due_date"),
                         "due date")
        self.assertEqual(doctor.normalize_header("Parent issue"),
                         "parent issue")

    def test_normalize_title(self):
        self.assertEqual(
            doctor.normalize_title("Fix Login Redirect!"),
            doctor.normalize_title("fix-login-redirect"))

    def test_placeholder_title(self):
        self.assertTrue(doctor.is_placeholder_title(""))
        self.assertTrue(doctor.is_placeholder_title("TBD"))
        self.assertTrue(doctor.is_placeholder_title("Untitled"))
        self.assertFalse(doctor.is_placeholder_title("Fix login"))

    def test_classify_status_done(self):
        self.assertEqual(doctor.classify_status("Done"), "done")
        self.assertEqual(doctor.classify_status("Completed"),
                         "done")
        self.assertEqual(doctor.classify_status("Shipped"), "done")

    def test_classify_status_canceled(self):
        self.assertEqual(doctor.classify_status("Canceled"),
                         "canceled")
        self.assertEqual(doctor.classify_status("Cancelled"),
                         "canceled")
        self.assertEqual(doctor.classify_status("Duplicate"),
                         "canceled")

    def test_classify_status_open(self):
        for status in ("Triage", "Backlog", "Todo",
                       "In Progress", "In Review"):
            self.assertEqual(doctor.classify_status(status),
                             "open", status)

    def test_classify_status_unknown_and_missing(self):
        self.assertEqual(doctor.classify_status("Frobnicate"),
                         "unknown")
        self.assertEqual(doctor.classify_status(""), "missing")
        self.assertEqual(doctor.classify_status(None), "missing")

    def test_person_is_missing(self):
        self.assertTrue(doctor.person_is_missing(""))
        self.assertTrue(doctor.person_is_missing("Unassigned"))
        self.assertTrue(doctor.person_is_missing(None))
        self.assertFalse(doctor.person_is_missing("Sara Kim"))

    def test_parse_priority_words(self):
        self.assertEqual(doctor.parse_priority("Urgent"), "urgent")
        self.assertEqual(doctor.parse_priority("High"), "high")
        self.assertEqual(doctor.parse_priority("Medium"), "medium")
        self.assertEqual(doctor.parse_priority("Low"), "low")

    def test_parse_priority_none_and_blank(self):
        self.assertEqual(doctor.parse_priority("No priority"),
                         "none")
        self.assertEqual(doctor.parse_priority(""), "blank")
        self.assertEqual(doctor.parse_priority(None), "blank")

    def test_parse_priority_numeric(self):
        self.assertEqual(doctor.parse_priority("0"), "none")
        self.assertEqual(doctor.parse_priority("1"), "urgent")
        self.assertEqual(doctor.parse_priority("2"), "high")
        self.assertEqual(doctor.parse_priority("3"), "medium")
        self.assertEqual(doctor.parse_priority("4"), "low")

    def test_parse_priority_unknown(self):
        self.assertEqual(doctor.parse_priority("Critical"),
                         "unknown")

    def test_parse_estimate_blank(self):
        self.assertEqual(doctor.parse_estimate(""), (None, False))
        self.assertEqual(doctor.parse_estimate(None), (None, False))

    def test_parse_estimate_integer(self):
        self.assertEqual(doctor.parse_estimate("3"), (3, False))

    def test_parse_estimate_fraction(self):
        self.assertEqual(doctor.parse_estimate("2.5"), (2.5, False))

    def test_parse_estimate_zero(self):
        self.assertEqual(doctor.parse_estimate("0"), (0, False))

    def test_parse_estimate_invalid(self):
        self.assertEqual(doctor.parse_estimate("three"),
                         (None, True))
        self.assertEqual(doctor.parse_estimate("-2"), (None, True))

    def test_split_list_cell(self):
        self.assertEqual(doctor.split_list_cell("a, b ,c"),
                         ["a", "b", "c"])
        self.assertEqual(doctor.split_list_cell("a; b"), ["a", "b"])
        self.assertEqual(doctor.split_list_cell(""), [])
        self.assertEqual(doctor.split_list_cell(None), [])

    def test_sla_is_breached(self):
        self.assertTrue(doctor.sla_is_breached("Breached"))
        self.assertTrue(doctor.sla_is_breached("SLA violated"))
        self.assertFalse(doctor.sla_is_breached("Within SLA"))
        self.assertFalse(doctor.sla_is_breached(""))

    def test_risk_level(self):
        self.assertEqual(doctor.risk_level(20), "HIGH")
        self.assertEqual(doctor.risk_level(19), "MEDIUM")
        self.assertEqual(doctor.risk_level(6), "MEDIUM")
        self.assertEqual(doctor.risk_level(5), "LOW")
        self.assertEqual(doctor.risk_level(0), "LOW")


class TestHeaderAliases(unittest.TestCase):
    def test_clean_row_has_no_findings(self):
        issues, findings = audit_rows([make_row()])
        self.assertEqual(len(issues), 1)
        self.assertEqual(findings, [])

    def test_alias_headers(self):
        text = ("Identifier,Name,State,Points,Assigned To,"
                "Deadline,Created At,Updated At\n"
                "ENG-1,Fix login,In Progress,3,Sara Kim,"
                "2027-01-10,2026-12-15,2026-12-22\n")
        issues, findings = audit_text(text)
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0]["title"], "Fix login")
        self.assertEqual(findings, [])

    def test_underscore_headers(self):
        text = ("issue_id,title,assignee,due_date,estimate\n"
                "ENG-1,Fix login,Sara Kim,2027-01-10,3\n")
        issues, findings = audit_text(text)
        self.assertEqual(findings, [])
        self.assertEqual(issues[0]["issue_id"], "ENG-1")

    def test_title_only_file_reads(self):
        issues, findings = audit_text(
            "Title,Status\nFix login,Todo\n")
        self.assertEqual(len(issues), 1)
        self.assertEqual(findings, [])

    def test_id_only_file_reads(self):
        issues, findings = audit_text("ID,Status\nENG-1,Todo\n")
        self.assertEqual(len(issues), 1)
        self.assertEqual(findings, [])

    def test_missing_required_columns_rejected(self):
        with self.assertRaises(ValueError) as caught:
            audit_text("Foo,Bar\n1,2\n")
        message = str(caught.exception)
        self.assertIn("aliases tried", message)
        self.assertIn("identifier", message)
        self.assertIn("title", message)

    def test_empty_file_rejected(self):
        with self.assertRaises(ValueError):
            audit_text("")

    def test_bom_header_reads(self):
        issues, findings = audit_text(
            "\ufeff" + HEADER_LINE + "\n" + make_row() + "\n")
        self.assertEqual(len(issues), 1)
        self.assertEqual(findings, [])

    def test_extra_columns_ignored(self):
        text = ("ID,Title,Custom Field,Status\n"
                "ENG-1,Fix login,whatever,Todo\n")
        issues, findings = audit_text(text)
        self.assertEqual(len(issues), 1)
        self.assertEqual(findings, [])

    def test_blank_rows_skipped(self):
        issues, findings = audit_text(
            HEADER_LINE + "\n\n" + make_row() + "\n\n")
        self.assertEqual(len(issues), 1)
        self.assertEqual(findings, [])

    def test_malformed_row_reported_and_skipped(self):
        issues, findings = audit_text(
            HEADER_LINE + "\n" + make_row() + "\nENG-9,only\n")
        self.assertEqual(len(issues), 1)
        self.assertIn("malformed-row", codes(findings))

    def test_absent_optional_columns_switch_checks_off(self):
        # No assignee, estimate, priority, or project
        # column: none of those warnings can fire.
        issues, findings = audit_text(
            "ID,Title,Status,Created,Updated\n"
            "ENG-1,Fix login,Todo,2026-12-15,2026-12-22\n")
        self.assertEqual(findings, [])


class TestParseFindings(unittest.TestCase):
    def test_duplicate_issue_id(self):
        issues, findings = audit_rows([
            make_row(), make_row(title="Another issue")])
        self.assertIn("duplicate-issue-id", codes(findings))

    def test_duplicate_issue_id_case_insensitive(self):
        issues, findings = audit_rows([
            make_row(), make_row(id="eng-101",
                                 title="Another issue")])
        self.assertIn("duplicate-issue-id", codes(findings))

    def test_empty_issue_id(self):
        issues, findings = audit_rows([make_row(id="")])
        self.assertIn("empty-issue-id", codes(findings))
        self.assertEqual(issues[0]["issue_id"], "row 2")

    def test_empty_title(self):
        issues, findings = audit_rows([make_row(title="")])
        self.assertIn("empty-title", codes(findings))

    def test_placeholder_title(self):
        issues, findings = audit_rows([make_row(title="TBD")])
        self.assertIn("empty-title", codes(findings))

    def test_invalid_estimate(self):
        issues, findings = audit_rows([make_row(estimate="three")])
        self.assertIn("invalid-estimate", codes(findings))

    def test_negative_estimate_invalid(self):
        issues, findings = audit_rows([make_row(estimate="-2")])
        self.assertIn("invalid-estimate", codes(findings))

    def test_invalid_date(self):
        issues, findings = audit_rows([make_row(created="junk",
                                                 triaged="",
                                                 started="")])
        self.assertIn("invalid-date", codes(findings))

    def test_future_created_date(self):
        issues, findings = audit_rows([
            make_row(created="2027-02-01", triaged="",
                     started="", updated="2027-02-02")])
        self.assertIn("future-date", codes(findings))

    def test_future_due_date_is_a_plan(self):
        issues, findings = audit_rows([make_row(due="2027-06-01")])
        self.assertNotIn("future-date", codes(findings))

    def test_future_cycle_end_is_a_plan(self):
        issues, findings = audit_rows([
            make_row(cycle_end="2027-06-01")])
        self.assertNotIn("future-date", codes(findings))


class TestStatusDateContradictions(unittest.TestCase):
    def test_done_no_completed_date(self):
        issues, findings = audit_rows([make_row(status="Done")])
        self.assertIn("done-no-completed-date", codes(findings))

    def test_done_with_completed_date_clean(self):
        issues, findings = audit_rows([
            make_row(status="Done", completed="2026-12-20",
                     updated="2026-12-20")])
        self.assertEqual(findings, [])

    def test_completed_date_open_status(self):
        issues, findings = audit_rows([
            make_row(completed="2026-12-20",
                     updated="2026-12-20")])
        self.assertIn("completed-date-open-status",
                      codes(findings))

    def test_canceled_date_open_status(self):
        issues, findings = audit_rows([
            make_row(status="Todo", started="",
                     canceled="2026-12-20",
                     updated="2026-12-20")])
        self.assertIn("canceled-date-open-status",
                      codes(findings))

    def test_canceled_with_completed_date(self):
        issues, findings = audit_rows([
            make_row(status="Canceled", started="",
                     completed="2026-12-20",
                     canceled="2026-12-19",
                     updated="2026-12-20")])
        self.assertIn("canceled-with-completed-date",
                      codes(findings))

    def test_canceled_no_date(self):
        issues, findings = audit_rows([
            make_row(status="Canceled")])
        self.assertIn("canceled-no-date", codes(findings))

    def test_canceled_with_date_clean(self):
        issues, findings = audit_rows([
            make_row(status="Canceled", started="",
                     canceled="2026-12-20",
                     updated="2026-12-20")])
        self.assertEqual(findings, [])

    def test_archived_open_status(self):
        issues, findings = audit_rows([
            make_row(status="Todo", started="",
                     archived="2026-12-20",
                     updated="2026-12-20")])
        self.assertIn("archived-open-status", codes(findings))

    def test_unknown_status_skipped(self):
        issues, findings = audit_rows([
            make_row(status="Frobnicate")])
        self.assertEqual(findings, [])


class TestDateOrder(unittest.TestCase):
    def test_completed_before_created(self):
        issues, findings = audit_rows([
            make_row(status="Done", started="",
                     completed="2026-12-10",
                     updated="2026-12-16")])
        self.assertIn("completed-before-created", codes(findings))

    def test_updated_before_created(self):
        issues, findings = audit_rows([
            make_row(updated="2026-12-10")])
        self.assertIn("updated-before-created", codes(findings))

    def test_started_before_created(self):
        issues, findings = audit_rows([
            make_row(started="2026-12-12")])
        self.assertIn("started-before-created", codes(findings))

    def test_triaged_before_created(self):
        issues, findings = audit_rows([
            make_row(triaged="2026-12-12")])
        self.assertIn("triaged-before-created", codes(findings))

    def test_canceled_before_created(self):
        issues, findings = audit_rows([
            make_row(status="Canceled", started="",
                     canceled="2026-12-10",
                     updated="2026-12-16")])
        self.assertIn("canceled-before-created", codes(findings))

    def test_completed_before_started(self):
        issues, findings = audit_rows([
            make_row(status="Done", completed="2026-12-15",
                     updated="2026-12-16")])
        # Completed on the created day, before the
        # started day: only the started check fires.
        self.assertIn("completed-before-started", codes(findings))
        self.assertNotIn("completed-before-created",
                         codes(findings))

    def test_cycle_end_before_start(self):
        issues, findings = audit_rows([
            make_row(cycle_start="2026-12-20",
                     cycle_end="2026-12-14")])
        self.assertIn("cycle-end-before-start", codes(findings))

    def test_due_before_created(self):
        issues, findings = audit_rows([
            make_row(created="2026-12-20", triaged="2026-12-20",
                     started="", due="2026-12-18")])
        self.assertIn("due-before-created", codes(findings))

    def test_started_after_due(self):
        issues, findings = audit_rows([
            make_row(due="2027-01-10", started="2027-01-12")])
        self.assertIn("started-after-due", codes(findings))

    def test_missing_created_date(self):
        issues, findings = audit_rows([
            make_row(created="", triaged="", started="")])
        self.assertIn("missing-created-date", codes(findings))


class TestOpenHygiene(unittest.TestCase):
    def test_missing_status_on_open_issue(self):
        for status in ("", "  "):
            with self.subTest(status=status):
                _, findings = audit_rows([make_row(status=status)])
                self.assertEqual(codes(findings), ["missing-status"])
                self.assertEqual(findings[0].severity, "warning")

    def test_blank_status_on_closed_issue(self):
        for field in ("completed", "canceled", "archived"):
            with self.subTest(field=field):
                row = make_row(status="", **{field: "2026-12-20"})
                _, findings = audit_rows([row])
                self.assertNotIn("missing-status", codes(findings))

    def test_status_column_not_exported(self):
        issues, findings = audit_text("ID,Title\nENG-1,Update docs\n")
        self.assertTrue(issues[0]["is_open"])
        self.assertNotIn("missing-status", codes(findings))

    def test_custom_status_is_not_missing(self):
        _, findings = audit_rows([make_row(status="Frobnicate")])
        self.assertNotIn("missing-status", codes(findings))

    def test_overdue_open(self):
        issues, findings = audit_rows([make_row(due="2026-12-20")])
        self.assertIn("overdue-open", codes(findings))

    def test_due_on_audit_date_not_overdue(self):
        issues, findings = audit_rows([make_row(due="2026-12-24")])
        self.assertNotIn("overdue-open", codes(findings))

    def test_completed_not_overdue(self):
        issues, findings = audit_rows([
            make_row(status="Done", completed="2026-12-20",
                     updated="2026-12-20", due="2026-12-22")])
        self.assertNotIn("overdue-open", codes(findings))

    def test_stale_open(self):
        issues, findings = audit_rows([
            make_row(created="2026-11-01", triaged="2026-11-01",
                     started="2026-11-02", updated="2026-11-20",
                     due="2027-01-10")])
        self.assertIn("stale-open", codes(findings))

    def test_stale_exactly_at_limit_counts(self):
        # Updated 2026-11-24 is exactly 30 days before
        # the 2026-12-24 audit date.
        issues, findings = audit_rows([
            make_row(created="2026-11-01", triaged="2026-11-01",
                     started="2026-11-02", updated="2026-11-24",
                     due="2027-01-10")])
        self.assertIn("stale-open", codes(findings))

    def test_stale_custom_limit(self):
        rows = [make_row(updated="2026-12-10")]
        issues, findings = audit_rows(rows)
        self.assertNotIn("stale-open", codes(findings))
        issues, findings = audit_rows(rows, stale_days=7)
        self.assertIn("stale-open", codes(findings))

    def test_stale_falls_back_to_created(self):
        issues, findings = audit_rows([
            make_row(created="2026-11-01", triaged="2026-11-01",
                     started="", updated="", due="2027-01-10")])
        self.assertIn("stale-open", codes(findings))

    def test_very_old_open(self):
        issues, findings = audit_rows([
            make_row(created="2026-09-01", triaged="2026-09-01",
                     started="", due="2027-01-10")])
        self.assertIn("very-old-open", codes(findings))
        self.assertNotIn("stale-open", codes(findings))

    def test_unassigned_open(self):
        issues, findings = audit_rows([make_row(assignee="")])
        self.assertIn("unassigned-open", codes(findings))

    def test_unassigned_completed_not_flagged(self):
        issues, findings = audit_rows([
            make_row(status="Done", assignee="",
                     completed="2026-12-20",
                     updated="2026-12-20")])
        self.assertNotIn("unassigned-open", codes(findings))

    def test_unestimated_open(self):
        issues, findings = audit_rows([make_row(estimate="")])
        self.assertIn("unestimated-open", codes(findings))

    def test_no_priority_open_word(self):
        issues, findings = audit_rows([
            make_row(priority="No priority")])
        self.assertIn("no-priority-open", codes(findings))

    def test_no_priority_open_blank(self):
        issues, findings = audit_rows([make_row(priority="")])
        self.assertIn("no-priority-open", codes(findings))

    def test_no_priority_open_numeric_zero(self):
        issues, findings = audit_rows([make_row(priority="0")])
        self.assertIn("no-priority-open", codes(findings))

    def test_unknown_priority(self):
        issues, findings = audit_rows([
            make_row(priority="Critical")])
        self.assertIn("unknown-priority", codes(findings))

    def test_missing_project_open(self):
        issues, findings = audit_rows([make_row(project="")])
        self.assertIn("missing-project-open", codes(findings))

    def test_estimate_outlier_zero(self):
        issues, findings = audit_rows([make_row(estimate="0")])
        self.assertIn("estimate-outlier", codes(findings))
        self.assertNotIn("unestimated-open", codes(findings))

    def test_estimate_outlier_huge(self):
        rows = [make_row(estimate="55")]
        _, findings = audit_rows(rows)
        self.assertEqual(codes(findings), ["estimate-outlier"])
        self.assertEqual(findings[0].severity, "warning")
        self.assertEqual(findings[0].message,
                         "estimate 55 is outside the usual 1 to 21 point "
                         "range, so it reads as a placeholder or a fat "
                         "fingered value")
        _, findings = audit_rows(rows, estimate_max=60)
        self.assertEqual(findings, [])

    def test_custom_estimate_max_is_inclusive(self):
        _, findings = audit_rows([make_row(estimate="60")], estimate_max=60)
        self.assertEqual(findings, [])
        _, findings = audit_rows([make_row(estimate="61")], estimate_max=60)
        self.assertEqual(codes(findings), ["estimate-outlier"])
        self.assertIn("--estimate-max 60", findings[0].message)

    def test_estimate_at_max_clean(self):
        issues, findings = audit_rows([make_row(estimate="21")])
        self.assertEqual(findings, [])

    def test_urgent_stale(self):
        issues, findings = audit_rows([
            make_row(priority="Urgent", updated="2026-12-10")])
        self.assertIn("urgent-stale", codes(findings))
        self.assertNotIn("stale-open", codes(findings))

    def test_urgent_fresh_clean(self):
        issues, findings = audit_rows([
            make_row(priority="Urgent", updated="2026-12-23")])
        self.assertEqual(findings, [])

    def test_blocked_stale(self):
        issues, findings = audit_rows([
            make_row(labels="blocked", created="2026-11-01",
                     triaged="2026-11-01", started="2026-11-02",
                     updated="2026-11-20", due="2027-01-10")])
        self.assertIn("blocked-stale", codes(findings))
        self.assertIn("stale-open", codes(findings))

    def test_blocked_fresh_not_flagged(self):
        issues, findings = audit_rows([make_row(labels="blocked")])
        self.assertNotIn("blocked-stale", codes(findings))

    def test_open_in_past_cycle(self):
        issues, findings = audit_rows([
            make_row(cycle_start="2026-12-07",
                     cycle_end="2026-12-20")])
        self.assertIn("open-in-past-cycle", codes(findings))

    def test_cycle_ending_on_audit_date_not_past(self):
        issues, findings = audit_rows([
            make_row(cycle_end="2026-12-24")])
        self.assertNotIn("open-in-past-cycle", codes(findings))

    def test_triage_old(self):
        issues, findings = audit_rows([
            make_row(status="Triage", started="", triaged="",
                     created="2026-12-10")])
        self.assertIn("triage-old", codes(findings))

    def test_triage_fresh_clean(self):
        issues, findings = audit_rows([
            make_row(status="Triage", started="", triaged="",
                     created="2026-12-22", updated="2026-12-23")])
        self.assertEqual(findings, [])


class TestCompletedAndCycle(unittest.TestCase):
    def test_completed_late(self):
        issues, findings = audit_rows([
            make_row(status="Done", completed="2026-12-20",
                     updated="2026-12-20", due="2026-12-18")])
        self.assertIn("completed-late", codes(findings))

    def test_completed_on_due_date_on_time(self):
        issues, findings = audit_rows([
            make_row(status="Done", completed="2026-12-20",
                     updated="2026-12-20", due="2026-12-20")])
        self.assertNotIn("completed-late", codes(findings))

    def test_completed_after_cycle_end(self):
        issues, findings = audit_rows([
            make_row(status="Done", completed="2026-12-20",
                     updated="2026-12-20",
                     cycle_start="2026-12-01",
                     cycle_end="2026-12-14",
                     due="2026-12-22")])
        self.assertIn("completed-after-cycle-end",
                      codes(findings))

    def test_sla_breached_open_is_error(self):
        issues, findings = audit_rows([make_row(sla="Breached")])
        breached = [item for item in findings
                    if item.code == "sla-breached"]
        self.assertEqual(len(breached), 1)
        self.assertEqual(breached[0].severity, "error")

    def test_sla_breached_closed_is_warning(self):
        issues, findings = audit_rows([
            make_row(status="Done", completed="2026-12-20",
                     updated="2026-12-20", sla="Breached")])
        breached = [item for item in findings
                    if item.code == "sla-breached"]
        self.assertEqual(len(breached), 1)
        self.assertEqual(breached[0].severity, "warning")

    def test_sla_within_clean(self):
        issues, findings = audit_rows([
            make_row(sla="Within SLA")])
        self.assertEqual(findings, [])


class TestDuplicatesLabelsParents(unittest.TestCase):
    def test_duplicate_title_open(self):
        issues, findings = audit_rows([
            make_row(),
            make_row(id="ENG-102", assignee="Tom Reed")])
        self.assertIn("duplicate-title-open", codes(findings))

    def test_duplicate_title_different_project_clean(self):
        issues, findings = audit_rows([
            make_row(),
            make_row(id="ENG-102", project="Mobile")])
        self.assertNotIn("duplicate-title-open", codes(findings))

    def test_duplicate_title_closed_not_flagged(self):
        issues, findings = audit_rows([
            make_row(),
            make_row(id="ENG-102", status="Done",
                     completed="2026-12-20",
                     updated="2026-12-20")])
        self.assertNotIn("duplicate-title-open", codes(findings))

    def test_label_case_variants(self):
        issues, findings = audit_rows([
            make_row(),
            make_row(id="ENG-102", title="Other issue",
                     labels="Bug")])
        self.assertIn("label-case-variants", codes(findings))

    def test_label_same_case_clean(self):
        issues, findings = audit_rows([
            make_row(),
            make_row(id="ENG-102", title="Other issue",
                     labels="bug, backend")])
        self.assertNotIn("label-case-variants", codes(findings))

    def test_duplicate_label_on_issue(self):
        issues, findings = audit_rows([
            make_row(labels="bug, Bug")])
        self.assertIn("duplicate-label", codes(findings))

    def test_parent_not_in_file(self):
        issues, findings = audit_rows([make_row(parent="ENG-999")])
        self.assertIn("parent-not-in-file", codes(findings))

    def test_parent_in_file_clean(self):
        issues, findings = audit_rows([
            make_row(title="Parent issue"),
            make_row(id="ENG-102", title="Child issue",
                     parent="ENG-101")])
        self.assertEqual(findings, [])

    def test_parent_by_title(self):
        issues, findings = audit_rows([
            make_row(title="Parent issue"),
            make_row(id="ENG-102", title="Child issue",
                     parent="Parent issue")])
        self.assertNotIn("parent-not-in-file", codes(findings))

    def test_parent_closed_subissue_open(self):
        issues, findings = audit_rows([
            make_row(title="Parent issue", status="Done",
                     completed="2026-12-20",
                     updated="2026-12-20"),
            make_row(id="ENG-102", title="Child issue",
                     parent="ENG-101")])
        self.assertIn("parent-closed-subissue-open",
                      codes(findings))

    def test_self_parent_by_id(self):
        issues, findings = audit_rows([make_row(parent="ENG-101")])
        self.assertIn("self-parent", codes(findings))

    def test_self_parent_by_title(self):
        issues, findings = audit_rows([
            make_row(parent="Fix login redirect")])
        self.assertIn("self-parent", codes(findings))


class TestConcentration(unittest.TestCase):
    def overdue_row(self, issue_id, assignee):
        return make_row(id=issue_id, title="Issue " + issue_id,
                        assignee=assignee, due="2026-12-20")

    def test_overdue_concentration(self):
        rows = [self.overdue_row("ENG-%d" % n, "Ana Ruiz")
                for n in (101, 102, 103)]
        rows.append(self.overdue_row("ENG-104", "Sara Kim"))
        issues, findings = audit_rows(rows)
        self.assertIn("overdue-concentration", codes(findings))

    def test_overdue_spread_clean(self):
        rows = [self.overdue_row("ENG-101", "Ana Ruiz"),
                self.overdue_row("ENG-102", "Sara Kim"),
                self.overdue_row("ENG-103", "Tom Reed"),
                self.overdue_row("ENG-104", "Maya Chen")]
        issues, findings = audit_rows(rows)
        self.assertNotIn("overdue-concentration", codes(findings))

    def test_open_load_concentration(self):
        rows = [make_row(id="ENG-%d" % n,
                         title="Issue %d" % n,
                         assignee="Ana Ruiz")
                for n in range(101, 106)]
        rows += [make_row(id="ENG-%d" % n,
                          title="Issue %d" % n,
                          assignee=name)
                 for n, name in ((106, "Sara Kim"),
                                 (107, "Tom Reed"),
                                 (108, "Maya Chen"))]
        issues, findings = audit_rows(rows)
        self.assertIn("open-load-concentration", codes(findings))

    def test_open_load_balanced_clean(self):
        names = ["Ana Ruiz", "Sara Kim", "Tom Reed",
                 "Maya Chen"] * 2
        rows = [make_row(id="ENG-%d" % (101 + index),
                         title="Issue %d" % index,
                         assignee=name)
                for index, name in enumerate(names)]
        issues, findings = audit_rows(rows)
        self.assertNotIn("open-load-concentration",
                         codes(findings))


class TestSummary(unittest.TestCase):
    def summarize_rows(self, rows):
        issues, findings = audit_rows(rows)
        return doctor.summarize(issues, findings, AS_OF)

    def test_clean_summary(self):
        summary = self.summarize_rows([make_row()])
        self.assertEqual(summary["issues"], 1)
        self.assertEqual(summary["open_issues"], 1)
        self.assertEqual(summary["health_score"], 100)
        self.assertEqual(summary["errors"], 0)

    def test_health_score_formula(self):
        # One overdue error on two issues:
        # 100 - (100 * 1) // 2 = 50.
        summary = self.summarize_rows([
            make_row(due="2026-12-20"),
            make_row(id="ENG-102", title="Other issue")])
        self.assertEqual(summary["errors"], 1)
        self.assertEqual(summary["health_score"], 50)

    def test_state_counts(self):
        summary = self.summarize_rows([
            make_row(),
            make_row(id="ENG-102", title="Done issue",
                     status="Done", completed="2026-12-20",
                     updated="2026-12-20"),
            make_row(id="ENG-103", title="Dropped issue",
                     status="Canceled", started="",
                     canceled="2026-12-20",
                     updated="2026-12-20")])
        self.assertEqual(summary["open_issues"], 1)
        self.assertEqual(summary["completed_issues"], 1)
        self.assertEqual(summary["canceled_issues"], 1)

    def test_median_cycle_time(self):
        summary = self.summarize_rows([
            make_row(status="Done", completed="2026-12-20",
                     updated="2026-12-20")])
        self.assertEqual(summary["median_cycle_days"], 5)

    def test_by_status_and_project(self):
        summary = self.summarize_rows([make_row()])
        self.assertEqual(summary["by_status"],
                         {"In Progress": 1})
        self.assertEqual(summary["by_project"],
                         {"Website": 1})

    def test_per_issue_risk_ranking(self):
        summary = self.summarize_rows([
            make_row(),
            make_row(id="ENG-102", title="Late issue",
                     due="2026-12-20")])
        self.assertEqual(summary["per_issue"][0]["issue"],
                         "ENG-102")
        self.assertEqual(summary["per_issue"][0]["score"], 10)

    def test_busiest_assignee(self):
        summary = self.summarize_rows([
            make_row(),
            make_row(id="ENG-102", title="Second issue"),
            make_row(id="ENG-103", title="Third issue",
                     assignee="Tom Reed")])
        self.assertEqual(
            summary["busiest_assignee"]["assignee"], "Sara Kim")
        self.assertEqual(summary["busiest_assignee"]["open"], 2)


class TestCli(unittest.TestCase):
    def run_cli(self, argv):
        stdout = io.StringIO()
        stderr = io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = doctor.main(argv)
        return code, stdout.getvalue(), stderr.getvalue()

    def example(self, name):
        return os.path.join(EXAMPLES, name)

    def test_clean_example(self):
        code, out, err = self.run_cli(
            [self.example("clean.csv"), "--as-of", "2026-12-24"])
        self.assertEqual(code, 0)
        self.assertIn("Issues: 10", out)
        self.assertIn("Health score: 100/100", out)
        self.assertIn("Errors: 0  Warnings: 0", out)

    def test_warnings_example_exit_zero(self):
        code, out, err = self.run_cli(
            [self.example("warnings-only.csv"),
             "--as-of", "2026-12-24"])
        self.assertEqual(code, 0)
        self.assertIn("Issues: 12", out)
        self.assertIn("Errors: 0  Warnings: 20", out)
        self.assertIn("Health score: 67/100", out)

    def test_warnings_example_strict_exit_one(self):
        code, out, err = self.run_cli(
            [self.example("warnings-only.csv"),
             "--as-of", "2026-12-24", "--strict"])
        self.assertEqual(code, 1)

    def test_sample_example(self):
        code, out, err = self.run_cli(
            [self.example("sample.csv"), "--as-of", "2026-12-24"])
        self.assertEqual(code, 1)
        self.assertIn("Issues: 34", out)
        self.assertIn("Errors: 26  Warnings: 24", out)
        self.assertIn("Health score: 10/100", out)

    def test_json_output(self):
        code, out, err = self.run_cli(
            [self.example("sample.csv"), "--as-of", "2026-12-24",
             "--json"])
        self.assertEqual(code, 1)
        report = json.loads(out)
        self.assertEqual(report["tool"], "linear-issue-doctor")
        self.assertEqual(report["summary"]["issues"], 34)
        self.assertEqual(len(report["findings"]), 50)

    def test_csv_format(self):
        code, out, err = self.run_cli(
            [self.example("sample.csv"), "--as-of", "2026-12-24",
             "--format", "csv"])
        self.assertEqual(code, 1)
        lines = out.strip().split("\n")
        self.assertEqual(lines[0], "issue,code,severity,message")
        self.assertEqual(len(lines), 51)

    def test_check_flag(self):
        code, out, err = self.run_cli(
            [self.example("sample.csv"), "--as-of", "2026-12-24",
             "--check"])
        self.assertEqual(code, 1)
        code, out, err = self.run_cli(
            [self.example("clean.csv"), "--as-of", "2026-12-24",
             "--check"])
        self.assertEqual(code, 0)

    def test_fail_on_never(self):
        code, out, err = self.run_cli(
            [self.example("sample.csv"), "--as-of", "2026-12-24",
             "--fail-on", "never"])
        self.assertEqual(code, 0)

    def test_fail_on_warning(self):
        code, out, err = self.run_cli(
            [self.example("warnings-only.csv"),
             "--as-of", "2026-12-24", "--fail-on", "warning"])
        self.assertEqual(code, 1)

    def test_missing_file_exit_two(self):
        code, out, err = self.run_cli(["/no/such/file.csv"])
        self.assertEqual(code, 2)
        self.assertIn("error:", err)

    def test_bad_as_of_exit_two(self):
        code, out, err = self.run_cli(
            [self.example("clean.csv"), "--as-of", "junk"])
        self.assertEqual(code, 2)

    def test_negative_stale_days_exit_two(self):
        code, out, err = self.run_cli(
            [self.example("clean.csv"), "--stale-days", "-1"])
        self.assertEqual(code, 2)

    def test_raised_estimate_max_still_warns_on_zero(self):
        code, out, err = self.run_cli(
            [self.example("warnings-only.csv"), "--as-of", "2026-12-24",
             "--estimate-max", "60", "--json"])
        self.assertEqual(code, 0)
        outliers = [f for f in json.loads(out)["findings"]
                    if f["code"] == "estimate-outlier"]
        self.assertEqual([f["issue"] for f in outliers], ["ENG-311"])
        self.assertEqual(outliers[0]["severity"], "warning")
        self.assertIn("--estimate-max 60", outliers[0]["message"])

    def test_negative_estimate_max_exit_two(self):
        code, out, err = self.run_cli(
            [self.example("clean.csv"), "--estimate-max", "-1"])
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("--estimate-max must be at least 0", err)

    def test_not_a_linear_export_exit_two(self):
        with tempfile.NamedTemporaryFile(
                "w", suffix=".csv", delete=False) as handle:
            handle.write("Foo,Bar\n1,2\n")
            path = handle.name
        try:
            code, out, err = self.run_cli([path])
        finally:
            os.unlink(path)
        self.assertEqual(code, 2)
        self.assertIn("aliases tried", err)

    def test_out_file(self):
        with tempfile.NamedTemporaryFile(
                suffix=".txt", delete=False) as handle:
            path = handle.name
        try:
            code, out, err = self.run_cli(
                [self.example("clean.csv"),
                 "--as-of", "2026-12-24", "--out", path])
            with open(path) as handle:
                written = handle.read()
        finally:
            os.unlink(path)
        self.assertEqual(code, 0)
        self.assertIn("linear-issue-doctor", written)

    def test_stdin(self):
        text = HEADER_LINE + "\n" + make_row() + "\n"
        old_stdin = sys.stdin
        sys.stdin = io.StringIO(text)
        try:
            code, out, err = self.run_cli(
                ["-", "--as-of", "2026-12-24"])
        finally:
            sys.stdin = old_stdin
        self.assertEqual(code, 0)
        self.assertIn("Issues: 1", out)

    def test_verbose_shows_all(self):
        code, out, err = self.run_cli(
            [self.example("sample.csv"), "--as-of", "2026-12-24",
             "--verbose"])
        self.assertEqual(code, 1)
        self.assertNotIn("more (use --verbose)", out)
        code, out, err = self.run_cli(
            [self.example("sample.csv"), "--as-of", "2026-12-24"])
        self.assertIn("more (use --verbose)", out)

    def test_version(self):
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            with self.assertRaises(SystemExit) as caught:
                doctor.main(["--version"])
        self.assertEqual(caught.exception.code, 0)
        self.assertIn("linear-issue-doctor 1.0.0",
                      stdout.getvalue())


if __name__ == "__main__":
    unittest.main()
