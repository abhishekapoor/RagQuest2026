from app.retrieval.llm_client import generate_text
from app.retrieval.semantic_search import SemanticSearch


class RAGPipeline:
    def __init__(self, search_engine=None):
        self.search_engine = search_engine or SemanticSearch()

    def retrieve(self, question, top_k=5):
        return self.search_engine.search(question, top_k=top_k)

    def generate_answer(self, question, documents):
        if not documents:
            return "I could not find relevant information."

        context_blocks = []
        for index, doc in enumerate(documents, start=1):
            citation = doc["metadata"]["citation"]
            context_blocks.append(
                f"SOURCE {index}\nCitation: {citation}\n\nContent:\n{doc['text']}\n-------------------------"
            )
        context = "\n".join(context_blocks)

        prompt = f"""
You are an enterprise assistant for Media Wave Interactive Pvt. Ltd.

Answer the user's question using ONLY the provided context.

RULES:
1. Do not invent facts.
2. If the context does not contain the answer, clearly say that the information is unavailable.
3. Cite claims using the exact citation provided.
4. Never invent or modify citations.
5. Give a clear and structured answer.

CONTEXT:
{context}

USER QUESTION:
{question}

ANSWER:
"""
        return generate_text(prompt, temperature=0.1)

    def ask(self, question):
        documents = self.retrieve(question, top_k=5)
        answer = self.generate_answer(question, documents)
        return {
            "question": question,
            "answer": answer,
            "sources": list(dict.fromkeys(doc["metadata"]["citation"] for doc in documents)),
        }
