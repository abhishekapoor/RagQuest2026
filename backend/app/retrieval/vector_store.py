import hashlib
import json

import chromadb

from app.config import CHROMA_DIR, logger


class VectorStore:
    def __init__(self, chroma_dir=None):
        path = str(chroma_dir or CHROMA_DIR)
        self.client = chromadb.PersistentClient(path=path)
        self.collection = self.client.get_or_create_collection(
            name="mwi_documents",
            metadata={"hnsw:space": "cosine"},
        )

    def _generate_id(self, metadata):
        """
        Generate stable IDs for PDF pages and other data sources.
        Preserve existing PDF IDs for backward compatibility.
        """
        source_file = metadata["source_file"]
        chunk_index = metadata["chunk_index"]

        if "page_number" in metadata and not metadata.get("record_id"):
            return f"{source_file}_p{metadata['page_number']}_c{chunk_index}"

        source_type = metadata.get("source_type", "document")
        source_identity = (
            metadata.get("record_id")
            or metadata.get("source_locator")
            or metadata.get("section")
            or metadata.get("line_number")
            or source_file
        )

        raw_id = f"{source_type}:{source_file}:{source_identity}:{chunk_index}"
        return hashlib.sha256(raw_id.encode("utf-8")).hexdigest()

    def _normalize_metadata(self, metadata):
        """ChromaDB metadata supports scalar values. Convert lists/dicts to JSON strings."""
        normalized = {}
        for key, value in metadata.items():
            if value is None:
                continue
            if isinstance(value, (dict, list)):
                value = json.dumps(value, ensure_ascii=False)
            if isinstance(value, (str, int, float, bool)):
                normalized[key] = value
            else:
                normalized[key] = str(value)
        return normalized

    def add_documents(self, documents, embeddings):
        """Store text chunks, embeddings and metadata."""
        if len(documents) != len(embeddings):
            raise ValueError("Documents and embeddings count mismatch")

        if not documents:
            return

        ids = []
        metadatas = []
        for doc in documents:
            metadata = doc["metadata"]
            if not metadata.get("source_file"):
                raise ValueError("Every document requires source_file metadata")
            if "chunk_index" not in metadata:
                raise ValueError("Every document requires chunk_index metadata")

            ids.append(self._generate_id(metadata))
            metadatas.append(self._normalize_metadata(metadata))

        embedding_rows = (
            embeddings.tolist() if hasattr(embeddings, "tolist") else embeddings
        )

        self.collection.upsert(
            ids=ids,
            documents=[doc["text"] for doc in documents],
            embeddings=embedding_rows,
            metadatas=metadatas,
        )
        logger.info("Stored %d chunks in ChromaDB.", len(documents))

    def search(self, query_embedding, top_k=5, where=None):
        query_args = {
            "query_embeddings": [
                query_embedding.tolist()
                if hasattr(query_embedding, "tolist")
                else query_embedding
            ],
            "n_results": top_k,
        }
        if where:
            query_args["where"] = where
        return self.collection.query(**query_args)

    def iter_batches(self, batch_size: int = 500, where=None):
        """Yield paginated batches from ChromaDB without exceeding SQL variable limits."""
        total = self.collection.count() if not where else None
        offset = 0
        while True:
            kwargs = {
                "limit": batch_size,
                "offset": offset,
                "include": ["documents", "metadatas"],
            }
            if where:
                kwargs["where"] = where

            batch = self.collection.get(**kwargs)
            ids = batch.get("ids") or []
            if not ids:
                break

            yield batch
            offset += len(ids)
            if len(ids) < batch_size or (total is not None and offset >= total):
                break

    def count(self):
        return self.collection.count()
