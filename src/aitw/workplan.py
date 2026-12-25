"""Turning a prioritised use case into a workplan a delivery team can run.

The shape of the plan is standard consulting delivery: frame, prove, pilot,
scale, then run and measure. What the code adds is that *duration and gate
criteria are derived from the case itself* — a case with weak data readiness gets
a longer proof phase and a harder gate, instead of the same six-week PoC every
case gets in a slide deck.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .models import Assumptions, UseCase

PHASE_BLUEPRINT = [
    ("G0", "Frame", "Business owner"),
    ("G1", "Prove", "Data & AI solution lead"),
    ("G2", "Pilot", "Business owner"),
    ("G3", "Scale", "Delivery lead"),
    ("G4", "Run & measure", "Operations owner"),
]


@dataclass
class Phase:
    gate: str
    name: str
    start_week: int
    weeks: int
    owner: str
    deliverables: list[str] = field(default_factory=list)
    exit_criteria: str = ""

    @property
    def end_week(self) -> int:
        return self.start_week + self.weeks


@dataclass
class Workplan:
    use_case_id: str
    use_case_name: str
    wave: int
    phases: list[Phase]
    total_weeks: int

    @property
    def end_week(self) -> int:
        return max(p.end_week for p in self.phases)


def _phase_weeks(case: UseCase) -> dict[str, int]:
    """Durations scale with the two things that actually slow delivery down."""
    data_gap = 5 - case.data_readiness
    feasibility_gap = 5 - case.feasibility
    return {
        "G0": 2,
        "G1": round(4 + data_gap * 1.5 + feasibility_gap * 1.0),
        "G2": round(6 + feasibility_gap * 1.5),
        "G3": round(8 + feasibility_gap * 2.0),
        "G4": 4,
    }


def _deliverables(gate: str, case: UseCase) -> list[str]:
    if gate == "G0":
        return [
            "Problem statement signed off by the business owner",
            "Value hypothesis with volume and unit-value assumptions",
            f"Data inventory against the {len(case.dependencies)} named dependencies",
        ]
    if gate == "G1":
        return [
            "Working proof of concept on real, not sample, data",
            "Measured baseline for: " + ", ".join(case.kpis[:2]),
            "Written go / no-go recommendation",
        ]
    if gate == "G2":
        return [
            "Pilot in one region or business unit",
            "Value tracking dashboard wired to the baseline KPIs",
            "Operating model: who owns the model after handover",
        ]
    if gate == "G3":
        return [
            "Production deployment with monitoring and fallback",
            "Adoption plan and training for the affected roles",
            "Benefits case re-based on pilot evidence",
        ]
    return [
        "Monthly value review against the business case",
        "Model performance and drift monitoring",
        "Re-assessment slot in the next portfolio cycle",
    ]


def _exit_criteria(gate: str, case: UseCase) -> str:
    if gate == "G0":
        return "Value driver accepted by finance; data gap understood and owned."
    if gate == "G1":
        return (
            "Baseline beaten by at least 30% of the modelled effect on real data, "
            "or the case is stopped."
        )
    if gate == "G2":
        return "Pilot delivers measured value within 15% of the business case."
    if gate == "G3":
        return f"Live in production and adopted by {int(case.adoption_at_scale * 100)}% of target users."
    return "Value realised and reported; case retired into run operations."


def build_workplan(case: UseCase, wave: int, start_week: int = 0) -> Workplan:
    durations = _phase_weeks(case)
    phases: list[Phase] = []
    cursor = start_week
    for gate, name, owner in PHASE_BLUEPRINT:
        weeks = durations[gate]
        phases.append(
            Phase(
                gate=gate,
                name=name,
                start_week=cursor,
                weeks=weeks,
                owner=owner,
                deliverables=_deliverables(gate, case),
                exit_criteria=_exit_criteria(gate, case),
            )
        )
        cursor += weeks
    return Workplan(
        use_case_id=case.id,
        use_case_name=case.name,
        wave=wave,
        phases=phases,
        total_weeks=sum(durations.values()),
    )


def schedule(rows, assumptions: Assumptions, include_parked: bool = False) -> list[Workplan]:
    """Lay the funded portfolio onto a two-wave roadmap.

    Wave 1 starts immediately and is staggered so the same platform team is never
    the bottleneck twice. Wave 2 starts once wave 1 has cleared its value gate.

    Tier C cases are deliberately *not* scheduled: they are a backlog, not a
    plan, and drawing them on the roadmap would imply a commitment nobody has
    made. Pass `include_parked=True` if you want them costed anyway.
    """
    by_wave: dict[int, list] = {1: [], 2: [], 3: []}
    for row in rows:
        wave = {"A": 1, "B": 2, "C": 3}[row.tier]
        by_wave[wave].append(row)

    offsets = {1: 0, 2: 20, 3: 44}
    stagger = {1: 3, 2: 5, 3: 6}
    plans: list[Workplan] = []
    for wave, group in by_wave.items():
        if wave == 3 and not include_parked:
            continue
        for index, row in enumerate(group):
            start = offsets[wave] + index * stagger[wave]
            plans.append(build_workplan(row.use_case, wave=wave, start_week=start))
    plans.sort(key=lambda p: (p.wave, p.phases[0].start_week))
    return plans
