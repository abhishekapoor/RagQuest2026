
from pathlib import Path

from app.ingestion.document_extractor import extract_document
from app.ingestion.chunker import chunk_documents
from app.ingestion.embedding import EmbeddingModel
from app.retrieval.vector_store import VectorStore


PROJECT_ROOT = Path(__file__).resolve().parents[3]

DOCUMENTS_DIR = (
    PROJECT_ROOT / "data" / "mwi_dataset" / "documents"
)


def ingest_documents():

    supported_extensions = {".docx", ".md", ".txt"}

    all_documents = []

    files = [
        file_path
        for file_path in DOCUMENTS_DIR.rglob("*")
        if file_path.is_file()
        and file_path.suffix.lower() in supported_extensions
    ]

    print(f"Found {len(files)} documents.")

    for file_path in files:

        print(f"Processing: {file_path.name}")

        extracted_documents = extract_document(file_path)

        chunks = chunk_documents(
            extracted_documents,
            chunk_size=900,
            overlap=150
        )

        all_documents.extend(chunks)

    if not all_documents:
        print("No documents found to ingest.")
        return

    print(f"Total chunks generated: {len(all_documents)}")

    embedding_model = EmbeddingModel()

    texts = [
        document["text"]
        for document in all_documents
    ]

    embeddings = embedding_model.generate_embeddings(texts)

    vector_store = VectorStore()

    vector_store.add_documents(
        all_documents,
        embeddings
    )

    print("Document ingestion completed!")
    print("Total vectors in database:", vector_store.count())


if __name__ == "__main__":
    ingest_documents()
