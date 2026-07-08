export type ChatRequest = {
  document_id: string;
  question: string;
  top_k?: number;
};

export type ChatSource = {
  page_number: number;
  text_preview: string;
  similarity_score: number;
};

export type ChatResponse = {
  answer: string;
  sources: ChatSource[];
};

export async function sendChatMessage(request: ChatRequest): Promise<ChatResponse> {
  const response = await fetch("/api/chat", {
    method: "POST",
    headers: {
      "Content-Type": "application/json"
    },
    body: JSON.stringify(request)
  });

  const responseBody = await response.json().catch(() => null);

  if (!response.ok) {
    const message =
      responseBody && typeof responseBody.detail === "string"
        ? responseBody.detail
        : `Chat request failed with status ${response.status}`;
    throw new Error(message);
  }

  return responseBody as ChatResponse;
}
