"""Pull ~1 year of daily bars for each futures contract and write data.json.

Run by GitHub Actions on a schedule; also runnable locally:
    pip install yfinance
    python scripts/fetch_futures.py
"""
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

import yfinance as yf

GROUPS = {
    "Indices": [
        ("ES=F", "S&P 500"), ("NQ=F", "Nasdaq 100"), ("YM=F", "DJIA"),
        ("RTY=F", "Russell 2000"), ("NKD=F", "Nikkei 225"),
        ("^STOXX50E", "Euro Stoxx 50"), ("^GDAXI", "DAX"), ("^VIX", "VIX"),
    ],
    "Rates": [
        ("ZQ=F", "30 Day Fed Funds"), ("ZT=F", "2 Year Note"), ("ZF=F", "5 Year Note"),
        ("ZN=F", "10 Year Note"), ("TN=F", "Ultra 10 Year"), ("ZB=F", "30 Year Bond"),
        ("UB=F", "Ultra Bond"), ("^TNX", "10 Year Yield"),
    ],
    "Energy": [
        ("CL=F", "Crude Oil WTI"), ("BZ=F", "Crude Oil Brent"), ("NG=F", "Natural Gas"),
        ("RB=F", "Gasoline RBOB"), ("HO=F", "Heating Oil"),
    ],
    "Metals": [
        ("GC=F", "Gold"), ("SI=F", "Silver"), ("HG=F", "Copper"),
        ("PL=F", "Platinum"), ("PA=F", "Palladium"),
    ],
    "Grains": [
        ("ZC=F", "Corn"), ("ZS=F", "Soybeans"), ("ZW=F", "Wheat"),
        ("ZM=F", "Soybean Meal"), ("ZL=F", "Soybean Oil"),
    ],
    "Softs & Meats": [
        ("KC=F", "Coffee"), ("SB=F", "Sugar"), ("CC=F", "Cocoa"), ("CT=F", "Cotton"),
        ("LE=F", "Live Cattle"), ("GF=F", "Feeder Cattle"), ("HE=F", "Lean Hogs"),
    ],
    "Currencies": [
        ("DX-Y.NYB", "US Dollar Index"), ("6E=F", "Euro"), ("6J=F", "Japanese Yen"),
        ("6B=F", "British Pound"), ("6A=F", "Australian Dollar"), ("6C=F", "Canadian Dollar"),
        ("6S=F", "Swiss Franc"), ("BTC=F", "Bitcoin"),
    ],
}


def clean(x):
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else round(float(x), 6)


def fetch(sym):
    df = yf.Ticker(sym).history(period="1y", interval="1d", auto_adjust=False)
    bars = []
    for ts, row in df.iterrows():
        o, h, l, c = (clean(row[k]) for k in ("Open", "High", "Low", "Close"))
        if None in (o, h, l, c):
            continue
        bars.append([ts.strftime("%Y-%m-%d"), o, h, l, c, int(row.get("Volume") or 0)])
    return bars


def main():
    out = {"updated": datetime.now(timezone.utc).isoformat(timespec="minutes"), "groups": []}
    failures = 0
    for group, items in GROUPS.items():
        g = {"name": group, "items": []}
        for sym, name in items:
            try:
                bars = fetch(sym)
            except Exception as e:  # keep going; one bad symbol shouldn't kill the board
                print(f"[warn] {sym}: {e}", file=sys.stderr)
                bars = []
            if not bars:
                failures += 1
            g["items"].append({"sym": sym, "name": name, "bars": bars})
        out["groups"].append(g)

    total = sum(len(v) for v in GROUPS.values())
    if failures == total:
        sys.exit("No data fetched for any symbol; leaving existing futures.json untouched.")

    path = Path(__file__).resolve().parent.parent / "site" / "data" / "futures.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, separators=(",", ":")))
    print(f"Wrote {path} ({total - failures}/{total} symbols)")


if __name__ == "__main__":
    main()
