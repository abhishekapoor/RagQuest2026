
import os
import re

from dotenv import load_dotenv
from google import genai

from app.retrieval.query_router import QueryRouter
from app.retrieval.gemini_sql import ask_database
from app.retrieval.rag_pipeline import RAGPipeline
from app.retrieval.semantic_search import SemanticSearch
from app.retrieval.sql_search import execute_readonly_query


load_dotenv()

client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY")
)

MODEL = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.5-flash-lite"
)


class HybridPipeline:

    def __init__(self):
        self.router = QueryRouter()

        self.semantic_search = SemanticSearch()

        self.rag = RAGPipeline(
            search_engine=self.semantic_search
        )

    def _retrieve_documents(self, question, category):
        """
        Retrieve source documents.
        For alert/fraud/payout questions, search email
        evidence first instead of competing with all 48k logs.
        """

        if category == "HYBRID":

            email_keywords = [
                "email", "hdfc", "fraud", "alert",
                "suspicious", "flagged", "payout"
            ]

            if any(
                word in question.lower()
                for word in email_keywords
            ):

                documents = self.semantic_search.search(
                    question,
                    top_k=10,
                    source_types=["email", "email_attachment"]
                )

                if documents:
                    return documents

        return self.rag.retrieve(
            question,
            top_k=5
        )

    def _extract_payout_ids(self, documents):
        """
        Discover payout IDs from retrieved evidence.
        No payout IDs are hardcoded.
        """

        payout_ids = set()

        for doc in documents:

            found = re.findall(
                r"\bPAY-\d+\b",
                doc["text"],
                flags=re.IGNORECASE
            )

            payout_ids.update(
                payout_id.upper()
                for payout_id in found
            )

        return sorted(payout_ids)

    def _lookup_payouts(self, payout_ids):
        """
        Retrieve only the payout records explicitly
        referenced by the retrieved source evidence.
        """

        if not payout_ids:
            return None

        # IDs are restricted to PAY- followed by digits.
        safe_ids = [
            f"'{payout_id}'"
            for payout_id in payout_ids
        ]

        sql = (
            "SELECT * FROM payouts "
            f"WHERE payout_id IN ({', '.join(safe_ids)})"
        )

        result = execute_readonly_query(sql)

        return {
            "sql": sql,
            "result": result
        }

    def _format_sql_evidence(self, sql_result):

        if not sql_result:
            return [], None

        rows = sql_result["result"]["rows"]

        sql_evidence = []

        for row in rows:

            record = dict(row)

            payout_id = record.get("payout_id")

            if payout_id:
                record["citation"] = (
                    f"[SQL: payouts:{payout_id}]"
                )

            sql_evidence.append(record)

        return sql_evidence, {
            "query": sql_result["sql"],
            "row_count": len(rows),
            "records": sql_evidence,
            "truncated": sql_result["result"]["truncated"]
        }

    def _deduplicate_documents(self, documents):
        """
        Group chunks belonging to the same source citation.
        Preserve all retrieved chunk text.
        """

        grouped = {}

        for doc in documents:

            metadata = doc["metadata"]
            citation = metadata.get("citation", "Unknown")

            if citation not in grouped:
                grouped[citation] = {
                    "metadata": metadata,
                    "distance": doc["distance"],
                    "texts": []
                }

            grouped[citation]["texts"].append(doc["text"])

            grouped[citation]["distance"] = min(
                grouped[citation]["distance"],
                doc["distance"]
            )

        output = []

        for citation, item in grouped.items():

            output.append({
                "metadata": item["metadata"],
                "distance": item["distance"],
                "text": "\n\n".join(item["texts"])
            })

        return output

    def ask(self, question):

        # Step 1: Classify the question
        route = self.router.classify(question)
        category = route["category"]

        print("Selected route:", category)
        print("Selected sources:", route.get("sources"))

        documents = []
        sql_result = None
        sql_evidence = []
        sql_response = None

        # Step 2: Evidence-first retrieval for HYBRID
        # Retrieve documents using router-selected sources
        if category in ("VECTOR", "HYBRID"):

            documents = self.semantic_search.search(
                question,
                top_k=5,
                candidate_k=15,
                source_types=route["sources"]
            )

            # Discover IDs from source evidence
            payout_ids = self._extract_payout_ids(
                documents
            )

            print("Retrieved documents:", len(documents))
            print("Discovered payout IDs:", payout_ids)

            # Step 3: Exact structured lookup
            if category == "HYBRID" and payout_ids:

                sql_result = self._lookup_payouts(
                    payout_ids
                )

        # Step 4: Standard SQL retrieval
        if category == "SQL":

            sql_result = ask_database(question)

        elif category == "HYBRID" and sql_result is None:

            # Preserve existing fallback for hybrid questions
            # where no entity IDs were discovered.
            sql_result = ask_database(question)

        # Step 5: Format SQL evidence
        if sql_result:

            sql_evidence, sql_response = (
                self._format_sql_evidence(sql_result)
            )

        # Step 6: Deduplicate document citations
        documents = self._deduplicate_documents(
            documents
        )

        if not documents and not sql_evidence:

            return {
                "route": category,
                "answer": "No relevant evidence was retrieved.",
                "sql": None,
                "documents": []
            }

        # Step 7: Build evidence context
        evidence = []

        if sql_evidence:

            evidence.append(f"""
STRUCTURED DATABASE EVIDENCE

Executed SQL:
{sql_result['sql']}

Matching database records:
{sql_evidence}

IMPORTANT:
These records verify structured attributes such as
payout IDs, amounts and statuses.
They do not independently establish why a payout
was flagged by an external organization.
""")

        for doc in documents:

            evidence.append(f"""
DOCUMENT EVIDENCE

Citation: {doc['metadata'].get('citation')}
Source type: {doc['metadata'].get('source_type')}
Content:
{doc['text']}
""")

        context = "\n\n".join(evidence)

        # Step 8: Generate grounded answer
        prompt = f"""
You are RagQuest, an evidence-grounded enterprise assistant.

Answer the user's question using ONLY the supplied evidence.

IMPORTANT RULES:

1. Distinguish source-document claims from database facts.

2. A payout is considered flagged by an external organization
   only when the retrieved source document explicitly identifies it.

3. Do not add other payouts merely because they belong
   to the same creator or appear in the same date range.

4. Use SQL records to verify payout IDs, creator IDs,
   amounts and statuses.

5. Never describe a PAID payout as FROZEN.

6. A request to freeze payouts does not prove that a freeze
   happened. A subsequent confirmation can establish it.

7. Never invent missing information.

8. Cite every important claim using the supplied citations,
   such as [EMAIL: EM-0070] or [SQL: payouts:PAY-9101].

9. If the sources disagree or do not establish a fact,
   explicitly mention the limitation.

10. Present multiple payout records in a readable table.

EVIDENCE:
{context}

USER QUESTION:
{question}

Provide a clear, concise and evidence-grounded answer.
"""

        response = client.models.generate_content(
            model=MODEL,
            contents=prompt
        )

        return {
            "route": category,
            "reason": route["reason"],
            "answer": response.text,

            "sql": sql_response,

            "documents": [
                {
                    "citation": doc["metadata"].get("citation"),
                    "distance": doc["distance"],
                    "text": doc["text"]
                }
                for doc in documents
            ]
        }


if __name__ == "__main__":

    pipeline = HybridPipeline()

    question = (
        "What suspicious creator payouts did HDFC "
        "flag on November 17, 2026?"
    )

    result = pipeline.ask(question)

    print("\nANSWER:")
    print(result["answer"])

    print("\nSQL:")
    print(result["sql"])

    print("\nDOCUMENTS:")
    for doc in result["documents"]:
        print(doc["citation"], doc["distance"])
