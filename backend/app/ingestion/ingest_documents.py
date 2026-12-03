from app.config import CHUNK_OVERLAP, CHUNK_SIZE, DOCUMENTS_DIR, logger
from app.ingestion.chunker import chunk_documents
from app.ingestion.document_extractor import extract_document
from app.ingestion.embedding import EmbeddingModel
from app.retrieval.vector_store import VectorStore


def ingest_documents():
    supported_extensions = {".docx", ".md", ".txt"}
    all_documents = []

    files = [
        file_path
        for file_path in DOCUMENTS_DIR.rglob("*")
        if file_path.is_file() and file_path.suffix.lower() in supported_extensions
    ]
    logger.info("Found %d non-PDF documents.", len(files))

    for file_path in files:
        extracted_documents = extract_document(file_path)
        chunks = chunk_documents(
            extracted_documents,
            chunk_size=CHUNK_SIZE,
            overlap=CHUNK_OVERLAP,
        )
        all_documents.extend(chunks)

    if not all_documents:
        logger.warning("No documents found to ingest.")
        return

    logger.info("Total non-PDF chunks generated: %d", len(all_documents))
    embedding_model = EmbeddingModel()
    texts = [document["text"] for document in all_documents]
    embeddings = embedding_model.generate_embeddings(texts, show_progress_bar=True)

    vector_store = VectorStore()
    vector_store.add_documents(all_documents, embeddings)
    logger.info("Document ingestion completed! Total vectors: %d", vector_store.count())
