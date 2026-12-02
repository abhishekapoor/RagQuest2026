
from app.retrieval.semantic_search import SemanticSearch

from google import genai
from dotenv import load_dotenv

import os


load_dotenv()

client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY")
)

MODEL = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.5-flash-lite"
)


class RAGPipeline:

    def __init__(self, search_engine=None):
        self.search_engine = search_engine or SemanticSearch()

    def retrieve(self, question, top_k=5):
        return self.search_engine.search(
            question,
            top_k=top_k
        )

    def generate_answer(self, question, documents):

        if not documents:
            return "I could not find relevant information."

        context = ""

        for index, doc in enumerate(documents, start=1):

            citation = doc["metadata"]["citation"]

            context += f"""
SOURCE {index}
Citation: {citation}

Content:
{doc['text']}

-------------------------
"""

        prompt = f"""
You are an enterprise assistant for
Media Wave Interactive Pvt. Ltd.

Answer the user's question using ONLY
the provided context.

RULES:
1. Do not invent facts.
2. If the context does not contain the answer,
   clearly say that the information is unavailable.
3. Cite claims using the exact citation provided.
4. Never invent or modify citations.
5. Give a clear and structured answer.

CONTEXT:
{context}

USER QUESTION:
{question}

ANSWER:
"""

        response = client.models.generate_content(
            model=MODEL,
            contents=prompt
        )

        return response.text

    def ask(self, question):

        documents = self.retrieve(
            question,
            top_k=5
        )

        answer = self.generate_answer(
            question,
            documents
        )

        return {
            "question": question,
            "answer": answer,
            "sources": list(dict.fromkeys(
                doc["metadata"]["citation"]
                for doc in documents
            ))
        }


if __name__ == "__main__":

    rag = RAGPipeline()

    question = (
        "What is the monthly salary of the CEO of MWI?"
    )

    result = rag.ask(question)

    print("\nQUESTION:")
    print(result["question"])

    print("\nGENERATED ANSWER:")
    print(result["answer"])

    print("\nSOURCES:")
    for source in result["sources"]:
        print(source)
