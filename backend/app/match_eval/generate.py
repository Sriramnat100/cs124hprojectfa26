"""Made-up but realistic test data for the match test.

We invent a campus full of scooters. Some get stolen, and spotters report
scooters the way real people do: often unsure of the brand, sometimes mixing up
black and gray, mentioning a mark or two in their own words, almost never
reading the serial number. Most reports are of scooters that were never stolen,
including plenty of black Segways that look a lot like a stolen one.

Every report knows which scooter it really shows ("truth"), so we can check the
matching's answers. The same seed always gives the same data.
"""

import math
import random
from datetime import datetime, timedelta, timezone

NOW = datetime(2026, 11, 1, 12, 0, tzinfo=timezone.utc)

# How common each brand and color is on campus (rough guesses, used as weights).
BRANDS = {"segway": 35, "xiaomi": 20, "gotrax": 20, "hiboy": 10, "apollo": 5, "other": 10}
MODELS = {
    "segway": ["Ninebot Max G30", "Ninebot ES2", "Ninebot F40"],
    "xiaomi": ["Mi Pro 2", "Mi Essential", "Mi 3"],
    "gotrax": ["G4", "XR Elite", "GXL V2"],
    "hiboy": ["S2", "S2 Pro", "Max V2"],
    "apollo": ["City", "Air"],
    "other": [""],
}
COLORS = {"black": 45, "gray": 15, "white": 12, "blue": 10, "red": 8, "green": 5, "other": 5}
# The color a spotter might say instead (bad light, seen from far away).
MIXUPS = {"black": "gray", "gray": "black", "white": "gray", "blue": "black", "red": "other", "green": "gray", "other": "black"}

# Siebel, Grainger, ECEB, Union, ISR, Main Library, Krannert (same as the Report page)
LANDMARKS = [(40.1138, -88.2249), (40.1125, -88.2269), (40.115, -88.228), (40.1092, -88.2272),
             (40.1071, -88.2205), (40.1047, -88.229), (40.108, -88.2224)]

TINTS = ["orange", "yellow", "white", "pink", "purple", "blue", "green", "red"]
STICKERS = ["Illini", "rubber duck", "NASA", "Pikachu", "skull", "rainbow", "cat", "smiley face", "Chicago flag", "band"]
SPOTS = ["stem", "deck", "front fender", "rear fender"]
FILLER = ["locked to the rack", "been here a few days", "looks abandoned", "parked by the door",
          "kickstand down", "next to the bike rack"]


# Each kind of mark returns (how the owner describes it, the Report form checkbox or None, ways a spotter might say it).
def _sticker(rng):
    kind, tint, spot = rng.choice(STICKERS), rng.choice(TINTS), rng.choice(SPOTS)
    return (f"{tint} {kind} sticker on the {spot}", "sticker",
            [f"{kind} sticker", f"{tint} sticker on the {spot}", f"decal on the {spot}", f"{tint} {kind} decal"])


def _scratches(rng):
    part = rng.choice(["deck", "stem", "front fender", "handlebar"])
    return f"scratches on the {part}", "scratches", [f"scratched {part}", f"scuffs on the {part}", "lots of scratches"]


def _basket(rng):
    tint = rng.choice(["black", "white", "wicker", "gray"])
    return f"{tint} basket on the front", "basket", ["basket on the front", f"{tint} basket", "crate on the front"]


def _phone_mount(rng):
    return "phone mount on the handlebar", "phone mount", ["phone holder on the handlebar", "phone mount"]


def _damage(rng):
    adj, thing = rng.choice([("cracked", "rear fender"), ("cracked", "front fender"), ("bent", "kickstand"),
                             ("broken", "headlight"), ("dented", "deck")])
    return f"{adj} {thing}", "damaged", [f"broken {thing}", f"{thing} is damaged", f"{adj} {thing}"]


def _bell(rng):
    tint = rng.choice(TINTS)
    return f"{tint} bell on the left handle", "bell", ["has a bell", f"{tint} bell"]


def _lights(rng):
    tint = rng.choice(["green", "blue", "purple", "red", "rainbow"])
    return f"{tint} LED lights under the deck", "lights", [f"{tint} lights underneath", f"{tint} LEDs", "lights under the deck"]


def _tape(rng):
    tint = rng.choice(TINTS)
    return f"{tint} tape wrapped around the handlebar", None, [f"{tint} tape on the handle", "taped handlebar"]


def _grips(rng):
    return "mismatched handle grips", None, ["grips don't match", "different colored grips"]


def _stripe(rng):
    tint = rng.choice(TINTS)
    return f"{tint} stripe down the stem", None, [f"{tint} stripe on the stem", "striped stem"]


