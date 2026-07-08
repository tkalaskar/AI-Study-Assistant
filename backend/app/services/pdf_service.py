from dataclasses import dataclass
from io import BytesIO
from uuid import uuid4

from pypdf import PdfReader
from pypdf.errors import PdfReadError


MAX_PDF_SIZE_BYTES = 10 * 1024 * 1024
PDF_MIME_TYPES = {"application/pdf", "application/x-pdf"}
TEXT_PREVIEW_LENGTH = 500


class PDFProcessingError(Exception):
    status_code = 400
    detail = "Unable to process PDF."


class InvalidFileTypeError(PDFProcessingError):
    detail = "Only PDF files are supported."


class EmptyFileError(PDFProcessingError):
    detail = "Uploaded file is empty."


class FileTooLargeError(PDFProcessingError):
    status_code = 413
    detail = "Uploaded PDF must be 10 MB or smaller."


class CorruptedPDFError(PDFProcessingError):
    detail = "Uploaded PDF is corrupted or unreadable."


class ScannedPDFError(PDFProcessingError):
    detail = "No extractable text found. The PDF may be scanned or image-only."


@dataclass(frozen=True)
class ExtractedPage:
    page_number: int
    text: str


@dataclass(frozen=True)
class ExtractedDocument:
    document_id: str
    filename: str
    pages: list[ExtractedPage]

    @property
    def page_count(self) -> int:
        return len(self.pages)

    @property
    def text_preview(self) -> str:
        text = "\n\n".join(page.text.strip() for page in self.pages if page.text.strip())
        return text[:TEXT_PREVIEW_LENGTH]


def validate_pdf_upload(filename: str, content_type: str | None, file_bytes: bytes) -> None:
    normalized_filename = filename.lower()
    normalized_content_type = (content_type or "").lower()

    if not normalized_filename.endswith(".pdf") or normalized_content_type not in PDF_MIME_TYPES:
        raise InvalidFileTypeError()

    if not file_bytes:
        raise EmptyFileError()

    if len(file_bytes) > MAX_PDF_SIZE_BYTES:
        raise FileTooLargeError()


def extract_pdf_text(filename: str, content_type: str | None, file_bytes: bytes) -> ExtractedDocument:
    validate_pdf_upload(filename=filename, content_type=content_type, file_bytes=file_bytes)

    try:
        reader = PdfReader(BytesIO(file_bytes))
        pages = [
            ExtractedPage(page_number=index + 1, text=page.extract_text() or "")
            for index, page in enumerate(reader.pages)
        ]
    except (PdfReadError, ValueError, KeyError, TypeError, AttributeError, OSError) as exc:
        raise CorruptedPDFError() from exc

    if not pages:
        raise CorruptedPDFError()

    if not any(page.text.strip() for page in pages):
        raise ScannedPDFError()

    return ExtractedDocument(
        document_id=str(uuid4()),
        filename=filename,
        pages=pages,
    )

