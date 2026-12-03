import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient

from app.chat_memory import get_history, initialize_memory, save_message, validate_conversation_id
from app.main import app, pipeline
from app.retrieval.gemini_sql import validate_sql
from app.retrieval.sql_search import execute_readonly_query


class RagQuestSuiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        cls.search = pipeline.semantic_search

    # 1. PDF-only retrieval
    def test_01_pdf_only_retrieval(self):
        res = self.search.search_multi_source(
            "What does MWI_Creator_Monetization_Policy_v4 say about Partner tier watch hours?",
            source_types=["document"],
            top_k=5,
        )
        citations = [d["metadata"]["citation"] for d in res["documents"]]
        self.assertTrue(
            any("MWI_Creator_Monetization_Policy_v4.pdf" in c for c in citations),
            f"Expected policy PDF in {citations}",
        )

    # 2. Email-only retrieval
    def test_02_email_only_retrieval(self):
        res = self.search.search_multi_source(
            "What did email EM-0014 say about CR-208 exception release?",
            source_types=["email"],
            top_k=5,
        )
        citations = [d["metadata"]["citation"] for d in res["documents"]]
        self.assertIn("[EMAIL: EM-0014]", citations)

    # 3. Slack-only retrieval
    def test_03_slack_only_retrieval(self):
        res = self.search.search_multi_source(
            "What did Slack message SL-0196 say about PAY-8801 and CR-208?",
            source_types=["slack"],
            top_k=5,
        )
        citations = [d["metadata"]["citation"] for d in res["documents"]]
        self.assertIn("[SLACK: SL-0196]", citations)

    # 4. Log-only retrieval
    def test_04_log_only_retrieval(self):
        res = self.search.search_multi_source(
            "Find CR-208 activity in rtmp_ingest.log or moderation_audit.log",
            source_types=["log"],
            top_k=5,
        )
        self.assertGreater(len(res["documents"]), 0)
        self.assertTrue(all(d["metadata"]["source_type"] == "log" for d in res["documents"]))
        self.assertTrue(any("CR-208" in d["text"] for d in res["documents"]))

    # 5. Multi-source retrieval (CR-208 & PAY-9101)
    def test_05_multi_source_retrieval_cr208_and_pay9101(self):
        res_cr = self.search.search_multi_source(
            "What happened to creator CR-208's Q3 payout?",
            top_k=14,
        )
        types_cr = {d["metadata"]["source_type"] for d in res_cr["documents"]}
        self.assertGreaterEqual(len(types_cr), 3, f"Expected >=3 source types, got {types_cr}")
        self.assertIn("email", types_cr)
        self.assertIn("slack", types_cr)

        res_pay = self.search.search_multi_source(
            "Why was PAY-9101 frozen?",
            top_k=14,
        )
        cits_pay = [d["metadata"]["citation"] for d in res_pay["documents"]]
        types_pay = {d["metadata"]["source_type"] for d in res_pay["documents"]}
        self.assertIn("[EMAIL: EM-0070]", cits_pay)
        self.assertIn("email_attachment", types_pay)
        self.assertIn("slack", types_pay)

    # 6. SQL-only read-only validation & execution
    def test_06_sql_readonly_and_queries(self):
        self.assertTrue(validate_sql("SELECT payout_id, net_inr, status FROM payouts WHERE net_inr > 50000"))
        with self.assertRaises(ValueError):
            validate_sql("DELETE FROM payouts WHERE payout_id = 'PAY-9101'")
        with self.assertRaises(ValueError):
            execute_readonly_query("DROP TABLE payouts")

        res = execute_readonly_query(
            "SELECT payout_id, net_inr, status FROM payouts WHERE net_inr > 50000 ORDER BY net_inr DESC"
        )
        self.assertGreater(res["row_count"], 0)
        self.assertTrue(all(r["net_inr"] > 50000 for r in res["rows"]))

    # 7. Hybrid SQL + vector entity enrichment
    def test_07_hybrid_entity_lookup_and_conflict_facts(self):
        entities = pipeline._extract_entities(["What happened to creator CR-208 and PAY-9101?"])
        self.assertIn("CR-208", entities["creator_ids"])
        self.assertIn("PAY-9101", entities["payout_ids"])

        sql_res = pipeline._run_entity_sql_lookups(entities)
        self.assertIsNotNone(sql_res)
        rows = sql_res["result"]["rows"]
        # Verify conflicting/nuanced real DB states:
        # CR-208 has kyc_status=PENDING yet PAY-8801 is PAID; PAY-9101 is PAID in DB despite freeze request
        cr_rows = [r for r in rows if r.get("_table") == "creators" and r.get("creator_id") == "CR-208"]
        pay9101_rows = [r for r in rows if r.get("_table") == "payouts" and r.get("payout_id") == "PAY-9101"]
        self.assertEqual(cr_rows[0]["kyc_status"], "PENDING")
        self.assertEqual(pay9101_rows[0]["status"], "PAID")

    # 8. Ambiguous follow-up handling (mocked LLM / heuristic fallback)
    def test_08_ambiguous_followup_triggers_clarification(self):
        history = [
            {"role": "user", "content": "What happened to PAY-9101?"},
            {"role": "assistant", "content": "PAY-9101 was PAID ([SQL: payouts:PAY-9101])."},
        ]
        with patch("app.retrieval.hybrid_pipeline.generate_text", return_value="CLARIFY: Which specific payout ID do you mean?"):
            res = pipeline.ask("What about the second payout?", history=history)
        self.assertEqual(res["route"], "CLARIFICATION")
        self.assertEqual(res["sources"], [])
        self.assertIn("payout", res["answer"].lower())

    # 9. Conversation memory isolation
    def test_09_conversation_isolation(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test_mem.db"
            initialize_memory(db_path)
            save_message("conv-alpha", "user", "Question about CR-208", db_path=db_path)
            save_message("conv-alpha", "assistant", "Answer about CR-208", metadata={"route": "MULTI_SOURCE"}, db_path=db_path)
            save_message("conv-beta", "user", "Question about PAY-9101", db_path=db_path)

            hist_a = get_history("conv-alpha", include_metadata=True, db_path=db_path)
            hist_b = get_history("conv-beta", include_metadata=True, db_path=db_path)

            self.assertEqual(len(hist_a), 2)
            self.assertEqual(len(hist_b), 1)
            self.assertEqual(hist_a[1]["result"]["route"], "MULTI_SOURCE")
            self.assertNotIn("PAY-9101", str(hist_a))
            self.assertNotIn("CR-208", str(hist_b))

        with self.assertRaises(ValueError):
            validate_conversation_id("../bad/id")

    # 10. Citation correctness & source detail endpoints
    def test_10_source_detail_and_pdf_endpoints(self):
        r_health = self.client.get("/api/health")
        self.assertEqual(r_health.status_code, 200)
        self.assertGreater(r_health.json()["vector_count"], 40000)

        r_email = self.client.get("/api/sources/email/EM-0014")
        self.assertEqual(r_email.status_code, 200)
        self.assertEqual(r_email.json()["citation"], "[EMAIL: EM-0014]")

        r_att = self.client.get("/api/sources/email_attachment/EM-0070:hdfc_fraud_alert_nov17.txt")
        self.assertEqual(r_att.status_code, 200)
        self.assertIn("PAY-9101", r_att.json()["content"])

        r_slack = self.client.get("/api/sources/slack/SL-0196")
        self.assertEqual(r_slack.status_code, 200)
        self.assertIn("PAY-8801", r_slack.json()["content"])

        r_log = self.client.get("/api/sources/log/rtmp_ingest.log:53")
        self.assertEqual(r_log.status_code, 200)
        self.assertIn("CR-208", r_log.json()["content"])

        r_sql = self.client.get("/api/sources/sql/payouts:PAY-9101")
        self.assertEqual(r_sql.status_code, 200)
        self.assertEqual(r_sql.json()["record"]["status"], "PAID")

        r_pdf = self.client.get("/api/documents/MWI_Creator_Monetization_Policy_v4.pdf")
        self.assertEqual(r_pdf.status_code, 200)
        self.assertEqual(r_pdf.headers["content-type"], "application/pdf")

        # Traversal protection
        r_bad = self.client.get("/api/documents/..%2F..%2F.env")
        self.assertIn(r_bad.status_code, (400, 404))

    # 11. Empty retrieval handled gracefully without HTTP 500
    def test_11_empty_retrieval_graceful(self):
        with patch("app.retrieval.query_router.generate_text", return_value='{"category": "VECTOR", "sources": ["document"], "reason": "test"}'):
            res = pipeline.ask("completely nonexistent quantum unicorn xyz12345")
        self.assertEqual(res["sources"], [])
        self.assertIn("No relevant evidence", res["answer"])

    # 12. Conflicting evidence prompt + end-to-end API response schema (mocked LLM)
    def test_12_api_chat_contract_and_conflicting_evidence(self):
        captured_prompts = []

        def fake_generate(prompt, **kwargs):
            if "query-resolution assistant" in prompt:
                return "QUESTION: Why was PAY-9101 flagged and what is its status?"
            if "intelligent query router" in prompt:
                return '{"category": "MULTI_SOURCE", "sources": ["document", "email", "email_attachment", "slack", "log"], "reason": "Multi-source fraud check"}'
            captured_prompts.append(prompt)
            return (
                "**Executive Summary**\n"
                "HDFC flagged PAY-9101 in [EMAIL: EM-0070], but SQLite shows PAY-9101 has status `PAID` [SQL: payouts:PAY-9101]."
            )

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_mem = Path(tmpdir) / "api_mem.db"
            initialize_memory(tmp_mem)
            with patch("app.main.get_history", side_effect=lambda cid, limit=10, include_metadata=False: get_history(cid, limit=limit, include_metadata=include_metadata, db_path=tmp_mem)), \
                 patch("app.main.save_message", side_effect=lambda cid, role, content, metadata=None: save_message(cid, role, content, metadata=metadata, db_path=tmp_mem)), \
                 patch("app.retrieval.hybrid_pipeline.generate_text", side_effect=fake_generate), \
                 patch("app.retrieval.query_router.generate_text", side_effect=fake_generate):
                resp = self.client.post(
                    "/api/chat",
                    json={
                        "question": "Why was PAY-9101 flagged and what is its status?",
                        "conversation_id": "test-contract-conv",
                    },
                )

        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["route"], "MULTI_SOURCE")
        self.assertEqual(data["conversation_id"], "test-contract-conv")
        self.assertGreater(len(data["sources"]), 0)
        self.assertIsNotNone(data["sql"])
        self.assertGreater(data["sql"]["row_count"], 0)
        # Ensure real conflicting facts were supplied to the prompt
        self.assertTrue(captured_prompts)
        self.assertIn("EM-0070", captured_prompts[0])
        self.assertIn("PAID", captured_prompts[0])
        # Verify standalone bold section header is normalized to ### heading
        self.assertIn("### Executive Summary", data["answer"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
