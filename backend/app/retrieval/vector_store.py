
import chromadb
import hashlib
import json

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

    def _generate_id(self, metadata):
        """
        Generate stable IDs for PDF pages and other data sources.
        Preserve existing PDF IDs for backward compatibility.
        """

        source_file = metadata["source_file"]
        chunk_index = metadata["chunk_index"]

        # Preserve existing PDF vector IDs
        if "page_number" in metadata and not metadata.get("record_id"):
            return (
                f"{source_file}_"
                f"p{metadata['page_number']}_"
                f"c{chunk_index}"
            )

        source_type = metadata.get("source_type", "document")

        source_identity = (
            metadata.get("record_id")
            or metadata.get("source_locator")
            or metadata.get("section")
            or metadata.get("line_number")
            or source_file
        )

        raw_id = (
            f"{source_type}:"
            f"{source_file}:"
            f"{source_identity}:"
            f"{chunk_index}"
        )

        return hashlib.sha256(
            raw_id.encode("utf-8")
        ).hexdigest()

    def _normalize_metadata(self, metadata):
        """
        ChromaDB metadata supports scalar values.
        Convert lists/dictionaries to JSON strings and omit None.
        """

        normalized = {}

        for key, value in metadata.items():

            if value is None:
                continue

            if isinstance(value, (dict, list)):
                value = json.dumps(
                    value,
                    ensure_ascii=False
                )

            if isinstance(value, (str, int, float, bool)):
                normalized[key] = value
            else:
                normalized[key] = str(value)

        return normalized

    def add_documents(self, documents, embeddings):
        """
        Store text chunks, embeddings and metadata.
        """

        if len(documents) != len(embeddings):
            raise ValueError(
                "Documents and embeddings count mismatch"
            )

        if not documents:
            return

        ids = []
        metadatas = []

        for doc in documents:

            metadata = doc["metadata"]

            if not metadata.get("source_file"):
                raise ValueError(
                    "Every document requires source_file metadata"
                )

            if "chunk_index" not in metadata:
                raise ValueError(
                    "Every document requires chunk_index metadata"
                )

            ids.append(self._generate_id(metadata))

            metadatas.append(
                self._normalize_metadata(metadata)
            )

        embedding_rows = (
            embeddings.tolist()
            if hasattr(embeddings, "tolist")
            else embeddings
        )

        self.collection.upsert(
            ids=ids,
            documents=[doc["text"] for doc in documents],
            embeddings=embedding_rows,
            metadatas=metadatas
        )

        print(f"Stored {len(documents)} chunks!")

    
    def search(self, query_embedding, top_k=5, where=None):

        query_args = {
            "query_embeddings": [
                query_embedding.tolist()
                if hasattr(query_embedding, "tolist")
                else query_embedding
            ],
            "n_results": top_k
        }

        # Apply metadata filter when provided
        if where:
            query_args["where"] = where

        return self.collection.query(**query_args)

    def count(self):
        return self.collection.count()


if __name__ == "__main__":
    store = VectorStore()
    print("Collection count:", store.count())
