import { FormEvent, useState } from "react";

import { ChatSource, sendChatMessage } from "../api/chat";

type ChatMessage =
  | {
      id: string;
      role: "user";
      content: string;
    }
  | {
      id: string;
      role: "assistant";
      content: string;
      sources: ChatSource[];
    };

type ChatPageProps = {
  documentId: string;
  onBackToUpload: () => void;
};

function ChatPage({ documentId, onBackToUpload }: ChatPageProps) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [question, setQuestion] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const trimmedQuestion = question.trim();

    if (!trimmedQuestion) {
      setErrorMessage("Ask a question before sending.");
      return;
    }

    const userMessage: ChatMessage = {
      id: crypto.randomUUID(),
      role: "user",
      content: trimmedQuestion
    };

    setMessages((currentMessages) => [...currentMessages, userMessage]);
    setQuestion("");
    setIsLoading(true);
    setErrorMessage(null);

    try {
      const response = await sendChatMessage({
        document_id: documentId,
        question: trimmedQuestion
      });

      setMessages((currentMessages) => [
        ...currentMessages,
        {
          id: crypto.randomUUID(),
          role: "assistant",
          content: response.answer,
          sources: response.sources
        }
      ]);
    } catch (error) {
      setErrorMessage(
        error instanceof Error
          ? error.message
          : "Something went wrong while asking the question."
      );
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <section className="chat-panel">
      <div className="chat-header">
        <div>
          <p className="eyebrow">Document chat</p>
          <h1>Ask your PDF</h1>
          <p className="summary">
            Answers are generated from retrieved chunks for document{" "}
            <strong>{documentId}</strong>.
          </p>
        </div>
        <button className="secondary-button" type="button" onClick={onBackToUpload}>
          Upload another PDF
        </button>
      </div>

      <div className="messages-panel" aria-live="polite">
        {messages.length === 0 && (
          <div className="empty-chat">
            <p className="state-title">No messages yet</p>
            <p>Ask a question about the uploaded PDF to start the conversation.</p>
          </div>
        )}

        {messages.map((message) => (
          <article
            className={`message-bubble message-bubble--${message.role}`}
            key={message.id}
          >
            <p className="message-role">
              {message.role === "user" ? "You" : "Assistant"}
            </p>
            <p>{message.content}</p>

            {message.role === "assistant" && message.sources.length > 0 && (
              <div className="sources-list">
                <p className="sources-title">Sources</p>
                {message.sources.map((source, index) => (
                  <div className="source-card" key={`${message.id}-${index}`}>
                    <div className="source-meta">
                      <span>Page {source.page_number}</span>
                      <span>Score {source.similarity_score.toFixed(2)}</span>
                    </div>
                    <p>{source.text_preview}</p>
                  </div>
                ))}
              </div>
            )}
          </article>
        ))}

        {isLoading && (
          <div className="message-bubble message-bubble--assistant">
            <p className="message-role">Assistant</p>
            <p>Searching the PDF and drafting an answer...</p>
          </div>
        )}
      </div>

      {errorMessage && (
        <div className="state-card state-card--error chat-error" role="alert">
          <span className="state-dot" />
          <div>
            <p className="state-title">Could not send question</p>
            <p>{errorMessage}</p>
          </div>
        </div>
      )}

      <form className="chat-form" onSubmit={handleSubmit}>
        <textarea
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          placeholder="Ask a question about this PDF..."
          rows={3}
          disabled={isLoading}
        />
        <button
          className="primary-button"
          type="submit"
          disabled={isLoading || !question.trim()}
        >
          {isLoading ? "Sending..." : "Send"}
        </button>
      </form>
    </section>
  );
}

export default ChatPage;

