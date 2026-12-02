
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

router = APIRouter(prefix="/api/documents", tags=["Documents"])

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DOCUMENTS_DIR = (
    PROJECT_ROOT / "data" / "mwi_dataset" / "documents"
).resolve()


@router.get("/{filename}")
def get_document(filename: str):
    # Only allow PDF filenames, not arbitrary paths.
    if Path(filename).name != filename or not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Invalid PDF filename")

    file_path = (DOCUMENTS_DIR / filename).resolve()

    if not file_path.is_relative_to(DOCUMENTS_DIR):
        raise HTTPException(status_code=400, detail="Invalid file path")

    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="Document not found")

    return FileResponse(
        path=file_path,
        media_type="application/pdf",
        headers={"Content-Disposition": "inline"}
    )
