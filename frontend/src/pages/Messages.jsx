import { useCallback, useEffect, useMemo, useState } from "react";
import {
  enablePageMessaging,
  facebookStatus,
  getConversationMessages,
  listConversations,
  sendMessage,
} from "../api/client";

export default function Messages() {
  const [status, setStatus] = useState(null);
  const [channel, setChannel] = useState("messenger");
  const [selectedPageId, setSelectedPageId] = useState("");
  const [selectedPhoneId, setSelectedPhoneId] = useState("");
  const [conversations, setConversations] = useState([]);
  const [activeId, setActiveId] = useState(null);
  const [thread, setThread] = useState(null);
  const [text, setText] = useState("");
  const [recipientId, setRecipientId] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [info, setInfo] = useState("");

  const pages = status?.connection?.pages || [];
  const phones = useMemo(() => {
    const list = [];
    for (const biz of status?.connection?.businesses || []) {
      for (const waba of biz.wabas || []) {
        for (const phone of waba.phone_numbers || []) {
          list.push({ ...phone, waba_id: waba.waba_id, waba_name: waba.name });
        }
      }
    }
    return list;
  }, [status]);

  const loadStatus = useCallback(async () => {
    try {
      const data = await facebookStatus();
      setStatus(data);
      if (!selectedPageId && data.connection?.pages?.[0]) {
        setSelectedPageId(data.connection.pages[0].page_id);
      }
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load Facebook status.");
    }
  }, [selectedPageId]);

  const loadConversations = useCallback(async () => {
    try {
      const params = { channel };
      if (channel === "messenger" && selectedPageId) params.page_id = selectedPageId;
      if (channel === "whatsapp" && selectedPhoneId) {
        params.phone_number_id = selectedPhoneId;
      }
      const data = await listConversations(params);
      setConversations(data);
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load conversations.");
    }
  }, [channel, selectedPageId, selectedPhoneId]);

  const loadThread = useCallback(async (id) => {
    if (!id) {
      setThread(null);
      return;
    }
    try {
      const data = await getConversationMessages(id);
      setThread(data);
      setRecipientId(data.conversation.external_user_id);
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load messages.");
    }
  }, []);

  useEffect(() => {
    loadStatus();
  }, [loadStatus]);

  useEffect(() => {
    loadConversations();
    const timer = setInterval(loadConversations, 5000);
    return () => clearInterval(timer);
  }, [loadConversations]);

  useEffect(() => {
    if (!activeId) return undefined;
    loadThread(activeId);
    const timer = setInterval(() => loadThread(activeId), 4000);
    return () => clearInterval(timer);
  }, [activeId, loadThread]);

  const onEnableMessaging = async () => {
    if (!selectedPageId) return;
    setBusy(true);
    setError("");
    setInfo("");
    try {
      await enablePageMessaging(selectedPageId);
      setInfo("Page subscribed to messaging webhooks.");
    } catch (err) {
      setError(err.response?.data?.detail || "Enable messaging failed.");
    } finally {
      setBusy(false);
    }
  };

  const onSend = async (e) => {
    e.preventDefault();
    if (!text.trim() || !recipientId.trim()) return;
    setBusy(true);
    setError("");
    try {
      const payload =
        channel === "messenger"
          ? {
              channel: "messenger",
              page_id: selectedPageId,
              recipient_id: recipientId.trim(),
              text: text.trim(),
            }
          : {
              channel: "whatsapp",
              phone_number_id: selectedPhoneId,
              recipient_id: recipientId.trim(),
              text: text.trim(),
            };
      const data = await sendMessage(payload);
      setText("");
      setActiveId(data.conversation.id);
      await loadConversations();
      await loadThread(data.conversation.id);
    } catch (err) {
      setError(err.response?.data?.detail || "Send failed.");
    } finally {
      setBusy(false);
    }
  };

  if (!status?.connected) {
    return (
      <section className="panel">
        <h1>Messages</h1>
        <p className="muted">
          Connect Facebook on the Social Media tab first, then return here.
        </p>
      </section>
    );
  }

  return (
    <section className="panel messages-panel">
      <div className="panel-header">
        <div>
          <h1>Messages</h1>
          <p className="muted">Messenger & WhatsApp conversations</p>
        </div>
        {channel === "messenger" && (
          <button type="button" className="secondary" onClick={onEnableMessaging} disabled={busy || !selectedPageId}>
            Enable Page messaging
          </button>
        )}
      </div>

      {error && <p className="error">{error}</p>}
      {info && <p className="success">{info}</p>}

      <div className="msg-controls">
        <label>
          Channel
          <select value={channel} onChange={(e) => { setChannel(e.target.value); setActiveId(null); setThread(null); }}>
            <option value="messenger">Facebook Messenger</option>
            <option value="whatsapp">WhatsApp</option>
          </select>
        </label>

        {channel === "messenger" ? (
          <label>
            Page
            <select value={selectedPageId} onChange={(e) => setSelectedPageId(e.target.value)}>
              {pages.map((p) => (
                <option key={p.page_id} value={p.page_id}>
                  {p.name}
                </option>
              ))}
            </select>
          </label>
        ) : (
          <label>
            WhatsApp phone
            <select
              value={selectedPhoneId}
              onChange={(e) => setSelectedPhoneId(e.target.value)}
            >
              {phones.length === 0 && <option value="">No phones connected</option>}
              {phones.map((p) => (
                <option key={p.phone_number_id} value={p.phone_number_id}>
                  {p.display_phone_number || p.phone_number_id}
                </option>
              ))}
            </select>
          </label>
        )}
      </div>

      {channel === "whatsapp" && phones.length === 0 && (
        <p className="muted">
          No WhatsApp Business phone numbers on this account yet. Discovery APIs
          are ready — add a WABA + phone in Meta Business Manager, then Refresh
          on Social Media.
        </p>
      )}

      <div className="msg-layout">
        <aside className="msg-list">
          <h3>Conversations</h3>
          {conversations.length === 0 && (
            <p className="muted">No conversations yet. Incoming webhooks will appear here.</p>
          )}
          {conversations.map((c) => (
            <button
              key={c.id}
              type="button"
              className={`conv-item ${activeId === c.id ? "active" : ""}`}
              onClick={() => setActiveId(c.id)}
            >
              <strong>{c.display_name || c.external_user_id}</strong>
              <span className="muted">{c.last_message_preview || "—"}</span>
            </button>
          ))}
        </aside>

        <div className="msg-thread">
          <div className="thread-scroll">
            {!thread && <p className="muted">Select a conversation or start a new reply below.</p>}
            {thread?.messages?.map((m) => (
              <div key={m.id} className={`bubble ${m.direction}`}>
                <div>{m.text || "(no text)"}</div>
                <small className="muted">
                  {m.direction} · {new Date(m.created_at).toLocaleString()}
                </small>
              </div>
            ))}
          </div>

          <form className="compose" onSubmit={onSend}>
            <label>
              Recipient ID (PSID or WhatsApp number)
              <input
                value={recipientId}
                onChange={(e) => setRecipientId(e.target.value)}
                placeholder={channel === "messenger" ? "Messenger PSID" : "15551234567"}
                required
              />
            </label>
            <label>
              Message
              <textarea
                value={text}
                onChange={(e) => setText(e.target.value)}
                rows={3}
                required
              />
            </label>
            <button
              type="submit"
              disabled={
                busy ||
                (channel === "messenger" && !selectedPageId) ||
                (channel === "whatsapp" && !selectedPhoneId)
              }
            >
              {busy ? "Sending…" : "Send"}
            </button>
          </form>
        </div>
      </div>
    </section>
  );
}
