from pathlib import Path
from docx import Document


def extract_docx(file_path):
    """Extract paragraphs and tables from a DOCX file."""
    file_path = Path(file_path)
    doc = Document(file_path)

    sections = []

    for paragraph in doc.paragraphs:
        text = paragraph.text.strip()
        if text:
            sections.append(text)

    for table_index, table in enumerate(doc.tables, start=1):
        rows = []
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells]
            rows.append(" | ".join(cells))

        sections.append(f"Table {table_index}:\n" + "\n".join(rows))

    return sections


def extract_text(file_path):
    """Extract text from Markdown or TXT files."""
    file_path = Path(file_path)
    text = file_path.read_text(encoding="utf-8", errors="replace")
    return [text] if text.strip() else []


def extract_document(file_path):
    """Route extraction based on file extension."""
    file_path = Path(file_path)
    extension = file_path.suffix.lower()

    if extension == ".docx":
        sections = extract_docx(file_path)
    elif extension in [".md", ".txt"]:
        sections = extract_text(file_path)
    else:
        raise ValueError(f"Unsupported file type: {extension}")

    documents = []
    for index, section in enumerate(sections):
        documents.append({
            "text": section,
            "metadata": {
                "source_file": file_path.name,
                "source_type": "document",
                "file_ext": extension,
                "section": f"section_{index + 1}",
                "chunk_index": index,
                "citation": f"[DOC: {file_path.name}#section_{index + 1}]",
            },
        })

    return documents
