import re
import time

from app.config import SOURCE_TYPES, logger
from app.retrieval.gemini_sql import SQLGenerationError, ask_database
from app.retrieval.llm_client import LLMUnavailableError, generate_text
from app.retrieval.query_router import QueryRouter
from app.retrieval.rag_pipeline import RAGPipeline
from app.retrieval.semantic_search import SemanticSearch
from app.retrieval.sql_search import execute_readonly_query

_PAYOUT_RE = re.compile(r"\bPAY-\d+\b", re.IGNORECASE)
_CREATOR_RE = re.compile(r"\bCR-\d+\b", re.IGNORECASE)
_EMP_RE = re.compile(r"\bEMP-\d+\b", re.IGNORECASE)
_AGENCY_RE = re.compile(r"\bAG-\d+\b", re.IGNORECASE)
_INCIDENT_RE = re.compile(r"\bINC-\d+\b", re.IGNORECASE)
_TXN_RE = re.compile(r"\bTXN-\d+\b", re.IGNORECASE)
_ORDINAL_AMBIGUOUS_RE = re.compile(
    r"\b(second|third|2nd|3rd|other|another|previous)\s+(payout|creator|transaction|incident|email)\b",
    re.IGNORECASE,
)


def _api_source_type(metadata: dict) -> str:
    st = metadata.get("source_type", "document")
    if st == "document":
        sf = str(metadata.get("source_file", "")).lower()
        if sf.endswith(".pdf") or metadata.get("page_number") is not None:
            return "pdf"
    return st


def _extract_source_id(api_type: str, metadata: dict) -> str:
    if api_type == "email":
        return str(metadata.get("email_id") or metadata.get("record_id") or metadata.get("source_file") or "")
    if api_type == "email_attachment":
        return str(metadata.get("record_id") or metadata.get("source_file") or "")
    if api_type == "slack":
        return str(metadata.get("message_id") or metadata.get("record_id") or "")
    if api_type == "log":
        return str(metadata.get("record_id") or f"{metadata.get('source_file')}:{metadata.get('line_number')}")
    if api_type == "pdf":
        sf = metadata.get("source_file", "")
        page = metadata.get("page_number")
        return f"{sf}#p{page}" if page is not None else str(sf)
    sf = metadata.get("source_file", "")
    sec = metadata.get("section")
    return f"{sf}#{sec}" if sec else str(sf)


