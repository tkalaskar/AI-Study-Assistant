import { ChangeEvent, FormEvent, useRef, useState } from "react";

import { DocumentUploadResponse, uploadDocument } from "../api/documents";

type UploadState =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "success"; data: DocumentUploadResponse }
  | { status: "error"; message: string };

type UploadPageProps = {
  onStartChatting: (documentId: string) => void;
};

function UploadPage({ onStartChatting }: UploadPageProps) {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [uploadState, setUploadState] = useState<UploadState>({ status: "idle" });

  function handleFileChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0] ?? null;
    setSelectedFile(file);
    setUploadState({ status: "idle" });
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (!selectedFile) {
      setUploadState({ status: "error", message: "Choose a PDF file first." });
      return;
    }

    if (selectedFile.type !== "application/pdf") {
      setUploadState({ status: "error", message: "Only PDF files can be uploaded." });
      return;
    }

    setUploadState({ status: "loading" });

    try {
      const data = await uploadDocument(selectedFile);
      setUploadState({ status: "success", data });
    } catch (error) {
      setUploadState({
        status: "error",
        message:
          error instanceof Error
            ? error.message
            : "Something went wrong while uploading the PDF."
      });
    }
  }

  function handleChooseFile() {
    fileInputRef.current?.click();
  }

  return (
    <section className="upload-panel">
      <p className="eyebrow">PDF RAG Study Assistant</p>
      <h1>PDF RAG Study Assistant</h1>
      <p className="summary">
        Upload a PDF to extract text and prepare chunks for document-aware chat.
      </p>

      <form className="upload-card" onSubmit={handleSubmit}>
        <input
          ref={fileInputRef}
          className="file-input"
          type="file"
          accept="application/pdf"
          onChange={handleFileChange}
        />

        <div className="file-picker-row">
          <button className="secondary-button" type="button" onClick={handleChooseFile}>
            Choose PDF
          </button>
          <div className="selected-file">
            <span className="field-label">Selected file</span>
            <strong>{selectedFile ? selectedFile.name : "No PDF selected"}</strong>
          </div>
        </div>

        <button
          className="primary-button"
          type="submit"
          disabled={!selectedFile || uploadState.status === "loading"}
        >
          {uploadState.status === "loading" ? "Uploading..." : "Upload"}
        </button>
      </form>

      {uploadState.status === "loading" && (
        <div className="state-card state-card--loading" aria-live="polite">
          <span className="state-dot" />
          <div>
            <p className="state-title">Uploading PDF</p>
            <p>Extracting text and creating chunks...</p>
          </div>
        </div>
      )}

      {uploadState.status === "error" && (
        <div className="state-card state-card--error" role="alert">
          <span className="state-dot" />
          <div>
            <p className="state-title">Upload failed</p>
            <p>{uploadState.message}</p>
          </div>
        </div>
      )}

      {uploadState.status === "success" && (
        <div className="state-card state-card--success">
          <span className="state-dot" />
          <div className="success-content">
            <p className="state-title">Upload complete</p>
            <dl className="result-grid">
              <div>
                <dt>Filename</dt>
                <dd>{uploadState.data.filename}</dd>
              </div>
              <div>
                <dt>Document ID</dt>
                <dd>{uploadState.data.document_id}</dd>
              </div>
              <div>
                <dt>Page count</dt>
                <dd>{uploadState.data.page_count}</dd>
              </div>
              <div>
                <dt>Chunks created</dt>
                <dd>{uploadState.data.chunks_created}</dd>
              </div>
            </dl>

            <button
              className="primary-button"
              type="button"
              onClick={() => onStartChatting(uploadState.data.document_id)}
            >
              Start Chatting
            </button>
          </div>
        </div>
      )}
    </section>
  );
}

export default UploadPage;

