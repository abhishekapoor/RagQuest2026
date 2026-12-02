
from app.ingestion.pdf_extractor import (
    DOCUMENTS_DIR,
    extract_pdf_pages
)

from app.ingestion.chunker import chunk_documents
from app.ingestion.embedding import EmbeddingModel
from app.retrieval.vector_store import VectorStore


def ingest_pdfs():

    print("Starting PDF ingestion...")

    pdf_files = list(DOCUMENTS_DIR.glob("*.pdf"))

    print("PDF files found:", len(pdf_files))

    all_documents = []

    # Step 1: Extract every PDF
    for pdf_path in pdf_files:

        print("\nProcessing:", pdf_path.name)

        pages = extract_pdf_pages(pdf_path)

        # Step 2: Chunk extracted pages
        chunks = chunk_documents(
            pages,
            chunk_size=900,
            overlap=150
        )

        all_documents.extend(chunks)

        print("Pages:", len(pages))
        print("Chunks:", len(chunks))

    print("\nTotal chunks:", len(all_documents))

    if not all_documents:
        print("No text chunks found.")
        return

    # Step 3: Generate embeddings
    embedding_model = EmbeddingModel()

    texts = [doc["text"] for doc in all_documents]

    embeddings = embedding_model.generate_embeddings(texts)

    # Step 4: Store in ChromaDB
    vector_store = VectorStore()

    vector_store.add_documents(
        all_documents,
        embeddings
    )

    print("\nPDF ingestion completed!")
    print("Total vectors in collection:", vector_store.count())


if __name__ == "__main__":
    ingest_pdfs()
