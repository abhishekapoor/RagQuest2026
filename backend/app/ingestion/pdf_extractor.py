from pathlib import Path
from pypdf import PdfReader

from app.config import DOCUMENTS_DIR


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
        text = (page.extract_text() or "").strip()
        if not text:
            continue

        documents.append({
            "text": text,
            "metadata": {
                "source_type": "document",
                "file_ext": ".pdf",
                "source_file": pdf_path.name,
                "page_number": page_number,
                "citation": f"[DOC: {pdf_path.name}#p{page_number}]",
            },
        })

    return documents
