import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import api from "./api";
import { AccountLayout, PasswordField, firstError } from "./AccountForm";

export function ForgotPassword() {
  const [email, setEmail] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function send(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const { data } = await api.post("/password-reset/", { email }, { skipAuth: true });
      setNotice(data.detail);
    } catch (err) {
      setError(firstError(err.response?.data?.detail || err.response?.data?.email) || "Could not request a reset. Try again shortly.");
    } finally {
      setBusy(false);
    }
  }

  return <AccountLayout title="Forgot your password?" description="Enter the email address you used to create your account."
    footer={<Link to="/login">Back to sign in</Link>}>
    {notice ? <p className="auth-notice" role="status">{notice}</p> : <form className="auth-form" onSubmit={send}>
      <div className="auth-field"><label htmlFor="reset-email">Email address</label>
        <input id="reset-email" type="email" name="email" autoComplete="email" maxLength={254} required
          value={email} onChange={(event) => setEmail(event.target.value)} /></div>
      {error && <p className="auth-error" role="alert">{error}</p>}
      <button disabled={busy}>{busy ? "Sending…" : "Send reset link"}</button>
    </form>}
  </AccountLayout>;
}

export function ResetPassword() {
  const { hash } = useLocation();
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();
  const values = new URLSearchParams(hash.slice(1));
  const uid = values.get("uid");
  const token = values.get("token");

  async function reset(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api.post("/password-reset/confirm/", { uid, token, password }, { skipAuth: true });
      localStorage.removeItem("access");
      localStorage.removeItem("refresh");
      navigate("/login", { replace: true, state: { message: "Password updated. Sign in with your new password." } });
    } catch (err) {
      setError(firstError(err.response?.data?.password || err.response?.data?.detail) || "Could not update the password right now.");
    } finally {
      setBusy(false);
    }
  }

  return <AccountLayout title="Choose a new password" footer={<Link to="/forgot-password">Request a new reset link</Link>}>
    {uid && token ? <form className="auth-form" onSubmit={reset}>
      <PasswordField autoComplete="new-password" minLength={8} value={password} onChange={(event) => setPassword(event.target.value)} />
      {error && <p className="auth-error" role="alert">{error}</p>}
      <button disabled={busy}>{busy ? "Updating…" : "Update password"}</button>
    </form> : <p className="auth-error" role="alert">This reset link is incomplete.</p>}
  </AccountLayout>;
}
