import { useEffect, useState } from "react";
import { Navigate } from "react-router-dom";
import api from "./api";

function ProtectedRoute({ children, staffOnly = false }) {
  const token = localStorage.getItem("access");
  const [profile, setProfile] = useState(null);

  useEffect(() => {
    if (!token || !staffOnly) return;
    const controller = new AbortController();
    api.get("/profile/", { signal: controller.signal })
      .then(({ data }) => setProfile({ token, isStaff: data.is_staff }))
      .catch(() => {
        if (!controller.signal.aborted) setProfile({ token, isStaff: false });
      });
    return () => controller.abort();
  }, [staffOnly, token]);

  if (!token) return <Navigate to="/login" replace />;
  if (!staffOnly) return children;
  if (profile?.token !== token) return <p className="status">Checking catalog access…</p>;
  return profile.isStaff ? children : <Navigate to="/books" replace />;
}

export default ProtectedRoute;
