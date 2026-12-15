import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import api from "./api";
import { AccountLayout, PasswordField, firstError } from "./AccountForm";

export default function Register() {
  const [details, setDetails] = useState({ username: "", email: "", password: "" });
  const [errors, setErrors] = useState({});
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();
  const bind = (name) => ({
    value: details[name],
    onChange: (event) => {
      const value = event.target.value;
      setDetails((current) => ({ ...current, [name]: value }));
    },
  });

  async function register(event) {
    event.preventDefault();
    setBusy(true);
    setErrors({});
    try {
      await api.post("/register/", details, { skipAuth: true });
      navigate("/login", { replace: true, state: { username: details.username, message: "Your account is ready. Sign in to get started." } });
    } catch (error) {
      setErrors(error.response?.data || { detail: "Registration is unavailable right now. Try again shortly." });
    } finally {
      setBusy(false);
    }
  }

  return <AccountLayout title="Create an account" description="Save books, make reading lists, and pick up where you left off."
    footer={<>Already have an account? <Link to="/login">Sign in</Link></>}>
    <form className="auth-form" onSubmit={register}>
      {[["username", "Username", "text"], ["email", "Email address", "email"]].map(([name, label, type]) =>
        <div className="auth-field" key={name}><label htmlFor={name}>{label}</label>
          <input id={name} name={name} type={type} autoComplete={name} maxLength={name === "email" ? 254 : 150}
            required aria-invalid={Boolean(errors[name])} aria-describedby={errors[name] ? `${name}-error` : undefined} {...bind(name)} />
          {firstError(errors[name]) && <p id={`${name}-error`} className="auth-error">{firstError(errors[name])}</p>}
        </div>)}
      <PasswordField autoComplete="new-password" minLength={8} error={firstError(errors.password)} {...bind("password")} />
      <p className="auth-hint">Use at least 8 characters and avoid common passwords.</p>
      {firstError(errors.detail || errors.non_field_errors) && <p className="auth-error" role="alert">{firstError(errors.detail || errors.non_field_errors)}</p>}
      <button disabled={busy}>{busy ? "Creating account…" : "Create account"}</button>
    </form>
  </AccountLayout>;
}
