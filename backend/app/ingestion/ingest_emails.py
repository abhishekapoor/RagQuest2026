from app.config import CHUNK_OVERLAP, CHUNK_SIZE, logger
from app.ingestion.chunker import chunk_documents
from app.ingestion.email_extractor import extract_emails
from app.ingestion.embedding import EmbeddingModel
from app.retrieval.vector_store import VectorStore


def ingest_emails():
    documents = extract_emails()
    if not documents:
        logger.warning("No email records found.")
        return

    chunks = chunk_documents(documents, chunk_size=CHUNK_SIZE, overlap=CHUNK_OVERLAP)
    logger.info("Total email chunks generated: %d", len(chunks))

    embedding_model = EmbeddingModel()
    texts = [document["text"] for document in chunks]
    embeddings = embedding_model.generate_embeddings(texts, show_progress_bar=True)

    vector_store = VectorStore()
    vector_store.add_documents(chunks, embeddings)
    logger.info("Email ingestion completed! Total vectors: %d", vector_store.count())
