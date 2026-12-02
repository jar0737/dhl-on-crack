import { useCallback, useEffect, useState } from "react";
import { apiFetch, errorMessage, jsonBody } from "./api.js";
import { Link } from "./router.jsx";

function LoginPage({ onSignedIn, expired }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState(expired ? "Your session ended. Please sign in again." : "");
  const [busy, setBusy] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const response = await apiFetch("/api/auth/login", jsonBody("POST", { username, password }));
      if (!response.ok) throw new Error(await errorMessage(response));
      onSignedIn(await response.json());
    } catch (err) {
      setError(err.message === "Failed to fetch" ? "Could not reach the server" : err.message);
      setPassword("");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="page login-page">
      <form className="panel login-card" onSubmit={submit}>
        <div className="brand-mark">PT</div>
        <p className="eyebrow">STAFF DASHBOARD</p>
        <h1 className="login-title">Sign in</h1>
        <label className="field">
          <span>Username</span>
          <input value={username} onChange={(e) => setUsername(e.target.value)} autoComplete="username" required autoFocus />
        </label>
        <label className="field">
          <span>Password</span>
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)}
            autoComplete="current-password" required />
        </label>
        {error && <p className="form-error" role="alert">{error}</p>}
        <button type="submit" className="btn-primary" disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
        <p className="login-footnote">Looking for a parcel? <Link to="/track">Track a package</Link></p>
      </form>
    </main>
  );
}

// Shows the sign-in page until the user has a valid session, then renders the dashboard.
export default function AuthGate({ children }) {
  const [state, setState] = useState({ phase: "checking" });

  const check = useCallback(async () => {
    try {
      const response = await apiFetch("/api/auth/me");
      setState(response.ok ? { phase: "in", user: await response.json() } : { phase: "out" });
    } catch {
      setState({ phase: "out" });
    }
  }, []);

  useEffect(() => {
    check();
    const onExpired = () => setState({ phase: "out", expired: true });
    window.addEventListener("auth:expired", onExpired);
    return () => window.removeEventListener("auth:expired", onExpired);
  }, [check]);

  const signOut = useCallback(async () => {
    await apiFetch("/api/auth/logout", { method: "POST" }).catch(() => {});
    setState({ phase: "out" });
  }, []);

  if (state.phase === "checking") return <main className="page"><p className="muted">Loading…</p></main>;
  if (state.phase === "out") {
    return <LoginPage expired={state.expired} onSignedIn={(user) => setState({ phase: "in", user })} />;
  }
  return children({ user: state.user, signOut });
}
