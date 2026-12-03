from app.config import logger
from app.ingestion.embedding import EmbeddingModel
from app.ingestion.log_extractor import extract_all_logs
from app.retrieval.vector_store import VectorStore

BATCH_SIZE = 500


def ingest_logs():
    documents = extract_all_logs()
    if not documents:
        logger.warning("No log records found.")
        return

    total_records = len(documents)
    logger.info("Total log records to ingest: %d", total_records)

    embedding_model = EmbeddingModel()
    vector_store = VectorStore()

    for start in range(0, total_records, BATCH_SIZE):
        batch = documents[start:start + BATCH_SIZE]
        texts = [document["text"] for document in batch]
        embeddings = embedding_model.generate_embeddings(texts, show_progress_bar=False)
        vector_store.add_documents(batch, embeddings)

        processed = min(start + BATCH_SIZE, total_records)
        logger.info(
            "Log ingestion progress: %d/%d (%.1f%%)",
            processed,
            total_records,
            processed / total_records * 100,
        )

    logger.info("Log ingestion completed! Total vectors: %d", vector_store.count())
