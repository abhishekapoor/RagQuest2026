from app.config import CHUNK_OVERLAP, CHUNK_SIZE, DOCUMENTS_DIR, logger
from app.ingestion.chunker import chunk_documents
from app.ingestion.embedding import EmbeddingModel
from app.ingestion.pdf_extractor import extract_pdf_pages
from app.retrieval.vector_store import VectorStore


def ingest_pdfs():
    logger.info("Starting PDF ingestion from %s", DOCUMENTS_DIR)
    pdf_files = list(DOCUMENTS_DIR.glob("*.pdf"))
    logger.info("PDF files found: %d", len(pdf_files))

    all_documents = []
    for pdf_path in pdf_files:
        pages = extract_pdf_pages(pdf_path)
        chunks = chunk_documents(pages, chunk_size=CHUNK_SIZE, overlap=CHUNK_OVERLAP)
        all_documents.extend(chunks)
        logger.info("%s -> %d pages, %d chunks", pdf_path.name, len(pages), len(chunks))

    if not all_documents:
        logger.warning("No PDF text chunks found.")
        return

    embedding_model = EmbeddingModel()
    texts = [doc["text"] for doc in all_documents]
    embeddings = embedding_model.generate_embeddings(texts, show_progress_bar=True)

    vector_store = VectorStore()
    vector_store.add_documents(all_documents, embeddings)
    logger.info("PDF ingestion completed! Total vectors: %d", vector_store.count())
