
import chromadb
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[3]

CHROMA_DIR = PROJECT_ROOT / "chroma_db"


class VectorStore:

    def __init__(self):
        self.client = chromadb.PersistentClient(
            path=str(CHROMA_DIR)
        )

        self.collection = self.client.get_or_create_collection(
            name="mwi_documents",
            metadata={"hnsw:space": "cosine"}
        )

    def add_documents(self, documents, embeddings):
        """
        Store text chunks, embeddings and metadata.
        """

        if len(documents) != len(embeddings):
            raise ValueError("Documents and embeddings count mismatch")

        if not documents:
            return

        ids = [
            f"{doc['metadata']['source_file']}_"
            f"p{doc['metadata']['page_number']}_"
            f"c{doc['metadata']['chunk_index']}"
            for doc in documents
        ]

        self.collection.upsert(
            ids=ids,
            documents=[doc["text"] for doc in documents],
            embeddings=embeddings.tolist(),
            metadatas=[doc["metadata"] for doc in documents]
        )

        print(f"Stored {len(documents)} chunks!")

    def search(self, query_embedding, top_k=5):
        return self.collection.query(
            query_embeddings=[query_embedding.tolist()],
            n_results=top_k
        )

    def count(self):
        return self.collection.count()


if __name__ == "__main__":
    store = VectorStore()
    print("Collection count:", store.count())
