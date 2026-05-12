# Fitness Tracker

Local-first running analysis app for Strava `.fit` exports.

Phase 1 focuses on running data:

- import `.fit` files manually
- parse the run locally
- derive a baseline pace-zone profile from the first imported run
- show time spent in each pace zone
- keep a local run history for future comparisons

## Why this shape

You do not have heart-rate data yet, so the first metric model uses pace zones. The parser already detects optional heart-rate data so future runs from a watch can add heart-rate zone analysis without changing the import path.

## Metrics currently tracked

- total elapsed time
- moving time
- distance
- average pace
- moving pace
- 1 km split pace
- split consistency
- elevation gain/loss when present
- cadence when present
- time and percentage in each pace zone

## Metrics worth adding next

- heart-rate zone time once HR data is available
- weekly mileage and weekly time
- best efforts by distance
- long-run progression
- pace at comparable effort
- workout volume for strength sessions
- recovery and load summaries

## Strava ingestion path

Current implementation: manual `.fit` upload.

Planned next path: direct Strava OAuth sync feeding the same normalized import pipeline.

## Gemini

Gemini is intentionally not in this first release. The current app computes metrics locally and deterministically. A later phase can add Gemini narrative summaries on top of these stored metrics without spending OpenAI credits.

## Local setup

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python run.py
```

Open `http://127.0.0.1:5001`.

