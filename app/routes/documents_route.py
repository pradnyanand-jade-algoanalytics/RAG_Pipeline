import shutil
import uuid
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile

from app.schemas.document import DocumentUploadResponse
from app.services.ingestion_service import ingest_document

router = APIRouter(
    prefix="/documents",
    tags=["Documents"]
)

UPLOAD_DIR = Path(__file__).resolve().parents[2] / "uploads"
ALLOWED_EXTENSIONS = {".pdf", ".docx"}


@router.post("/upload", response_model=DocumentUploadResponse)
def upload_document(file: UploadFile = File(...)) -> DocumentUploadResponse:
    original_name = file.filename or ""
    suffix = Path(original_name).suffix.lower()

    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Only PDF and DOCX files are allowed.",
        )

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    saved_path = UPLOAD_DIR / f"{uuid.uuid4().hex}{suffix}"

    try:
        with saved_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except OSError as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Could not save the uploaded file: {exc}",
        ) from exc
    finally:
        file.file.close()

    try:
        chunks_stored = ingest_document(str(saved_path))
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to process the document: {exc}",
        ) from exc

    return DocumentUploadResponse(
        filename=original_name,
        chunks_stored=chunks_stored,
        message="Document uploaded and stored successfully.",
    )
