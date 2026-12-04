"""The demo data (app/seed_demo.py) as a test with known answers.

seed_demo.py's comments say which report is meant to be which stolen scooter.
Here each report carries that answer as "truth" (None = none of the stolen scooters).
The data is copied, not imported, because importing seed_demo opens the database.
"""

from datetime import datetime, timedelta, timezone

NOW = datetime(2026, 11, 1, 12, 0, tzinfo=timezone.utc)

LANDMARKS = {
    "Siebel": (40.1138, -88.2249), "Grainger": (40.1125, -88.2269), "ECEB": (40.115, -88.228),
    "Union": (40.1092, -88.2272), "ISR": (40.1071, -88.2205), "Main Library": (40.1047, -88.229),
    "Krannert": (40.108, -88.2224),
}

# (id, brand, model, color, serial, marks, stolen how many hours ago). The demo's Apollo isn't stolen, so it's left out.
SCOOTERS = [
    (1, "segway", "Ninebot Max G30", "black", "SEG-G30-48213",
     "Orange Illini sticker on the stem, scratches on the front fender, phone mount on the handlebar", 48),
    (2, "xiaomi", "Mi Pro 2", "red", "XM-PRO2-77310",
     "White stripe down the stem, one gray replacement grip, small basket on the front", 72),
    (3, "gotrax", "G4", "blue", None,
     "Yellow rubber duck decal on the deck, bell on the handlebar", 24),
    (4, "hiboy", "S2", "white", "HB-S2-10094",
     "Cracked rear fender, green LED lights under the deck", 20),
]

# (truth, brand, color, features, landmark, seen how many hours ago, notes)
REPORTS = [
    (1, "unsure", "black", ["sticker"], "Grainger", 5, "Serial on the deck reads SEG-G30-48213"),
    (2, "xiaomi", "red", [], "Union", 9, "frame says xm pro2 77310"),
    (1, "segway", "black", ["sticker", "scratches"], "Siebel", 12, "Orange stickers on the stem and a scuffed fender"),
    (2, "xiaomi", "red", ["basket"], "Main Library", 24, "White stripe, the grips don't match"),
    (3, "gotrax", "blue", ["sticker", "bell"], "ISR", 6, "Little duck sticker on the deck"),
    (4, "hiboy", "white", ["damaged", "lights"], "ECEB", 3, "Rear fender is broken, green lights underneath"),
    (2, "unsure", "red", ["basket"], "Krannert", 30, None),
    (3, "unsure", "blue", [], "Union", 8, "Has a rubber duck on it"),
    (1, "segway", "black", ["phone mount"], "Grainger", 40, None),
    (1, "segway", "black", ["sticker"], "Siebel", 96, "Illini sticker on the stem"),  # seen before it was stolen
    (None, "apollo", "green", ["basket"], "Main Library", 15, "Clean scooter, looks brand new"),
    (None, "segway", "gray", [], "ECEB", 18, None),
    (None, "other", "white", ["bell"], "Krannert", 26, "Kids' scooter with a pink bell"),
]


def cases():
    """Return (stolen scooters, reports) in the same shape the matching code gets from the database."""
    scooters = [
        {"id": sid, "brand": brand, "model": model, "color": color, "serial_number": serial, "marks": marks,
         "status": "stolen", "stolen_at": (NOW - timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M:%S")}
        for sid, brand, model, color, serial, marks, hours in SCOOTERS
    ]
    reports = []
    for rid, (truth, brand, color, features, landmark, hours, notes) in enumerate(REPORTS, start=1):
        lat, lng = LANDMARKS[landmark]
        reports.append({
            "id": rid, "brand": brand, "color": color, "features": sorted(features), "notes": notes,
            "serial_number": None, "seen_at": (NOW - timedelta(hours=hours)).isoformat(timespec="seconds"),
            "lat": lat, "lng": lng, "landmark": landmark, "truth": truth,
        })
    return scooters, reports
