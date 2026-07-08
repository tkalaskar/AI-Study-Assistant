import { useEffect, useState } from "react";

import ChatPage from "./pages/ChatPage";
import UploadPage from "./pages/UploadPage";

type AppView = "upload" | "chat";

function getDocumentIdFromLocation(): string | null {
  const params = new URLSearchParams(window.location.search);
  const queryDocumentId = params.get("document_id")?.trim();

  if (queryDocumentId) {
    return queryDocumentId;
  }

  const routeMatch = window.location.pathname.match(/^\/chat\/([^/]+)$/);

  if (!routeMatch) {
    return null;
  }

  return decodeURIComponent(routeMatch[1]).trim() || null;
}

function App() {
  const initialDocumentId = getDocumentIdFromLocation();
  const [view, setView] = useState<AppView>(initialDocumentId ? "chat" : "upload");
  const [documentId, setDocumentId] = useState<string | null>(initialDocumentId);

  useEffect(() => {
    function handlePopState() {
      const routeDocumentId = getDocumentIdFromLocation();
      setDocumentId(routeDocumentId);
      setView(routeDocumentId ? "chat" : "upload");
    }

    window.addEventListener("popstate", handlePopState);
    return () => window.removeEventListener("popstate", handlePopState);
  }, []);

  function handleStartChatting(nextDocumentId: string) {
    setDocumentId(nextDocumentId);
    setView("chat");
    window.history.pushState({}, "", `/chat/${encodeURIComponent(nextDocumentId)}`);
  }

  function handleBackToUpload() {
    setView("upload");
    setDocumentId(null);
    window.history.pushState({}, "", "/");
  }

  return (
    <main className="app-shell">
      {view === "chat" && documentId ? (
        <ChatPage documentId={documentId} onBackToUpload={handleBackToUpload} />
      ) : (
        <UploadPage onStartChatting={handleStartChatting} />
      )}
    </main>
  );
}

export default App;
