import pytest

from app.services.chunking_service import chunk_pages


def test_chunk_pages_handles_short_page() -> None:
    chunks = chunk_pages(
        document_id="doc-1",
        pages=[{"page_number": 1, "text": "Short study note."}],
    )

    assert len(chunks) == 1
    assert chunks[0].chunk_id == "doc-1:p1:c0"
    assert chunks[0].document_id == "doc-1"
    assert chunks[0].page_number == 1
    assert chunks[0].text == "Short study note."
    assert chunks[0].start_char == 0
    assert chunks[0].end_char == len("Short study note.")


def test_chunk_pages_skips_empty_pages() -> None:
    chunks = chunk_pages(
        document_id="doc-1",
        pages=[
            {"page_number": 1, "text": "   \n"},
            {"page_number": 2, "text": "Useful content."},
        ],
    )

    assert len(chunks) == 1
    assert chunks[0].page_number == 2
    assert chunks[0].text == "Useful content."


def test_chunk_pages_uses_default_size_and_overlap() -> None:
    words = [f"word{i:03d}" for i in range(260)]
    text = " ".join(words)

    chunks = chunk_pages(document_id="doc-1", pages=[{"page_number": 3, "text": text}])

    assert len(chunks) > 1
    assert all(len(chunk.text) <= 1000 for chunk in chunks)
    assert chunks[0].page_number == 3
    assert chunks[1].start_char < chunks[0].end_char
    assert chunks[0].text.endswith(" ") is False
    assert chunks[1].text.startswith(" ") is False


def test_chunk_pages_avoids_splitting_words_where_possible() -> None:
    text = "alpha beta gamma delta epsilon zeta eta theta iota kappa"

    chunks = chunk_pages(
        document_id="doc-1",
        pages=[{"page_number": 1, "text": text}],
        chunk_size=20,
        chunk_overlap=5,
    )

    assert len(chunks) > 1

    for chunk in chunks:
        assert len(chunk.text) <= 20
        if chunk.start_char > 0:
            assert text[chunk.start_char - 1].isspace()
        if chunk.end_char < len(text):
            assert text[chunk.end_char].isspace()

    for previous_chunk, next_chunk in zip(chunks, chunks[1:]):
        assert next_chunk.start_char < previous_chunk.end_char


def test_chunk_pages_preserves_page_metadata_across_pages() -> None:
    chunks = chunk_pages(
        document_id="doc-2",
        pages=[
            {"page_number": 4, "text": "first page text"},
            {"page_number": 9, "text": "second page text"},
        ],
        filename="lecture.pdf",
    )

    assert [chunk.chunk_id for chunk in chunks] == ["doc-2:p4:c0", "doc-2:p9:c0"]
    assert [chunk.page_number for chunk in chunks] == [4, 9]
    assert [chunk.filename for chunk in chunks] == ["lecture.pdf", "lecture.pdf"]
    assert all(chunk.document_id == "doc-2" for chunk in chunks)


def test_chunk_pages_falls_back_for_single_long_word() -> None:
    text = "x" * 1200

    chunks = chunk_pages(
        document_id="doc-1",
        pages=[{"page_number": 1, "text": text}],
    )

    assert [len(chunk.text) for chunk in chunks] == [1000, 350]
    assert chunks[1].start_char == 850
    assert chunks[1].end_char == 1200


def test_chunk_pages_rejects_invalid_overlap() -> None:
    with pytest.raises(ValueError, match="chunk_overlap must be smaller"):
        chunk_pages(
            document_id="doc-1",
            pages=[{"page_number": 1, "text": "text"}],
            chunk_size=100,
            chunk_overlap=100,
        )
