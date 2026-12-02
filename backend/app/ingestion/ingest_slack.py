
from app.ingestion.slack_extractor import extract_slack_messages
from app.ingestion.chunker import chunk_documents
from app.ingestion.embedding import EmbeddingModel
from app.retrieval.vector_store import VectorStore


def ingest_slack():

    # 1. Extract Slack messages
    documents = extract_slack_messages()

    if not documents:
        print("No Slack messages found.")
        return

    # 2. Chunk messages
    chunks = chunk_documents(
        documents,
        chunk_size=900,
        overlap=150
    )

    print(f"Total Slack chunks generated: {len(chunks)}")

    # 3. Generate embeddings
    embedding_model = EmbeddingModel()

    texts = [
        document["text"]
        for document in chunks
    ]

    embeddings = embedding_model.generate_embeddings(texts)

    # 4. Store in ChromaDB
    vector_store = VectorStore()

    vector_store.add_documents(
        chunks,
        embeddings
    )

    print("\nSlack ingestion completed!")
    print("Total vectors in database:", vector_store.count())


if __name__ == "__main__":
    ingest_slack()
