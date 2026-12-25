"""Which markets does this land in first?

The second half of a transformation consultant's job is sequencing: an AI use
case that works in one market does not automatically work in the next. This
module builds a readiness index from open World Bank indicators and sorts markets
into three rollout waves, so the recommendation is a ranked list rather than a
map with pins on it.

Indicators (all World Bank Open Data, CC BY 4.0):
    LP.LPI.OVRL.XQ   Logistics Performance Index, overall (1-5)
    IT.NET.USER.ZS   Individuals using the internet (% of population)
    NY.GDP.PCAP.CD   GDP per capita (current US$)
    SP.POP.TOTL      Population, total
"""

from __future__ import annotations

import csv
import json
import math
from dataclasses import dataclass, field

from .models import DATA_DIR, Assumptions

CACHE = DATA_DIR / "cache"


@dataclass
class Market:
    numeric_id: str
    iso3: str
    name: str
    population: float
    lpi: float
    lpi_year: int
    internet: float
    gdp_pc: float
    readiness: float = 0.0
    scale: float = 0.0
    priority: float = 0.0
    wave: int = 3
    notes: list[str] = field(default_factory=list)


def _load_code_map() -> dict[str, str]:
    mapping: dict[str, str] = {}
    with (CACHE / "country_codes.csv").open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            numeric = (row.get("ISO3166-1-numeric") or "").strip()
            iso3 = (row.get("ISO3166-1-Alpha-3") or "").strip()
            if numeric and iso3 and numeric.isdigit():
                mapping[numeric.zfill(3)] = iso3
    return mapping


def _load_indicators() -> dict[str, dict[str, dict]]:
    with (CACHE / "wb_indicators.json").open(encoding="utf-8") as handle:
        payload = json.load(handle)
    return {key: entry["values"] for key, entry in payload["indicators"].items()}


def _zscore_normalise(values: list[float]) -> list[float]:
    """Mean 0 / sd 1, then min-max to 0..1 so the index reads as a 0-100 scale."""
    mean = sum(values) / len(values)
    variance = sum((v - mean) ** 2 for v in values) / len(values)
    sd = math.sqrt(variance) or 1.0
    z = [(v - mean) / sd for v in values]
    low, high = min(z), max(z)
    span = (high - low) or 1.0
    return [(v - low) / span for v in z]


def build_markets(shapes, assumptions: Assumptions) -> list[Market]:
    code_map = _load_code_map()
    indicators = _load_indicators()
    minimum_population = float(assumptions.rollout["min_population"])

    markets: list[Market] = []
    for shape in shapes:
        iso3 = code_map.get(shape.numeric_id)
        if not iso3:
            continue
        try:
            lpi = indicators["lpi"][iso3]
            internet = indicators["internet"][iso3]
            population = indicators["population"][iso3]
            gdp_pc = indicators["gdp_pc"][iso3]
        except KeyError:
            continue
        if population["value"] < minimum_population:
            continue
        markets.append(
            Market(
                numeric_id=shape.numeric_id,
                iso3=iso3,
                name=shape.name,
                population=population["value"],
                lpi=lpi["value"],
                lpi_year=lpi["year"],
                internet=internet["value"],
                gdp_pc=gdp_pc["value"],
            )
        )

    if not markets:
        return []

    config = assumptions.rollout
    inputs = config["readiness_inputs"]
    lpi_component = _zscore_normalise([m.lpi for m in markets])
    internet_component = _zscore_normalise([m.internet for m in markets])
    gdp_component = _zscore_normalise([math.log(max(m.gdp_pc, 1.0)) for m in markets])
    scale_component = _zscore_normalise([math.log(max(m.population, 1.0)) for m in markets])

    weights = config["weights"]
    for index, market in enumerate(markets):
        market.readiness = (
            inputs["lpi"] * lpi_component[index]
            + inputs["internet"] * internet_component[index]
            + inputs["gdp_pc"] * gdp_component[index]
        )
        market.scale = scale_component[index]
        market.priority = (
            weights["readiness"] * market.readiness + weights["scale"] * market.scale
        )

    markets.sort(key=lambda m: (-m.priority, m.iso3))

    # Assign waves by cumulative share of the ranked market list.
    total = len(markets)
    cumulative = 0.0
    bounds: list[int] = []
    for share in config["wave_shares"][:-1]:
        cumulative += share
        bounds.append(round(cumulative * total))

    for index, market in enumerate(markets):
        if index < bounds[0]:
            market.wave = 1
        elif index < bounds[1]:
            market.wave = 2
        else:
            market.wave = 3

    return markets


def wave_counts(markets: list[Market]) -> dict[int, int]:
    counts = {1: 0, 2: 0, 3: 0}
    for market in markets:
        counts[market.wave] = counts.get(market.wave, 0) + 1
    return counts


def top_markets(markets: list[Market], limit: int = 8) -> list[Market]:
    return sorted(markets, key=lambda m: -m.priority)[:limit]
