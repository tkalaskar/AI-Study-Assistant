export type DocumentUploadResponse = {
  document_id: string;
  filename: string;
  page_count: number;
  chunks_created: number;
  text_preview: string;
};

export async function uploadDocument(file: File): Promise<DocumentUploadResponse> {
  const formData = new FormData();
  formData.append("file", file);

  const response = await fetch("/api/documents/upload", {
    method: "POST",
    body: formData
  });

  const responseBody = await response.json().catch(() => null);

  if (!response.ok) {
    const message =
      responseBody && typeof responseBody.detail === "string"
        ? responseBody.detail
        : `Upload failed with status ${response.status}`;
    throw new Error(message);
  }

  return responseBody as DocumentUploadResponse;
}

