"""Feature 3: score how likely a sighting is a given stolen scooter.

Deliberately simple and free (no APIs, no ML libraries):

1. Serial number: if the stolen scooter's serial appears in the serial the
   spotter typed or in their notes (ignoring dashes, spaces and case), it's a
   "serial" match and always ranks first.
2. Otherwise a 0-99 score from five parts:
   - brand:  +BRAND_POINTS same, -20 different, 0 if the spotter wasn't sure
   - color:  +COLOR_POINTS same, -20 different, 0 if the spotter wasn't sure
   - text:   up to +TEXT_POINTS for how similar the descriptions are. Both sides
             are turned into words (owner's marks/model vs. spotter's features/notes),
             synonyms are merged ("decal" -> "sticker"), and we compare them
             with TF-IDF cosine similarity, so rare words like "duck" count
             more than common ones like "scooter". That's averaged with the
             share of the owner's details the spotter mentioned.
   - place:  up to +PLACE_POINTS when it's seen near where the owner says it was
             stolen, halving for every PLACE_HALF_KM farther (never below 1, since
             stolen scooters get ridden away). Half the points if there's no pin.
   - time:   up to +TIME_POINTS when it's seen soon after the theft, halving every
             TIME_HALF_HOURS. -15 instead if it was seen before it was stolen.

python -m app.match_eval measures how well these weights work; run it after changing them.
"""

import math
import re
from collections import Counter
from datetime import datetime, timezone

BRAND_POINTS = 20
COLOR_POINTS = 20
TEXT_POINTS = 40
PLACE_POINTS = 10
PLACE_HALF_KM = 1.0
TIME_POINTS = 10
TIME_HALF_HOURS = 48
MISMATCH_PENALTY = 20
BEFORE_STOLEN_PENALTY = 15

TIERS = [(60, "strong"), (30, "possible"), (0, "weak")]

STOPWORDS = set("""
a an and are as at be by for from has have in is it its of on or that the this to was
were with near there their very just looks look like one some my your i we our
""".split())

# Words that mean the same thing for our purposes all become one word.
SYNONYMS = {
    "decal": "sticker", "label": "sticker", "logo": "sticker",
    "scratch": "scratch", "scuff": "scratch", "scrape": "scratch",
    "dent": "damage", "bent": "damage", "broken": "damage", "crack": "damage", "damaged": "damage",
    "grey": "gray", "silver": "gray",
    "crate": "basket", "bag": "basket",
    "holder": "mount", "phone": "mount",
    "headlight": "light", "led": "light", "lights": "light",
    "handlebar": "handle", "grip": "handle", "handle": "handle",
    "floorboard": "deck", "board": "deck", "platform": "deck",
    "illinois": "illini", "uiuc": "illini",
    "fender": "fender", "mudguard": "fender",
}


