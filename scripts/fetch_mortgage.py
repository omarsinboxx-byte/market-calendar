"""Pull weekly mortgage rates (Freddie Mac PMMS via FRED) plus the 10-year
Treasury yield, and write site/data/mortgage.json.

Uses FRED's public CSV download, so no API key is needed.
Standard library only. Run locally with:
    python scripts/fetch_mortgage.py
"""
import csv
import io
import json
import sys
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

SERIES = {
    "m30": "MORTGAGE30US",  # 30-year fixed, weekly (Thursdays)
    "m15": "MORTGAGE15US",  # 15-year fixed, weekly (Thursdays)
    "t10": "DGS10",         # 10-year Treasury constant maturity, daily
}
YEARS = 5
URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={id}&cosd={start}"
OUT = Path(__file__).resolve().parent.parent / "site" / "data" / "mortgage.json"


def fetch(series_id, start):
    req = urllib.request.Request(
        URL.format(id=series_id, start=start.isoformat()),
        headers={"User-Agent": "market-calendar/1.0 (GitHub Actions)"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        text = r.read().decode("utf-8")
    rows = []
    reader = csv.reader(io.StringIO(text))
    next(reader, None)  # header: observation_date (or DATE), SERIES_ID
    for row in reader:
        if len(row) < 2 or row[1] in ("", "."):
            continue
        try:
            rows.append([row[0], round(float(row[1]), 3)])
        except ValueError:
            continue
    if not rows:
        raise ValueError(f"{series_id}: no observations parsed")
    return rows


def main():
    start = date.today() - timedelta(days=365 * YEARS + 10)
    old = {}
    if OUT.exists():
        try:
            old = json.loads(OUT.read_text()).get("series", {})
        except Exception:
            old = {}

    series, stale = {}, []
    for key, sid in SERIES.items():
        try:
            series[key] = fetch(sid, start)
        except Exception as e:  # keep last good data for this series
            print(f"[warn] {sid}: {e}", file=sys.stderr)
            if key in old:
                series[key] = old[key]
                stale.append(key)

    if not series.get("m30"):
        sys.exit("No 30-year data; leaving existing mortgage.json untouched.")

    out = {
        "updated": datetime.now(timezone.utc).isoformat(timespec="minutes"),
        "source": "Freddie Mac Primary Mortgage Market Survey and US Treasury, via FRED",
        "stale": stale,
        "series": series,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, separators=(",", ":")))
    latest = series["m30"][-1]
    print(f"Wrote {OUT} (30Y {latest[1]}% as of {latest[0]}; stale: {stale or 'none'})")


if __name__ == "__main__":
    main()
