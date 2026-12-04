"""Match alerts: tell owners when a report looks like their stolen scooter.

When a sighting is reported (routers/sightings.py) or a scooter is marked stolen
(routers/scooters.py), the new pairs are scored with app/matching.py, the same
code the Possible Matches page uses. Every pair that reaches the owner's alert
level becomes one notification, never two for the same pair.

Owners answer "This is mine" or "Not mine". Those answers hide wrong matches,
give the spotter bonus points (routers/points.py), and are kept as training
data for the scoring.

Never alerted: reports from before the theft, the owner's own reports,
recovered scooters, and pairs the owner already said aren't theirs.
"""

import json
import logging
import sqlite3
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..auth import get_current_user
from ..db import get_db, run_schema
from ..matching import build_index, compare, seen_before_theft

router = APIRouter(tags=["alerts"])
log = logging.getLogger(__name__)

# The alert levels owners pick from in Settings: name -> (label, score needed). None = no alerts.
LEVELS = {
    "near_certain": ("Near-certain", 85),
    "normal": ("Normal", 70),
    "strong": ("Every strong match", 60),
    "off": ("Off", None),
}
DEFAULT_LEVEL = "normal"
LOOKBACK_DAYS = 7   # when a scooter is marked stolen (or the level changes), reports this recent are checked
LIST_LIMIT = 50


def init_tables():
    run_schema("""
        CREATE TABLE IF NOT EXISTS notifications (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            owner_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            scooter_id  INTEGER NOT NULL REFERENCES scooters(id) ON DELETE CASCADE,
            sighting_id INTEGER NOT NULL REFERENCES sightings(id) ON DELETE CASCADE,
            score       INTEGER NOT NULL,
            reasons     TEXT NOT NULL DEFAULT '[]',  -- JSON list: why it matched, when the alert was made
            created_at  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            read_at     TEXT,
            UNIQUE (scooter_id, sighting_id)
        );
        CREATE INDEX IF NOT EXISTS notifications_owner ON notifications (owner_id, read_at);
        -- The owner's answer for one pair. Also the training data for the scoring.
        CREATE TABLE IF NOT EXISTS match_feedback (
            scooter_id  INTEGER NOT NULL REFERENCES scooters(id) ON DELETE CASCADE,
            sighting_id INTEGER NOT NULL REFERENCES sightings(id) ON DELETE CASCADE,
            verdict     TEXT NOT NULL CHECK (verdict IN ('mine', 'not_mine')),
            score       INTEGER,  -- what the scoring said when the owner answered
            created_at  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (scooter_id, sighting_id)
        );
        CREATE TABLE IF NOT EXISTS alert_settings (
            user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
            level   TEXT NOT NULL
        );
    """)


# --- loading -----------------------------------------------------------------

def load_stolen(db):
    return [dict(row) for row in db.execute("SELECT * FROM scooters WHERE status = 'stolen'")]


def load_sightings(db, where="", args=()):
    sightings = []
    for row in db.execute(f"SELECT * FROM sightings {where}", args):
        sighting = dict(row)
        sighting["features"] = json.loads(sighting["features"] or "[]")
        sightings.append(sighting)
    return sightings


def recent_sightings(db):
    since = datetime.now(timezone.utc) - timedelta(days=LOOKBACK_DAYS)
    # seen_at is always stored as UTC ISO text, so text comparison works
    return load_sightings(db, "WHERE seen_at >= ?", (since.isoformat(timespec="seconds"),))


def level_of(db, user_id):
    row = db.execute("SELECT level FROM alert_settings WHERE user_id = ?", (user_id,)).fetchone()
    return row["level"] if row and row["level"] in LEVELS else DEFAULT_LEVEL


# --- creating alerts -----------------------------------------------------------

