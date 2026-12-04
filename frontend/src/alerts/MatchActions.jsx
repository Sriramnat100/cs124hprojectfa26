import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api.js";
import { alertsChanged } from "./useUnreadAlerts.js";
import "./alerts.css";

// "This is mine" / "Not mine" for one (stolen scooter, sighting) pair, used on the
// alerts page and on Possible Matches. Answers are saved as training data for the scoring.
//   mine     -> show it on the map, offer "Got it back?", and the spotter gets bonus points
//   not_mine -> hidden from now on (with an undo)
export default function MatchActions({ scooterId, sightingId, verdict: initial = null, scooterStatus, onAnswer, onRecovered }) {
  const [verdict, setVerdict] = useState(initial);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [recovered, setRecovered] = useState(scooterStatus && scooterStatus !== "stolen");
  const mapLink = `/view-sightings?sighting=${sightingId}`;

  async function run(action) {
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const answer = (next) => run(async () => {
    await api("/feedback", { method: "POST", body: { scooter_id: scooterId, sighting_id: sightingId, verdict: next } });
    setVerdict(next);
    onAnswer?.(next);
    alertsChanged();
  });

  const markRecovered = () => run(async () => {
    await api(`/scooters/${scooterId}/recovered`, { method: "POST" });
    setRecovered(true);
    onRecovered?.();
  });

  if (verdict === "not_mine") {
    return (
      <div className="ma ma-hidden">
        <span>Hidden. You said this isn't your scooter.</span>
        <button type="button" className="link" onClick={() => answer(null)} disabled={busy}>Undo</button>
        {error && <p className="error">{error}</p>}
      </div>
    );
  }

  if (verdict === "mine") {
    return (
      <div className="ma ma-mine">
        <p className="ma-thanks">
          <b>✓ You said this is your scooter.</b> The person who reported it gets bonus points as thanks
          (they never see who you are).
        </p>
        <div className="ma-row">
          <Link to={mapLink} className="ma-btn ghost">🗺️ View on map</Link>
          {recovered ? (
            <span className="ma-done">🎉 Marked as recovered. Alerts for it have stopped.</span>
          ) : (
            <button type="button" className="ma-btn" onClick={markRecovered} disabled={busy}>Got it back? Mark as recovered</button>
          )}
          <button type="button" className="link ma-undo" onClick={() => answer(null)} disabled={busy}>Undo</button>
        </div>
        {error && <p className="error">{error}</p>}
      </div>
    );
  }

  return (
    <div className="ma">
      <div className="ma-row">
        <button type="button" className="ma-btn" onClick={() => answer("mine")} disabled={busy}>✓ This is mine</button>
        <button type="button" className="ma-btn ghost" onClick={() => answer("not_mine")} disabled={busy}>✕ Not mine</button>
        <Link to={mapLink} className="ma-btn ghost">🗺️ View on map</Link>
      </div>
      {error && <p className="error">{error}</p>}
    </div>
  );
}
