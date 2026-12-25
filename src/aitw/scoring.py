"""Prioritisation: turning twelve honest business cases into a ranked portfolio.

Two rules keep this defensible:

1. Value is normalised *within* the portfolio. The score answers "which of these
   should we do first", not "is this worth doing at all" — the absolute test is
   the NPV and the payback, which are reported separately.
2. Feasibility, data readiness and strategic fit are kept as separate axes rather
   than collapsed into one number early. A high-value, low-readiness case is not
   a bad case; it is a different kind of decision, and the tier tells you which.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .models import Assumptions, UseCase
from .value import ValueProfile, profile


@dataclass
class ScoredUseCase:
    profile: ValueProfile
    components: dict[str, float]
    score: float
    tier: str
    tier_label: str
    rank: int
    rationale: str = ""

    @property
    def use_case(self) -> UseCase:
        return self.profile.use_case

    @property
    def npv(self) -> float:
        return self.profile.npv


# A score alone must never be able to recommend a case that loses money, or one
# that cannot pay back inside a planning horizon. These two rules override it.
PAYBACK_CEILING_MONTHS = 24


def _normalise(values: list[float]) -> list[float]:
    """Min-max to 0..1; a flat series scores 0.5 everywhere."""
    if not values:
        return []
    low, high = min(values), max(values)
    if math.isclose(high, low):
        return [0.5 for _ in values]
    return [(v - low) / (high - low) for v in values]


def score_portfolio(
    use_cases: list[UseCase], assumptions: Assumptions
) -> list[ScoredUseCase]:
    profiles = [profile(case, assumptions) for case in use_cases]

    # Log-scaled so one outlier cannot flatten the rest of the portfolio.
    value_inputs = [math.log1p(max(p.npv, 0.0)) for p in profiles]
    value_scores = _normalise(value_inputs)

    scored: list[ScoredUseCase] = []
    horizon = max(assumptions.speed_horizon_months, 1)
    for prof, value_score in zip(profiles, value_scores):
        case = prof.use_case
        components = {
            "value": value_score,
            "feasibility": case.feasibility / 5.0,
            "data_readiness": case.data_readiness / 5.0,
            "strategic_fit": case.strategic_fit / 5.0,
            "speed": 1.0 - min(case.time_to_value_months, horizon) / horizon,
        }
        total = sum(components[key] * weight for key, weight in assumptions.weights.items())
        tier = "C"
        for candidate in ("A", "B"):
            if total >= assumptions.tiers[candidate]:
                tier = candidate
                break

        rationale = "Clears the funding threshold on score."
        if prof.npv <= 0:
            tier = "C"
            rationale = "Negative NPV as scoped — stop or re-scope, do not fund."
        elif prof.payback_months > PAYBACK_CEILING_MONTHS and tier == "A":
            tier = "B"
            rationale = (
                f"Strong score but pays back in {prof.payback_months:.0f} months, "
                f"beyond the {PAYBACK_CEILING_MONTHS}-month ceiling for immediate funding."
            )

        scored.append(
            ScoredUseCase(
                profile=prof,
                components=components,
                score=total,
                tier=tier,
                tier_label=assumptions.tier_labels[tier],
                rank=0,
                rationale=rationale,
            )
        )

    scored.sort(key=lambda item: item.score, reverse=True)
    for position, item in enumerate(scored, start=1):
        item.rank = position
    return scored


def summary(rows: list[ScoredUseCase]) -> dict[str, float]:
    """Portfolio-level numbers the executive summary is built from."""
    total_npv = sum(r.npv for r in rows)
    total_build = sum(r.profile.build_cost for r in rows)
    annual = sum(r.profile.net_annual_value for r in rows)
    funded = [r for r in rows if r.tier == "A"]
    return {
        "count": len(rows),
        "tier_a_count": len(funded),
        "tier_b_count": sum(1 for r in rows if r.tier == "B"),
        "tier_c_count": sum(1 for r in rows if r.tier == "C"),
        "portfolio_npv": total_npv,
        "portfolio_build_cost": total_build,
        "tier_a_npv": sum(r.npv for r in funded),
        "tier_a_build_cost": sum(r.profile.build_cost for r in funded),
        "portfolio_run_cost": sum(r.profile.use_case.run_cost_eur_yr for r in rows),
        "annual_net_value": annual,
        "quick_wins": sum(
            1 for r in rows if r.use_case.time_to_value_months <= 6 and r.tier in {"A", "B"}
        ),
    }
