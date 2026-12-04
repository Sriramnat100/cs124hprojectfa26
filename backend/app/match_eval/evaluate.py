"""Score test reports with app/matching.py and count right and wrong alerts."""

from ..matching import rank, seen_before_theft
from ..routers import alerts

# The alert levels owners choose from in Settings: (name, score needed to send an alert).
LEVELS = [(name, score) for name, score in alerts.LEVELS.values() if score is not None]
DEFAULT_LEVEL = alerts.LEVELS[alerts.DEFAULT_LEVEL][0]


def score_pairs(scooters, sightings):
    """Every (stolen scooter, report) pair an alert check would look at, scored exactly as the app does.

    Reports from before the theft are left out, because alerts skip them whatever they score.
    """
    pairs = []
    for result in rank(scooters, sightings):
        scooter = result["scooter"]
        for match in result["matches"]:
            if seen_before_theft(scooter, match["sighting"]):
                continue
            pairs.append({**match, "scooter": scooter, "correct": match["sighting"].get("truth") == scooter["id"]})
    return pairs


def summarize(pairs, cutoff):
    """What owners would get if alerts went out for every pair scoring `cutoff` or more."""
    alerts = [p for p in pairs if p["score"] >= cutoff]
    right = [p for p in alerts if p["correct"]]
    should = [p for p in pairs if p["correct"]]
    return {
        "caught": len(right),                  # true matches that would alert
        "total": len(should),                  # true matches there were
        "wrong": len(alerts) - len(right),     # alerts about the wrong scooter
        "alerts": len(alerts),
        "owners_alerted": len({p["scooter"]["id"] for p in right}),  # stolen scooters with at least one right alert
        "owners": len({p["scooter"]["id"] for p in should}),          # stolen scooters that were actually seen
        "stolen": len({p["scooter"]["id"] for p in pairs}),           # every stolen scooter (each owner gets alerts)
    }
