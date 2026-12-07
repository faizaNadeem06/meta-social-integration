import { useEffect, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { facebookCallback } from "../api/client";

export default function FacebookCallback() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const [error, setError] = useState("");
  const started = useRef(false);

  useEffect(() => {
    const code = params.get("code");
    const oauthError = params.get("error_description") || params.get("error");
    if (oauthError) {
      setError(oauthError);
      return;
    }
    if (!code) {
      setError("Missing authorization code from Facebook.");
      return;
    }

    // Single-flight across StrictMode remounts; still navigate after success.
    const lockKey = `fb_oauth_done_${code}`;
    if (sessionStorage.getItem(lockKey) === "done") {
      navigate("/social", { replace: true });
      return;
    }
    if (started.current || sessionStorage.getItem(lockKey) === "pending") {
      return;
    }
    started.current = true;
    sessionStorage.setItem(lockKey, "pending");

    (async () => {
      try {
        await facebookCallback(code);
        sessionStorage.setItem(lockKey, "done");
        navigate("/social", { replace: true });
      } catch (err) {
        sessionStorage.removeItem(lockKey);
        started.current = false;
        setError(
          err.response?.data?.detail ||
            "Failed to complete Facebook connection.",
        );
      }
    })();
  }, [params, navigate]);

  return (
    <section className="panel">
      <h1>Connecting Facebook…</h1>
      {error ? (
        <>
          <p className="error">{error}</p>
          <button type="button" onClick={() => navigate("/social")}>
            Back to Social Media
          </button>
        </>
      ) : (
        <p className="muted">Exchanging authorization code and discovering accounts…</p>
      )}
    </section>
  );
}
