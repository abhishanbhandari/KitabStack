import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import api from "./api";
import { AccountLayout, PasswordField } from "./AccountForm";

export default function Login() {
  const { state } = useLocation();
  const [username, setUsername] = useState(state?.username || "");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();

  async function signIn(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const { data } = await api.post("/token/", { username, password }, { skipAuth: true });
      localStorage.setItem("access", data.access);
      localStorage.setItem("refresh", data.refresh);
      navigate("/books", { replace: true });
    } catch (err) {
      setError(err.response?.status === 401 ? "Check your username and password." : "Sign-in is unavailable right now. Try again shortly.");
    } finally {
      setBusy(false);
    }
  }

  return <AccountLayout title="Sign in" description="Open your shelves, reading history, and saved books."
    footer={<>New to Kitab Stack? <Link to="/register">Create an account</Link></>}>
    {state?.message && <p className="auth-notice" role="status">{state.message}</p>}
    <form className="auth-form" onSubmit={signIn}>
      <div className="auth-field"><label htmlFor="account-username">Username</label>
        <input id="account-username" name="username" autoComplete="username" value={username}
          onChange={(event) => setUsername(event.target.value)} required />
      </div>
      <PasswordField autoComplete="current-password" value={password} onChange={(event) => setPassword(event.target.value)} />
      <Link className="auth-recovery-link" to="/forgot-password">Forgot password?</Link>
      {error && <p className="auth-error" role="alert">{error}</p>}
      <button disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
    </form>
  </AccountLayout>;
}
