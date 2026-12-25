"""Refresh the cached World Bank indicators used by the rollout-wave model.

The repository ships a cached snapshot so that `python -m aitw` runs offline and
reproduces byte-identical numbers. Run this script only when you want to pull a
newer vintage.

    python scripts/fetch_market_data.py            # refresh cache
    python scripts/fetch_market_data.py --dry-run  # print what would be fetched

Source: World Bank Open Data (CC BY 4.0). No API key required.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "cache" / "wb_indicators.json"

# World Bank indicator code -> short key used downstream.
INDICATORS = {
    "LP.LPI.OVRL.XQ": "lpi",          # Logistics Performance Index, overall score (1-5)
    "IT.NET.USER.ZS": "internet",     # Individuals using the Internet (% of population)
    "SP.POP.TOTL": "population",      # Population, total
    "NY.GDP.PCAP.CD": "gdp_pc",       # GDP per capita (current US$)
}

# Only the most recent N years are scanned, newest first.
YEAR_WINDOW = "2015:2026"
API = (
    "https://api.worldbank.org/v2/country/all/indicator/{code}"
    "?format=json&per_page=20000&date=" + YEAR_WINDOW
)
HEADERS = {"User-Agent": "ai-transformation-workbench/1.0 (portfolio project)"}


def fetch_indicator(code: str) -> dict[str, dict]:
    """Return {iso3: {"value": float, "year": int}} using the newest non-null year."""
    request = urllib.request.Request(API.format(code=code), headers=HEADERS)
    with urllib.request.urlopen(request, timeout=90) as response:
        payload = json.loads(response.read().decode("utf-8"))

    if not isinstance(payload, list) or len(payload) < 2 or payload[1] is None:
        raise RuntimeError(f"unexpected World Bank payload for {code}")

    latest: dict[str, dict] = {}
    for row in payload[1]:
        value = row.get("value")
        if value is None:
            continue
        iso3 = row["countryiso3code"]
        if not iso3:
            continue
        year = int(row["date"])
        current = latest.get(iso3)
        if current is None or year > current["year"]:
            latest[iso3] = {"value": float(value), "year": year}
    return latest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if args.dry_run:
        for code, key in INDICATORS.items():
            print(f"{key:12s} <- {API.format(code=code)}")
        return 0

    snapshot: dict[str, dict] = {"source": "World Bank Open Data", "license": "CC BY 4.0",
                                 "api": "https://api.worldbank.org/v2", "indicators": {}}
    for code, key in INDICATORS.items():
        print(f"fetching {key} ({code}) ...", file=sys.stderr)
        try:
            snapshot["indicators"][key] = {
                "world_bank_code": code,
                "values": fetch_indicator(code),
            }
        except (urllib.error.URLError, RuntimeError) as exc:
            print(f"  failed: {exc}", file=sys.stderr)
            if CACHE.exists():
                print("  keeping existing cache", file=sys.stderr)
                return 1
            raise

    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps(snapshot, indent=1, sort_keys=True), encoding="utf-8")
    counts = {k: len(v["values"]) for k, v in snapshot["indicators"].items()}
    print(f"wrote {CACHE.relative_to(ROOT)} -> {counts}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
