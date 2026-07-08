from uuid import UUID

from fastapi.testclient import TestClient

from app.main import app
from app.services.pdf_service import MAX_PDF_SIZE_BYTES, extract_pdf_text

client = TestClient(app)


def _pdf_object_bytes(objects: list[bytes]) -> bytes:
    chunks = [b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"]
    offsets = []

    for object_id, body in enumerate(objects, start=1):
        offsets.append(sum(len(chunk) for chunk in chunks))
        chunks.append(f"{object_id} 0 obj\n".encode())
        chunks.append(body)
        chunks.append(b"\nendobj\n")

    xref_offset = sum(len(chunk) for chunk in chunks)
    xref_chunks = [
        b"xref\n",
        f"0 {len(objects) + 1}\n".encode(),
        b"0000000000 65535 f \n",
    ]

    for offset in offsets:
        xref_chunks.append(f"{offset:010d} 00000 n \n".encode())

    trailer = (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n"
    ).encode()

    return b"".join([*chunks, *xref_chunks, trailer])


def _content_stream(text: str) -> bytes:
    stream = b""

    if text:
        escaped_text = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream = f"BT\n/F1 18 Tf\n72 720 Td\n({escaped_text}) Tj\nET\n".encode()

    return b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"endstream"


def _build_pdf(page_texts: list[str]) -> bytes:
    objects: dict[int, bytes] = {
        1: b"<< /Type /Catalog /Pages 2 0 R >>",
        3: b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    }
    kids = []
    next_object_id = 4

    for text in page_texts:
        page_id = next_object_id
        content_id = next_object_id + 1
        next_object_id += 2

        kids.append(f"{page_id} 0 R")
        objects[page_id] = (
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 3 0 R >> >> "
            + f"/Contents {content_id} 0 R >>".encode()
        )
        objects[content_id] = _content_stream(text)

    objects[2] = (
        f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(page_texts)} >>"
    ).encode()

    return _pdf_object_bytes([objects[object_id] for object_id in range(1, next_object_id)])


def test_upload_pdf_extracts_text_preview() -> None:
    pdf_bytes = _build_pdf(["Hello PDF Study Assistant"])

    response = client.post(
        "/api/documents/upload",
        files={"file": ("study.pdf", pdf_bytes, "application/pdf")},
    )

    assert response.status_code == 200
    body = response.json()
    UUID(body["document_id"])
    assert body["filename"] == "study.pdf"
    assert body["page_count"] == 1
    assert body["chunks_created"] == 1
    assert "Hello PDF Study Assistant" in body["text_preview"]


def test_extract_pdf_text_preserves_page_numbers() -> None:
    pdf_bytes = _build_pdf(["Page one notes", "Page two notes"])

    document = extract_pdf_text(
        filename="notes.pdf",
        content_type="application/pdf",
        file_bytes=pdf_bytes,
    )

    assert [page.page_number for page in document.pages] == [1, 2]
    assert [page.text.strip() for page in document.pages] == [
        "Page one notes",
        "Page two notes",
    ]


def test_upload_rejects_invalid_file_type() -> None:
    response = client.post(
        "/api/documents/upload",
        files={"file": ("notes.txt", b"not a pdf", "text/plain")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Only PDF files are supported."


def test_upload_rejects_empty_file() -> None:
    response = client.post(
        "/api/documents/upload",
        files={"file": ("empty.pdf", b"", "application/pdf")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Uploaded file is empty."


def test_upload_rejects_corrupted_pdf() -> None:
    response = client.post(
        "/api/documents/upload",
        files={"file": ("broken.pdf", b"%PDF-1.4\nnot a real pdf", "application/pdf")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Uploaded PDF is corrupted or unreadable."


def test_upload_rejects_scanned_pdf_with_no_extractable_text() -> None:
    pdf_bytes = _build_pdf([""])

    response = client.post(
        "/api/documents/upload",
        files={"file": ("scanned.pdf", pdf_bytes, "application/pdf")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "No extractable text found. The PDF may be scanned or image-only."
    )


def test_upload_rejects_file_larger_than_10_mb() -> None:
    oversized_pdf = b"%PDF-1.4\n" + b"0" * (MAX_PDF_SIZE_BYTES + 1)

    response = client.post(
        "/api/documents/upload",
        files={"file": ("large.pdf", oversized_pdf, "application/pdf")},
    )

    assert response.status_code == 413
    assert response.json()["detail"] == "Uploaded PDF must be 10 MB or smaller."
