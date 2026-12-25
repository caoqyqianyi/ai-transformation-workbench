"""Domain model for an AI use-case portfolio.

Everything here is deliberately plain: dataclasses, no third-party imports. A
consultant should be able to open `data/use_cases.json`, change a number, re-run
one command, and get a defensible brief.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "data"


@dataclass(frozen=True)
class ValueDriver:
    """One line of the business case: a volume multiplied by a unit value."""

    label: str
    volume: float
    unit_value_eur: float
    unit: str

    def annual_value(self) -> float:
        return self.volume * self.unit_value_eur


@dataclass
class UseCase:
    id: str
    name: str
    short: str
    domain: str
    problem: str
    users: str
    ai_type: str
    kpis: list[str]
    value_drivers: list[ValueDriver]
    adoption_at_scale: float
    build_cost_eur: float
    run_cost_eur_yr: float
    data_readiness: int
    feasibility: int
    strategic_fit: int
    time_to_value_months: int
    geospatial: bool
    dependencies: list[str] = field(default_factory=list)
    risks: list[str] = field(default_factory=list)
    division: str = ""
    spatial_method: str = ""

    @property
    def gross_annual_benefit(self) -> float:
        """Benefit if the solution were used by everyone, all year."""
        return sum(driver.annual_value() for driver in self.value_drivers)

    def validate(self) -> None:
        if not 1 <= self.data_readiness <= 5:
            raise ValueError(f"{self.id}: data_readiness must be 1..5")
        if not 1 <= self.feasibility <= 5:
            raise ValueError(f"{self.id}: feasibility must be 1..5")
        if not 1 <= self.strategic_fit <= 5:
            raise ValueError(f"{self.id}: strategic_fit must be 1..5")
        if not 0 < self.adoption_at_scale <= 1:
            raise ValueError(f"{self.id}: adoption_at_scale must be in (0, 1]")
        if not self.value_drivers:
            raise ValueError(f"{self.id}: at least one value driver is required")
        if self.build_cost_eur <= 0:
            raise ValueError(f"{self.id}: build_cost_eur must be positive")


@dataclass
class Portfolio:
    title: str
    baseline_year: int
    currency: str
    disclaimer: str
    use_cases: list[UseCase]


@dataclass
class Assumptions:
    currency: str
    currency_symbol: str
    discount_rate: float
    npv_years: int
    ramp_curve: list[float]
    weights: dict[str, float]
    tiers: dict[str, float]
    tier_labels: dict[str, str]
    speed_horizon_months: int
    rollout: dict[str, Any]
    policy_scenarios: dict[str, dict[str, Any]] = field(default_factory=dict)


def _read_json(path: Path) -> Any:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def load_portfolio(path: Path | None = None) -> Portfolio:
    payload = _read_json(path or DATA_DIR / "use_cases.json")
    meta = payload["portfolio"]
    cases = []
    for raw in payload["use_cases"]:
        case = UseCase(
            id=raw["id"],
            name=raw["name"],
            short=raw.get("short", raw["name"]),
            domain=raw["domain"],
            problem=raw["problem"],
            users=raw["users"],
            ai_type=raw["ai_type"],
            kpis=list(raw["kpis"]),
            value_drivers=[
                ValueDriver(
                    label=d["label"],
                    volume=float(d["volume"]),
                    unit_value_eur=float(d["unit_value_eur"]),
                    unit=d["unit"],
                )
                for d in raw["value_drivers"]
            ],
            adoption_at_scale=float(raw["adoption_at_scale"]),
            build_cost_eur=float(raw["build_cost_eur"]),
            run_cost_eur_yr=float(raw["run_cost_eur_yr"]),
            data_readiness=int(raw["data_readiness"]),
            feasibility=int(raw["feasibility"]),
            strategic_fit=int(raw["strategic_fit"]),
            time_to_value_months=int(raw["time_to_value_months"]),
            geospatial=bool(raw["geospatial"]),
            dependencies=list(raw.get("dependencies", [])),
            risks=list(raw.get("risks", [])),
            division=raw.get("division", ""),
            spatial_method=raw.get("spatial_method", ""),
        )
        case.validate()
        cases.append(case)
    return Portfolio(
        title=meta["title"],
        baseline_year=int(meta["baseline_year"]),
        currency=meta["currency"],
        disclaimer=meta["disclaimer"],
        use_cases=cases,
    )


def load_assumptions(path: Path | None = None) -> Assumptions:
    payload = _read_json(path or DATA_DIR / "assumptions.json")
    total = sum(payload["weights"].values())
    if abs(total - 1.0) > 1e-6:
        raise ValueError(f"scoring weights must sum to 1.0, got {total}")
    return Assumptions(
        currency=payload["currency"],
        currency_symbol=payload["currency_symbol"],
        discount_rate=float(payload["discount_rate"]),
        npv_years=int(payload["npv_years"]),
        ramp_curve=[float(x) for x in payload["ramp_curve"]],
        weights=payload["weights"],
        tiers=payload["tiers"],
        tier_labels=payload["tier_labels"],
        speed_horizon_months=int(payload["speed_horizon_months"]),
        rollout=payload["rollout"],
        policy_scenarios=payload.get("policy_scenarios", {}),
    )