def alert_owners(db, scooters, sightings):
    """Make a notification for every (stolen scooter, sighting) pair at or above its owner's level.

    Words are weighed over every stolen scooter and every report, like the Possible
    Matches page, so an alert shows the same score the owner sees there.
    """
    if not scooters or not sightings:
        return 0
    index = build_index(load_stolen(db), load_sightings(db))
    not_mine = {
        (row["scooter_id"], row["sighting_id"])
        for row in db.execute("SELECT scooter_id, sighting_id FROM match_feedback WHERE verdict = 'not_mine'")
    }
    created = 0
    for scooter in scooters:
        cutoff = LEVELS[level_of(db, scooter["owner_id"])][1]
        if cutoff is None or scooter["status"] != "stolen":
            continue
        for sighting in sightings:
            if (sighting["reporter_id"] == scooter["owner_id"] or seen_before_theft(scooter, sighting)
                    or (scooter["id"], sighting["id"]) in not_mine):
                continue
            result = compare(scooter, sighting, index)
            if result["score"] >= cutoff:
                created += db.execute(
                    "INSERT OR IGNORE INTO notifications (owner_id, scooter_id, sighting_id, score, reasons) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (scooter["owner_id"], scooter["id"], sighting["id"], result["score"], json.dumps(result["reasons"])),
                ).rowcount
    db.commit()
    return created


def on_new_sighting(db, sighting_id):
    """Right after a report is saved. A problem here is logged, never shown as a failed report."""
    try:
        alert_owners(db, load_stolen(db), load_sightings(db, "WHERE id = ?", (sighting_id,)))
    except Exception:
        log.exception("Couldn't check sighting %s for alerts", sighting_id)


def on_scooter_stolen(db, scooter_id):
    """Right after a scooter is marked stolen: check the last week of reports against it."""
    try:
        alert_owners(db, [s for s in load_stolen(db) if s["id"] == scooter_id], recent_sightings(db))
    except Exception:
        log.exception("Couldn't check scooter %s for alerts", scooter_id)


def check_recent(db):
    """Every stolen scooter against the last week of reports (used by seed_demo)."""
    return alert_owners(db, load_stolen(db), recent_sightings(db))


# --- notifications -------------------------------------------------------------

def utc_iso(sqlite_time):
    """SQLite's CURRENT_TIMESTAMP is UTC without a timezone; mark it so browsers convert it correctly."""
    return sqlite_time.replace(" ", "T") + "+00:00" if sqlite_time else None


def scooter_card(db, scooter_id):
    row = db.execute("SELECT id, brand, model, color, status FROM scooters WHERE id = ?", (scooter_id,)).fetchone()
    photo = db.execute(
        "SELECT filename FROM scooter_photos WHERE scooter_id = ? ORDER BY id LIMIT 1", (scooter_id,)
    ).fetchone()
    return {**dict(row), "photo": f"/scooters/photos/{photo['filename']}" if photo else None}


def sighting_card(db, sighting_id):
    """A sighting as owners may see it: never who reported it or the serial they typed."""
    row = db.execute(
        "SELECT id, lat, lng, landmark, seen_at, brand, color, features, situation, notes FROM sightings WHERE id = ?",
        (sighting_id,),
    ).fetchone()
    photos = db.execute(
        "SELECT filename, label FROM sighting_photos WHERE sighting_id = ? ORDER BY position", (sighting_id,)
    ).fetchall()
    return {
        **dict(row),
        "features": json.loads(row["features"] or "[]"),
        "photos": [{"url": f"/sightings/photos/{p['filename']}", "label": p["label"]} for p in photos],
    }


@router.get("/notifications")
def my_notifications(user=Depends(get_current_user), db: sqlite3.Connection = Depends(get_db)):
    rows = db.execute(
        """SELECT n.*, f.verdict FROM notifications n
           LEFT JOIN match_feedback f ON f.scooter_id = n.scooter_id AND f.sighting_id = n.sighting_id
           WHERE n.owner_id = ? ORDER BY n.created_at DESC, n.score DESC, n.id DESC LIMIT ?""",
        (user["id"], LIST_LIMIT),
    ).fetchall()
    return [
        {
            "id": row["id"],
            "score": row["score"],
            "reasons": json.loads(row["reasons"]),
            "created_at": utc_iso(row["created_at"]),
            "read": row["read_at"] is not None,
            "verdict": row["verdict"],
            "scooter": scooter_card(db, row["scooter_id"]),
            "sighting": sighting_card(db, row["sighting_id"]),
        }
        for row in rows
    ]


