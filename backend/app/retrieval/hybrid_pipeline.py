
from app.retrieval.query_router import QueryRouter
from app.retrieval.gemini_sql import ask_database
from app.retrieval.rag_pipeline import RAGPipeline

from dotenv import load_dotenv
from google import genai

import os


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
        self.rag = RAGPipeline()

    def ask(self, question):

        # Step 1: Classify question
        route = self.router.classify(question)

        category = route["category"]

        print("\nSelected route:", category)
        sql_result = None
        documents = []
        evidence = []

        
        # Step 2: SQL retrieval
        if category in ("SQL", "HYBRID"):

            sql_result = ask_database(question)

            rows = sql_result["result"]["rows"]
            # Calculate counts deterministically
            total_payout_records = len(rows)

            unique_creator_count = (
                len({row["creator_id"] for row in rows})
                if rows and "creator_id" in rows[0]
                else None
            )

            sql_evidence = []

            for row in rows:
                record = dict(row)

                payout_id = record.get("payout_id")

                if payout_id and "payouts" in sql_result["sql"].lower():
                    record["citation"] = f"[SQL: payouts:{payout_id}]"

                sql_evidence.append(record)

            evidence.append(
                f"""
            STRUCTURED DATABASE EVIDENCE

            Executed SQL:
            {sql_result['sql']}

            Total frozen payout records:
            {total_payout_records}

            Total unique creators:
            {unique_creator_count}

            IMPORTANT:
            These counts were calculated programmatically from the SQL query results. Do not recalculate or change them.

            Database records:
            {sql_evidence}
            """
            )

        # Step 3: Vector retrieval
        if category in ("VECTOR", "HYBRID"):

            documents = self.rag.retrieve(
                question,
                top_k=5
            )

            for doc in documents:

                evidence.append(
                    f"""
                    DOCUMENT EVIDENCE:
                    Citation: {doc['metadata']['citation']}
                    Content: {doc['text']}
                    """
                )

        # Step 4: Generate final answer
        if not evidence:
            return {
                "route": category,
                "answer": "No relevant evidence was retrieved."
            }

        context = "\n\n".join(evidence)

        prompt = f"""
You are an enterprise assistant for
Media Wave Interactive Pvt. Ltd.

Answer the user's question using the evidence below.

RULES:
1. Do not invent facts.
2. Use only the supplied evidence.
3. Clearly distinguish database facts from policy statements.
4. Include exact document citations where available.
5. Do not invent citations.
6. If evidence is insufficient, say so.
7. Cite database records using their supplied SQL citations.
8. Cite document claims using their supplied DOC citations.
9. Never use a document citation to support a database fact.
10. Distinguish the number of records from the number of unique entities.
11. Do not infer the reason for an individual payout freeze unless the database or documents explicitly establish it.
12. Distinguish between a documented policy trigger and the verified reason for a specific record's status.
13. Preserve exact project names and their individual responsibilities from source documents.
14. Count unique entities separately from database records.
15. Use the programmatically supplied record counts exactly.
    Never independently recalculate or modify those counts.

EVIDENCE:
{context}

USER QUESTION:
{question}
"""

        response = client.models.generate_content(
            model=MODEL,
            contents=prompt
        )

        return {
            "route": category,
            "reason": route["reason"],
            "answer": response.text,

            "sql": {
                "query": sql_result["sql"],
                "row_count": sql_result["result"]["row_count"],
                "records": sql_evidence,
                "truncated": sql_result["result"]["truncated"]
            } if sql_result else None,

            "documents": [
                {
                    "citation": doc["metadata"]["citation"],
                    "distance": doc["distance"],
                    "text": doc["text"]
                }
                for doc in documents
            ]
        }


if __name__ == "__main__":

    pipeline = HybridPipeline()

    questions = [
        "How many creators belong to each tier?",

        "What security requirements must object storage buckets enforce?",

        "Which creators have frozen payouts and what policy governs payout freezes?"
    ]

    for question in questions:

        print("\n" + "=" * 70)
        print("QUESTION:", question)

        result = pipeline.ask(question)

        print("ANSWER:", result["answer"])
        print("SQL:", result["sql"])
        print("DOCUMENTS:", result["documents"])
