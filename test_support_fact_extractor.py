"""Regression coverage for free-text evidence used to approve a saved fix."""

import json
from pathlib import Path
import unittest

from meko_support_triage import WRITER, decide, load_catalog, memory_text, ticket_facts
from support_fact_extractor import extract_facts


ROOT = Path(__file__).parent
CATALOG = load_catalog(ROOT / "approved-fixes.json")


def approved_memories(*ids):
    return [
        {"memory": memory_text(CATALOG[ticket_id]), "agent_id": WRITER}
        for ticket_id in ids
    ]


class FactExtractionTest(unittest.TestCase):
    def test_demo_cases_from_text(self):
        cases = json.loads((ROOT / "triage-demo-cases.json").read_text(encoding="utf-8"))
        for case in cases:
            with self.subTest(case=case["case"]):
                ticket = case["ticket"]
                extracted = extract_facts(ticket["subject"], ticket["message"])
                result = decide(
                    CATALOG,
                    extracted["facts"],
                    approved_memories(case["expected_candidate"]),
                )
                self.assertEqual(result["decision"], case["expected_decision"])
                self.assertTrue(extracted["facts"])
                for key in extracted["facts"]:
                    self.assertTrue(extracted["evidence"][key])
                    for quote in extracted["evidence"][key]:
                        self.assertIn(quote, ticket["message"])

    def test_other_approved_cases_with_explicit_body_evidence(self):
        messages = {
            "S03": "A single inbound message triggers two alerts. Legacy and current inbox rules both match.",
            "S04": "The intended role changed to Viewer. The outstanding invitation still displays Editor. "
                   "The recipient has yet to accept the invite.",
            "S05": "The web report displays the last column. The portrait PDF crops the last column.",
            "S06": "Archived records show up on the dashboard. The saved dashboard view includes Archived. "
                   "Underlying project statuses are correct.",
            "S07": "The weekly digest is in French instead of English. The notification language is French.",
            "S08": "Our team moved to a new region. The workspace calendar still uses the previous region.",
            "S09": "The CSV preview shows all columns. The header has trailing whitespace and fails field mapping.",
            "S10": "The dashboard snapshot is stale. The source rows and the live report both show current values.",
        }
        for source, message in messages.items():
            with self.subTest(source=source):
                extracted = extract_facts("Support request", message)
                result = decide(CATALOG, extracted["facts"], approved_memories(source))
                self.assertEqual(result.get("source_ticket"), source, extracted)

    def test_subject_and_unknown_facts_do_not_approve(self):
        subject = "Scheduled CSV has wrong time zone after a change; manual CSV is correct"
        message = "The workspace time zone changed yesterday. I haven't tested manual export."
        extracted = extract_facts(subject, message)
        self.assertNotIn("manual_csv_correct_timezone", extracted["facts"])
        result = decide(CATALOG, extracted["facts"], approved_memories("S01"))
        self.assertEqual(result["decision"], "escalate")

    def test_hypothetical_statements_do_not_approve(self):
        scenarios = (
            "If the scheduled CSV still uses UTC after the workspace time zone changed, "
            "and manual export is correct, should we resave the schedule?",
            "Imagine this example. Scheduled CSV still uses UTC after the workspace time zone changed. "
            "Manual CSV is correct.",
        )
        for message in scenarios:
            with self.subTest(message=message):
                extracted = extract_facts("Question about exports", message)
                result = decide(CATALOG, extracted["facts"], approved_memories("S01"))
                self.assertEqual(result["decision"], "escalate")

    def test_contradictory_body_reports_do_not_approve(self):
        message = (
            "Scheduled CSV still uses UTC after the workspace time zone changed. "
            "Manual CSV is correct. Manual CSV is also wrong."
        )
        extracted = extract_facts("Conflicting CSV results", message)
        self.assertIn("manual_csv_correct_timezone", extracted["conflicts"])
        self.assertNotIn("manual_csv_correct_timezone", extracted["facts"])
        result = decide(CATALOG, extracted["facts"], approved_memories("S01"))
        self.assertEqual(result["decision"], "escalate")

    def test_partial_correctness_does_not_approve(self):
        for qualification in ("except for the timestamps", "only in the preview"):
            with self.subTest(qualification=qualification):
                message = (
                    "Scheduled CSV still uses UTC after the workspace time zone changed. "
                    f"Manual CSV is correct {qualification}."
                )
                extracted = extract_facts("CSV export", message)
                self.assertNotEqual(extracted["facts"].get("manual_csv_correct_timezone"), True)
                result = decide(CATALOG, extracted["facts"], approved_memories("S01"))
                self.assertEqual(result["decision"], "escalate")

    def test_incomplete_or_off_target_evidence_does_not_approve(self):
        cases = (
            (
                "S01", "Export timestamps",
                "Scheduled CSV still uses UTC after the workspace time zone changed. "
                "We never observed any evidence that the manual CSV is correct.",
            ),
            (
                "S02", "Slack notifications",
                "Slack alerts are delivered to the wrong channel. No one is tagged. "
                "The routing rule owner is blank.",
            ),
            (
                "S04", "Invitation",
                "The invitation is pending deletion. The invitation still says editor. "
                "The intended role is viewer.",
            ),
        )
        for source, subject, message in cases:
            with self.subTest(source=source):
                extracted = extract_facts(subject, message)
                result = decide(CATALOG, extracted["facts"], approved_memories(source))
                self.assertEqual(result["decision"], "escalate")

    def test_operator_facts_cannot_suppress_opposing_body_evidence(self):
        ticket = {
            "subject": "Wrong timestamps",
            "message": "Both scheduled and manual CSVs are wrong by an hour.",
            "facts": CATALOG["S01"]["required_facts"],
        }
        state = ticket_facts(ticket)
        self.assertIn("manual_csv_correct_timezone", state["conflicts"])
        result = decide(
            CATALOG, state["facts"], approved_memories("S01"), conflicts=state["conflicts"]
        )
        self.assertEqual(result["reason"], "conflicting_facts")


if __name__ == "__main__":
    unittest.main()
