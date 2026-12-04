"""Feature 3: rank sightings against the logged-in owner's stolen scooters.

Owners only see their own scooters here. Sightings come from everyone, but
without who reported them or the serial the spotter typed, like the sightings map.
Words are weighed over every stolen scooter, so each score is exactly the one in
the owner's alerts (routers/alerts.py). Sightings the owner said aren't theirs
are left out; ones they confirmed come back with verdict "mine".
"""

import sqlite3

from fastapi import APIRouter, Depends

from ..auth import get_current_user
from ..db import get_db
from ..matching import build_index, rank
from .alerts import load_sightings, load_stolen

router = APIRouter(prefix="/matches", tags=["matches"])


def init_tables():
    pass  # no tables of its own: it reads scooters, sightings and match_feedback


def photos(db, table, key, owner_id, url_prefix):
    rows = db.execute(f"SELECT filename FROM {table} WHERE {key} = ? ORDER BY id", (owner_id,)).fetchall()
    return [f"{url_prefix}/{r['filename']}" for r in rows]


@router.get("")
def my_matches(user=Depends(get_current_user), db: sqlite3.Connection = Depends(get_db)):
    stolen = load_stolen(db)
    scooters = sorted((s for s in stolen if s["owner_id"] == user["id"]), key=lambda s: s["stolen_at"] or "", reverse=True)
    for scooter in scooters:
        scooter["photos"] = photos(db, "scooter_photos", "scooter_id", scooter["id"], "/scooters/photos")

    sightings = load_sightings(db, "ORDER BY seen_at DESC")
    for sighting in sightings:
        sighting["photos"] = photos(db, "sighting_photos", "sighting_id", sighting["id"], "/sightings/photos")
    index = build_index(stolen, sightings)

    answers = {
        (row["scooter_id"], row["sighting_id"]): row["verdict"]
        for row in db.execute(
            "SELECT f.scooter_id, f.sighting_id, f.verdict FROM match_feedback f "
            "JOIN scooters s ON s.id = f.scooter_id WHERE s.owner_id = ?",
            (user["id"],),
        )
    }
    # Your own reports aren't evidence about your own scooter.
    others = [s for s in sightings if s["reporter_id"] != user["id"]]
    results = []
    for result in rank(scooters, others, index):
        matches = []
        for match in result["matches"]:
            verdict = answers.get((result["scooter"]["id"], match["sighting"]["id"]))
            if verdict != "not_mine":
                matches.append({**match, "verdict": verdict})
        results.append({"scooter": result["scooter"], "matches": matches})

    # Matching needed these, but owners shouldn't learn who reported a sighting,
    # or a serial number the spotter read off some other scooter.
    for sighting in others:
        del sighting["reporter_id"], sighting["serial_number"]
    return {"total_sightings": len(others), "results": results}
