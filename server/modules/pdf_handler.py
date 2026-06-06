import re
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile
from pydantic import BaseModel

from server.logger import get_logger


logger = get_logger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
UPLOAD_DIR = PROJECT_ROOT / "uploads"
MAX_PDF_SIZE_BYTES = 20 * 1024 * 1024
PDF_HEADER = b"%PDF"


class SavedPDF(BaseModel):
    original_filename: str
    saved_filename: str
    saved_path: str
    size_bytes: int


def ensure_upload_dir(upload_dir: Path = UPLOAD_DIR) -> Path:
    upload_dir.mkdir(parents=True, exist_ok=True)
    return upload_dir


def sanitize_filename(filename: str) -> str:
    original_name = Path(filename).name
    safe_name = re.sub(r"[^A-Za-z0-9_.-]", "_", original_name)
    safe_name = safe_name.strip("._")

    if not safe_name:
        safe_name = "uploaded_document.pdf"

    if not safe_name.lower().endswith(".pdf"):
        safe_name = f"{safe_name}.pdf"

    return safe_name


def validate_pdf_filename(filename: str | None) -> None:
    if not filename:
        raise ValueError("Uploaded file must have a filename.")

    if not filename.lower().endswith(".pdf"):
        raise ValueError("Only PDF files are allowed.")


def validate_pdf_content(file_bytes: bytes) -> None:
    if not file_bytes:
        raise ValueError("Uploaded PDF is empty.")

    if len(file_bytes) > MAX_PDF_SIZE_BYTES:
        max_mb = MAX_PDF_SIZE_BYTES // (1024 * 1024)
        raise ValueError(f"PDF is too large. Maximum allowed size is {max_mb} MB.")

    if not file_bytes.startswith(PDF_HEADER):
        raise ValueError("Uploaded file does not look like a valid PDF.")


def create_saved_filename(original_filename: str) -> str:
    safe_name = sanitize_filename(original_filename)
    return f"{uuid4().hex}_{safe_name}"


async def save_uploaded_pdf(
    file: UploadFile,
    upload_dir: Path = UPLOAD_DIR,
) -> SavedPDF:
    validate_pdf_filename(file.filename)

    file_bytes = await file.read()
    validate_pdf_content(file_bytes)

    target_dir = ensure_upload_dir(upload_dir)
    saved_filename = create_saved_filename(file.filename or "uploaded_document.pdf")
    saved_path = target_dir / saved_filename

    saved_path.write_bytes(file_bytes)
    logger.info("Saved uploaded PDF: %s", saved_path)

    return SavedPDF(
        original_filename=file.filename or "unknown.pdf",
        saved_filename=saved_filename,
        saved_path=str(saved_path),
        size_bytes=len(file_bytes),
    )


def list_uploaded_pdfs(upload_dir: Path = UPLOAD_DIR) -> list[Path]:
    if not upload_dir.exists():
        return []

    return sorted(upload_dir.glob("*.pdf"))


def get_uploaded_pdf_path(filename: str, upload_dir: Path = UPLOAD_DIR) -> Path:
    safe_name = sanitize_filename(filename)
    pdf_path = upload_dir / safe_name

    if not pdf_path.exists():
        raise FileNotFoundError(f"Uploaded PDF not found: {safe_name}")

    return pdf_path
