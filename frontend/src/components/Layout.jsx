import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function Layout() {
  const { user, logout } = useAuth();

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">learning-app</div>
        <nav>
          <NavLink to="/" end>
            Home
          </NavLink>
          <NavLink to="/social">Social Media</NavLink>
          <NavLink to="/messages">Messages</NavLink>
          <NavLink to="/knowledge">Knowledge Base</NavLink>
          <NavLink to="/voice">Voice</NavLink>
        </nav>
        <div className="user-slot">
          <span className="muted">{user?.email}</span>
          <button type="button" className="secondary" onClick={logout}>
            Log out
          </button>
        </div>
      </header>
      <main>
        <Outlet />
      </main>
    </div>
  );
}
