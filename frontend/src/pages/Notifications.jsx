import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api.js";
import MatchActions from "../alerts/MatchActions.jsx";
import { reasonClass } from "../alerts/reasons.js";
import { alertsChanged } from "../alerts/useUnreadAlerts.js";
import { label } from "../scooterOptions.js";
import { BRANDS, COLORS, FEATURES, labelFor } from "../sighting/constants.js";
import { formatWhen, photoUrl, timeAgo } from "../sighting/helpers.js";
import "../alerts/alerts.css";
import "./matches.css";

// Alerts: reports that look like one of your stolen scooters (backend/app/routers/alerts.py).
// Opening the page marks them read; ones that were new stay highlighted until you leave.
export default function Notifications() {
  const [items, setItems] = useState(null);
  const [settings, setSettings] = useState(null);
  const [error, setError] = useState("");
  const fresh = useRef(new Set());

  useEffect(() => {
    let alive = true;
    api("/notifications")
      .then((list) => {
        if (!alive) return;
        fresh.current = new Set(list.filter((n) => !n.read).map((n) => n.id));
        setItems(list);
        if (fresh.current.size > 0) api("/notifications/read", { method: "POST" }).then(alertsChanged).catch(() => {});
      })
      .catch((err) => alive && setError(err.message));
    api("/notifications/settings").then((s) => alive && setSettings(s)).catch(() => {});
    return () => { alive = false; };
  }, []);

  // "Got it back?" changes the scooter on every alert about it.
  const recovered = (scooterId) =>
    setItems((list) => list.map((n) => (n.scooter.id === scooterId ? { ...n, scooter: { ...n.scooter, status: "registered" } } : n)));

  const level = settings?.levels.find((l) => l.value === settings.level);

  return (
    <main className="page al-page">
      <header className="al-head">
        <span className="al-eyebrow">Alerts</span>
        <h1>Possible sightings of your scooter</h1>
        <p className="muted">
          {!level ? "When someone reports a scooter that looks like your stolen one, it shows up here."
            : level.min_score === null ? <>Alerts are <b>off</b>. Turn them on in <Link to="/settings">Settings</Link>.</>
            : <>You get an alert when a report scores <b>{level.min_score}+</b> for one of your stolen scooters
                ({level.label} level, <Link to="/settings">change</Link>). <Link to="/matches">All possible matches →</Link></>}
        </p>
      </header>

      {error && <p className="error">{error}</p>}
      {!items && !error && <p className="muted">Loading…</p>}
      {items && items.length === 0 && (
        <div className="al-empty">
          <span aria-hidden="true">🔔</span>
          <b>No alerts yet</b>
          <p className="muted">
            Alerts only come for scooters marked stolen. If yours was stolen, open it in <Link to="/my-scooters">My Scooter</Link> and
            tap <b>Mark as stolen</b>.
          </p>
        </div>
      )}

      <div className="al-list">
        {items?.map((n) => <AlertCard key={n.id} alert={n} isNew={fresh.current.has(n.id)} onRecovered={() => recovered(n.scooter.id)} />)}
      </div>
    </main>
  );
}

function AlertCard({ alert: n, isNew, onRecovered }) {
  const { scooter: sc, sighting: s } = n;
  const [verdict, setVerdict] = useState(n.verdict);
  const said = [
    s.brand && s.brand !== "unsure" ? labelFor(BRANDS, s.brand) : null,
    s.color && s.color !== "unsure" ? label(s.color) : null,
    ...s.features.map((f) => labelFor(FEATURES, f)),
  ].filter(Boolean);
  const serial = n.reasons.includes("Serial number matches");

  return (
    <article className={`al-card ${isNew ? "new" : ""} ${sc.status !== "stolen" || verdict === "not_mine" ? "done" : ""}`}>
      <Photo photos={s.photos} color={s.color} />
      <div className="al-body">
        <div className="al-top">
          <span className={`al-score ${serial ? "serial" : ""}`} title="Match score out of 100">{serial ? "🔢" : n.score}</span>
          <div className="al-title">
            <b>Looks like your {label(sc.color)} {label(sc.brand)}{sc.model ? ` ${sc.model}` : ""}</b>
            <small className="muted">
              📍 {s.landmark ? `Near ${s.landmark}` : "Pinned on the map"} · <span title={formatWhen(s.seen_at)}>seen {timeAgo(s.seen_at)}</span>
            </small>
          </div>
          {isNew && <span className="al-new">New</span>}
          {sc.status !== "stolen" && <span className="badge">Recovered</span>}
        </div>

        <p className="al-said">
          <span className="muted">The spotter said: </span>
          {said.length ? said.join(" · ") : <span className="muted">no details</span>}
          {s.notes && <i> “{s.notes}”</i>}
        </p>
        <div className="reasons">
          {n.reasons.map((r) => <span key={r} className={reasonClass(r)}>{r}</span>)}
        </div>

        <MatchActions scooterId={sc.id} sightingId={s.id} verdict={verdict} scooterStatus={sc.status} onAnswer={setVerdict} onRecovered={onRecovered} />
      </div>
    </article>
  );
}

function Photo({ photos, color }) {
  if (photos.length > 0) {
    return (
      <a className="al-photo" href={photoUrl(photos[0].url)} target="_blank" rel="noreferrer" title="Open photo">
        <img src={photoUrl(photos[0].url)} alt={photos[0].label ?? "Reported scooter"} />
        {photos.length > 1 && <span>+{photos.length - 1}</span>}
      </a>
    );
  }
  const swatch = COLORS.find((c) => c.value === color)?.swatch ?? "var(--line)";
  return <div className="al-photo swatch" style={{ background: swatch }}>🛴</div>;
}
