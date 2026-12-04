import { useEffect, useRef, useState } from "react";
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import { useUnreadAlerts } from "../alerts/useUnreadAlerts.js";
import { useAuth } from "../AuthContext.jsx";
import { avatarClass, avatarStyle, usePoints } from "../cosmetics.js";
import { AVATAR_COLORS, initialsFor, useSettings } from "../settings.js";
import "./nav.css";

// Glass navigation bar shown on every page.
export default function NavBar() {
  const { user, logout } = useAuth();
  const settings = useSettings(user);
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);
  const [linksOpen, setLinksOpen] = useState(false);
  const points = usePoints(user);
  const unread = useUnreadAlerts(user);
  const menuRef = useRef(null);

  // Close menus when the page changes, on outside clicks, and on Escape.
  useEffect(() => { setMenuOpen(false); setLinksOpen(false); }, [pathname]);
  useEffect(() => {
    const onClick = (e) => { if (!menuRef.current?.contains(e.target)) setMenuOpen(false); };
    const onKey = (e) => { if (e.key === "Escape") { setMenuOpen(false); setLinksOpen(false); } };
    document.addEventListener("click", onClick);
    document.addEventListener("keydown", onKey);
    return () => { document.removeEventListener("click", onClick); document.removeEventListener("keydown", onKey); };
  }, []);

  // Editing a scooter lives under My Scooter (scooter page → "Edit details"), so it stays highlighted there.
  const scooterActive = pathname === "/my-scooters" || pathname === "/register-scooter" || pathname.startsWith("/scooters/");
  const linkClass = (active) => (active ? "active" : undefined);

  return (
    <header className="nav">
      <Link className="nav-brand" to="/" aria-label="ScooterTrace home">
        <span className="nav-mark" aria-hidden="true">
          <svg viewBox="0 0 24 24" fill="none" stroke="#06121F" strokeWidth="2.4" strokeLinecap="round"><path d="M7 18l6-12h3" /><circle cx="6" cy="18" r="2.4" /><circle cx="18" cy="18" r="2.4" /><path d="M6 18h12" /></svg>
        </span>
        ScooterTrace
      </Link>

      <nav className={`nav-links ${linksOpen ? "open" : ""}`} id="nav-links" aria-label="Main">
        <NavLink to="/my-scooters" className={() => linkClass(scooterActive)}>My Scooter</NavLink>
        <NavLink to="/submit-sighting" className={({ isActive }) => linkClass(isActive)}>Reporting</NavLink>
        <NavLink to="/view-sightings" className={({ isActive }) => linkClass(isActive)}>Explore Map</NavLink>
        <NavLink to="/matches" className={({ isActive }) => linkClass(isActive)}>Possible Matches</NavLink>
        <NavLink to="/points" className={({ isActive }) => linkClass(isActive)}>Points</NavLink>
        <NavLink to="/settings" className={({ isActive }) => linkClass(isActive)}>Settings</NavLink>
      </nav>

      <div className="nav-right" ref={menuRef}>
        <button type="button" className="nav-burger" aria-label="Open menu" aria-expanded={linksOpen} aria-controls="nav-links" onClick={() => setLinksOpen((o) => !o)}>
          <span /><span />
        </button>
        {user ? (
          <>
            <Link
              to="/notifications"
              className={`nav-bell ${pathname === "/notifications" ? "active" : ""}`}
              aria-label={unread ? `Alerts, ${unread} new` : "Alerts"}
              title="Alerts about your stolen scooter"
            >
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <path d="M6 8a6 6 0 1 1 12 0c0 7 3 9 3 9H3s3-2 3-9" /><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0" />
              </svg>
              {unread > 0 && <span className="nav-badge">{unread > 9 ? "9+" : unread}</span>}
            </Link>
            <button
              type="button"
              className={`nav-avatar ${avatarClass(points?.frame)}`}
              style={avatarStyle({ background: points?.background, frame: points?.frame, baseBg: AVATAR_COLORS[settings.avatarColor] ?? AVATAR_COLORS.teal })}
              aria-label="Profile menu"
              aria-haspopup="true"
              aria-expanded={menuOpen}
              onClick={() => setMenuOpen((o) => !o)}
            >
              {initialsFor(user, settings)}
            </button>
            <div className={`nav-menu ${menuOpen ? "open" : ""}`} role="menu">
              <div className="nav-who">
                <b>{settings.displayName || user.email.split("@")[0]}</b>
                <span>{user.email}</span>
                {points !== null && (
                  <Link to="/points" className="points nav-points">
                    🏆 {points.balance} pts{points.rank && ` · #${points.rank} this week`}
                  </Link>
                )}
              </div>
              <Link to="/notifications" role="menuitem">Alerts{unread > 0 && ` (${unread} new)`}</Link>
              <Link to="/my-sightings" role="menuitem">My sightings</Link>
              <Link to="/points/shop" role="menuitem">Points shop</Link>
              <Link to="/settings" role="menuitem">Settings</Link>
              <button type="button" role="menuitem" className="nav-logout" onClick={async () => { await logout(); navigate("/"); }}>Log out</button>
            </div>
          </>
        ) : (
          <Link to="/login" className="nav-login">Log in</Link>
        )}
      </div>
    </header>
  );
}
