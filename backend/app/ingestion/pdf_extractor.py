
from pathlib import Path
from pypdf import PdfReader


PROJECT_ROOT = Path(__file__).resolve().parents[3]

DOCUMENTS_DIR = (
    PROJECT_ROOT / "data" / "mwi_dataset" / "documents"
)


def extract_pdf_pages(pdf_path: Path):
    """
    Extract text from a PDF page by page.

    Each page becomes one document with:
    - Extracted text
    - Source filename
    - Page number
    - Citation
    """

    reader = PdfReader(str(pdf_path))

    documents = []

    for page_number, page in enumerate(reader.pages, start=1):

        text = page.extract_text() or ""
        text = text.strip()

        # Skip pages with no extractable text
        if not text:
            continue

        document = {
            "text": text,
            "metadata": {
                "source_type": "document",
                "source_file": pdf_path.name,
                "page_number": page_number,
                "citation": (
                    f"[DOC: {pdf_path.name}#p{page_number}]"
                )
            }
        }

        documents.append(document)

    return documents


def main():
    pdf_files = list(DOCUMENTS_DIR.glob("*.pdf"))

    print(f"Found {len(pdf_files)} PDF files")

    if not pdf_files:
        print("No PDFs found. Check DOCUMENTS_DIR.")
        return

    # Test extraction on the first PDF
    pdf_path = pdf_files[0]

    print(f"\nExtracting: {pdf_path.name}")

    documents = extract_pdf_pages(pdf_path)

    print(f"Extracted pages: {len(documents)}")

    for doc in documents[:2]:
        print("\n" + "=" * 60)
        print("METADATA:")
        print(doc["metadata"])

        print("\nTEXT PREVIEW:")
        print(doc["text"][:500])


if __name__ == "__main__":
    main()
