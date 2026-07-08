from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from app.api.dependencies import get_analytics_service
from app.schemas import DocumentUploadResponse
from app.services.analytics_service import AnalyticsLoggingError
from app.services.chunking_service import chunk_pages
from app.services.pdf_service import (
    MAX_PDF_SIZE_BYTES,
    PDFProcessingError,
    extract_pdf_text,
)

router = APIRouter(prefix="/api/documents", tags=["documents"])


@router.post("/upload", response_model=DocumentUploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    analytics_service=Depends(get_analytics_service),
) -> DocumentUploadResponse:
    file_bytes = await file.read(MAX_PDF_SIZE_BYTES + 1)

    try:
        document = extract_pdf_text(
            filename=file.filename or "",
            content_type=file.content_type,
            file_bytes=file_bytes,
        )
    except PDFProcessingError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    chunks = chunk_pages(
        document_id=document.document_id,
        filename=document.filename,
        pages=document.pages,
    )
    chunks_created = len(chunks)

    try:
        analytics_service.log_uploaded_document(
            document_id=document.document_id,
            filename=document.filename,
            page_count=document.page_count,
            chunks_created=chunks_created,
            file_size_bytes=len(file_bytes),
            content_type=file.content_type,
        )
    except AnalyticsLoggingError:
        pass

    return DocumentUploadResponse(
        document_id=document.document_id,
        filename=document.filename,
        page_count=document.page_count,
        chunks_created=chunks_created,
        text_preview=document.text_preview,
    )
