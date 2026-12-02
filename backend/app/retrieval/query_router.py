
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

def parse_json_response(response_text):
    if not response_text or not response_text.strip():
        raise ValueError("Gemini returned an empty response")

    text = response_text.strip()

    # Remove Markdown code fences if present
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)

    return json.loads(text)

class QueryRouter:

    def classify(self, question):

        prompt = f"""
You are a query classifier for an enterprise RAG system.

Classify the user question into exactly one category:

1. SQL
   Use for questions requiring structured database operations:
   counts, sums, averages, rankings, filtering, comparisons
   or information stored in relational tables.

2. VECTOR
   Use for questions about policies, documents, emails,
   Slack conversations, logs or explanations based on text.

3. HYBRID
   Use when answering requires BOTH structured database
   information and unstructured textual information.

Examples:

Question: How many creators belong to each tier?
Category: SQL

Question: What does the cloud security policy say?
Category: VECTOR

Question: Which creators have frozen payouts and what is
the policy governing payout freezes?
Category: HYBRID

Question: What is the total gross payout for each tier?
Category: SQL

Question: Explain the creator monetization policy.
Category: VECTOR

Return ONLY valid JSON:
{{
    "category": "SQL",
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

            if category not in {"SQL", "VECTOR", "HYBRID"}:
                raise ValueError("Invalid category")

            return {
                "category": category,
                "reason": result.get("reason", "")
            }

        except (json.JSONDecodeError, KeyError, ValueError):
            raise ValueError(
                f"Invalid classification response: {response.text}"
            )


if __name__ == "__main__":

    router = QueryRouter()

    test_questions = [
        "How many creators belong to each tier?",

        "What security requirements must object storage buckets enforce?",

        "Which creators have frozen payouts and what policy governs payout freezes?",

        "What is the total gross payout for each creator tier?",

        "Explain the creator monetization policy."
    ]

    for question in test_questions:

        result = router.classify(question)

        print("\nQUESTION:", question)
        print("CATEGORY:", result["category"])
        print("REASON:", result["reason"])
