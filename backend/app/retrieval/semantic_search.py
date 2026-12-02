
from app.ingestion.embedding import EmbeddingModel
from app.retrieval.vector_store import VectorStore


class SemanticSearch:

    def __init__(self):
        self.embedding_model = EmbeddingModel()
        self.vector_store = VectorStore()

    def search(self, query, top_k=5):

        # Convert user question into an embedding
        query_embedding = self.embedding_model.generate_embeddings(
            [query]
        )[0]

        # Retrieve similar chunks from ChromaDB
        results = self.vector_store.search(
            query_embedding,
            top_k
        )

        retrieved_documents = []

        if not results["documents"] or not results["documents"][0]:
            return retrieved_documents

        for i in range(len(results["documents"][0])):

            retrieved_documents.append({
                "text": results["documents"][0][i],
                "metadata": results["metadatas"][0][i],
                "distance": results["distances"][0][i]
            })

        return retrieved_documents


if __name__ == "__main__":

    search_engine = SemanticSearch()

    query = "What are the security requirements for cloud object storage?"

    results = search_engine.search(query, top_k=5)

    print("\nUSER QUERY:", query)

    for index, result in enumerate(results, start=1):

        print("\n" + "=" * 70)
        print(f"RESULT {index}")

        print("Citation:", result["metadata"]["citation"])
        print("Distance:", result["distance"])
        print("Text:", result["text"][:500])
