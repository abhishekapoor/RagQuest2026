
from sentence_transformers import CrossEncoder


class DocumentReranker:

    def __init__(
        self,
        model_name="cross-encoder/ms-marco-MiniLM-L-6-v2"
    ):
        print("Loading reranker model...")

        self.model = CrossEncoder(model_name)

        print("Reranker model loaded!")

    def rerank(self, query, documents, top_k=5):

        if not documents:
            return []

        pairs = [
            (query, doc["text"])
            for doc in documents
        ]

        scores = self.model.predict(pairs)

        ranked_documents = []

        for doc, score in zip(documents, scores):
            result = doc.copy()
            result["rerank_score"] = float(score)
            ranked_documents.append(result)

        ranked_documents.sort(
            key=lambda x: x["rerank_score"],
            reverse=True
        )

        return ranked_documents[:top_k]


if __name__ == "__main__":

    from app.retrieval.semantic_search import SemanticSearch

    query = "What suspicious creator payouts did HDFC flag on November 17, 2026?"

    search = SemanticSearch()

    documents = search.search(
        query,
        top_k=10,
        source_types=["email", "email_attachment"]
    )

    reranker = DocumentReranker()

    results = reranker.rerank(
        query,
        documents,
        top_k=5
    )

    for i, doc in enumerate(results, start=1):
        print(f"\nRank: {i}")
        print("Citation:", doc["metadata"].get("citation"))
        print("Score:", doc["rerank_score"])
        print("Text:", doc["text"][:400])
