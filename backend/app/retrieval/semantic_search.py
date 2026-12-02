
from app.ingestion.embedding import EmbeddingModel
from app.retrieval.vector_store import VectorStore
from app.retrieval.reranker import DocumentReranker


class SemanticSearch:

    def __init__(self):
        self.embedding_model = EmbeddingModel()
        self.vector_store = VectorStore()
        self.reranker = DocumentReranker()

    def search(
        self,
        query,
        top_k=5,
        source_types=None,
        candidate_k=10
    ):

        query_embedding = self.embedding_model.generate_embeddings(
            [query]
        )[0]

        where = None

        if source_types:
            if len(source_types) == 1:
                where = {"source_type": source_types[0]}
            else:
                where = {"source_type": {"$in": source_types}}

        results = self.vector_store.search(
            query_embedding,
            top_k=candidate_k,
            where=where
        )

        documents = []

        if not results["documents"] or not results["documents"][0]:
            return []

        for i in range(len(results["documents"][0])):
            documents.append({
                "text": results["documents"][0][i],
                "metadata": results["metadatas"][0][i],
                "distance": results["distances"][0][i]
            })

        # Rerank candidates
        ranked_documents = self.reranker.rerank(
            query,
            documents,
            top_k=len(documents)
        )

        # Keep only sufficiently relevant documents
        ranked_documents = [
            doc for doc in ranked_documents
            if doc["rerank_score"] >= -1.0
        ]

        # Deduplicate by citation, keeping the highest-ranked chunk
        unique_documents = []
        seen_citations = set()

        for doc in ranked_documents:
            citation = doc["metadata"].get("citation")

            if citation and citation in seen_citations:
                continue

            if citation:
                seen_citations.add(citation)

            unique_documents.append(doc)

        return unique_documents[:top_k]


if __name__ == "__main__":

    search_engine = SemanticSearch()

    query = "What suspicious creator payouts did HDFC flag on November 17, 2026?"

    results = search_engine.search(
        query,
        top_k=5,
        candidate_k=10,
        source_types=["email", "email_attachment"]
    )

    for i, doc in enumerate(results, start=1):
        print(f"\nRank: {i}")
        print("Citation:", doc["metadata"].get("citation"))
        print("Distance:", doc["distance"])
        print("Rerank score:", doc["rerank_score"])
        print("Text:", doc["text"][:400])