@router.get("/notifications/unread")
def unread_count(user=Depends(get_current_user), db: sqlite3.Connection = Depends(get_db)):
    count = db.execute(
        "SELECT COUNT(*) FROM notifications WHERE owner_id = ? AND read_at IS NULL", (user["id"],)
    ).fetchone()[0]
    return {"count": count}


@router.post("/notifications/read")
def mark_all_read(user=Depends(get_current_user), db: sqlite3.Connection = Depends(get_db)):
    db.execute(
        "UPDATE notifications SET read_at = CURRENT_TIMESTAMP WHERE owner_id = ? AND read_at IS NULL", (user["id"],)
    )
    db.commit()
    return {"ok": True}


# --- alert level ---------------------------------------------------------------

def settings_for(db, user_id):
    return {
        "level": level_of(db, user_id),
        "levels": [{"value": name, "label": label, "min_score": score} for name, (label, score) in LEVELS.items()],
    }


class AlertSettings(BaseModel):
    level: str


@router.get("/notifications/settings")
def get_settings(user=Depends(get_current_user), db: sqlite3.Connection = Depends(get_db)):
    return settings_for(db, user["id"])


@router.put("/notifications/settings")
def set_settings(body: AlertSettings, user=Depends(get_current_user), db: sqlite3.Connection = Depends(get_db)):
    if body.level not in LEVELS:
        raise HTTPException(400, "Unknown alert level")
    db.execute(
        "INSERT INTO alert_settings (user_id, level) VALUES (?, ?) "
        "ON CONFLICT (user_id) DO UPDATE SET level = excluded.level",
        (user["id"], body.level),
    )
    db.commit()
    # A more sensitive level also applies to the last week's reports, not just future ones.
    mine = [s for s in load_stolen(db) if s["owner_id"] == user["id"]]
    alert_owners(db, mine, recent_sightings(db))
    return settings_for(db, user["id"])


# --- "This is mine" / "Not mine" -----------------------------------------------

class Feedback(BaseModel):
    scooter_id: int
    sighting_id: int
    verdict: str | None  # "mine", "not_mine", or None to take an answer back


@router.post("/feedback")
def answer(body: Feedback, user=Depends(get_current_user), db: sqlite3.Connection = Depends(get_db)):
    scooter = db.execute(
        "SELECT * FROM scooters WHERE id = ? AND owner_id = ?", (body.scooter_id, user["id"])
    ).fetchone()
    if scooter is None:
        raise HTTPException(404, "Scooter not found")
    sighting = load_sightings(db, "WHERE id = ?", (body.sighting_id,))
    if not sighting:
        raise HTTPException(404, "Sighting not found")

    if body.verdict is None:
        db.execute(
            "DELETE FROM match_feedback WHERE scooter_id = ? AND sighting_id = ?", (body.scooter_id, body.sighting_id)
        )
    elif body.verdict in ("mine", "not_mine"):
        score = compare(dict(scooter), sighting[0], build_index(load_stolen(db), load_sightings(db)))["score"]
        db.execute(
            "INSERT INTO match_feedback (scooter_id, sighting_id, verdict, score) VALUES (?, ?, ?, ?) "
            "ON CONFLICT (scooter_id, sighting_id) DO UPDATE SET "
            "verdict = excluded.verdict, score = excluded.score, created_at = CURRENT_TIMESTAMP",
            (body.scooter_id, body.sighting_id, body.verdict, score),
        )
    else:
        raise HTTPException(400, "verdict must be 'mine', 'not_mine' or null")

    # Answering counts as reading the alert about it.
    db.execute(
        "UPDATE notifications SET read_at = COALESCE(read_at, CURRENT_TIMESTAMP) WHERE scooter_id = ? AND sighting_id = ?",
        (body.scooter_id, body.sighting_id),
    )
    db.commit()
    spotter_bonus = body.verdict == "mine" and sighting[0]["reporter_id"] != user["id"]
    return {"verdict": body.verdict, "spotter_bonus": spotter_bonus}
