from fastapi import APIRouter, File, HTTPException, UploadFile, status
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from server.logger import get_logger
from server.modules.load_vectorestore import index_pdf_to_pinecone
from server.modules.pdf_handler import SavedPDF, save_uploaded_pdf


logger = get_logger(__name__)

router = APIRouter(prefix="/pdf", tags=["PDF Upload"])


class UploadPDFResponse(BaseModel):
    status: str
    message: str
    file: SavedPDF
    vectors_indexed: int


@router.post(
    "/upload",
    response_model=UploadPDFResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_pdf(file: UploadFile = File(...)):
    try:
        logger.info("PDF upload request received: %s", file.filename)
        saved_pdf = await save_uploaded_pdf(file)

        vectors_indexed = await run_in_threadpool(
            index_pdf_to_pinecone,
            saved_pdf.saved_path,
        )

        logger.info(
            "PDF upload and indexing completed: %s vectors indexed",
            vectors_indexed,
        )

        return UploadPDFResponse(
            status="success",
            message="PDF uploaded and indexed into Pinecone successfully.",
            file=saved_pdf,
            vectors_indexed=vectors_indexed,
        )

    except ValueError as exc:
        logger.warning("PDF upload validation failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        logger.exception("PDF upload or indexing failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to upload and index PDF.",
        ) from exc
