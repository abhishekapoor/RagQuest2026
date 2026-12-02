
from app.ingestion.email_extractor import extract_emails
from app.ingestion.chunker import chunk_documents
from app.ingestion.embedding import EmbeddingModel
from app.retrieval.vector_store import VectorStore


def ingest_emails():

    # 1. Extract emails and attachments
    documents = extract_emails()

    if not documents:
        print("No email records found.")
        return

    # 2. Split records into searchable chunks
    chunks = chunk_documents(
        documents,
        chunk_size=900,
        overlap=150
    )

    print(f"Total email chunks generated: {len(chunks)}")

    # 3. Generate embeddings
    embedding_model = EmbeddingModel()

    texts = [
        document["text"]
        for document in chunks
    ]

    embeddings = embedding_model.generate_embeddings(texts)

    # 4. Store in existing ChromaDB collection
    vector_store = VectorStore()

    vector_store.add_documents(
        chunks,
        embeddings
    )

    print("\nEmail ingestion completed!")
    print("Total vectors in database:", vector_store.count())


if __name__ == "__main__":
    ingest_emails()
