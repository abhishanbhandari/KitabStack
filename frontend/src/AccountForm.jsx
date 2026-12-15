import { useState } from "react";
import { Link } from "react-router-dom";

export function AccountLayout({ title, description, children, footer }) {
  return <section className="account-layout" aria-labelledby="account-title">
    <div className="account-copy">
      <Link className="account-back" to="/books">Kitab Stack catalog</Link>
      <h1 id="account-title">{title}</h1>
      {description && <p className="account-description">{description}</p>}
      {children}
      {footer && <p className="account-switch">{footer}</p>}
    </div>
    <aside className="account-bookplate" aria-label="From the collection">
      <figure>
        <img src="/library-alice-cover.jpg" alt="" width="200" height="276" />
        <figcaption>
          <cite>Alice’s Adventures in Wonderland</cite>
          <span>Lewis Carroll · 1865</span>
          <a href="https://www.gutenberg.org/ebooks/11">Project Gutenberg edition</a>
        </figcaption>
      </figure>
    </aside>
  </section>;
}

export function PasswordField({ autoComplete, minLength, value, onChange, error }) {
  const [visible, setVisible] = useState(false);
  return <div className="auth-field">
    <label htmlFor="account-password">Password</label>
    <div className="password-input">
      <input id="account-password" name="password" type={visible ? "text" : "password"} autoComplete={autoComplete}
        minLength={minLength} maxLength={128} value={value} onChange={onChange} required
        aria-invalid={Boolean(error)} aria-describedby={error ? "account-password-error" : undefined} />
      <button className="text-button" type="button" aria-pressed={visible} onClick={() => setVisible(!visible)}>
        {visible ? "Hide" : "Show"}
      </button>
    </div>
    {error && <p className="auth-error" id="account-password-error">{error}</p>}
  </div>;
}

export function firstError(value) {
  return Array.isArray(value) ? value[0] : typeof value === "string" ? value : null;
}
