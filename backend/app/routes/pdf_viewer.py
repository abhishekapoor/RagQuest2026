from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.config import DOCUMENTS_DIR

router = APIRouter(prefix="/api/documents", tags=["Documents"])
_RESOLVED_DOCS_DIR = DOCUMENTS_DIR.resolve()


@router.get("/{filename}")
def get_document(filename: str):
    """Serve PDF files inline for page-level citation viewing."""
    if Path(filename).name != filename or not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Invalid PDF filename")

    file_path = (_RESOLVED_DOCS_DIR / filename).resolve()
    if not file_path.is_relative_to(_RESOLVED_DOCS_DIR):
        raise HTTPException(status_code=400, detail="Invalid file path")

    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="Document not found")

    return FileResponse(
        path=file_path,
        media_type="application/pdf",
        headers={"Content-Disposition": "inline"},
    )
