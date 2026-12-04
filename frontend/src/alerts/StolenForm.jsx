import { useEffect, useState } from "react";
import "leaflet/dist/leaflet.css";
import { MapContainer, Marker, TileLayer, useMap, useMapEvents } from "react-leaflet";
import { CAMPUS_CENTER, LANDMARKS } from "../sighting/constants.js";
import { nearestLandmark } from "../sighting/helpers.js";
import { pinIcon } from "../sighting/pinIcon.js";
import "../sighting/sighting.css";
import "./alerts.css";

const MAX_DAYS_BACK = 30; // same limit as the backend

// "2026-11-09T14:05" in local time, the format <input type="datetime-local"> uses.
function localInputValue(date) {
  const pad = (n) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

function ClickToPlace({ onPick }) {
  useMapEvents({ click: (e) => onPick(e.latlng) });
  return null;
}

// Move the map to a building picked from the buttons (not on clicks, to avoid jumps).
function FlyTo({ target }) {
  const map = useMap();
  useEffect(() => {
    if (target) map.flyTo([target.lat, target.lng], Math.max(map.getZoom(), 17), { duration: 0.6 });
  }, [target, map]);
  return null;
}

// Asked when marking a scooter stolen. Both questions are optional: reports close to
// where and when the owner last saw it score higher (backend/app/matching.py).
export default function StolenForm({ busy, onSubmit, onCancel }) {
  const [loc, setLoc] = useState(null);
  const [flyTarget, setFlyTarget] = useState(null);
  const [earlier, setEarlier] = useState(false);
  const [time, setTime] = useState(() => localInputValue(new Date()));

  const now = new Date();
  const picked = earlier && time ? new Date(time) : null;
  const badTime = picked && (picked > now || picked < new Date(now - MAX_DAYS_BACK * 864e5));
  const place = (latlng) => setLoc({ lat: Number(latlng.lat.toFixed(6)), lng: Number(latlng.lng.toFixed(6)) });
  const landmark = loc && nearestLandmark(loc);

  function submit() {
    onSubmit({
      lat: loc?.lat ?? null,
      lng: loc?.lng ?? null,
      last_seen: picked ? picked.toISOString() : "",
    });
  }

  return (
    <div className="sf">
      <div>
        <h2>Report it stolen</h2>
        <p className="muted">
          Both questions are optional, but they help: reports close to where and when you last saw it score higher.
          We'll also check the last week of reports and alert you about any that look like it.
        </p>
      </div>

      <div className="sf-field">
        <span className="sf-label">Where did you last see it?</span>
        <MapContainer center={CAMPUS_CENTER} zoom={15} className="sf-map">
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
            url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
          />
          <ClickToPlace onPick={place} />
          <FlyTo target={flyTarget} />
          {loc && (
            <Marker position={[loc.lat, loc.lng]} icon={pinIcon} draggable eventHandlers={{ dragend: (e) => place(e.target.getLatLng()) }} />
          )}
        </MapContainer>
        <div className="sg-chips">
          {LANDMARKS.map((l) => (
            <button key={l.name} type="button" className={`sg-chip ${landmark === l.name ? "on" : ""}`} onClick={() => { setLoc({ lat: l.lat, lng: l.lng }); setFlyTarget({ lat: l.lat, lng: l.lng }); }}>
              {l.name}
            </button>
          ))}
        </div>
        <p className="sf-loc">
          {loc ? (
            <>📍 {landmark ? <>Near <b>{landmark}</b></> : <b>Custom spot</b>} · <button type="button" className="link" onClick={() => setLoc(null)}>Not sure, remove pin</button></>
          ) : (
            <span className="muted">Click the map or pick a building. Skip it if you're not sure.</span>
          )}
        </p>
      </div>

      <div className="sf-field">
        <span className="sf-label">When did you last see it?</span>
        <label className="sf-radio"><input type="radio" checked={!earlier} onChange={() => setEarlier(false)} /> Just now</label>
        <label className="sf-radio">
          <input type="radio" checked={earlier} onChange={() => setEarlier(true)} /> Earlier:
          <input type="datetime-local" value={time} max={localInputValue(now)} min={localInputValue(new Date(now - MAX_DAYS_BACK * 864e5))}
            onChange={(e) => { setTime(e.target.value); setEarlier(true); }} aria-label="When you last saw it" />
        </label>
        {badTime && <p className="error">Pick a time in the last {MAX_DAYS_BACK} days, not in the future.</p>}
      </div>

      <div className="sf-actions">
        <button type="button" className="danger" onClick={submit} disabled={busy || badTime}>🚨 Report stolen</button>
        <button type="button" className="secondary" onClick={onCancel} disabled={busy}>Cancel</button>
      </div>
    </div>
  );
}
