import unittest

from meko_memory_smoke import WRITER
from meko_support_triage import decide_from_context, format_fix_memory, parse_fix_record


class TriageLogicTests(unittest.TestCase):
    def test_unpromoted_writer_memory_is_not_approved(self):
        fix = {
            "fix_id": "FIX-101",
            "symptoms": "Scheduled CSV uses UTC",
            "cause": "Cached timezone",
            "resolution": "Resave schedule",
            "required_facts": {"scheduled_csv_wrong_timezone": True},
            "saved_by_agent": WRITER,
            "approver": "pending",
        }
        ctx = {
            "knowledge_base": [],
            "memory": [{
                "id": "mem-1",
                "agent_id": WRITER,
                "memory": format_fix_memory(fix),
                "metadata": {"fix_id": "FIX-101", "required_facts": fix["required_facts"], "resolution": "Resave schedule"},
            }],
            "conversation": [],
        }
        res = decide_from_context({"scheduled_csv_wrong_timezone": True}, ctx, promoted_memories=[])
        self.assertEqual(res["decision"], "escalate")
        self.assertEqual(res["reason"], "pending_learning_approval")
        self.assertEqual(res["pending_candidate_ids"], ["FIX-101"])

    def test_promoted_learning_matches_by_id_even_if_text_rewritten(self):
        ctx = {
            "knowledge_base": [{
                "id": "mem-2",
                "chunk_text": "Rewritten summary by Meko [S01] about CSV export timezone.",
                "metadata_filters": {},
            }],
            "memory": [],
            "conversation": [],
        }
        promoted = [{
            "id": "mem-2",
            "memory": "Rewritten text",
            "metadata": {
                "fix_id": "S01",
                "required_facts": {"scheduled_csv_wrong_timezone": True},
                "resolution": "Resave the scheduled CSV export settings.",
                "saved_by_agent": WRITER,
                "approver": "lead@contextcon.dev",
            },
        }]
        res = decide_from_context({"scheduled_csv_wrong_timezone": True}, ctx, promoted)
        self.assertEqual(res["decision"], "reuse_fix")
        self.assertEqual(res["source_ticket"], "S01")
        self.assertEqual(res["saved_by_agent"], WRITER)
        self.assertEqual(res["approver"], "lead@contextcon.dev")

    def test_new_ticket_solves_from_knowledge_base_docs(self):
        ctx = {
            "knowledge_base": [{
                "id": "kb-1",
                "document_id": "doc-1",
                "chunk_text": "Webhooks retry with exponential backoff up to 5 attempts.\n\nResolution: Check Settings > Webhooks for paused endpoints.",
                "rerank_score": 0.9,
            }],
            "memory": [],
            "conversation": [],
        }
        res = decide_from_context({}, ctx, promoted_memories=[])
        self.assertEqual(res["decision"], "solve_from_docs")
        self.assertIn("Settings > Webhooks", res["resolution"])

    def test_parse_fix_record_from_text_fallback(self):
        fix = {
            "fix_id": "FIX-202",
            "symptoms": "Webhook paused",
            "cause": "429 rate limit",
            "resolution": "Resume webhook",
            "required_facts": {"webhook_paused": True},
            "saved_by_agent": "agent-a",
            "approver": "alice",
        }
        parsed = parse_fix_record({"id": "m202", "memory": format_fix_memory(fix)})
        self.assertEqual(parsed["fix_id"], "FIX-202")
        self.assertEqual(parsed["required_facts"], {"webhook_paused": True})
        self.assertEqual(parsed["resolution"], "Resume webhook")
        self.assertEqual(parsed["approver"], "alice")


if __name__ == "__main__":
    unittest.main()
