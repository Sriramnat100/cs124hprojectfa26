import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api.js";
import { alertsChanged } from "../alerts/useUnreadAlerts.js";
import { useAuth } from "../AuthContext.jsx";
import Avatar from "../components/Avatar.jsx";
import { usePoints } from "../cosmetics.js";
import { AVATAR_COLORS, initialsFor, loadSettings, saveSettings } from "../settings.js";
import "./settings.css";

// Settings. Match alerts are saved to your account (the backend needs them when a report comes in);
// everything else is UI only and saved in this browser.
export default function Settings() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [s, setS] = useState(() => loadSettings(user));
  const [saved, setSaved] = useState(false);
  const points = usePoints(user);
  const savedTimer = useRef(0);
  const [alerts, setAlerts] = useState(null); // { level, levels } from the backend
  const [alertError, setAlertError] = useState("");

  useEffect(() => {
    api("/notifications/settings").then(setAlerts).catch((err) => setAlertError(err.message));
  }, []);

  const flashSaved = () => {
    setSaved(true);
    clearTimeout(savedTimer.current);
    savedTimer.current = setTimeout(() => setSaved(false), 1600);
  };

  const update = (changes) => {
    const next = { ...s, ...changes };
    setS(next);
    saveSettings(user, next);
    flashSaved();
  };

  async function setAlertLevel(level) {
    const before = alerts;
    setAlerts({ ...alerts, level });
    setAlertError("");
    try {
      setAlerts(await api("/notifications/settings", { method: "PUT", body: { level } }));
      flashSaved();
      alertsChanged(); // a more sensitive level can turn up alerts from the last week
    } catch (err) {
      setAlerts(before);
      setAlertError(err.message);
    }
  }

  return (
    <main className="page st-page">
      <header className="st-head">
        <div>
          <span className="st-eyebrow">Settings</span>
          <h1>Your preferences</h1>
          <p className="muted">Match alerts are saved to your account. Everything else is saved on this device.</p>
        </div>
        <span className={`st-saved ${saved ? "show" : ""}`} role="status">✓ Saved</span>
      </header>

      <section className="st-card" aria-labelledby="st-profile">
        <h2 id="st-profile">Profile</h2>
        <div className="st-profile">
          <Avatar size={72} initials={initialsFor(user, s)} baseBg={AVATAR_COLORS[s.avatarColor]} background={points?.background} frame={points?.frame} />
          <div className="st-fields">
            <label className="st-field">
              Display name
              <input value={s.displayName} maxLength={40} placeholder={user.email.split("@")[0]} onChange={(e) => update({ displayName: e.target.value })} />
            </label>
            <div className="st-field">
              Avatar color
              <div className="st-swatches" role="radiogroup" aria-label="Avatar color">
                {Object.entries(AVATAR_COLORS).map(([name, bg]) => (
                  <button key={name} type="button" role="radio" aria-checked={s.avatarColor === name} aria-label={name}
                    className={`st-swatch ${s.avatarColor === name ? "on" : ""}`} style={{ background: bg }} onClick={() => update({ avatarColor: name })} />
                ))}
              </div>
              {points?.background && (
                <small className="muted">You're wearing a background from the <Link to="/points/shop">points shop</Link>. Take it off there to use these colors.</small>
              )}
            </div>
          </div>
        </div>
      </section>

      <section className="st-card" aria-labelledby="st-appearance">
        <h2 id="st-appearance">Appearance</h2>
        <Toggle label="Reduce motion" hint="Turns off the scroll animations and the moving 3D scooter on the home page."
          checked={s.reduceMotion} onChange={(v) => update({ reduceMotion: v })} />
      </section>

      <section className="st-card" aria-labelledby="st-prefs">
        <h2 id="st-prefs">Preferences</h2>
        <label className="st-row">
          <span><b>Default map time range</b><small>What Explore Map shows first.</small></span>
          <select value={s.mapRange} onChange={(e) => update({ mapRange: e.target.value })}>
            <option value="1">Last 24 hours</option>
            <option value="7">Last 7 days</option>
            <option value="30">Last 30 days</option>
            <option value="all">All time</option>
          </select>
        </label>
        <label className="st-row">
          <span>
            <b>Match alerts</b>
            <small>
              How sure a report should be before the 🔔 tells you it might be your stolen scooter.
              Higher means fewer alerts, but you might miss one. <Link to="/notifications">See your alerts</Link>
            </small>
            {alertError && <small className="error">{alertError}</small>}
          </span>
          <select value={alerts?.level ?? ""} disabled={!alerts} onChange={(e) => setAlertLevel(e.target.value)}>
            {!alerts && <option value="">Loading…</option>}
            {alerts?.levels.map((l) => (
              <option key={l.value} value={l.value}>{l.min_score === null ? l.label : `${l.label} (${l.min_score}+)`}</option>
            ))}
          </select>
        </label>
        <Toggle label="Weekly campus summary" hint="A short recap of sightings near you. (Coming soon.)"
          checked={s.notifyWeekly} onChange={(v) => update({ notifyWeekly: v })} />
      </section>

      <section className="st-card" aria-labelledby="st-account">
        <h2 id="st-account">Account</h2>
        <div className="st-row">
          <span><b>Email</b><small>{user.email}</small></span>
          <button type="button" className="st-logout" onClick={async () => { await logout(); navigate("/"); }}>Log out</button>
        </div>
      </section>
    </main>
  );
}

function Toggle({ label, hint, checked, onChange }) {
  return (
    <label className="st-row">
      <span><b>{label}</b><small>{hint}</small></span>
      <input type="checkbox" role="switch" className="st-switch" checked={checked} onChange={(e) => onChange(e.target.checked)} />
    </label>
  );
}
