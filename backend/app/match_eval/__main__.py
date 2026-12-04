"""Match test: how well does app/matching.py pick out stolen scooters?

Run from the backend folder (venv active):

    python -m app.match_eval              # demo set + generated set (seed 124)
    python -m app.match_eval --seed 7     # a different made-up campus

For each alert sensitivity it shows how many true matches would alert and how
many wrong alerts owners would get. Nothing touches the database. Run it before
and after changing the scoring to see whether the change helped.
"""

import argparse

from . import demo_cases, generate
from .evaluate import DEFAULT_LEVEL, LEVELS, score_pairs, summarize


def pct(a, b):
    return f"{round(100 * a / b)}%" if b else "-"


def table(title, pairs):
    print(f"\n{title}")
    print(f"  {'Alert level':<30}{'Caught':<15}{'Owners alerted':<17}{'Wrong alerts':<14}Wrong per owner")
    for name, cutoff in LEVELS:
        s = summarize(pairs, cutoff)
        label = f"{name} ({cutoff}+)" + (" *" if name == DEFAULT_LEVEL else "")
        caught = f"{s['caught']}/{s['total']} ({pct(s['caught'], s['total'])})"
        owners = f"{s['owners_alerted']}/{s['owners']}"
        per_owner = f"{s['wrong'] / s['stolen']:.2f}" if s["stolen"] else "-"
        print(f"  {label:<30}{caught:<15}{owners:<17}{s['wrong']:<14}{per_owner}")


def short(text, n=70):
    text = text or ""
    return text if len(text) <= n else text[: n - 1] + "…"


def show(pair):
    s, k = pair["scooter"], pair["sighting"]
    said = ", ".join(filter(None, [k["brand"], k["color"], " + ".join(k["features"])]))
    print(f"  {pair['score']:>3}  owner:  {s['brand']} {s['color']}, \"{short(s['marks'])}\"")
    print(f"       report: {said}, \"{short(k['notes'])}\"")
    print(f"       why:    {'; '.join(pair['reasons'])}")


def examples(pairs, cutoff, n=3):
    misses = sorted((p for p in pairs if p["correct"] and p["score"] < cutoff), key=lambda p: p["score"])[:n]
    wrong = sorted((p for p in pairs if not p["correct"] and p["score"] >= cutoff), key=lambda p: -p["score"])[:n]
    print(f"\nLowest-scoring true matches (missed at {cutoff}+):")
    for p in misses:
        show(p)
    print(f"\nHighest-scoring wrong matches (wrong alerts at {cutoff}+):")
    for p in wrong or []:
        show(p)
    if not wrong:
        print("  none")


def main():
    parser = argparse.ArgumentParser(description="Measure how well the matching finds stolen scooters.")
    parser.add_argument("--seed", type=int, default=124, help="which made-up campus to generate (default 124)")
    parser.add_argument("--stolen", type=int, default=60, help="stolen scooters in the generated set (default 60)")
    parser.add_argument("--others", type=int, default=400, help="reports of never-stolen scooters (default 400)")
    args = parser.parse_args()

    demo_scooters, demo_reports = demo_cases.cases()
    gen_scooters, gen_reports = generate.cases(args.seed, args.stolen, args.others)
    demo, gen = score_pairs(demo_scooters, demo_reports), score_pairs(gen_scooters, gen_reports)

    print("Match test for app/matching.py (no database used)")
    print(f"  Demo set:      {len(demo_scooters)} stolen scooters, {len(demo_reports)} reports")
    print(f"  Generated set: {len(gen_scooters)} stolen scooters, {len(gen_reports)} reports (seed {args.seed})")
    print("\n  Caught = true matches that would alert. Owners alerted = stolen scooters that got at least")
    print("  one right alert. Wrong alerts = alerts about the wrong scooter, in total and per owner")
    print("  (the generated set is about 12 days of reports). * = the default for new owners.")
    print("  Reports from before a theft never alert.")

    table("Demo set", demo)
    table("Generated set", gen)
    examples(gen, dict(LEVELS)[DEFAULT_LEVEL])


if __name__ == "__main__":
    main()
