import { useCallback, useEffect, useState } from "react";
import {
  enablePageMessaging,
  facebookDisconnect,
  facebookRefresh,
  facebookStatus,
  getFacebookConnectUrl,
} from "../api/client";

export default function SocialMedia() {
  const [status, setStatus] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");

  const load = useCallback(async () => {
    setError("");
    setLoading(true);
    try {
      const data = await facebookStatus();
      setStatus(data);
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load Facebook status.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const onConnect = async () => {
    setBusy(true);
    setError("");
    try {
      const url = await getFacebookConnectUrl();
      window.location.href = url;
    } catch (err) {
      setError(err.response?.data?.detail || "Could not start Facebook login.");
      setBusy(false);
    }
  };

  const onRefresh = async () => {
    setBusy(true);
    setError("");
    try {
      const data = await facebookRefresh();
      setStatus(data);
    } catch (err) {
      setError(err.response?.data?.detail || "Refresh failed.");
    } finally {
      setBusy(false);
    }
  };

  const onDisconnect = async () => {
    if (!window.confirm("Disconnect Facebook from this app?")) return;
    setBusy(true);
    setError("");
    try {
      const data = await facebookDisconnect();
      setStatus(data);
    } catch (err) {
      setError(err.response?.data?.detail || "Disconnect failed.");
    } finally {
      setBusy(false);
    }
  };

  const onEnableMessaging = async (pageId) => {
    setBusy(true);
    setError("");
    setInfo("");
    try {
      await enablePageMessaging(pageId);
      setInfo(`Messaging webhooks enabled for page ${pageId}.`);
    } catch (err) {
      setError(err.response?.data?.detail || "Enable messaging failed.");
    } finally {
      setBusy(false);
    }
  };

  if (loading) {
    return (
      <section className="panel">
        <h1>Social Media</h1>
        <p className="muted">Loading…</p>
      </section>
    );
  }

  const connected = status?.connected;
  const connection = status?.connection;

  return (
    <section className="panel">
      <div className="panel-header">
        <div>
          <h1>Social Media</h1>
          <p className="muted">Facebook integration for Assignment 1</p>
        </div>
        <div className="actions">
          {!connected ? (
            <button type="button" onClick={onConnect} disabled={busy}>
              Connect Facebook
            </button>
          ) : (
            <>
              <button type="button" className="secondary" onClick={onRefresh} disabled={busy}>
                Refresh
              </button>
              <button type="button" className="danger" onClick={onDisconnect} disabled={busy}>
                Disconnect
              </button>
            </>
          )}
        </div>
      </div>

      {error && <p className="error">{error}</p>}
      {info && <p className="success">{info}</p>}

      {!connected && (
        <div className="empty-state">
          <p>No Facebook account connected yet.</p>
          <p className="muted">
            Click Connect Facebook to authorize Pages and Business discovery via
            Meta OAuth.
          </p>
        </div>
      )}

      {connected && connection && (
        <>
          <div className="profile-row">
            {connection.picture_url ? (
              <img src={connection.picture_url} alt="" className="avatar" />
            ) : (
              <div className="avatar placeholder" />
            )}
            <div>
              <h2>{connection.name || "Facebook user"}</h2>
              <p className="muted">FB User ID: {connection.fb_user_id}</p>
              {connection.token_expires_at && (
                <p className="muted">
                  Long-lived token expires:{" "}
                  {new Date(connection.token_expires_at).toLocaleString()}
                </p>
              )}
            </div>
          </div>

          <h3>Facebook Pages</h3>
          {connection.pages?.length ? (
            <table className="data-table">
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Page ID</th>
                  <th>Category</th>
                  <th>Token</th>
                  <th>Messaging</th>
                </tr>
              </thead>
              <tbody>
                {connection.pages.map((page) => (
                  <tr key={page.page_id}>
                    <td>{page.name}</td>
                    <td>
                      <code>{page.page_id}</code>
                    </td>
                    <td>{page.category || "—"}</td>
                    <td>
                      <code>{page.page_access_token_preview || "—"}</code>
                    </td>
                    <td>
                      <button
                        type="button"
                        className="secondary"
                        disabled={busy}
                        onClick={() => onEnableMessaging(page.page_id)}
                      >
                        Enable
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <p className="muted">
              No Pages found. Create a Facebook Page and ensure your user is an
              admin, then click Refresh.
            </p>
          )}

          <h3>Business Portfolios & WhatsApp</h3>
          {connection.businesses?.length ? (
            connection.businesses.map((biz) => (
              <div key={biz.business_id} className="card-block">
                <h4>
                  {biz.name || "Business"}{" "}
                  <span className="muted">
                    (<code>{biz.business_id}</code>
                  </span>
                </h4>
                {biz.wabas?.length ? (
                  biz.wabas.map((waba) => (
                    <div key={waba.waba_id} className="nested-block">
                      <p>
                        <strong>WABA:</strong> {waba.name || "—"}{" "}
                        <code>{waba.waba_id}</code>
                      </p>
                      {waba.phone_numbers?.length ? (
                        <table className="data-table">
                          <thead>
                            <tr>
                              <th>Display</th>
                              <th>Phone Number ID</th>
                              <th>Verified name</th>
                              <th>Quality</th>
                              <th>Status</th>
                            </tr>
                          </thead>
                          <tbody>
                            {waba.phone_numbers.map((phone) => (
                              <tr key={phone.phone_number_id}>
                                <td>{phone.display_phone_number || "—"}</td>
                                <td>
                                  <code>{phone.phone_number_id}</code>
                                </td>
                                <td>{phone.verified_name || "—"}</td>
                                <td>{phone.quality_rating || "—"}</td>
                                <td>{phone.code_verification_status || "—"}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      ) : (
                        <p className="muted">No phone numbers on this WABA.</p>
                      )}
                    </div>
                  ))
                ) : (
                  <p className="muted">No WhatsApp Business Accounts on this portfolio.</p>
                )}
              </div>
            ))
          ) : (
            <p className="muted">
              No Business Portfolios / WABAs discovered for this account. Pages
              connection still succeeded.
            </p>
          )}
        </>
      )}
    </section>
  );
}
