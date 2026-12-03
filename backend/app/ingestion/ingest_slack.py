from app.config import CHUNK_OVERLAP, CHUNK_SIZE, logger
from app.ingestion.chunker import chunk_documents
from app.ingestion.embedding import EmbeddingModel
from app.ingestion.slack_extractor import extract_slack_messages
from app.retrieval.vector_store import VectorStore


def ingest_slack():
    documents = extract_slack_messages()
    if not documents:
        logger.warning("No Slack messages found.")
        return

    chunks = chunk_documents(documents, chunk_size=CHUNK_SIZE, overlap=CHUNK_OVERLAP)
    logger.info("Total Slack chunks generated: %d", len(chunks))

    embedding_model = EmbeddingModel()
    texts = [document["text"] for document in chunks]
    embeddings = embedding_model.generate_embeddings(texts, show_progress_bar=True)

    vector_store = VectorStore()
    vector_store.add_documents(chunks, embeddings)
    logger.info("Slack ingestion completed! Total vectors: %d", vector_store.count())