class HybridPipeline:
    def __init__(self, semantic_search: SemanticSearch | None = None, router: QueryRouter | None = None):
        self.router = router or QueryRouter()
        self.semantic_search = semantic_search or SemanticSearch()
        self.rag = RAGPipeline(search_engine=self.semantic_search)

    def _extract_entities(self, texts: list[str]) -> dict[str, list[str]]:
        combined = "\n".join(t for t in texts if t)
        return {
            "payout_ids": sorted({m.upper() for m in _PAYOUT_RE.findall(combined)}),
            "creator_ids": sorted({m.upper() for m in _CREATOR_RE.findall(combined)}),
            "emp_ids": sorted({m.upper() for m in _EMP_RE.findall(combined)}),
            "agency_ids": sorted({m.upper() for m in _AGENCY_RE.findall(combined)}),
            "incident_ids": sorted({m.upper() for m in _INCIDENT_RE.findall(combined)}),
            "txn_ids": sorted({m.upper() for m in _TXN_RE.findall(combined)}),
        }

    def _run_entity_sql_lookups(self, entities: dict[str, list[str]]) -> dict | None:
        """
        Execute parameterized read-only SQLite lookups for entities explicitly
        discovered in the query or retrieved source documents.
        """
        queries_executed: list[str] = []
        all_records: list[dict] = []
        truncated = False

        def run_in_query(table: str, pk_col: str, filter_col: str, ids: list[str], limit: int = 25):
            nonlocal truncated
            if not ids:
                return []
            ids_slice = ids[:limit]
            placeholders = ", ".join("?" for _ in ids_slice)
            sql = f'SELECT * FROM "{table}" WHERE "{filter_col}" IN ({placeholders})'
            res = execute_readonly_query(sql, tuple(ids_slice))
            queries_executed.append(
                f'SELECT * FROM "{table}" WHERE "{filter_col}" IN ({", ".join(repr(i) for i in ids_slice)})'
            )
            if res["truncated"]:
                truncated = True
            tagged = []
            for row in res["rows"]:
                rec = dict(row)
                pk_val = rec.get(pk_col)
                if pk_val is not None:
                    rec["citation"] = f"[SQL: {table}:{pk_val}]"
                rec["_table"] = table
                tagged.append(rec)
            return tagged

        payout_ids = entities.get("payout_ids", [])
        creator_ids = list(entities.get("creator_ids", []))
        emp_ids = entities.get("emp_ids", [])
        agency_ids = entities.get("agency_ids", [])
        incident_ids = entities.get("incident_ids", [])
        txn_ids = entities.get("txn_ids", [])

        # 1. Payouts directly referenced
        payout_rows = run_in_query("payouts", "payout_id", "payout_id", payout_ids)
        all_records.extend(payout_rows)
        for pr in payout_rows:
            cid = pr.get("creator_id")
            if cid and cid not in creator_ids:
                creator_ids.append(cid)

        # 2. Creators and their operational records
        if creator_ids:
            all_records.extend(run_in_query("creators", "creator_id", "creator_id", creator_ids))
            # Include payouts for explicitly referenced creators if not already fetched
            existing_pay = {r.get("payout_id") for r in all_records if r.get("_table") == "payouts"}
            creator_payouts = run_in_query("payouts", "payout_id", "creator_id", creator_ids)
            for cp in creator_payouts:
                if cp.get("payout_id") not in existing_pay:
                    all_records.append(cp)
                    existing_pay.add(cp.get("payout_id"))
            all_records.extend(run_in_query("channel_status", "creator_id", "creator_id", creator_ids))
            all_records.extend(run_in_query("dmca_strikes", "strike_id", "creator_id", creator_ids))
            all_records.extend(run_in_query("fraud_overrides", "override_id", "creator_id", creator_ids))

        # 3. Agencies, Employees, Incidents, Transactions
        if agency_ids:
            all_records.extend(run_in_query("agencies", "agency_id", "agency_id", agency_ids))
        if emp_ids:
            all_records.extend(run_in_query("employees", "emp_id", "emp_id", emp_ids, limit=15))
        if incident_ids:
            all_records.extend(run_in_query("incidents", "incident_id", "incident_id", incident_ids))
        if txn_ids:
            all_records.extend(run_in_query("transactions", "txn_id", "txn_id", txn_ids, limit=20))

        if not queries_executed:
            return None

        return {
            "sql": ";\n".join(queries_executed),
            "result": {
                "rows": all_records,
                "row_count": len(all_records),
                "truncated": truncated,
            },
            "pretagged": True,
        }

    def _format_sql_evidence(self, sql_result: dict | None) -> tuple[list[dict], dict | None]:
        if not sql_result:
            return [], None

        rows = sql_result["result"]["rows"]
        sql_evidence = []
        pk_candidates = (
            "payout_id", "creator_id", "emp_id", "agency_id",
            "txn_id", "incident_id", "strike_id", "override_id",
            "project_id", "perm_id",
        )

        for row in rows:
            record = dict(row)
            if "citation" not in record:
                for pk in pk_candidates:
                    if pk in record and record[pk] is not None:
                        table_guess = pk.replace("_id", "s")
                        if pk == "agency_id":
                            table_guess = "agencies"
                        elif pk == "emp_id":
                            table_guess = "employees"
                        elif pk == "txn_id":
                            table_guess = "transactions"
                        elif pk == "strike_id":
                            table_guess = "dmca_strikes"
                        elif pk == "override_id":
                            table_guess = "fraud_overrides"
                        elif pk == "perm_id":
                            table_guess = "role_permissions"
                        record["citation"] = f"[SQL: {table_guess}:{record[pk]}]"
                        break
            sql_evidence.append(record)

        return sql_evidence, {
            "query": sql_result["sql"],
            "row_count": len(sql_evidence),
            "records": sql_evidence,
            "truncated": bool(sql_result["result"].get("truncated", False)),
        }

    def _deduplicate_documents(self, documents: list[dict]) -> list[dict]:
        """
        Group chunks belonging to the same citation and source type without losing useful evidence.
        """
        grouped: dict[str, dict] = {}
        for doc in documents:
            metadata = doc.get("metadata") or {}
            api_type = _api_source_type(metadata)
            citation = metadata.get("citation") or metadata.get("record_id") or "Unknown"
            group_key = f"{api_type}::{citation}::{metadata.get('source_file', '')}"

            if group_key not in grouped:
                grouped[group_key] = {
                    "api_type": api_type,
                    "metadata": metadata,
                    "distance": doc.get("distance"),
                    "relevance_score": doc.get("relevance_score", 0.0),
                    "rerank_score": doc.get("rerank_score"),
                    "matched_via": list(doc.get("matched_via", [])),
                    "texts": [],
                }

            entry = grouped[group_key]
            if doc["text"] not in entry["texts"]:
                entry["texts"].append(doc["text"])

            if doc.get("distance") is not None:
                entry["distance"] = (
                    doc["distance"]
                    if entry["distance"] is None
                    else min(entry["distance"], doc["distance"])
                )
            if doc.get("relevance_score", 0.0) > entry["relevance_score"]:
                entry["relevance_score"] = doc["relevance_score"]
            for m in doc.get("matched_via", []):
                if m not in entry["matched_via"]:
                    entry["matched_via"].append(m)

        output = []
        for item in grouped.values():
            output.append({
                "api_type": item["api_type"],
                "metadata": item["metadata"],
                "distance": item["distance"],
                "relevance_score": item["relevance_score"],
                "rerank_score": item["rerank_score"],
                "matched_via": item["matched_via"],
                "text": "\n\n".join(item["texts"]),
            })

        output.sort(key=lambda d: d["relevance_score"], reverse=True)
        return output

    def _format_api_sources(self, documents: list[dict]) -> list[dict]:
        sources = []
        for doc in documents:
            meta = doc["metadata"]
            api_type = doc["api_type"]
            sources.append({
                "source_type": api_type,
                "source_id": _extract_source_id(api_type, meta),
                "filename": meta.get("source_file", ""),
                "citation": meta.get("citation", ""),
                "snippet": doc["text"],
                "relevance_score": doc.get("relevance_score"),
                "distance": doc.get("distance"),
                "matched_via": doc.get("matched_via", []),
                "metadata": meta,
            })
        return sources

    def _resolve_question(self, question: str, history: list[dict]) -> str:
        """
        Resolve follow-up questions using bounded conversation history.
        Ask for clarification when references are ambiguous.
        """
        if not history:
            return question

        trimmed_history = []
        for msg in history[-10:]:
            content = str(msg.get("content", ""))
            if len(content) > 800:
                content = content[:800] + "... [truncated]"
            trimmed_history.append(f"{msg['role'].upper()}: {content}")
        conversation = "\n".join(trimmed_history)

        prompt = f"""
You are a query-resolution assistant for RagQuest.

Analyze the latest user question using the conversation history.

Return EXACTLY ONE line starting with either QUESTION: or CLARIFY:

1. If the question is already standalone:
QUESTION: <original question>

2. If the question refers to an entity clearly and unambiguously identified in the conversation:
QUESTION: <rewritten standalone question>

3. If the reference is ambiguous, underspecified, or refers to an item never established (e.g. "the second payout" when only one payout was discussed or no ordered list was established):
CLARIFY: <short, polite clarification question asking which specific entity the user means>

STRICT RULES:
- Never invent IDs, names, amounts, or entities.
- "Second payout" (or "third", "the other one") requires an explicitly established list or ordering in the conversation.
- Do not use outside knowledge.
- Never answer the user's question.

CONVERSATION:
{conversation}

LATEST QUESTION:
{question}
"""
        try:
            result = generate_text(prompt, temperature=0.0)
            if result.startswith("CLARIFY:"):
                return result
            if result.startswith("QUESTION:"):
                return result[len("QUESTION:"):].strip()
            return question
        except LLMUnavailableError as exc:
            logger.warning("Follow-up resolution unavailable (%s); checking heuristic guard.", exc)
            if _ORDINAL_AMBIGUOUS_RE.search(question):
                return "CLARIFY: Could you clarify which specific entity or ID you are referring to?"
            return question

    def ask(self, question: str, history: list[dict] | None = None) -> dict:
        t_start = time.perf_counter()
        history = history or []

        # Step 1: Resolve follow-up questions using recent history
        search_question = self._resolve_question(question, history)
        logger.info("Question=%r | Resolved=%r", question, search_question)

        if search_question.startswith("CLARIFY:"):
            return {
                "route": "CLARIFICATION",
                "reason": "Ambiguous reference in conversation",
                "sources_searched": [],
                "answer": search_question.replace("CLARIFY:", "", 1).strip(),
                "sql": None,
                "sources": [],
                "timings": {
                    "retrieval_ms": 0.0,
                    "generation_ms": 0.0,
                    "total_ms": round((time.perf_counter() - t_start) * 1000, 1),
                },
            }

        # Step 2: Classify query route
        route = self.router.classify(search_question)
        category = route["category"]
        logger.info("Route=%s | RouterSources=%s", category, route.get("sources"))

        documents: list[dict] = []
        sources_searched: list[str] = []
        retrieval_ms = 0.0
        sql_result = None
        sql_evidence: list[dict] = []
        sql_response = None

        # Step 3: Multi-source unstructured retrieval
        if category in ("VECTOR", "HYBRID", "MULTI_SOURCE"):
            target_sources = (
                list(SOURCE_TYPES)
                if category == "MULTI_SOURCE"
                else (route.get("sources") or list(SOURCE_TYPES))
            )
            top_k = 14 if category == "MULTI_SOURCE" else 10

            retrieval_payload = self.semantic_search.search_multi_source(
                query=search_question,
                source_types=target_sources,
                top_k=top_k,
            )
            documents = retrieval_payload["documents"]
            sources_searched = list(retrieval_payload["sources_searched"])
            retrieval_ms += retrieval_payload["retrieval_ms"]

            # Broaden automatically if narrow VECTOR selection found too little evidence
            if category == "VECTOR" and len(documents) < 2 and set(target_sources) != set(SOURCE_TYPES):
                logger.info("Broadening VECTOR search to all sources due to sparse initial results.")
                broad_payload = self.semantic_search.search_multi_source(
                    query=search_question,
                    source_types=list(SOURCE_TYPES),
                    top_k=10,
                )
                if len(broad_payload["documents"]) > len(documents):
                    documents = broad_payload["documents"]
                sources_searched = list(dict.fromkeys([*sources_searched, *broad_payload["sources_searched"]]))
                retrieval_ms += broad_payload["retrieval_ms"]

        # Step 4: Structured SQL retrieval / multi-entity verification
        if category == "SQL":
            sources_searched.append("sql")
            try:
                sql_result = ask_database(search_question)
            except (SQLGenerationError, LLMUnavailableError) as exc:
                logger.warning("SQL route failed: %s", exc)
                return {
                    "route": category,
                    "reason": route.get("reason", ""),
                    "sources_searched": sources_searched,
                    "answer": (
                        "I could not execute a valid database query for that question. "
                        "Please try rephrasing with specific table fields or entity IDs."
                    ),
                    "sql": None,
                    "sources": [],
                    "timings": {
                        "retrieval_ms": round(retrieval_ms, 1),
                        "generation_ms": 0.0,
                        "total_ms": round((time.perf_counter() - t_start) * 1000, 1),
                    },
                }

        elif category in ("HYBRID", "MULTI_SOURCE"):
            entities = self._extract_entities(
                [search_question] + [d["text"] for d in documents]
            )
            has_entities = any(entities.values())

            if has_entities:
                sources_searched.append("sql")
                sql_result = self._run_entity_sql_lookups(entities)

            # Fallback to Text-to-SQL if no entity IDs were found or entity lookup returned 0 rows
            if sql_result is None or sql_result["result"]["row_count"] == 0:
                if "sql" not in sources_searched:
                    sources_searched.append("sql")
                try:
                    sql_result = ask_database(search_question)
                except (SQLGenerationError, LLMUnavailableError) as exc:
                    logger.warning("Text-to-SQL fallback skipped (%s); proceeding with document evidence.", exc)

        # Step 5: Format SQL & deduplicate document evidence
        if sql_result:
            sql_evidence, sql_response = self._format_sql_evidence(sql_result)

        documents = self._deduplicate_documents(documents)
        api_sources = self._format_api_sources(documents)

        # Normalize display list of searched sources (pdf/document, email, email_attachment, slack, log, sql)
        display_searched = []
        for s in sources_searched:
            label = "pdf/document" if s == "document" else s
            if label not in display_searched:
                display_searched.append(label)

        if not api_sources and not sql_evidence:
            return {
                "route": category,
                "reason": route.get("reason", ""),
                "sources_searched": display_searched,
                "answer": "No relevant evidence was retrieved from the searched enterprise sources for this question.",
                "sql": sql_response,
                "sources": [],
                "timings": {
                    "retrieval_ms": round(retrieval_ms, 1),
                    "generation_ms": 0.0,
                    "total_ms": round((time.perf_counter() - t_start) * 1000, 1),
                },
            }

        # Step 6: Build grounded evidence context
        evidence_blocks = []

        if sql_evidence:
            evidence_blocks.append(f"""
STRUCTURED DATABASE EVIDENCE (SQLite)
Executed SQL:
{sql_result['sql']}

Matching database records ({len(sql_evidence)} rows):
{sql_evidence}

NOTE: SQL records establish structured attributes (IDs, amounts, statuses, timestamps, foreign keys),
not external motives or narrative context unless corroborated by documents/communications.
""")

        for src in api_sources:
            evidence_blocks.append(f"""
UNSTRUCTURED EVIDENCE [{src['source_type'].upper()}]
Citation: {src['citation']}
Filename: {src['filename']}
Source ID: {src['source_id']}
Relevance Score: {src['relevance_score']}
Content:
{src['snippet']}
""")

        context = "\n---\n".join(evidence_blocks)

        history_lines = []
        for msg in history[-6:]:
            txt = str(msg.get("content", ""))
            if len(txt) > 500:
                txt = txt[:500] + "..."
            history_lines.append(f"{msg['role'].upper()}: {txt}")
        conversation_context = "\n".join(history_lines)

        # Step 7: Generate strictly evidence-grounded answer
        prompt = f"""
You are RagQuest, an evidence-grounded enterprise investigation assistant for Media Wave Interactive Pvt. Ltd. (MWI).

Answer the user's question using ONLY the CURRENT EVIDENCE below.

STRICT GROUNDING RULES:
1. Base every factual claim solely on CURRENT EVIDENCE.
2. PREVIOUS CONVERSATION is provided ONLY to understand follow-up context; NEVER treat prior assistant answers as factual proof.
3. Cite every important claim inline using the exact citation IDs provided (e.g., [DOC: MWI_Creator_Monetization_Policy_v4.pdf#p1], [EMAIL: EM-0014], [SLACK: SL-0196], [LOG: moderation_audit.log:3248], [SQL: payouts:PAY-8801]). Never invent or alter a citation ID.
4. Clearly distinguish SQL database facts from claims in emails, Slack messages, PDFs/documents, and logs.
5. If sources conflict (for example, an email or Slack assumption vs. actual SQLite status), explicitly explain the conflict.
6. If evidence is missing or insufficient to confirm a claim, explicitly state what is missing.
7. Never invent missing IDs, dates, amounts, or outcomes.
8. Never claim an action happened merely because someone requested, planned, or recommended it.
9. Explicitly distinguish planned, requested, approved, completed (PAID), failed, and cancelled/frozen events.
10. Never describe a PAID payout as FROZEN.
11. Never assume two records belong to the same entity unless evidence explicitly links them.
12. Only cite a retrieved source if its contents actually support the claim.

OUTPUT POLISH & FORMATTING RULES:
- Write in crisp, scannable, executive-ready Markdown.
- Format Indian Rupee amounts clearly (e.g., `₹4,20,000 INR`) and keep exact UTC timestamps where relevant.
- For simple single-fact or tabular SQL questions:
  - Lead with a 1-2 sentence direct answer including totals/counts.
  - Present multi-row records in a clean Markdown table. If there are more than 12 rows, show the top 10 most relevant rows in the table and note that all rows are available in the SQL Database Records panel below.
- For complex or multi-source investigative questions, organize the answer using `###` Markdown headings (include ONLY the sections relevant to the question):
  - `### Executive Summary` (2-3 crisp sentences with the bottom-line answer)
  - `### Key Findings` (bullet points with **bold lead-ins** and inline citations)
  - `### Timeline of Events` (chronological bullets or compact table: `Timestamp (UTC) | Source | Event`)
  - `### Structured Database Facts` (compact Markdown table or bullets verified from SQLite)
  - `### Supporting Evidence` (grouped or clearly attributed insights from PDFs, emails, Slack, logs)
  - `### Conflicts or Missing Information` (explicitly call out discrepancies or gaps)
  - `### Final Conclusion` (1-2 sentence verified takeaway)
- Never output raw Python dicts/JSON blobs or unformatted wall-of-text paragraphs.

PREVIOUS CONVERSATION (reference resolution only, NOT factual evidence):
{conversation_context or "None"}

ORIGINAL USER QUESTION:
{question}

RESOLVED QUESTION:
{search_question}

SOURCES ACTUALLY SEARCHED:
{", ".join(display_searched)}

CURRENT EVIDENCE:
{context}

Provide a clear, polished, evidence-grounded Markdown answer:
"""

        t_gen = time.perf_counter()
        try:
            raw_answer = generate_text(prompt, temperature=0.1)
            answer = self._polish_answer_text(raw_answer)
        except LLMUnavailableError as exc:
            logger.error("Answer generation failed: %s", exc)
            answer = (
                "Retrieved evidence successfully, but the language model is temporarily unavailable "
                "to synthesize a narrative summary. Please inspect the retrieved SQL records and "
                "source snippets in the Evidence panel below."
            )
        generation_ms = round((time.perf_counter() - t_gen) * 1000, 1)

        return {
            "route": category,
            "reason": route.get("reason", ""),
            "sources_searched": display_searched,
            "answer": answer,
            "sql": sql_response,
            "sources": api_sources,
            "timings": {
                "retrieval_ms": round(retrieval_ms, 1),
                "generation_ms": generation_ms,
                "total_ms": round((time.perf_counter() - t_start) * 1000, 1),
            },
        }

    @staticmethod
    def _polish_answer_text(text: str) -> str:
        """Normalize standalone bold section titles into ### headings and tidy spacing."""
        section_names = (
            "Executive Summary",
            "Key Findings",
            "Timeline of Events",
            "Structured Database Facts",
            "Supporting Evidence",
            "Conflicts or Missing Information",
            "Final Conclusion",
        )
        cleaned = (text or "").strip()
        for name in section_names:
            cleaned = re.sub(
                rf"(?m)^\s*\*\*{re.escape(name)}:?\*\*\s*$",
                f"### {name}",
                cleaned,
            )
        cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
        return cleaned
