from collections.abc import Iterable, Mapping
from typing import Any

from app.schemas import DocumentChunk


DEFAULT_CHUNK_SIZE = 1000
DEFAULT_CHUNK_OVERLAP = 150


def chunk_pages(
    document_id: str,
    pages: Iterable[Any],
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
    filename: str | None = None,
) -> list[DocumentChunk]:
    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than 0.")

    if chunk_overlap < 0:
        raise ValueError("chunk_overlap cannot be negative.")

    if chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be smaller than chunk_size.")

    chunks: list[DocumentChunk] = []

    for page in pages:
        page_number = int(_get_page_value(page, "page_number"))
        text = str(_get_page_value(page, "text") or "")

        if not text.strip():
            continue

        page_chunk_index = 0

        for start_char, end_char, chunk_text in _chunk_text(
            text=text,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        ):
            chunks.append(
                DocumentChunk(
                    chunk_id=f"{document_id}:p{page_number}:c{page_chunk_index}",
                    document_id=document_id,
                    filename=filename,
                    page_number=page_number,
                    text=chunk_text,
                    start_char=start_char,
                    end_char=end_char,
                )
            )
            page_chunk_index += 1

    return chunks


def _get_page_value(page: Any, field_name: str) -> Any:
    if isinstance(page, Mapping):
        return page[field_name]

    return getattr(page, field_name)


def _chunk_text(
    text: str,
    chunk_size: int,
    chunk_overlap: int,
) -> list[tuple[int, int, str]]:
    chunks: list[tuple[int, int, str]] = []
    text_length = len(text)
    start_char = _skip_whitespace_forward(text, 0)

    while start_char < text_length:
        hard_end = min(start_char + chunk_size, text_length)
        end_char = _choose_word_boundary_end(text, start_char, hard_end)
        start_char, end_char = _trim_chunk_bounds(text, start_char, end_char)

        if start_char >= end_char:
            break

        chunks.append((start_char, end_char, text[start_char:end_char]))

        if end_char >= text_length:
            break

        next_start_target = max(end_char - chunk_overlap, start_char + 1)
        next_start = _choose_word_boundary_start(text, next_start_target, end_char)

        if next_start <= start_char:
            next_start = start_char + 1

        start_char = _skip_whitespace_forward(text, next_start)

    return chunks


def _choose_word_boundary_end(text: str, start_char: int, hard_end: int) -> int:
    if hard_end >= len(text):
        return len(text)

    if text[hard_end].isspace() or text[hard_end - 1].isspace():
        return hard_end

    previous_space = text.rfind(" ", start_char + 1, hard_end)
    previous_newline = text.rfind("\n", start_char + 1, hard_end)
    boundary = max(previous_space, previous_newline)

    if boundary > start_char:
        return boundary

    return hard_end


def _choose_word_boundary_start(text: str, target_start: int, previous_end: int) -> int:
    if target_start <= 0:
        return 0

    if target_start >= len(text):
        return len(text)

    if text[target_start].isspace():
        return _skip_whitespace_forward(text, target_start)

    if text[target_start - 1].isspace():
        return target_start

    previous_space = _find_previous_whitespace(text, target_start)
    next_space = _find_next_whitespace(text, target_start, previous_end)

    candidates = []
    if previous_space is not None:
        candidates.append(_skip_whitespace_forward(text, previous_space))
    if next_space is not None:
        candidates.append(_skip_whitespace_forward(text, next_space))

    if not candidates:
        return target_start

    return min(candidates, key=lambda candidate: abs(candidate - target_start))


def _find_previous_whitespace(text: str, start: int) -> int | None:
    for index in range(start, -1, -1):
        if text[index].isspace():
            return index

    return None


def _find_next_whitespace(text: str, start: int, stop: int) -> int | None:
    for index in range(start, min(stop, len(text))):
        if text[index].isspace():
            return index

    return None


def _skip_whitespace_forward(text: str, index: int) -> int:
    while index < len(text) and text[index].isspace():
        index += 1

    return index


def _trim_chunk_bounds(text: str, start_char: int, end_char: int) -> tuple[int, int]:
    start_char = _skip_whitespace_forward(text, start_char)

    while end_char > start_char and text[end_char - 1].isspace():
        end_char -= 1

    return start_char, end_char
