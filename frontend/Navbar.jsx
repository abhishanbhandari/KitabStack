import { useEffect, useState } from "react";
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import api from "./src/api";

function Navbar() {
  const location = useLocation();
  const navigate = useNavigate();
  const access = localStorage.getItem("access");
  const [account, setAccount] = useState(null);
  const current = account?.token === access ? account.profile : null;

  useEffect(() => {
    if (!access) return;
    const controller = new AbortController();
    api.get("/profile/", { signal: controller.signal })
      .then(({ data }) => setAccount({ profile: data, token: access }))
      .catch(() => {});
    return () => controller.abort();
  }, [access]);

  function handleLogout() {
    localStorage.removeItem("access");
    localStorage.removeItem("refresh");
    navigate("/login");
  }

  return (
    <nav className="navbar" aria-label="Main navigation">
      <div className="navbar-inner">
        <Link to="/books" className="logo">
          <img className="logo-mark" src={`${import.meta.env.BASE_URL}favicon.svg`} alt="" width="40" height="40" />
          <span className="wordmark">Kitab<span>Stack</span></span>
        </Link>
        <div className="nav-links library-nav">
          <Link to="/books" aria-current={!location.hash && (location.pathname === "/" || location.pathname.startsWith("/books")) ? "page" : undefined}>Explore</Link>
          <Link to="/books#subjects" aria-current={location.hash === "#subjects" ? "location" : undefined}>Subjects</Link>
          <NavLink to="/collections">Collections</NavLink>
        </div>
        <div className="nav-links account-nav">
          {access ? <>
            <NavLink to="/dashboard">Dashboard</NavLink>
            <NavLink to="/my-library">My Library</NavLink>
            <details className="account-menu" key={location.key} onKeyDown={(event) => {
              if (event.key === "Escape") {
                event.currentTarget.open = false;
                event.currentTarget.querySelector("summary").focus();
              }
            }}>
              <summary><span className="account-initial" aria-hidden="true">{current?.username?.slice(0, 1).toUpperCase() || "A"}</span>
                <span>{current?.username || "Account"}</span><span className="account-caret" aria-hidden="true" /></summary>
              <div className="account-menu-links">
                <NavLink to="/profile">Profile</NavLink>
                {current?.is_staff && <NavLink to="/staff">Staff workspace</NavLink>}
                <button type="button" onClick={handleLogout}>Sign out</button>
              </div>
            </details>
          </> : <>
            <NavLink to="/login">Login</NavLink>
            <NavLink className="nav-action" to="/register">Create account</NavLink>
          </>}
        </div>
      </div>
    </nav>
  );
}

export default Navbar;
