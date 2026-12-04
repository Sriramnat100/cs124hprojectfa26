"""Match test: measure how well app/matching.py picks out stolen scooters.

Run it with `python -m app.match_eval` (see __main__.py). It never touches the database.

- demo_cases.py: the demo data from seed_demo.py, with the right answers written down
- generate.py:   a made-up campus with realistic reports, also with the right answers
- evaluate.py:   scores every pair with the real matching code and counts right/wrong alerts
"""