def stem(word):
    """Very rough stemming so "stickers"/"sticker", "scratched"/"scratches" line up."""
    for suffix in ("ing", "ed", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            word = word[: -len(suffix)]
            break
    return word


def words(text):
    out = []
    for raw in re.findall(r"[a-z]+", (text or "").lower()):
        if raw in STOPWORDS or len(raw) < 3:
            continue
        word = SYNONYMS.get(raw) or SYNONYMS.get(stem(raw)) or stem(raw)
        out.append(word)
    return out


def normalize_serial(text):
    return re.sub(r"[^A-Z0-9]", "", (text or "").upper())


def scooter_text(s):
    return " ".join(filter(None, [s.get("model"), s.get("marks")]))


def sighting_text(s):
    return " ".join(filter(None, [" ".join(s.get("features") or []), s.get("notes")]))


class TextIndex:
    """TF-IDF over every description we're comparing, so rare words weigh more."""

    def __init__(self, texts):
        docs = [set(words(t)) for t in texts]
        n = len(docs) or 1
        df = Counter(w for d in docs for w in d)
        self.idf = {w: math.log((1 + n) / (1 + c)) + 1 for w, c in df.items()}

    def vector(self, text):
        counts = Counter(words(text))
        return {w: c * self.idf.get(w, 1.0) for w, c in counts.items()}

    @staticmethod
    def cosine(a, b):
        dot = sum(a[w] * b[w] for w in a.keys() & b.keys())
        if not dot:
            return 0.0
        return dot / (math.sqrt(sum(v * v for v in a.values())) * math.sqrt(sum(v * v for v in b.values())))


def build_index(scooters, sightings):
    return TextIndex([scooter_text(s) for s in scooters] + [sighting_text(s) for s in sightings])


# --- place and time ----------------------------------------------------------

def to_utc(text):
    """Both "2026-10-17 18:00:00" (SQLite, UTC) and ISO times like "2026-10-17T18:00:00+00:00"."""
    when = datetime.fromisoformat(text.replace(" ", "T").replace("Z", "+00:00"))
    return when.astimezone(timezone.utc) if when.tzinfo else when.replace(tzinfo=timezone.utc)


def hours_after_theft(scooter, sighting):
    """Hours from the theft to the sighting (negative = seen before it was stolen), or None if unknown."""
    if not scooter.get("stolen_at") or not sighting.get("seen_at"):
        return None
    return (to_utc(sighting["seen_at"]) - to_utc(scooter["stolen_at"])).total_seconds() / 3600


def seen_before_theft(scooter, sighting):
    hours = hours_after_theft(scooter, sighting)
    return hours is not None and hours < 0


def km_between(lat1, lng1, lat2, lng2):
    """Straight-line distance. Flat-map math is plenty for one campus."""
    north = (lat2 - lat1) * 111.32
    east = (lng2 - lng1) * 111.32 * math.cos(math.radians((lat1 + lat2) / 2))
    return math.hypot(north, east)


def place_reason(km):
    if km < 0.05:
        return "Seen right where it was stolen"
    distance = f"{round(km * 20) * 50} m" if km < 1 else f"{km:.1f} km"
    return f"Seen {distance} from where it was stolen"


def hours_text(hours):
    if hours < 1:
        return "within an hour"
    if hours < 48:
        return f"{round(hours)} h"
    return f"{round(hours / 24)} days"


# --- scoring -----------------------------------------------------------------

def compare(scooter, sighting, index):
    """Return {score, tier, reasons, shared_words} for one stolen scooter vs one sighting."""
    reasons = []

    serial = normalize_serial(scooter.get("serial_number"))
    # Checked separately so the end of one field and the start of the other can't combine into a serial.
    seen = [normalize_serial(sighting.get(field)) for field in ("serial_number", "notes")]
    if len(serial) >= 5 and any(serial in text for text in seen):
        return {"score": 100, "tier": "serial", "reasons": ["Serial number matches"], "shared_words": []}

    score = 0
    for field, points, label in (("brand", BRAND_POINTS, "brand"), ("color", COLOR_POINTS, "color")):
        said = sighting.get(field)
        if not said or said == "unsure":
            reasons.append(f"Spotter wasn't sure of the {label}")
        elif said == scooter[field]:
            score += points
            reasons.append(f"Same {label}")
        else:
            score -= MISMATCH_PENALTY
            reasons.append(f"Different {label} ({said})")

    a, b = index.vector(scooter_text(scooter)), index.vector(sighting_text(sighting))
    shared = sorted(a.keys() & b.keys(), key=lambda w: -index.idf.get(w, 0))
    # Cosine alone favors very short sightings ("phone mount" vs. a long owner description),
    # so blend it with how many of the owner's details the spotter actually mentioned.
    coverage = len(shared) / len(a) if a else 0
    similarity = (index.cosine(a, b) + coverage) / 2
    if similarity > 0:
        score += round(similarity * TEXT_POINTS)
        reasons.append(f"Description {round(similarity * 100)}% similar")

    if scooter.get("stolen_lat") is not None and sighting.get("lat") is not None:
        km = km_between(scooter["stolen_lat"], scooter["stolen_lng"], sighting["lat"], sighting["lng"])
        score += max(1, round(PLACE_POINTS * 0.5 ** (km / PLACE_HALF_KM)))
        reasons.append(place_reason(km))
    else:
        score += round(PLACE_POINTS / 2)  # no pin: don't punish owners who weren't sure where

    hours = hours_after_theft(scooter, sighting)
    if hours is not None and hours < 0:
        score -= BEFORE_STOLEN_PENALTY
        reasons.append("Seen before it was reported stolen")
    elif hours is not None:
        score += round(TIME_POINTS * 0.5 ** (hours / TIME_HALF_HOURS))
        reasons.append(f"Seen {hours_text(hours)} after it was stolen")

    score = max(0, min(99, score))
    tier = next(name for cutoff, name in TIERS if score >= cutoff)
    return {"score": score, "tier": tier, "reasons": reasons, "shared_words": shared}


def rank(scooters, sightings, index=None):
    """For each stolen scooter, every sighting ranked best first (serial matches on top).

    Pass `index` (from build_index) to weigh words over a bigger set than these scooters,
    so the same pair always gets the same score on every page and in alerts.
    """
    index = index or build_index(scooters, sightings)
    results = []
    for scooter in scooters:
        matches = [{"sighting": s, **compare(scooter, s, index)} for s in sightings]
        matches.sort(key=lambda m: m["sighting"]["seen_at"] or "", reverse=True)  # ties: newest first
        matches.sort(key=lambda m: (m["tier"] != "serial", -m["score"]))
        results.append({"scooter": scooter, "matches": matches})
    # Scooters with the most promising sighting first.
    best = lambda r: (r["matches"][0]["score"] if r["matches"] else -1)
    results.sort(key=best, reverse=True)
    return results
