import { useCallback, useEffect, useRef, useState } from "react";
import { getAccessToken, getTwilioVoiceStatus } from "../api/client";

const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

function wsUrl() {
  const base = API_URL.replace(/^http/, "ws");
  const token = getAccessToken() || "";
  return `${base}/ws/voice/?token=${encodeURIComponent(token)}`;
}

export default function VoiceAgent() {
  const [status, setStatus] = useState("idle");
  const [log, setLog] = useState([]);
  const [twilio, setTwilio] = useState(null);
  const [error, setError] = useState("");
  const [listening, setListening] = useState(false);

  const wsRef = useRef(null);
  const recognitionRef = useRef(null);
  const speakingRef = useRef(false);
  const wantListenRef = useRef(false);

  const pushLog = useCallback((role, text, meta) => {
    setLog((prev) => [...prev, { role, text, meta, at: new Date().toISOString() }]);
  }, []);

  useEffect(() => {
    getTwilioVoiceStatus()
      .then(setTwilio)
      .catch(() => setTwilio(null));
  }, []);

  const stopSpeaking = useCallback(() => {
    if (typeof window !== "undefined" && window.speechSynthesis) {
      window.speechSynthesis.cancel();
    }
    speakingRef.current = false;
  }, []);

  const speak = useCallback(
    (text) => {
      if (!text || typeof window === "undefined" || !window.speechSynthesis) return;
      stopSpeaking();
      const utter = new SpeechSynthesisUtterance(text);
      utter.rate = 1.05;
      speakingRef.current = true;
      utter.onend = () => {
        speakingRef.current = false;
      };
      window.speechSynthesis.speak(utter);
    },
    [stopSpeaking]
  );

  const handleServerMessage = useCallback(
    (data) => {
      if (data.type === "session.ready") {
        setStatus("ready");
        pushLog("system", data.message || "Connected");
        return;
      }
      if (data.type === "thinking") {
        pushLog("you", data.text);
        return;
      }
      if (data.type === "agent.reply") {
        pushLog("agent", data.reply, data.tool_results);
        speak(data.reply);
        if (data.end_session) {
          setStatus("ended");
          wantListenRef.current = false;
          recognitionRef.current?.stop?.();
          setListening(false);
        }
        return;
      }
      if (data.type === "session.end") {
        setStatus("ended");
        return;
      }
      if (data.type === "error") {
        setError(data.message || "Voice error");
      }
    },
    [pushLog, speak]
  );

  const connect = useCallback(() => {
    setError("");
    if (wsRef.current && wsRef.current.readyState <= 1) {
      return;
    }
    const ws = new WebSocket(wsUrl());
    wsRef.current = ws;
    setStatus("connecting");
    ws.onopen = () => setStatus("ready");
    ws.onclose = () => {
      setStatus((s) => (s === "ended" ? "ended" : "idle"));
      setListening(false);
      wantListenRef.current = false;
    };
    ws.onerror = () => setError("WebSocket connection failed. Is Daphne/ASGI running?");
    ws.onmessage = (event) => {
      try {
        handleServerMessage(JSON.parse(event.data));
      } catch {
        setError("Bad server message");
      }
    };
  }, [handleServerMessage]);

  const disconnect = useCallback(() => {
    wantListenRef.current = false;
    recognitionRef.current?.stop?.();
    stopSpeaking();
    wsRef.current?.close();
    wsRef.current = null;
    setListening(false);
    setStatus("idle");
  }, [stopSpeaking]);

  const sendUtterance = useCallback(
    (text) => {
      const trimmed = (text || "").trim();
      if (!trimmed || !wsRef.current || wsRef.current.readyState !== 1) return;
      // Barge-in: stop agent speech when user talks
      if (speakingRef.current) {
        stopSpeaking();
        wsRef.current.send(JSON.stringify({ type: "interrupt" }));
      }
      wsRef.current.send(JSON.stringify({ type: "utterance", text: trimmed }));
    },
    [stopSpeaking]
  );

  const startListening = useCallback(() => {
    const SpeechRecognition =
      window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
      setError("SpeechRecognition is not supported in this browser. Use Chrome, or type below.");
      return;
    }
    if (!wsRef.current || wsRef.current.readyState !== 1) {
      connect();
    }
    wantListenRef.current = true;
    const recognition = new SpeechRecognition();
    recognition.continuous = true;
    recognition.interimResults = true;
    recognition.lang = "en-US";

    recognition.onresult = (event) => {
      let finalText = "";
      for (let i = event.resultIndex; i < event.results.length; i += 1) {
        const result = event.results[i];
        if (result.isFinal) {
          finalText += result[0].transcript;
        }
      }
      if (finalText.trim()) {
        // Full-duplex barge-in while agent is speaking
        if (speakingRef.current) {
          stopSpeaking();
          wsRef.current?.send(JSON.stringify({ type: "interrupt" }));
        }
        sendUtterance(finalText);
      }
    };

    recognition.onerror = (event) => {
      if (event.error !== "aborted" && event.error !== "no-speech") {
        setError(`Mic error: ${event.error}`);
      }
    };

    recognition.onend = () => {
      if (wantListenRef.current) {
        try {
          recognition.start();
        } catch {
          setListening(false);
        }
      } else {
        setListening(false);
      }
    };

    recognitionRef.current = recognition;
    try {
      recognition.start();
      setListening(true);
      setStatus("listening");
    } catch (err) {
      setError(String(err));
    }
  }, [connect, sendUtterance, stopSpeaking]);

  const stopListening = useCallback(() => {
    wantListenRef.current = false;
    recognitionRef.current?.stop?.();
    setListening(false);
    setStatus((s) => (s === "ended" ? "ended" : "ready"));
  }, []);

  useEffect(() => () => disconnect(), [disconnect]);

  const [typed, setTyped] = useState("");

  return (
    <div className="panel">
      <div className="panel-header">
        <div>
          <h1>Voice Agent</h1>
          <p className="muted">
            Full-duplex browser voice session over WebSocket. Speak anytime to
            interrupt (barge-in). Tools: knowledge search, end call, transfer call.
          </p>
        </div>
        <div className="actions">
          {status === "idle" || status === "ended" ? (
            <button type="button" onClick={connect}>
              Connect
            </button>
          ) : (
            <button type="button" className="secondary" onClick={disconnect}>
              Disconnect
            </button>
          )}
          {!listening ? (
            <button type="button" onClick={startListening} disabled={status === "idle"}>
              Start mic
            </button>
          ) : (
            <button type="button" className="danger" onClick={stopListening}>
              Stop mic
            </button>
          )}
        </div>
      </div>

      <p>
        Status: <strong>{status}</strong>
        {listening ? " · listening" : ""}
        {speakingRef.current ? " · speaking" : ""}
      </p>
      {error ? <p className="error">{error}</p> : null}

      <div className="card-block">
        <h3>Twilio / Realtime R&amp;D</h3>
        {twilio ? (
          <ul className="muted">
            <li>Twilio configured: {String(twilio.twilio_configured)}</li>
            <li>Transfer number set: {String(twilio.human_transfer_number_set)}</li>
            <li>OpenAI Realtime ready: {String(twilio.openai_realtime_ready)}</li>
            <li>{twilio.notes}</li>
          </ul>
        ) : (
          <p className="muted">Could not load Twilio status (backend may be offline).</p>
        )}
      </div>

      <div className="msg-thread kb-chat">
        <div className="thread-scroll">
          {log.length === 0 ? (
            <p className="muted">Connect, then start the mic or type a message.</p>
          ) : (
            log.map((entry, idx) => (
              <div
                key={idx}
                className={`bubble ${entry.role === "you" ? "out" : "in"}`}
              >
                <div className="muted" style={{ fontSize: "0.8em" }}>
                  {entry.role}
                </div>
                <div>{entry.text}</div>
              </div>
            ))
          )}
        </div>
        <form
          className="compose"
          onSubmit={(e) => {
            e.preventDefault();
            if (!typed.trim()) return;
            if (!wsRef.current || wsRef.current.readyState !== 1) connect();
            setTimeout(() => sendUtterance(typed), 200);
            setTyped("");
          }}
        >
          <textarea
            rows={2}
            value={typed}
            onChange={(e) => setTyped(e.target.value)}
            placeholder="Type if mic is unavailable…"
          />
          <div className="actions" style={{ marginTop: "0.5rem" }}>
            <button type="submit">Send text</button>
          </div>
        </form>
      </div>
    </div>
  );
}
