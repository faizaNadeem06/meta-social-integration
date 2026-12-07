import { useCallback, useEffect, useState } from "react";
import {
  deleteKnowledgeDocument,
  knowledgeChat,
  listKnowledgeDocuments,
  reprocessKnowledgeDocument,
  uploadKnowledgeDocument,
} from "../api/client";

export default function KnowledgeBase() {
  const [docs, setDocs] = useState([]);
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");
  const [busy, setBusy] = useState(false);
  const [chatInput, setChatInput] = useState("");
  const [messages, setMessages] = useState([]);

  const loadDocs = useCallback(async () => {
    try {
      const data = await listKnowledgeDocuments();
      setDocs(data);
      setError("");
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load documents.");
    }
  }, []);

  useEffect(() => {
    loadDocs();
  }, [loadDocs]);

  const onUpload = async (event) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setBusy(true);
    setError("");
    setInfo("Uploading and processing…");
    try {
      const doc = await uploadKnowledgeDocument(file);
      setInfo(
        doc.status === "ready"
          ? `Processed ${doc.filename} (${doc.chunk_count} chunks).`
          : `Uploaded ${doc.filename} — status: ${doc.status}. ${doc.error || ""}`
      );
      await loadDocs();
    } catch (err) {
      setError(err.response?.data?.detail || "Upload failed.");
      setInfo("");
    } finally {
      setBusy(false);
    }
  };

  const onDelete = async (id) => {
    if (!window.confirm("Remove this document from the knowledge base?")) return;
    setBusy(true);
    try {
      await deleteKnowledgeDocument(id);
      await loadDocs();
      setInfo("Document removed.");
    } catch (err) {
      setError(err.response?.data?.detail || "Delete failed.");
    } finally {
      setBusy(false);
    }
  };

  const onReprocess = async (id) => {
    setBusy(true);
    try {
      await reprocessKnowledgeDocument(id);
      await loadDocs();
      setInfo("Reprocessed document.");
    } catch (err) {
      setError(err.response?.data?.detail || "Reprocess failed.");
    } finally {
      setBusy(false);
    }
  };

  const onChat = async (event) => {
    event.preventDefault();
    const text = chatInput.trim();
    if (!text) return;
    setChatInput("");
    setMessages((prev) => [...prev, { role: "user", text }]);
    setBusy(true);
    try {
      const data = await knowledgeChat(text);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text: data.answer,
          sources: data.sources || [],
          error: data.error,
        },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text: err.response?.data?.detail || "Chat request failed.",
        },
      ]);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="panel">
      <div className="panel-header">
        <div>
          <h1>Knowledge Base</h1>
          <p className="muted">
            Upload business PDFs/DOCX. Text is chunked, embedded with Ollama, and
            stored in Chroma (or Pinecone if configured). The same RAG powers
            Messenger, WhatsApp, and the voice agent.
          </p>
        </div>
        <label className="actions">
          <span className="secondary" style={{ display: "inline-block", padding: "0.65rem 1rem", borderRadius: 8, background: "#eef2f6", cursor: "pointer", fontWeight: 600 }}>
            {busy ? "Working…" : "Upload document"}
          </span>
          <input
            type="file"
            accept=".pdf,.docx,.doc,.txt,.md"
            hidden
            disabled={busy}
            onChange={onUpload}
          />
        </label>
      </div>

      {error ? <p className="error">{error}</p> : null}
      {info ? <p className="success">{info}</p> : null}

      <h2>Uploaded documents</h2>
      {docs.length === 0 ? (
        <p className="empty-state muted">No documents yet. Upload a PDF or DOCX to begin.</p>
      ) : (
        <table className="data-table">
          <thead>
            <tr>
              <th>File</th>
              <th>Status</th>
              <th>Chunks</th>
              <th>Uploaded</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {docs.map((doc) => (
              <tr key={doc.id}>
                <td>{doc.filename}</td>
                <td>
                  <span className={`status-pill status-${doc.status}`}>{doc.status}</span>
                  {doc.error ? <div className="muted">{doc.error}</div> : null}
                </td>
                <td>{doc.chunk_count}</td>
                <td>{new Date(doc.uploaded_at).toLocaleString()}</td>
                <td className="actions">
                  {doc.status === "failed" ? (
                    <button type="button" className="secondary" disabled={busy} onClick={() => onReprocess(doc.id)}>
                      Retry
                    </button>
                  ) : null}
                  <button type="button" className="danger" disabled={busy} onClick={() => onDelete(doc.id)}>
                    Remove
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      <h2>Test chatbot</h2>
      <p className="muted">Ask a business question grounded in your uploaded documents.</p>
      <div className="msg-thread kb-chat">
        <div className="thread-scroll">
          {messages.length === 0 ? (
            <p className="muted">No messages yet.</p>
          ) : (
            messages.map((m, idx) => (
              <div key={idx} className={`bubble ${m.role === "user" ? "out" : "in"}`}>
                <div>{m.text}</div>
                {m.sources?.length ? (
                  <div className="muted" style={{ marginTop: "0.35rem", fontSize: "0.85em" }}>
                    Sources: {m.sources.map((s) => s.filename).filter(Boolean).join(", ")}
                  </div>
                ) : null}
              </div>
            ))
          )}
        </div>
        <form className="compose" onSubmit={onChat}>
          <textarea
            rows={2}
            value={chatInput}
            onChange={(e) => setChatInput(e.target.value)}
            placeholder="Ask about your business…"
            disabled={busy}
          />
          <div className="actions" style={{ marginTop: "0.5rem" }}>
            <button type="submit" disabled={busy || !chatInput.trim()}>
              Send
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