def _writing(rng):
    return "name written on the deck in marker", None, ["something written on the deck", "marker writing on the deck"]


MARK_KINDS = [_sticker, _scratches, _basket, _phone_mount, _damage, _bell, _lights, _tape, _grips, _stripe, _writing]


def _pick(rng, weights):
    return rng.choices(list(weights), list(weights.values()))[0]


def _near(rng, lat, lng, meters):
    """A point about `meters` away in a random direction."""
    bearing = rng.uniform(0, 2 * math.pi)
    return (lat + meters * math.cos(bearing) / 111_320,
            lng + meters * math.sin(bearing) / (111_320 * math.cos(math.radians(lat))))


def _scooter(rng, sid):
    """A scooter as its owner would register it, plus its marks (for spotters to notice)."""
    brand = _pick(rng, BRANDS)
    marks = [kind(rng) for kind in rng.sample(MARK_KINDS, rng.choices([1, 2, 3], [4, 4, 2])[0])]
    text = ", ".join(owner for owner, _, _ in marks)
    scooter = {
        "id": sid, "brand": brand, "model": rng.choice(MODELS[brand]), "color": _pick(rng, COLORS),
        "serial_number": f"{brand[:3].upper()}-{rng.randint(10000, 99999)}" if rng.random() < 0.6 else None,
        "marks": text[0].upper() + text[1:], "status": "stolen",
    }
    return scooter, marks


def _report(rng, rid, scooter, marks, seen_at, lat, lng, truth):
    """What a spotter would type about this scooter."""
    r = rng.random()
    if r < 0.70:
        brand = scooter["brand"]
    elif r < 0.95:
        brand = "unsure"
    else:
        brand = rng.choice([b for b in BRANDS if b != scooter["brand"]])
    r = rng.random()
    color = scooter["color"] if r < 0.80 else MIXUPS[scooter["color"]] if r < 0.90 else "unsure"

    features, notes = set(), []
    for _, checkbox, phrases in marks:
        if rng.random() < 0.6:  # noticed this mark
            if checkbox and rng.random() < 0.7:
                features.add(checkbox)
            if rng.random() < 0.5:
                notes.append(rng.choice(phrases))
    if rng.random() < 0.2:
        notes.append(rng.choice(FILLER))
    serial = scooter["serial_number"] if scooter["serial_number"] and rng.random() < 0.05 else None

    return {
        "id": rid, "brand": brand, "color": color, "features": sorted(features), "notes": ", ".join(notes) or None,
        "serial_number": serial, "seen_at": seen_at.isoformat(timespec="seconds"), "lat": lat, "lng": lng,
        "truth": truth,
    }


def _ridden_distance(rng):
    """How far from where it was stolen a stolen scooter gets seen (meters). Some get ridden far."""
    r = rng.random()
    if r < 0.5:
        return rng.uniform(0, 500)
    if r < 0.8:
        return rng.uniform(500, 1500)
    return rng.uniform(1500, 4000)


def cases(seed=124, stolen=60, others=400):
    """Return (stolen scooters, reports). `others` = reports of scooters that were never stolen."""
    rng = random.Random(seed)
    scooters, reports = [], []

    for sid in range(1, stolen + 1):
        scooter, marks = _scooter(rng, sid)
        stolen_at = NOW - timedelta(hours=rng.uniform(12, 240))
        scooter["stolen_at"] = stolen_at.strftime("%Y-%m-%d %H:%M:%S")
        # Where it was stolen (not used by the scoring yet; ready for the "where was it stolen" pin).
        scooter["stolen_lat"], scooter["stolen_lng"] = _near(rng, *rng.choice(LANDMARKS), rng.uniform(0, 300))
        scooters.append(scooter)

        hours_since = (NOW - stolen_at).total_seconds() / 3600
        for _ in range(rng.choices([0, 1, 2, 3], [15, 40, 30, 15])[0]):
            delay = rng.expovariate(1 / 36)  # most reports come in the first day or two
            if delay > hours_since:
                delay = rng.uniform(0, hours_since)
            lat, lng = _near(rng, scooter["stolen_lat"], scooter["stolen_lng"], _ridden_distance(rng))
            reports.append(_report(rng, len(reports) + 1, scooter, marks, stolen_at + timedelta(hours=delay),
                                   lat, lng, truth=sid))

    for _ in range(others):
        scooter, marks = _scooter(rng, None)
        seen_at = NOW - timedelta(hours=rng.uniform(0, 288))
        lat, lng = _near(rng, *rng.choice(LANDMARKS), rng.uniform(0, 800))
        reports.append(_report(rng, len(reports) + 1, scooter, marks, seen_at, lat, lng, truth=None))

    return scooters, reports
