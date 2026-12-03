import json
import re

from app.config import SOURCE_TYPES, logger
from app.retrieval.llm_client import LLMUnavailableError, generate_text

VALID_CATEGORIES = {"SQL", "VECTOR", "HYBRID", "MULTI_SOURCE"}
VALID_SOURCES = set(SOURCE_TYPES)

_ENTITY_ID_RE = re.compile(r"\b(?:CR|PAY|EMP|AG|INC|TXN|OVR|PRJ|DMCA)-\d+\b", re.IGNORECASE)
_SQL_HINT_RE = re.compile(
    r"\b(how many|count|total|sum|average|avg|list all|show all|top \d+|above|below|greater than|less than|between|highest|lowest|rank)\b",
    re.IGNORECASE,
)
_INVESTIGATION_HINT_RE = re.compile(
    r"\b(what happened|why was|why did|investigate|timeline|approve|approved|approval|freeze|frozen|flag|flagged|before|after|incident|fraud|audit|slack|email|policy|log)\b",
    re.IGNORECASE,
)


def parse_json_response(response_text: str) -> dict:
    if not response_text or not response_text.strip():
        raise ValueError("Gemini returned an empty response")

    text = response_text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return json.loads(text)


def _fallback_classify(question: str) -> dict:
    """Deterministic fallback routing when Gemini classification is unavailable."""
    has_entity = bool(_ENTITY_ID_RE.search(question))
    has_sql_hint = bool(_SQL_HINT_RE.search(question))
    has_investigation = bool(_INVESTIGATION_HINT_RE.search(question))

    if has_sql_hint and not has_investigation and not has_entity:
        return {
            "category": "SQL",
            "sources": [],
            "reason": "Fallback route: structured aggregation/filtering query.",
        }

    if has_entity or has_investigation:
        return {
            "category": "MULTI_SOURCE",
            "sources": list(SOURCE_TYPES),
            "reason": "Fallback route: multi-source investigation across documents, communications, logs, and SQL.",
        }

    return {
        "category": "VECTOR",
        "sources": ["document", "email", "slack"],
        "reason": "Fallback route: general unstructured knowledge retrieval.",
    }


class QueryRouter:
    def classify(self, question: str) -> dict:
        prompt = f"""
You are an intelligent query router for an enterprise Hybrid RAG system at Media Wave Interactive Pvt. Ltd. (MWI).

Your task is to classify the user's question into one category and identify relevant unstructured sources.

CATEGORIES:
1. SQL:
   Use ONLY when the answer requires purely structured relational database queries (counts, sums, averages, filtering, rankings, listing rows) with NO need for emails, Slack, policies, or logs.
2. VECTOR:
   Use when the answer requires unstructured knowledge (policies, runbooks, guidelines, or single-source document/email/Slack/log lookup) with NO structured database lookup needed.
3. HYBRID:
   Use when the answer needs targeted unstructured evidence (1-2 specific source types) combined with structured SQL verification.
4. MULTI_SOURCE:
   Use when investigating an entity, incident, payout, freeze, approval, fraud alert, failure timeline, or cross-department event that may span policies (document), emails, email attachments, Slack discussions, system logs, and SQL database records.

AVAILABLE UNSTRUCTURED SOURCES:
- document: PDFs, DOCX, Markdown, and TXT policies, SOPs, reports, postmortems, runbooks.
- email: Email threads and correspondence.
- email_attachment: Files attached to emails.
- slack: Internal Slack messages and discussions.
- log: System, auth, RTMP ingest, cloud ACL, moderation, gifting, and payment gateway logs.

ROUTING RULES:
- For SQL, return "sources": [].
- For MULTI_SOURCE, include all relevant sources (often all 5: ["document", "email", "email_attachment", "slack", "log"]).
- For HYBRID or VECTOR, include at least one source from the available sources.
- Never invent source names outside: document, email, email_attachment, slack, log.

EXAMPLES:
Question: What does the creator monetization policy say about Partner tier?
Output: {{"category": "VECTOR", "sources": ["document"], "reason": "Requires policy PDF/document evidence."}}

Question: Show all payouts above ₹50,000.
Output: {{"category": "SQL", "sources": [], "reason": "Purely structured payout table query."}}

Question: What happened to creator CR-208's Q3 payout?
Output: {{"category": "MULTI_SOURCE", "sources": ["document", "email", "email_attachment", "slack", "log"], "reason": "Requires monetization policy, email approvals, Slack discussions, logs, and SQL payout/creator records."}}

Question: Why was PAY-9101 frozen?
Output: {{"category": "MULTI_SOURCE", "sources": ["document", "email", "email_attachment", "slack", "log"], "reason": "Requires fraud alert email/attachment, Slack confirmations, policy rules, logs, and SQL payout status."}}

Question: Who approved the payout and what did Slack say?
Output: {{"category": "MULTI_SOURCE", "sources": ["email", "slack", "document"], "reason": "Requires email/Slack communications plus SQL payout approval verification."}}

Return ONLY valid JSON:
{{
    "category": "MULTI_SOURCE",
    "sources": ["document", "email", "email_attachment", "slack", "log"],
    "reason": "Short explanation"
}}

USER QUESTION:
{question}
"""

        try:
            response_text = generate_text(
                prompt,
                temperature=0.0,
                response_mime_type="application/json",
            )
            result = parse_json_response(response_text)
            category = str(result["category"]).upper().strip()
            sources = result.get("sources", [])

            if category not in VALID_CATEGORIES:
                raise ValueError(f"Invalid category: {category}")
            if not isinstance(sources, list):
                raise ValueError("Sources must be a list")

            sources = [s for s in dict.fromkeys(sources) if isinstance(s, str) and s in VALID_SOURCES]

            if category == "SQL" and sources:
                sources = []

            if category in {"VECTOR", "HYBRID", "MULTI_SOURCE"} and not sources:
                sources = list(SOURCE_TYPES)

            # Never let a narrow classification drop key evidence when entity IDs or investigation cues appear
            if category in {"VECTOR", "HYBRID"} and (
                _ENTITY_ID_RE.search(question) or _INVESTIGATION_HINT_RE.search(question)
            ):
                if category == "HYBRID" or _ENTITY_ID_RE.search(question):
                    category = "MULTI_SOURCE"
                    sources = list(dict.fromkeys([*sources, *SOURCE_TYPES]))

            return {
                "category": category,
                "sources": sources,
                "reason": str(result.get("reason", "")).strip(),
            }
        except (LLMUnavailableError, json.JSONDecodeError, KeyError, ValueError, TypeError) as exc:
            logger.warning("Router fell back to heuristic classification (%s)", exc)
            return _fallback_classify(question)
