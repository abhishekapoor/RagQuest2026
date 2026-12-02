
import re
import json
import os

from dotenv import load_dotenv
from google import genai


load_dotenv()

client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY")
)

MODEL = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.5-flash-lite"
)

VALID_CATEGORIES = {"SQL", "VECTOR", "HYBRID"}

VALID_SOURCES = {
    "email",
    "email_attachment",
    "slack",
    "document",
    "log"
}


def parse_json_response(response_text):

    if not response_text or not response_text.strip():
        raise ValueError("Gemini returned an empty response")

    text = response_text.strip()

    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)

    return json.loads(text)


class QueryRouter:

    def classify(self, question):

        prompt = f"""
You are an intelligent query router for an enterprise
Hybrid RAG system at Media Wave Interactive Pvt. Ltd.

Your task is to identify:

1. Query category
2. Relevant unstructured data sources

CATEGORY RULES:

SQL:
Use when the answer requires only structured relational
database information such as counts, sums, averages,
filtering, rankings or comparisons.

VECTOR:
Use when the answer requires only unstructured information
from documents, emails, Slack or logs.

HYBRID:
Use when the answer requires both structured SQL data
and unstructured textual evidence.

AVAILABLE SOURCES:

email:
Email conversations and correspondence.

email_attachment:
Files attached to email messages.

slack:
Internal Slack messages and discussions.

document:
PDF, DOCX, TXT and Markdown documents.

log:
Application logs, audit logs, payment logs and CSV/JSON
event records ingested as logs.


SOURCE SELECTION RULES:

1. Select only sources explicitly needed to answer the question.

2. Use email and email_attachment when the question asks
   about email alerts, correspondence, bank notifications,
   or attached reports.

3. Use slack only when the question asks about internal
   discussions, Slack messages, or employee conversations.

4. Use document when the question asks about policies,
   handbooks, reports, specifications, or formal procedures.

5. Use log only when the question explicitly requires
   application logs, audit trails, payment gateway events,
   system events, or log investigation.

6. Do not select log merely because a question mentions
   fraud, payments, incidents, or suspicious activity.

7. For HYBRID questions, select the unstructured sources
   needed for evidence. SQL will independently provide
   structured records.

8. Never select every source by default.


EXAMPLES:

Question: What suspicious creator payouts did HDFC flag
on November 17, 2026?

Output:
{{"category":"HYBRID",
 "sources":["email","email_attachment"],
 "reason":"The HDFC alert and its attachment provide the evidence; SQL verifies payout records."}}


Question: How many creators belong to each tier?

Output:
{{"category":"SQL","sources":[],"reason":"Requires structured creator data."}}

Question: What does the cloud security policy say?

Output:
{{"category":"VECTOR","sources":["document"],"reason":"Requires policy document evidence."}}

Question: What suspicious creator payouts did HDFC flag?

Output:
{{"category":"HYBRID","sources":["email","email_attachment"],"reason":"Requires the HDFC alert and structured payout records."}}

Question: What did employees discuss about the HDFC fraud alert in Slack?

Output:
{{"category":"VECTOR","sources":["slack"],"reason":"Requires internal Slack discussions."}}

Question: Investigate the HDFC fraud alert using emails and payment logs.

Output:
{{"category":"HYBRID","sources":["email","email_attachment","log"],"reason":"Requires email evidence, payment logs and potentially structured records."}}

Question: Explain the creator monetization policy.

Output:
{{"category":"VECTOR","sources":["document"],"reason":"Requires the policy document."}}

Return ONLY valid JSON with this exact structure:

{{
    "category": "SQL",
    "sources": [],
    "reason": "Short explanation"
}}

USER QUESTION:
{question}
"""

        response = client.models.generate_content(
            model=MODEL,
            contents=prompt
        )

        try:

            result = parse_json_response(response.text)

            category = result["category"].upper()
            sources = result["sources"]

            if category not in VALID_CATEGORIES:
                raise ValueError("Invalid category")

            if not isinstance(sources, list):
                raise ValueError("Sources must be a list")

            sources = list(dict.fromkeys(sources))

            if not all(
                isinstance(source, str) and source in VALID_SOURCES
                for source in sources
            ):
                raise ValueError("Invalid source type")

            if category == "SQL" and sources:
                raise ValueError("SQL queries must have empty sources")

            if category in {"VECTOR", "HYBRID"} and not sources:
                raise ValueError(
                    "VECTOR and HYBRID queries need at least one source"
                )

            return {
                "category": category,
                "sources": sources,
                "reason": result.get("reason", "")
            }

        except (json.JSONDecodeError, KeyError, ValueError, TypeError) as e:

            raise ValueError(
                f"Invalid classification response: {response.text}. "
                f"Reason: {e}"
            )


if __name__ == "__main__":

    router = QueryRouter()

    test_questions = [

        "How many creators belong to each tier?",

        "What security requirements must object storage buckets enforce?",

        "Which creators have frozen payouts and what policy governs payout freezes?",

        "What is the total gross payout for each creator tier?",

        "Explain the creator monetization policy.",

        "What suspicious creator payouts did HDFC flag on November 17, 2026?",

        "What did employees discuss about the HDFC fraud alert in Slack?",

        "Find payment failures in the payment gateway logs.",

        "What does the HDFC email say about suspicious prepaid instruments?"
    ]

    for question in test_questions:

        result = router.classify(question)

        print("\nQUESTION:", question)
        print("CATEGORY:", result["category"])
        print("SOURCES:", result["sources"])
        print("REASON:", result["reason"])
