
from app.ingestion.log_extractor import extract_all_logs
from app.ingestion.embedding import EmbeddingModel
from app.retrieval.vector_store import VectorStore


BATCH_SIZE = 500


def ingest_logs():

    # 1. Extract all log records
    documents = extract_all_logs()

    if not documents:
        print("No log records found.")
        return

    print(f"\nTotal records to ingest: {len(documents)}")

    # 2. Initialize models once
    embedding_model = EmbeddingModel()
    vector_store = VectorStore()

    total_records = len(documents)

    # 3. Process records in batches
    for start in range(0, total_records, BATCH_SIZE):

        batch = documents[start:start + BATCH_SIZE]

        texts = [
            document["text"]
            for document in batch
        ]

        embeddings = embedding_model.generate_embeddings(texts)

        vector_store.add_documents(
            batch,
            embeddings
        )

        processed = min(start + BATCH_SIZE, total_records)

        print(
            f"Progress: {processed}/{total_records} "
            f"({processed / total_records * 100:.1f}%)"
        )

    print("\nLog ingestion completed!")
    print("Total vectors in database:", vector_store.count())


if __name__ == "__main__":
    ingest_logs()
