
def split_text(text, chunk_size=900, overlap=150):
    """
    Split text into overlapping chunks.
    Prefer paragraph, newline and sentence boundaries.
    """

    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be between 0 and chunk_size")

    chunks = []
    start = 0

    while start < len(text):

        end = min(start + chunk_size, len(text))

        if end < len(text):
            # Try to find a natural boundary near the end.
            search_start = start + int(chunk_size * 0.7)

            boundaries = [
                text.rfind("\n\n", search_start, end),
                text.rfind("\n", search_start, end),
                text.rfind(". ", search_start, end),
                text.rfind(" ", search_start, end)
            ]

            best_boundary = max(boundaries)

            if best_boundary > start:
                end = best_boundary + 1

        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        if end >= len(text):
            break

        # Move forward while retaining overlap.
        next_start = max(start + 1, end - overlap)

        # Avoid starting in the middle of a word.
        while (
            next_start < end
            and not text[next_start - 1].isspace()
            and not text[next_start].isspace()
        ):
            next_start += 1

        start = next_start

    return chunks


def chunk_documents(documents, chunk_size=900, overlap=150):
    """
    Chunk extracted page documents while preserving metadata.
    """

    chunked_documents = []

    for document in documents:

        text = document["text"]
        metadata = document["metadata"]

        chunks = split_text(
            text,
            chunk_size=chunk_size,
            overlap=overlap
        )

        for index, chunk in enumerate(chunks):

            chunked_documents.append({
                "text": chunk,
                "metadata": {
                    **metadata,
                    "chunk_index": index
                }
            })

    return chunked_documents


if __name__ == "__main__":
    from app.ingestion.pdf_extractor import (
        extract_pdf_pages,
        DOCUMENTS_DIR
    )

    from pathlib import Path

    pdf_path = next(DOCUMENTS_DIR.glob("*.pdf"))

    pages = extract_pdf_pages(pdf_path)

    chunks = chunk_documents(
        pages,
        chunk_size=900,
        overlap=150
    )

    print("PDF:", pdf_path.name)
    print("Extracted pages:", len(pages))
    print("Generated chunks:", len(chunks))

    for chunk in chunks[:3]:
        print("\n" + "=" * 60)
        print("METADATA:", chunk["metadata"])
        print("TEXT LENGTH:", len(chunk["text"]))
        print("TEXT:", chunk["text"][:300])

