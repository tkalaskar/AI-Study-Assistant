from typing import Literal

from pydantic import BaseModel, Field, field_validator


class DocumentUploadResponse(BaseModel):
    document_id: str = Field(..., description="Generated ID for the uploaded document.")
    filename: str
    page_count: int
    chunks_created: int
    text_preview: str


class ExtractedPageInput(BaseModel):
    page_number: int = Field(..., ge=1)
    text: str


class DocumentChunk(BaseModel):
    chunk_id: str
    document_id: str
    filename: str | None = None
    page_number: int
    text: str
    start_char: int
    end_char: int


class VectorSearchResult(BaseModel):
    chunk_id: str
    document_id: str
    filename: str
    page_number: int
    text: str
    distance: float | None = None


class ChatRequest(BaseModel):
    document_id: str = Field(..., min_length=1)
    question: str = Field(..., min_length=1, max_length=4000)
    top_k: int = Field(default=5, ge=1, le=20)

    @field_validator("document_id", "question")
    @classmethod
    def validate_not_blank(cls, value: str) -> str:
        stripped_value = value.strip()

        if not stripped_value:
            raise ValueError("Value must not be blank.")

        return stripped_value


class ChatSource(BaseModel):
    page_number: int
    text_preview: str
    similarity_score: float = Field(..., ge=0.0, le=1.0)


class ChatResponse(BaseModel):
    answer: str
    sources: list[ChatSource]


class UserFeedbackRequest(BaseModel):
    document_id: str = Field(..., min_length=1)
    rating: Literal["up", "down"]
    comment: str | None = Field(default=None, max_length=2000)
    conversation_id: str | None = None
    message_id: str | None = None

    @field_validator("document_id")
    @classmethod
    def validate_document_id(cls, value: str) -> str:
        stripped_value = value.strip()

        if not stripped_value:
            raise ValueError("Value must not be blank.")

        return stripped_value

    @field_validator("comment")
    @classmethod
    def normalize_comment(cls, value: str | None) -> str | None:
        if value is None:
            return None

        stripped_value = value.strip()
        return stripped_value or None


class UserFeedbackResponse(BaseModel):
    feedback_id: str
    status: str = "logged"
