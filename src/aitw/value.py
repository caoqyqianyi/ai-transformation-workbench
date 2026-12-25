"""Business-case arithmetic: what a use case is worth, and when it pays back.

The model is intentionally boring and inspectable. A steering committee will ask
"where does this number come from", and every number here traces back to one
line in `data/use_cases.json`.
"""

from __future__ import annotations

from dataclasses import dataclass

from .models import Assumptions, UseCase


@dataclass
class ValueProfile:
    use_case: UseCase
    gross_annual_benefit: float      # 100% adoption, full year
    realistic_annual_benefit: float  # adoption-adjusted
    net_annual_value: float          # after run cost
    build_cost: float
    payback_months: float
    npv: float
    roi_3y: float
    driver_breakdown: list[tuple[str, float]]


def annual_benefit(case: UseCase) -> float:
    """Adoption-adjusted annual benefit, before run cost."""
    return case.gross_annual_benefit * case.adoption_at_scale


def net_annual_value(case: UseCase) -> float:
    return annual_benefit(case) - case.run_cost_eur_yr


def payback_months(case: UseCase) -> float:
    monthly = net_annual_value(case) / 12.0
    if monthly <= 0:
        return float("inf")
    return case.build_cost_eur / monthly


def npv(case: UseCase, assumptions: Assumptions) -> float:
    """Discounted net value over the horizon, using the declared ramp curve."""
    rate = assumptions.discount_rate
    annual = net_annual_value(case)
    total = -case.build_cost_eur
    for year in range(1, assumptions.npv_years + 1):
        ramp = assumptions.ramp_curve[min(year, len(assumptions.ramp_curve)) - 1]
        total += (annual * ramp) / ((1 + rate) ** year)
    return total


def roi_3y(case: UseCase, assumptions: Assumptions) -> float:
    """Return on investment over the horizon: (undiscounted net) / total cost."""
    annual = net_annual_value(case)
    horizon = assumptions.npv_years
    benefit = sum(
        annual * assumptions.ramp_curve[min(y, len(assumptions.ramp_curve)) - 1]
        for y in range(1, horizon + 1)
    )
    cost = case.build_cost_eur + case.run_cost_eur_yr * horizon
    if cost <= 0:
        return 0.0
    return benefit / cost - 1.0


def profile(case: UseCase, assumptions: Assumptions) -> ValueProfile:
    breakdown = sorted(
        ((d.label, d.annual_value() * case.adoption_at_scale) for d in case.value_drivers),
        key=lambda item: item[1],
        reverse=True,
    )
    return ValueProfile(
        use_case=case,
        gross_annual_benefit=case.gross_annual_benefit,
        realistic_annual_benefit=annual_benefit(case),
        net_annual_value=net_annual_value(case),
        build_cost=case.build_cost_eur,
        payback_months=payback_months(case),
        npv=npv(case, assumptions),
        roi_3y=roi_3y(case, assumptions),
        driver_breakdown=breakdown,
    )
