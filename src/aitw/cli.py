"""Command line entry points.

    python -m aitw report          # build docs/index.html and docs/portfolio.csv
    python -m aitw list            # ranked portfolio in the terminal
    python -m aitw plan UC-03      # full workplan for one case
    python -m aitw check           # validate the data files, exit non-zero on error
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

from . import geo, market, render, workplan
from .models import REPO_ROOT, load_assumptions, load_portfolio
from .scoring import score_portfolio, summary


def _rows():
    portfolio = load_portfolio()
    assumptions = load_assumptions()
    rows = score_portfolio(portfolio.use_cases, assumptions)
    return portfolio, assumptions, rows


def _context():
    portfolio, assumptions, rows = _rows()
    shapes = geo.load_shapes()
    markets = market.build_markets(shapes, assumptions)
    return portfolio, assumptions, rows, shapes, markets


def cmd_report(args: argparse.Namespace) -> int:
    portfolio, assumptions, rows, shapes, markets = _context()
    plans = workplan.schedule(rows, assumptions)
    counts = market.wave_counts(markets)

    out_dir = Path(args.outdir) if args.outdir else REPO_ROOT / "docs"
    out_dir.mkdir(parents=True, exist_ok=True)

    page = render.render(portfolio, assumptions, rows, plans, shapes, markets, counts)
    html_path = out_dir / "index.html"
    html_path.write_text(page, encoding="utf-8")

    csv_path = out_dir / "portfolio.csv"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow([
            "rank", "id", "name", "domain", "tier", "tier_label", "score",
            "npv_eur", "build_cost_eur", "run_cost_eur_yr", "net_annual_value_eur",
            "payback_months", "roi_3y", "time_to_value_months", "adoption_at_scale", "geospatial",
        ])
        for row in rows:
            writer.writerow([
                row.rank, row.use_case.id, row.use_case.name, row.use_case.domain,
                row.tier, row.tier_label, f"{row.score:.4f}",
                round(row.npv), round(row.profile.build_cost),
                round(row.use_case.run_cost_eur_yr), round(row.profile.net_annual_value),
                f"{row.profile.payback_months:.1f}", f"{row.profile.roi_3y:.3f}",
                row.use_case.time_to_value_months, row.use_case.adoption_at_scale,
                int(row.use_case.geospatial),
            ])

    stats = summary(rows)
    print(f"brief     {html_path.relative_to(REPO_ROOT)}  ({html_path.stat().st_size / 1024:.0f} KB)")
    print(f"portfolio {csv_path.relative_to(REPO_ROOT)}  ({len(rows)} cases)")
    print(
        f"\n{stats['tier_a_count']} to fund, {stats['tier_b_count']} to prove, "
        f"{stats['tier_c_count']} to park  ·  "
        f"funded NPV {stats['tier_a_npv'] / 1e6:.1f}m on {stats['tier_a_build_cost'] / 1e6:.1f}m build"
    )
    print(f"markets   {len(markets)} assessed  ·  waves {counts[1]}/{counts[2]}/{counts[3]}")
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    _, assumptions, rows = _rows()
    header = f"{'#':>2}  {'id':5} {'tier':4} {'score':>5} {'NPV':>9} {'payback':>8}  name"
    print(header)
    print("-" * len(header))
    for row in rows:
        print(
            f"{row.rank:>2}  {row.use_case.id:5} {row.tier:4} {row.score:5.3f} "
            f"{render.eur(row.npv):>9} {row.profile.payback_months:7.1f}m  {row.use_case.name}"
        )
    stats = summary(rows)
    print(
        f"\nPortfolio NPV {render.eur(stats['portfolio_npv'])}  ·  "
        f"build {render.eur(stats['portfolio_build_cost'])}  ·  "
        f"run {render.eur(stats['portfolio_run_cost'])}/yr"
    )
    return 0


def cmd_plan(args: argparse.Namespace) -> int:
    _, assumptions, rows = _rows()
    match = next((r for r in rows if r.use_case.id.lower() == args.id.lower()), None)
    if match is None:
        print(f"no use case with id {args.id!r}", file=sys.stderr)
        return 2
    plan = workplan.build_workplan(match.use_case, wave={"A": 1, "B": 2, "C": 3}[match.tier])
    print(f"{match.use_case.id} — {match.use_case.name}")
    print(f"tier {match.tier} ({match.tier_label}) · NPV {render.eur(match.npv)} · "
          f"payback {match.profile.payback_months:.1f} months\n")
    for phase in plan.phases:
        print(f"{phase.gate}  {phase.name:<16} weeks {phase.start_week:>3}–{phase.end_week:<3} "
              f"owner: {phase.owner}")
        for item in phase.deliverables:
            print(f"      · {item}")
        print(f"      gate: {phase.exit_criteria}\n")
    print(f"total {plan.total_weeks} weeks")
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    portfolio, assumptions, rows = _rows()
    problems: list[str] = []

    ids = [case.id for case in portfolio.use_cases]
    if len(ids) != len(set(ids)):
        problems.append("duplicate use case ids")

    total = sum(assumptions.weights.values())
    if abs(total - 1.0) > 1e-9:
        problems.append(f"weights sum to {total}, expected 1.0")

    for row in rows:
        if row.npv > 0 and row.profile.payback_months == float("inf"):
            problems.append(f"{row.use_case.id}: positive NPV but no payback")
        if row.tier == "A" and row.npv <= 0:
            problems.append(f"{row.use_case.id}: tier A with non-positive NPV")

    shapes = geo.load_shapes()
    markets = market.build_markets(shapes, assumptions)
    if not markets:
        problems.append("no markets could be assessed")

    print(f"{len(rows)} use cases · {len(shapes)} shapes · {len(markets)} markets assessed")
    if problems:
        for problem in problems:
            print(f"FAIL  {problem}", file=sys.stderr)
        return 1
    print("OK")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="aitw", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command")

    report = sub.add_parser("report", help="build the HTML brief and the CSV export")
    report.add_argument("--outdir", help="where to write the outputs (default: docs/)")
    report.set_defaults(func=cmd_report)

    listing = sub.add_parser("list", help="print the ranked portfolio")
    listing.set_defaults(func=cmd_list)

    plan = sub.add_parser("plan", help="print the workplan for one use case")
    plan.add_argument("id", help="use case id, e.g. UC-03")
    plan.set_defaults(func=cmd_plan)

    check = sub.add_parser("check", help="validate the data files")
    check.set_defaults(func=cmd_check)

    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        args = parser.parse_args(["report"])
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
