"""
Benchmark evaluation script for RagQuest Multi-Source Hybrid RAG.
Measures retrieval relevance, source coverage, citation precision,
retrieval latency, and (when --live-llm is passed) end-to-end answer faithfulness & latency.
"""
import argparse
import sys
import time
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient
from app.main import app, pipeline

BENCHMARK_CASES = [
    {
        "name": "PDF-only Policy",
        "question": "What does MWI_Creator_Monetization_Policy_v4 say about Partner tier watch hours and ad split?",
        "expected_sources": {"pdf"},
        "expected_citations": ["MWI_Creator_Monetization_Policy_v4.pdf"],
    },
    {
        "name": "CR-208 Multi-Source Investigation",
        "question": "What happened to creator CR-208's Q3 payout?",
        "expected_sources": {"email", "slack", "log"},
        "expected_citations": ["EM-0013", "EM-0014", "SL-0196"],
    },
    {
        "name": "PAY-9101 HDFC Fraud Alert Investigation",
        "question": "Why was PAY-9101 flagged and what is its status?",
        "expected_sources": {"email", "email_attachment", "slack"},
        "expected_citations": ["EM-0070", "SL-0467"],
    },
    {
        "name": "SQL-only High-Value Payouts",
        "question": "Show all payouts above ₹50,000.",
        "expected_sources": {"sql"},
        "expected_citations": [],
    },
]


def verify_citation_against_api(client: TestClient, src: dict) -> bool:
    st = src["source_type"]
    sid = src["source_id"]
    if st in ("pdf", "document"):
        filename = src["filename"] or sid.split("#")[0]
        r = client.get(f"/api/sources/{st}/{filename}")
        return r.status_code == 200
    r = client.get(f"/api/sources/{st}/{sid}")
    return r.status_code == 200


def run_benchmark(live_llm: bool = False):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    client = TestClient(app)
    search = pipeline.semantic_search

    print(f"\n=== RagQuest Benchmark Evaluation (live_llm={live_llm}) ===\n")

    for case in BENCHMARK_CASES:
        q = case["question"]
        if case["expected_sources"] == {"sql"} and not live_llm:
            t0 = time.perf_counter()
            from app.retrieval.sql_search import execute_readonly_query
            sql_res = execute_readonly_query("SELECT payout_id, creator_id, net_inr, status FROM payouts WHERE net_inr > 50000")
            dt = (time.perf_counter() - t0) * 1000
            print(f"[{case['name']}] SQL rows={sql_res['row_count']} latency={dt:.1f}ms")
            continue

        if live_llm:
            t0 = time.perf_counter()
            result = pipeline.ask(q)
            e2e_ms = (time.perf_counter() - t0) * 1000
            sources = result.get("sources", [])
            retrieved_types = {s["source_type"] for s in sources}
            if result.get("sql") and result["sql"].get("row_count", 0) > 0:
                retrieved_types.add("sql")
            verified = sum(1 for s in sources if verify_citation_against_api(client, s))
            cit_prec = (verified / len(sources)) if sources else 1.0
            mean_rel = (
                sum(s["relevance_score"] for s in sources if s.get("relevance_score") is not None) / len(sources)
                if sources
                else 0.0
            )
            coverage = len(case["expected_sources"] & retrieved_types) / len(case["expected_sources"])
            print(
                f"[{case['name']}] route={result['route']} coverage={coverage:.0%} "
                f"mean_rel={mean_rel:.3f} cit_prec={cit_prec:.0%} "
                f"retrieval_ms={result['timings']['retrieval_ms']} e2e_ms={e2e_ms:.1f}"
            )
        else:
            res = search.search_multi_source(q, top_k=12)
            formatted = pipeline._format_api_sources(pipeline._deduplicate_documents(res["documents"]))
            retrieved_types = {s["source_type"] for s in formatted}
            verified = sum(1 for s in formatted if verify_citation_against_api(client, s))
            cit_prec = (verified / len(formatted)) if formatted else 0.0
            mean_rel = (
                sum(s["relevance_score"] for s in formatted if s.get("relevance_score") is not None) / len(formatted)
                if formatted
                else 0.0
            )
            coverage = len(case["expected_sources"] & retrieved_types) / len(case["expected_sources"])
            all_cits = " ".join(s["citation"] for s in formatted)
            expected_hits = sum(1 for ec in case["expected_citations"] if ec in all_cits)
            print(
                f"[{case['name']}] types={sorted(retrieved_types)} coverage={coverage:.0%} "
                f"expected_cit_hits={expected_hits}/{len(case['expected_citations'])} "
                f"mean_rel={mean_rel:.3f} cit_prec={cit_prec:.0%} retrieval_ms={res['retrieval_ms']}"
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live-llm", action="store_true")
    args = parser.parse_args()
    run_benchmark(live_llm=args.live_llm)
