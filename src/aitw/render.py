"""Renders the portfolio review as one self-contained HTML file.

Constraints that shaped this: it must open from a USB stick with no network, print
cleanly, and still be worth clicking. So: no fonts to fetch, no chart library, no
tile server. Every chart is inline SVG generated here, every interaction is a few
dozen lines of vanilla JS, and all the data a tooltip needs travels on the element
as a data attribute.
"""

from __future__ import annotations

import html

from . import geo
from .market import Market
from .models import Assumptions, Portfolio
from .scoring import ScoredUseCase, summary
from .workplan import Workplan

# ---------------------------------------------------------------- design tokens

INK = "#202020"
MUTED = "#717171"
LINE = "#e3e3e3"
ACCENT = "#96493d"
TIER_COLOURS = {"A": "#96493d", "B": "#6f6a63", "C": "#c6bfb5"}
PHASE_COLOURS = ["#f3e2ce", "#dbb69b", "#b97e5f", "#92503d", "#6e332b"]
WAVE_COLOURS = {1: "#a15a46", 2: "#c89a7c", 3: "#edd8be"}
NODATA = "#e6e6e4"

WORDS = {1: "One", 2: "Two", 3: "Three", 4: "Four", 5: "Five", 6: "Six",
         7: "Seven", 8: "Eight", 9: "Nine", 10: "Ten", 11: "Eleven", 12: "Twelve"}


def esc(text: str) -> str:
    return html.escape(str(text), quote=True)


def eur(value: float, decimals: int = 1) -> str:
    """Compact euro formatting: €24.0m, €0.7m, −€0.9m."""
    sign = "−" if value < 0 else ""
    return f"{sign}€{abs(value) / 1e6:.{decimals}f}m"


def num_word(n: int) -> str:
    return WORDS.get(n, str(n))


def clip(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


# ------------------------------------------------------------ positioning matrix


def positioning_matrix(rows: list[ScoredUseCase], width: int = 1000) -> str:
    """Value bands against delivery-difficulty bands, with the cases placed in cells.

    A scatter would show more, but twelve points with near-identical value and
    difficulty stack into an unreadable blob. Bucketing is honest about the
    precision of the inputs and lets every case carry its label.
    """

    def value_band(npv: float) -> int:
        if npv >= 5e6:
            return 0
        return 1 if npv >= 1e6 else 2

    def difficulty_band(row: ScoredUseCase) -> int:
        score = 10 - (row.use_case.feasibility + row.use_case.data_readiness)
        if score <= 3:
            return 0
        return 1 if score <= 5 else 2

    cells: dict[tuple[int, int], list[ScoredUseCase]] = {}
    for row in rows:
        cells.setdefault((value_band(row.npv), difficulty_band(row)), []).append(row)
    for group in cells.values():
        group.sort(key=lambda r: -r.npv)

    left, right, top, bottom = 156.0, 22.0, 46.0, 58.0
    col_w = (width - left - right) / 3
    pill_h, pill_gap, pad = 26, 6, 12
    row_heights = []
    for band in range(3):
        tallest = max((len(cells.get((band, col), [])) for col in range(3)), default=0)
        row_heights.append(max(104.0, pad * 2 + tallest * pill_h + max(tallest - 1, 0) * pill_gap))

    height = top + sum(row_heights) + bottom
    parts = [f'<svg viewBox="0 0 {width:.0f} {height:.0f}" class="chart" role="img" '
             f'aria-label="Use cases positioned by value and delivery difficulty">']

    col_titles = [("Low difficulty", "score ≤ 3"), ("Medium", "4 – 5"), ("High", "score 6")]
    for col, (title, sub) in enumerate(col_titles):
        cx = left + col * col_w + col_w / 2
        parts.append(f'<text x="{cx:.1f}" y="{top - 24:.1f}" class="col-title" '
                     f'text-anchor="middle">{title}</text>')
        parts.append(f'<text x="{cx:.1f}" y="{top - 10:.1f}" class="col-sub" '
                     f'text-anchor="middle">{sub}</text>')

    y = top
    for band, row_h in enumerate(row_heights):
        label, sub = [
            ("High value", "≥ €5m NPV"),
            ("Mid value", "€1 – 5m"),
            ("Low or negative", "< €1m"),
        ][band]
        parts.append(f'<text x="{left - 16:.1f}" y="{y + row_h / 2 - 3:.1f}" class="row-title" '
                     f'text-anchor="end">{label}</text>')
        parts.append(f'<text x="{left - 16:.1f}" y="{y + row_h / 2 + 13:.1f}" class="row-sub" '
                     f'text-anchor="end">{sub}</text>')

        for col in range(3):
            cell_x = left + col * col_w + 4
            cell_y = y + 4
            cell_w = col_w - 8
            cell_h = row_h - 8
            tint = "#faf3ea" if (band, col) == (0, 0) else "#ffffff"
            stroke = "#d3e3e5" if (band, col) == (0, 0) else LINE
            parts.append(f'<rect x="{cell_x:.1f}" y="{cell_y:.1f}" width="{cell_w:.1f}" '
                         f'height="{cell_h:.1f}" fill="{tint}" stroke="{stroke}" stroke-width="1"/>')

            pill_x = cell_x + 10
            pill_w = cell_w - 20
            for index, row in enumerate(cells.get((band, col), [])):
                pill_y = cell_y + pad + index * (pill_h + pill_gap)
                colour = TIER_COLOURS[row.tier]
                tip = (f"<b>{esc(row.use_case.id)} · {esc(row.use_case.name)}</b><br>"
                       f"NPV {eur(row.npv)} · pays back in {row.profile.payback_months:.1f} months"
                       f"<br>Tier {row.tier} — {esc(row.tier_label)}")
                available = pill_w - 74
                label_text = clip(f"{row.use_case.id.split('-')[1]}  {row.use_case.short}",
                                  max(int(available / 5.6), 12))
                parts.append(
                    f'<g class="pill" data-id="{esc(row.use_case.id)}" data-tier="{row.tier}" '
                    f'data-geo="{int(row.use_case.geospatial)}" '
                    f'data-tip="{esc(tip)}">'
                    f'<rect x="{pill_x:.1f}" y="{pill_y:.1f}" width="{pill_w:.1f}" height="{pill_h}" '
                    f'rx="2" fill="#ffffff" stroke="#e6e9ee" class="pill-bg"/>'
                    f'<rect class="pill-accent" x="{pill_x:.1f}" y="{pill_y:.1f}" width="3" '
                    f'height="{pill_h}" fill="{colour}"/>'
                    f'<text x="{pill_x + 12:.1f}" y="{pill_y + 17:.1f}" class="pill-label">'
                    f'{esc(label_text)}</text>'
                    f'<text x="{pill_x + pill_w - 9:.1f}" y="{pill_y + 17:.1f}" class="pill-value" '
                    f'text-anchor="end">{eur(row.npv)}</text>'
                    f'</g>'
                )
        y += row_h

    parts.append(f'<text x="{left + (width - left - right) / 2:.1f}" y="{height - 16:.1f}" '
                 f'class="axis-label" text-anchor="middle">Delivery difficulty  ·  '
                 f'10 − feasibility − data readiness</text>')
    parts.append("</svg>")
    return "".join(parts)


# -------------------------------------------------------------------- value bars


def value_bars(rows: list[ScoredUseCase], width: int = 1000) -> str:
    ordered = sorted(rows, key=lambda r: r.npv, reverse=True)
    row_h, top, label_w = 34, 28, 320.0
    bar_left, bar_right = 330.0, 860.0
    height = top + row_h * len(ordered) + 34
    values = [r.npv / 1e6 for r in ordered]
    lo, hi = min(min(values), 0.0), max(max(values), 0.1)
    span = hi - lo or 1.0

    def sx(v: float) -> float:
        return bar_left + (v - lo) / span * (bar_right - bar_left)

    parts = [f'<svg viewBox="0 0 {width} {height}" class="chart" role="img" '
             f'aria-label="Three-year net present value by use case">']
    parts.append(f'<text x="{width - 14}" y="{top - 14:.1f}" class="axis-label sortable" '
                 f'text-anchor="end" data-sort="payback" data-label="payback">payback</text>')
    parts.append(f'<text x="{bar_left:.1f}" y="{top - 14:.1f}" class="axis-label sortable is-sorted" '
                 f'data-sort="npv" data-label="3-year net present value">'
                 f'3-year net present value</text>')

    zero_x = sx(0.0)
    for index, row in enumerate(ordered):
        y = top + index * row_h
        bar_y = 6
        bar_h = row_h - 14
        x1 = sx(row.npv / 1e6)
        width_px = max(abs(x1 - zero_x), 1.2)
        left_x = zero_x if row.npv >= 0 else x1
        colour = TIER_COLOURS[row.tier]
        tip = (f"<b>{esc(row.use_case.name)}</b><br>NPV {eur(row.npv)} · build "
               f"{eur(row.profile.build_cost)}<br>Payback {row.profile.payback_months:.1f} months · "
               f"ROI over three years {row.profile.roi_3y * 100:.0f}%")
        parts.append(f'<g class="brow" data-id="{esc(row.use_case.id)}" data-npv="{row.npv:.2f}" '
                     f'data-payback="{row.profile.payback_months:.3f}" '
                     f'data-score="{row.score:.4f}" transform="translate(0,{y:.1f})">')
        parts.append(f'<text x="{label_w - 14:.1f}" y="{bar_h / 1.6:.1f}" class="row-label" '
                     f'text-anchor="end">{esc(row.use_case.short)}</text>')
        parts.append(
            f'<rect x="{left_x:.1f}" y="{bar_y:.1f}" width="{width_px:.1f}" height="{bar_h:.1f}" '
            f'fill="{colour}" fill-opacity="0.92" class="bar" data-id="{esc(row.use_case.id)}" '
            f'data-tier="{row.tier}" '
            f'data-geo="{int(row.use_case.geospatial)}" data-tip="{esc(tip)}"/>'
        )
        if row.npv >= 0:
            label_x, anchor = min(x1 + 8, width - 120), "start"
        else:
            label_x, anchor = zero_x + 8, "start"
        parts.append(f'<text x="{label_x:.1f}" y="{bar_h / 1.6:.1f}" class="bar-value" '
                     f'text-anchor="{anchor}">{eur(row.npv)}</text>')
        parts.append(f'<text x="{width - 14}" y="{bar_h / 1.6:.1f}" class="bar-meta" '
                     f'text-anchor="end">{row.profile.payback_months:.0f} mo</text>')
        parts.append('</g>')

    parts.append(f'<line x1="{zero_x:.1f}" y1="{top - 6:.1f}" x2="{zero_x:.1f}" '
                 f'y2="{top + row_h * len(ordered) - 4:.1f}" stroke="{MUTED}" stroke-width="1"/>')
    parts.append("</svg>")
    return "".join(parts)


# ----------------------------------------------------------------------- gantt


def gantt(plans: list[Workplan], rows: list[ScoredUseCase], width: int = 1000) -> str:
    by_id = {row.use_case.id: row for row in rows}
    label_w, top, row_h = 252, 48, 33
    timeline_left = label_w + 12
    timeline_right = width - 24
    horizon = max(plan.end_week for plan in plans)
    horizon = ((horizon // 8) + 1) * 8
    height = top + row_h * len(plans) + 44

    def sx(week: float) -> float:
        return timeline_left + week / horizon * (timeline_right - timeline_left)

    parts = [f'<svg viewBox="0 0 {width} {height}" class="chart" role="img" '
             f'aria-label="Delivery roadmap by wave and gate">']

    for month in range(0, horizon // 4 + 1):
        x = sx(month * 4)
        parts.append(f'<line x1="{x:.1f}" y1="{top - 8:.1f}" x2="{x:.1f}" '
                     f'y2="{top + row_h * len(plans):.1f}" stroke="{LINE}" stroke-width="0.8"/>')
        parts.append(f'<text x="{x:.1f}" y="{top - 16:.1f}" class="tick" text-anchor="middle">'
                     f'{month}</text>')

    for index, plan in enumerate(plans):
        row = by_id[plan.use_case_id]
        y = top + index * row_h
        parts.append(f'<g class="grow" data-id="{esc(row.use_case.id)}">')
        parts.append(f'<rect class="grow-bg" x="0" y="{y - 1:.1f}" width="{width}" '
                     f'height="{row_h:.1f}" fill="#faf3ea" opacity="0"/>')
        parts.append(f'<text x="{label_w}" y="{y + 15:.1f}" class="row-label" text-anchor="end">'
                     f'{esc(row.use_case.short)}</text>')
        for phase_index, phase in enumerate(plan.phases):
            x0, x1 = sx(phase.start_week), sx(phase.end_week)
            colour = PHASE_COLOURS[min(phase_index, len(PHASE_COLOURS) - 1)]
            tip = (f"<b>{esc(row.use_case.id)} · {esc(phase.gate)} {esc(phase.name)}</b><br>"
                   f"Weeks {phase.start_week}–{phase.end_week} · owner {esc(phase.owner)}<br>"
                   f"Gate: {esc(phase.exit_criteria)}")
            parts.append(f'<rect x="{x0:.1f}" y="{y + 7:.1f}" width="{max(x1 - x0 - 1.2, 1.0):.1f}" '
                         f'height="15" fill="{colour}" class="bar" data-tier="{row.tier}" '
                         f'data-geo="{int(row.use_case.geospatial)}" data-tip="{esc(tip)}"/>')
            parts.append(f'<circle cx="{x1:.1f}" cy="{y + 14.5:.1f}" r="2.4" fill="#ffffff" '
                         f'stroke="#202020" stroke-width="1"/>')
        parts.append('</g>')

    parts.append(f'<text x="{(timeline_left + timeline_right) / 2:.1f}" y="{height - 14:.1f}" '
                 f'class="axis-label" text-anchor="middle">months from kick-off</text>')
    parts.append("</svg>")
    return "".join(parts)


# ------------------------------------------------------------------- world map


def world_map(shapes, markets: list[Market], width: int = 1000) -> str:
    wave_of = {m.numeric_id: m.wave for m in markets}
    market_of = {m.numeric_id: m for m in markets}
    parts = [f'<svg viewBox="{geo.VIEWBOX}" class="chart map" role="img" '
             f'aria-label="Rollout waves by market">']
    for shape in shapes:
        wave = wave_of.get(shape.numeric_id)
        fill = WAVE_COLOURS[wave] if wave else NODATA
        market = market_of.get(shape.numeric_id)
        if market:
            tip = (f"<b>{esc(market.name)}</b><br>Wave {market.wave} · priority "
                   f"{market.priority * 100:.0f} of 100<br>LPI {market.lpi:.1f} ({market.lpi_year}) · "
                   f"internet {market.internet:.0f}% · population {market.population / 1e6:.1f}m")
            data = (f' data-iso="{market.iso3}" data-prio="{market.priority:.4f}" '
                    f'data-pop="{market.population:.0f}" data-lpi="{market.lpi:.2f}"')
        else:
            tip = f"<b>{esc(shape.name)}</b><br>Not assessed — missing indicator coverage"
            data = ""
        parts.append(
            f'<path d="{geo.shape_to_path(shape)}" fill="{fill}" stroke="#ffffff" '
            f'stroke-width="0.4" class="country" data-wave="{wave or 0}"{data} '
            f'data-tip="{esc(tip)}"><title>{esc(tip)}</title></path>'
        )
    parts.append("</svg>")
    return "".join(parts)


# ----------------------------------------------------------------------- cards


def insight(row: ScoredUseCase) -> str:
    """The one line that says why this case sits where it sits."""
    if row.tier == "C":
        return row.rationale
    dimensions = {k: v for k, v in row.components.items() if k != "value"}
    weakest = min(dimensions, key=dimensions.get)
    if dimensions[weakest] >= 0.7:
        return "No binding constraint across delivery, data and strategic fit."
    return {
        "feasibility": "Delivery complexity, not value, is the risk here.",
        "data_readiness": "Data readiness, not modelling, is what would delay this.",
        "strategic_fit": "A decent case, but the one furthest from the strategy.",
        "speed": "Slow to first value — the benefits land late in the horizon.",
    }[weakest]


def case_card(row: ScoredUseCase) -> str:
    case = row.use_case
    drivers = "".join(
        f"<li><span>{esc(label)}</span><b>{eur(value, 2)} / yr</b></li>"
        for label, value in row.profile.driver_breakdown
    )
    chips = [f'<span class="chip tier tier-{row.tier.lower()}" data-tier-chip>'
             f'{esc(row.tier_label)}</span>',
             f'<span class="chip">{esc(case.division or case.domain)}</span>']
    if case.geospatial:
        chips.append('<span class="chip geo">Geospatial</span>')
    spatial = ""
    if case.spatial_method:
        spatial = (f'<p class="detail-h">The spatial method</p>'
                   f'<p class="detail-p">{esc(case.spatial_method)}</p>')

    return f"""
      <article class="card" data-id="{esc(case.id)}" data-tier="{row.tier}"
               data-geo="{int(case.geospatial)}" id="{esc(case.id)}">
        <header class="card-head">
          <span class="rank">{row.rank:02d}</span>
          <div>
            <h3>{esc(case.name)}</h3>
            <p class="chips">{''.join(chips)}</p>
          </div>
        </header>
        <p class="problem">{esc(case.problem)}</p>
        <dl class="facts">
          <div><dt>Net value / yr</dt><dd>{eur(row.profile.net_annual_value)}</dd></div>
          <div><dt>3-yr NPV</dt><dd>{eur(row.npv)}</dd></div>
          <div><dt>Payback</dt><dd>{row.profile.payback_months:.1f} months</dd></div>
          <div><dt>Investment</dt><dd>{eur(row.profile.build_cost)}<span class="sub"> + {eur(case.run_cost_eur_yr)}/yr</span></dd></div>
        </dl>
        <p class="rationale">{esc(insight(row))}</p>
        <details>
          <summary>Business case, dependencies and risks</summary>
          <p class="detail-h">Where the value comes from</p>
          <ul class="drivers">{drivers}</ul>
          <p class="detail-h">Adoption assumption</p>
          <p class="detail-p">{case.adoption_at_scale * 100:.0f}% of target volume reached within the three-year horizon.</p>
          <p class="detail-h">Depends on</p>
          <p class="detail-p">{esc(' · '.join(case.dependencies))}</p>
          {spatial}
          <p class="detail-h">Main risks</p>
          <p class="detail-p">{esc(' · '.join(case.risks))}</p>
          <p class="detail-h">Measured by</p>
          <p class="detail-p">{esc(' · '.join(case.kpis))}</p>
        </details>
      </article>"""


# ------------------------------------------------------------------------ page


def narrative(rows: list[ScoredUseCase], market_count: int, wave_counts: dict[int, int]) -> str:
    stats = summary(rows)
    biggest = max(rows, key=lambda r: r.npv)
    fastest = min((r for r in rows if r.tier != "C"), key=lambda r: r.profile.payback_months)
    return (
        f"<p>Twelve candidate use cases were framed, sized and tested against the same value model. "
        f"<strong>{num_word(stats['tier_a_count'])} clear the funding bar</strong>, requiring "
        f"{eur(stats['tier_a_build_cost'])} of build investment to release "
        f"{eur(stats['tier_a_npv'])} of discounted net value over three years. "
        f"{num_word(stats['tier_b_count'])} are worth proving in a pilot but not yet worth committing "
        f"to, and {num_word(stats['tier_c_count']).lower()} lose money as currently scoped — the "
        f"recommendation is to stop them rather than pilot them.</p>"
        f"<p>The largest single case is {esc(biggest.use_case.short).lower()} at {eur(biggest.npv)}, "
        f"but it is not the first thing to do: {esc(fastest.use_case.short).lower()} pays back in "
        f"{fastest.profile.payback_months:.1f} months and builds the foundation the bigger cases "
        f"depend on. Sequenced this way, the portfolio produces "
        f"{eur(stats['annual_net_value'], 0)} of net annual value at scale across "
        f"{market_count} assessed markets, with {wave_counts[1]} anchor markets carrying wave one.</p>"
    )


CSS = """
:root{--ink:#211f1c;--muted:#7a736b;--line:#e8e2d9;--soft:#faf6ef;
--accent:#96493d;--accent-dark:#7a3830;--accent-tint:#f7ebe6;--hero:#f6e5bc;--max:1280px}
*{box-sizing:border-box}
img,svg{max-width:100%}
html{-webkit-text-size-adjust:100%;scroll-behavior:smooth}
body{margin:0;background:#fff;color:var(--ink);
font:16px/1.6 "Helvetica Neue",Helvetica,Arial,sans-serif;
font-feature-settings:"kern" 1,"liga" 1;-webkit-font-smoothing:antialiased}
.wrap{max-width:var(--max);margin:0 auto;padding:0 40px}
code{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:12.5px}

/* ---- masthead ---- */
.site{position:sticky;top:0;z-index:40;background:#fff;border-bottom:1px solid var(--line)}
.site .wrap{display:flex;align-items:center;justify-content:space-between;gap:40px;height:94px}
.brand{display:flex;flex-direction:column;gap:4px;text-decoration:none;line-height:1}
.brand .b1{font-size:10.5px;font-weight:700;letter-spacing:.16em;text-transform:uppercase;color:var(--accent)}
.brand .b2{font-size:15px;font-weight:700;letter-spacing:.005em;text-transform:uppercase;color:var(--ink)}
.nav{display:flex;align-items:center;gap:24px;font-size:13.5px}
.nav a{color:var(--ink);text-decoration:none;padding:5px 0;border-bottom:2px solid transparent;transition:.15s}
.nav a:hover{color:var(--accent);border-bottom-color:var(--accent)}
.nav a.is-active{border-bottom-color:var(--accent)}
.nav a.cta{color:var(--accent);font-weight:700}

/* ---- hero ---- */
.hero{background:var(--hero);padding:70px 0 0}
.hero-grid{display:grid;grid-template-columns:minmax(0,1fr) 302px;gap:72px;align-items:start}
.hero-meta{border-top:2px solid rgba(33,31,28,.85);padding-top:18px;margin-top:4px}
.hm-h{margin:0 0 6px;font-size:11px;font-weight:700;letter-spacing:.16em;text-transform:uppercase;
color:rgba(33,31,28,.62)}
.hero-meta dl{margin:0}
.hero-meta dl>div{display:grid;grid-template-columns:84px 1fr;gap:10px;padding:11px 0;
border-top:1px solid rgba(33,31,28,.16)}
.hero-meta dl>div:first-child{border-top:0;padding-top:4px}
.hero-meta dt{font-size:10px;font-weight:700;letter-spacing:.1em;text-transform:uppercase;
color:rgba(33,31,28,.58);padding-top:2px}
.hero-meta dd{margin:0;font-size:13.5px;line-height:1.45;color:#211f1c}
.hero-eyebrow{margin:0 0 30px;font-size:11px;font-weight:700;letter-spacing:.16em;
text-transform:uppercase;color:rgba(33,31,28,.7)}
.hero h1{margin:0 0 28px;font-size:clamp(32px,4.4vw,60px);line-height:1.02;
letter-spacing:-.022em;font-weight:700;text-transform:uppercase;color:#211f1c}
.hero-lede{margin:0;max-width:56ch;font-size:18px;line-height:1.55;color:rgba(33,31,28,.86)}
.hero-lede strong{font-weight:700}
.crumbs{display:flex;gap:9px;align-items:center;padding-top:42px;padding-bottom:16px;
font-size:12px;color:rgba(33,31,28,.66)}
.crumbs .sep{opacity:.55}

/* ---- section furniture ---- */
main{padding:0}
section{padding:84px 0;border-top:1px solid var(--line);scroll-margin-top:96px}
section.intro{border-top:0;padding:72px 0 80px}
section.band{background:var(--soft)}
.eyebrow{display:flex;align-items:center;gap:12px;margin:0 0 20px;font-size:11px;
font-weight:700;letter-spacing:.16em;text-transform:uppercase;color:var(--accent)}
.eyebrow::before{content:"";display:block;flex:none;width:28px;height:2px;background:var(--accent)}
.display{margin:0;font-size:clamp(27px,2.9vw,40px);line-height:1.1;letter-spacing:-.018em;font-weight:300}
.display-lg{font-size:clamp(31px,3.7vw,50px);letter-spacing:-.022em}
.dek{margin:22px 0 34px;max-width:72ch;font-size:17px;line-height:1.6;color:#4a4a4a}
.dek strong{color:var(--ink);font-weight:700}

/* ---- figures ---- */
.figures{display:grid;grid-template-columns:repeat(4,1fr);gap:40px;margin:48px 0 0}
.figure .n{display:block;font-size:clamp(36px,4.2vw,56px);line-height:1;font-weight:300;
letter-spacing:-.045em;font-variant-numeric:tabular-nums}
.figure .l{display:block;margin-top:14px;max-width:30ch;font-size:12.5px;line-height:1.45;color:var(--muted)}
.narrative{margin:60px 0 0;max-width:74ch;font-size:16.5px;line-height:1.62;color:#333}
.narrative p{margin:0 0 14px}

/* ---- pull quote ---- */
.quote{background:var(--soft);border-top:1px solid var(--line);padding:72px 0}
.quote blockquote{margin:0;max-width:30ch;font-size:clamp(24px,2.9vw,38px);line-height:1.24;
font-weight:300;letter-spacing:-.02em;text-wrap:balance}
.quote blockquote span{color:var(--accent)}
.quote cite{display:block;margin-top:24px;font-size:11px;font-style:normal;letter-spacing:.16em;
text-transform:uppercase;color:var(--muted)}

/* ---- charts ---- */
figure{margin:0}
figcaption{margin-top:18px;max-width:88ch;font-size:12.5px;line-height:1.55;color:var(--muted)}
svg.chart{width:100%;height:auto;display:block;overflow:visible}
svg.map{overflow:hidden;background:#fff}
text{font-family:inherit}
.tick{font-size:11.5px;fill:#9a9a9a}
.axis-label{font-size:11.5px;fill:var(--muted);letter-spacing:.03em}
.row-label{font-size:12.5px;fill:var(--ink)}
.brow{transition:transform .55s cubic-bezier(.2,.8,.2,1)}
.axis-label.sortable{cursor:pointer;transition:fill .18s ease}
.axis-label.sortable:hover{fill:var(--accent)}
.axis-label.is-sorted{fill:var(--ink);font-weight:700}
.grow .grow-bg{transition:opacity .18s ease}
.grow:hover .grow-bg{opacity:1}
.pill-bg{transition:stroke .18s ease,fill .18s ease}
.pill.hl .pill-bg{stroke:var(--accent);fill:#fbf4ee}
.pill.hl .pill-label{fill:var(--accent)}
.brow.hl .row-label,.brow.hl .bar-value,.brow.hl .bar-meta{fill:var(--accent)}
rect.bar.hl{stroke:var(--ink);stroke-width:1.1;paint-order:stroke}
.card.hl{box-shadow:0 0 0 1px var(--accent)}
@media (prefers-reduced-motion:reduce){.brow,.grow .grow-bg,.pill-bg,.bar,.country{transition:none}}
.row-title{font-size:12.5px;fill:var(--ink);font-weight:700}
.row-sub{font-size:10.5px;fill:var(--muted)}
.col-title{font-size:11.5px;fill:var(--muted);letter-spacing:.08em;font-weight:700}
.col-sub{font-size:10.5px;fill:#a0a0a0}
.bar-value{font-size:11.5px;fill:var(--ink);font-variant-numeric:tabular-nums}
.bar-meta{font-size:11px;fill:var(--muted);font-variant-numeric:tabular-nums}
.pill-label{font-size:11.5px;fill:var(--ink)}
.pill-value{font-size:11.5px;fill:var(--muted);font-variant-numeric:tabular-nums}

/* ---- chip buttons ---- */
.filters,.policy,.lens{display:flex;flex-wrap:wrap;align-items:baseline;gap:0 32px;
margin:0 0 26px;border-bottom:1px solid var(--line)}
.policy{margin-bottom:18px}
.filters button,.policy button,.lens button{font:inherit;font-size:13px;letter-spacing:.01em;
padding:8px 0 12px;margin-bottom:-1px;border:0;border-bottom:2px solid transparent;background:none;
color:#8b8b8b;cursor:pointer;transition:color .14s,border-color .14s}
.filters button:hover,.policy button:hover,.lens button:hover{color:var(--ink)}
.filters button:focus-visible,.policy button:focus-visible,.lens button:focus-visible{
outline:2px solid var(--accent);outline-offset:3px}
.filters button[aria-pressed="true"],.policy button[aria-pressed="true"],
.lens button[aria-pressed="true"]{color:var(--ink);border-bottom-color:var(--accent);font-weight:700}
.count{margin-left:auto;font-size:12px;color:var(--muted)}
.policy-note{margin:0 0 26px;font-size:12.5px;line-height:1.5;color:var(--muted);max-width:70ch}
.lens{margin:0 0 14px}

/* ---- geospatial block ---- */
.geo-stats{display:grid;grid-template-columns:repeat(3,1fr);gap:40px;margin:40px 0 0;
padding-top:34px;border-top:1px solid var(--line)}
.geo-stats .n{display:block;font-size:clamp(30px,3.4vw,44px);line-height:1;font-weight:300;
letter-spacing:-.04em;font-variant-numeric:tabular-nums}
.geo-stats .l{display:block;margin-top:12px;font-size:12.5px;line-height:1.45;color:var(--muted);max-width:26ch}
.geo-list{margin:46px 0 0;border-top:1px solid var(--ink)}
.geo-row{display:grid;grid-template-columns:88px minmax(0,1fr) 116px;gap:20px;
padding:18px 0;border-bottom:1px solid var(--line);align-items:baseline;transition:background .15s}
.geo-row:hover{background:#fbfafa}
.geo-id{font-size:12px;font-weight:700;letter-spacing:.04em;color:var(--accent);
font-variant-numeric:tabular-nums}
.geo-name{margin:0;font-size:15.5px;font-weight:700;line-height:1.35}
.geo-link{color:inherit;text-decoration:none;border-bottom:1px solid transparent}
.geo-link:hover{color:var(--accent);border-bottom-color:var(--accent)}
.geo-method{margin:5px 0 0;font-size:13px;line-height:1.5;color:#5c5c5c}
.geo-npv{font-size:15px;font-weight:700;text-align:right;font-variant-numeric:tabular-nums;
white-space:nowrap}
.geo-npv span{display:block;white-space:normal;font-size:11px;font-weight:400;color:var(--muted);
letter-spacing:.06em;text-transform:uppercase}

/* ---- case cards ---- */
.cards{display:grid;grid-template-columns:repeat(2,1fr);gap:24px;margin-top:10px}
.card{display:flex;flex-direction:column;background:#fff;border:1px solid var(--line);padding:26px 26px 22px;
scroll-margin-top:96px;transition:box-shadow .5s}
.card.flash{box-shadow:0 0 0 2px var(--accent)}
.card.hide{display:none}
.card-head{display:flex;gap:16px;align-items:flex-start}
.rank{padding-top:5px;min-width:22px;font-size:12px;color:#b9b9b9;font-variant-numeric:tabular-nums}
.card h3{margin:0;font-size:17.5px;line-height:1.3;font-weight:700;letter-spacing:-.005em}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin:10px 0 0}
.chip{padding:4px 9px;border:1px solid var(--line);font-size:10.5px;font-weight:700;
letter-spacing:.1em;text-transform:uppercase;color:var(--muted)}
.chip.tier-a{background:var(--accent-tint);border-color:#e6cfc6;color:var(--accent-dark)}
.chip.tier-b{background:#f0f0f0;border-color:#dedede;color:#3e4247}
.chip.tier-c{background:#fafafa;border-color:#e9e9e9;color:#8c8c8c}
.chip.geo{background:#ffffff;border-color:#d9cabf;color:var(--accent-dark)}
.problem{margin:16px 0 18px;font-size:14.5px;line-height:1.55;color:#3f3f3f}
.facts{display:grid;grid-template-columns:1fr 1fr;gap:14px 18px;margin:0 0 16px;padding:16px 0;
border-top:1px solid var(--line);border-bottom:1px solid var(--line)}
.facts div{margin:0}
.facts dt{font-size:10px;font-weight:700;letter-spacing:.09em;text-transform:uppercase;color:var(--muted)}
.facts dd{margin:4px 0 0;font-size:15.5px;font-weight:700;font-variant-numeric:tabular-nums}
.facts .sub{font-size:11px;font-weight:400;color:var(--muted)}
.rationale{margin:0 0 12px;font-size:13px;line-height:1.5;color:var(--muted)}
details{margin-top:auto}
summary{cursor:pointer;padding:4px 0;font-size:13px;color:var(--accent);list-style:none}
summary::-webkit-details-marker{display:none}
summary::after{content:" +";color:var(--muted)}
details[open] summary::after{content:" –"}
.detail-h{margin:14px 0 4px;font-size:10px;font-weight:700;letter-spacing:.09em;
text-transform:uppercase;color:var(--muted)}
.detail-p{margin:0;font-size:13.5px;line-height:1.55;color:#3f3f3f}
.drivers{list-style:none;margin:0;padding:0;font-size:13.5px}
.drivers li{display:flex;justify-content:space-between;gap:12px;padding:4px 0;border-bottom:1px dotted var(--line)}
.drivers li b{font-variant-numeric:tabular-nums;white-space:nowrap}

/* ---- legend, tables, method ---- */
.legend{display:flex;gap:22px;flex-wrap:wrap;margin:18px 0 0;font-size:12.5px;color:var(--muted)}
.legend span{display:flex;align-items:center;gap:8px}
.legend[hidden]{display:none}
.sw{width:11px;height:11px;display:inline-block;border:1px solid rgba(0,0,0,.14)}
.tablewrap{margin-top:26px;overflow-x:auto}
table.markets{width:100%;min-width:660px;border-collapse:collapse;font-size:13.5px}
table.markets th{text-align:left;padding:10px;font-size:10px;font-weight:700;letter-spacing:.09em;
text-transform:uppercase;color:var(--muted);border-bottom:1px solid var(--ink)}
table.markets td{padding:9px 10px;border-bottom:1px solid #eeeeee;font-variant-numeric:tabular-nums}
table.markets th.num,table.markets td.num{text-align:right}
.bar-cell{width:150px}
.bar-cell .track{background:#f1f1f1;height:6px}
.bar-cell .track span{display:block;height:6px}
.method .display{margin-bottom:34px}
.method-grid{display:grid;grid-template-columns:minmax(0,1.5fr) minmax(0,1fr);gap:72px;align-items:start}
.method p{margin:0 0 14px;max-width:80ch;font-size:14.5px;line-height:1.62;color:#3f3f3f}
.method p strong{color:var(--ink)}
.method code{background:#e4e4e4;padding:1px 5px}
.method-sheet{border-top:2px solid var(--ink);padding-top:16px}
.sheet-h{margin:0 0 10px!important;font-size:10px;font-weight:700;letter-spacing:.14em;
text-transform:uppercase;color:var(--muted)}
.method-sheet dl{margin:0}
.method-sheet dl>div{display:flex;justify-content:space-between;gap:16px;padding:9px 0;
border-top:1px solid var(--line)}
.method-sheet dl>div:first-child{border-top:0}
.method-sheet dt{font-size:12.5px;color:var(--muted)}
.method-sheet dd{margin:0;font-size:12.5px;font-weight:700;font-variant-numeric:tabular-nums;
white-space:nowrap}
.sheet-note{margin:14px 0 0!important;font-size:11.5px!important;line-height:1.5!important;
color:var(--muted)!important}
.disclaimer{margin-top:26px!important;padding-top:20px;border-top:1px solid var(--line);
font-size:13px!important;color:var(--muted)!important}
footer{padding:34px 0 64px;border-top:1px solid var(--line);font-size:12px;color:var(--muted)}
footer .wrap{display:flex;justify-content:space-between;gap:24px;flex-wrap:wrap}
footer code{background:#f2f2f2;padding:1px 4px}

/* ---- tooltip ---- */
#tip{position:fixed;z-index:50;max-width:340px;padding:11px 13px;background:#202020;color:#f4f4f4;
font-size:12.5px;line-height:1.5;pointer-events:none;opacity:0;transition:opacity .1s;
box-shadow:0 10px 28px rgba(0,0,0,.24)}
#tip b{color:#fff}
body[data-filter="A"] .pill:not([data-tier="A"]),
body[data-filter="B"] .pill:not([data-tier="B"]),
body[data-filter="C"] .pill:not([data-tier="C"]),
body[data-filter="geo"] .pill:not([data-geo="1"]){opacity:.18}
body[data-filter="A"] .bar:not([data-tier="A"]),
body[data-filter="B"] .bar:not([data-tier="B"]),
body[data-filter="C"] .bar:not([data-tier="C"]),
body[data-filter="geo"] .bar:not([data-geo="1"]){opacity:.15}
.pill,.bar,.country{cursor:default;transition:fill .25s ease}

@media(max-width:980px){
  .wrap{padding:0 24px}
  .site .wrap{height:auto;padding:18px 24px;flex-direction:column;align-items:flex-start;gap:14px}
  .nav{flex-wrap:wrap;gap:16px}
  section{padding:60px 0}
  .figures{grid-template-columns:repeat(2,1fr);gap:30px;margin-top:38px}
  .geo-stats{grid-template-columns:1fr;gap:26px}
  .geo-row{grid-template-columns:64px minmax(0,1fr);row-gap:8px}
  .geo-npv{grid-column:2;text-align:left}
  .cards{grid-template-columns:1fr}
  .hero{padding-top:48px}
  .hero-grid{grid-template-columns:1fr;gap:34px}
  .hero-meta{max-width:420px;margin-bottom:8px}
  .hero-meta dl>div:last-child{border-bottom:1px solid rgba(33,31,28,.16)}
  .method-grid{grid-template-columns:1fr;gap:34px}
  .quote{padding:52px 0}
}
@media(max-width:560px){
  .figures{grid-template-columns:1fr;gap:24px}
  .facts{grid-template-columns:1fr}
  .nav{gap:12px;font-size:12.5px}
  .crumbs{padding-top:26px}
}
@media print{
  body{background:#fff}
  .site,.filters,.policy,.lens,#tip{display:none!important}
  .hero{background:#fff;padding:0 0 24px}
  .hero h1{color:#000;font-size:34px}
  section{border-top:1px solid #ddd;break-inside:avoid;padding:28px 0}
  .card{break-inside:avoid}
  details{display:none}
}
"""

JS = """
(function(){
  var body=document.body, tip=document.getElementById('tip');

  function readJson(id){ return JSON.parse(document.getElementById(id).textContent); }
  var CASES=readJson('case-data'), PRESETS=readJson('preset-data'), PALETTE=readJson('palette-data');
  var LABEL=PALETTE.labels, TIER_FILL=PALETTE.tier, WAVE_FILL=PALETTE.wave, RAMP=PALETTE.ramp;
  var CUR=PALETTE.currency||'\u20ac';

  /* ---------- tooltips ---------- */
  function place(x,y,w,h){
    if(x+w>window.innerWidth-8) x=window.innerWidth-w-8;
    if(y+h>window.innerHeight-8) y=window.innerHeight-h-8;
    tip.style.left=Math.max(8,x)+'px'; tip.style.top=Math.max(8,y)+'px';
  }
  function show(el,e){
    tip.innerHTML=el.getAttribute('data-tip'); tip.style.opacity='1';
    var r=tip.getBoundingClientRect();
    place(e.clientX+16,e.clientY+16,r.width,r.height);
  }
  document.addEventListener('mousemove',function(e){
    var t=e.target.closest('[data-tip]');
    if(t){ show(t,e); } else if(tip.style.opacity==='1'){ tip.style.opacity='0'; }
  });
  document.addEventListener('focusin',function(e){
    var t=e.target.closest('[data-tip]');
    if(!t) return;
    tip.innerHTML=t.getAttribute('data-tip'); tip.style.opacity='1';
    var r=t.getBoundingClientRect(), tr=tip.getBoundingClientRect();
    place(r.left, r.bottom+8, tr.width, tr.height);
  });

  /* ---------- tier filters ---------- */
  var filters=[].slice.call(document.querySelectorAll('.filters button'));
  var cards=[].slice.call(document.querySelectorAll('.card'));
  var counter=document.getElementById('count');
  var currentFilter='all';
  function applyFilter(value){
    currentFilter=value;
    body.setAttribute('data-filter',value);
    var visible=cards.filter(function(c){
      var ok = value==='all' || c.getAttribute('data-tier')===value ||
               (value==='geo' && c.getAttribute('data-geo')==='1');
      c.classList.toggle('hide',!ok);
      return ok;
    }).length;
    counter.textContent=visible+' of '+cards.length+' cases shown';
    body.setAttribute('data-visible',String(visible));
    filters.forEach(function(b){ b.setAttribute('aria-pressed', String(b.dataset.filter===value)); });
  }
  filters.forEach(function(b){ b.addEventListener('click',function(){ applyFilter(b.dataset.filter); }); });

  /* ---------- policy sandbox: the same rule as src/aitw/scoring.py ---------- */
  var WORDS=['Zero','One','Two','Three','Four','Five','Six','Seven','Eight','Nine','Ten','Eleven','Twelve'];
  var bars={}, pills={}, cardEls={};
  [].forEach.call(document.querySelectorAll('.bar[data-id]'),function(el){bars[el.getAttribute('data-id')]=el;});
  [].forEach.call(document.querySelectorAll('.pill[data-id]'),function(el){pills[el.getAttribute('data-id')]=el;});
  [].forEach.call(document.querySelectorAll('.card[data-id]'),function(el){cardEls[el.getAttribute('data-id')]=el;});

  function money(v){ var s=v<0?'\u2212':''; return s+CUR+(Math.abs(v)/1e6).toFixed(1)+'m'; }
  function setText(id,text){ var el=document.getElementById(id); if(el) el.textContent=text; }

  function scoreAll(policy){
    var logs=CASES.map(function(c){ return Math.log1p(Math.max(c.npv,0)); });
    var lo=Math.min.apply(null,logs), hi=Math.max.apply(null,logs), span=hi-lo;
    return CASES.map(function(c){
      var comp={
        value: span>1e-9 ? (Math.log1p(Math.max(c.npv,0))-lo)/span : 0.5,
        feasibility: c.feas/5,
        data_readiness: c.readi/5,
        strategic_fit: c.fit/5,
        speed: 1-Math.min(c.ttv,18)/18
      };
      var total=0;
      for(var k in policy.weights){ total += (comp[k]||0)*policy.weights[k]; }
      var tier = total>=policy.tiers.A ? 'A' : (total>=policy.tiers.B ? 'B' : 'C');
      if(c.npv<=0){ tier='C'; }
      else if(tier==='A' && c.payback>policy.payback_cap){ tier='B'; }
      return {id:c.id, tier:tier, score:total, npv:c.npv, build:c.build};
    });
  }

  function applyPolicy(key){
    var policy=PRESETS[key];
    if(!policy) return;
    var results=scoreAll(policy), funded=0, pilot=0, parked=0, npv=0, build=0;
    results.forEach(function(r){
      if(r.tier==='A'){ funded++; npv+=r.npv; build+=r.build; }
      else if(r.tier==='B'){ pilot++; } else { parked++; }
      var fill=TIER_FILL[r.tier];
      var bar=bars[r.id];
      if(bar){ bar.setAttribute('fill',fill); bar.setAttribute('data-tier',r.tier); }
      var pill=pills[r.id];
      if(pill){
        pill.setAttribute('data-tier',r.tier);
        var accent=pill.querySelector('.pill-accent');
        if(accent) accent.setAttribute('fill',fill);
      }
      var card=cardEls[r.id];
      if(card){
        card.setAttribute('data-tier',r.tier);
        var chip=card.querySelector('[data-tier-chip]');
        if(chip){
          chip.className='chip tier tier-'+r.tier.toLowerCase();
          chip.textContent=LABEL[r.tier];
        }
      }
    });
    setText('kpi-npv',money(npv));
    setText('kpi-build',money(build));
    setText('kpi-count',funded+' / '+CASES.length);
    setText('rec-headline',WORDS[funded]+' to fund, '+WORDS[pilot].toLowerCase()+
            ' to prove, '+WORDS[parked].toLowerCase()+' to stop');
    setText('policy-readout',WORDS[funded]+' to fund \u00b7 '+money(npv));
    setText('policy-note',policy.note);
    [].forEach.call(document.querySelectorAll('.policy button'),function(b){
      b.setAttribute('aria-pressed',String(b.dataset.policy===key));
    });
    body.setAttribute('data-policy',key);
    applyFilter(currentFilter);
  }
  [].forEach.call(document.querySelectorAll('.policy button'),function(b){
    b.addEventListener('click',function(){ applyPolicy(b.dataset.policy); });
  });

  /* ---------- map lens ---------- */
  var COUNTRIES=[].slice.call(document.querySelectorAll('path.country'));
  function lens(name){
    var values=COUNTRIES.filter(function(el){ return el.getAttribute('data-prio'); })
      .map(function(el){
        return name==='population'
          ? Math.log10(Math.max(Number(el.getAttribute('data-pop')),1))
          : Number(el.getAttribute('data-prio'));
      })
      .sort(function(a,b){ return a-b; });
    var edges=[1,2,3,4].map(function(i){
      return values[Math.min(Math.floor(values.length*i/5), values.length-1)];
    });
    COUNTRIES.forEach(function(el){
      if(name==='wave'){
        el.setAttribute('fill', WAVE_FILL[el.getAttribute('data-wave')] || '#e8e8e8');
        return;
      }
      if(!el.getAttribute('data-prio')){ el.setAttribute('fill','#e8e8e8'); return; }
      var v = name==='population'
        ? Math.log10(Math.max(Number(el.getAttribute('data-pop')),1))
        : Number(el.getAttribute('data-prio'));
      var step=0;
      for(var i=0;i<edges.length;i++){ if(v>=edges[i]) step++; }
      el.setAttribute('fill', RAMP[Math.min(step,RAMP.length-1)]);
    });
    document.getElementById('legend-wave').hidden = (name!=='wave');
    document.getElementById('legend-ramp').hidden = (name==='wave');
    [].forEach.call(document.querySelectorAll('.lens button'),function(b){
      b.setAttribute('aria-pressed',String(b.getAttribute('data-lens')===name));
    });
    body.setAttribute('data-lens',name);
  }
  [].forEach.call(document.querySelectorAll('.lens button'),function(b){
    b.addEventListener('click',function(){ lens(b.getAttribute('data-lens')); });
  });

  /* ---------- the value chart re-ranks itself ---------- */
  var browRows=[].slice.call(document.querySelectorAll('.brow'));
  var ROW_H=34, ROW_TOP=28, sortState={key:'npv',dir:-1};
  if(browRows.length){
    var t0=String(browRows[0].getAttribute('transform')||'');
    if(t0.indexOf(',')>-1) ROW_TOP=parseFloat(t0.slice(t0.indexOf(',')+1).replace(')',''))||28;
  }
  function paintHeads(){
    [].forEach.call(document.querySelectorAll('.axis-label.sortable'),function(h){
      var on=h.getAttribute('data-sort')===sortState.key, base=h.getAttribute('data-label')||'';
      h.classList.toggle('is-sorted',on);
      h.textContent=base+(on?(sortState.dir<0?' \u2193':' \u2191'):' \u21c5');
    });
  }
  function sortBars(key){
    if(!browRows.length) return;
    sortState.dir=(key===sortState.key)?-sortState.dir:(key==='payback'?1:-1);
    sortState.key=key;
    browRows.slice().sort(function(a,b){
      return sortState.dir*(parseFloat(a.getAttribute('data-'+key))-parseFloat(b.getAttribute('data-'+key)));
    }).forEach(function(g,i){ g.setAttribute('transform','translate(0,'+(ROW_TOP+i*ROW_H)+')'); });
    paintHeads();
  }
  [].forEach.call(document.querySelectorAll('.axis-label.sortable'),function(h){
    h.addEventListener('click',function(){ sortBars(h.getAttribute('data-sort')); });
  });
  paintHeads();

  /* ---------- one case, one colour, in every view at once ---------- */
  var hlId=null;
  function paintHL(id){
    if(id===hlId) return;
    if(hlId){ [].forEach.call(document.querySelectorAll('[data-id="'+hlId+'"]'),function(el){ el.classList.remove('hl'); }); }
    hlId=id;
    if(id){ [].forEach.call(document.querySelectorAll('[data-id="'+id+'"]'),function(el){ el.classList.add('hl'); }); }
  }
  document.addEventListener('mouseover',function(e){
    var host=e.target&&e.target.closest?e.target.closest('[data-id]'):null;
    paintHL(host?host.getAttribute('data-id'):null);
  });
  document.addEventListener('mouseout',function(e){ if(!e.relatedTarget) paintHL(null); });

  /* ---------- any figure can send you to its card ---------- */
  document.addEventListener('click',function(e){
    var host=e.target&&e.target.closest?e.target.closest('[data-id]'):null;
    if(!host||host.closest('.card')) return;
    var id=host.getAttribute('data-id'), card=document.getElementById(id);
    if(!card||!card.classList.contains('card')) return;
    var detail=card.querySelector('details'); if(detail) detail.open=true;
    card.scrollIntoView({behavior:'smooth',block:'center'});
    card.classList.add('flash');
    setTimeout(function(){ card.classList.remove('flash'); },1800);
  });

  /* ---------- active section in the masthead ---------- */
  var navLinks=[].slice.call(document.querySelectorAll('.nav a[href^="#"]'));
  var navTargets=navLinks.map(function(a){ return document.querySelector(a.getAttribute('href')); });
  function onScroll(){
    var y=window.scrollY+180, active=-1;
    navTargets.forEach(function(t,i){ if(t && t.offsetTop<=y) active=i; });
    navLinks.forEach(function(a,i){ a.classList.toggle('is-active', i===active); });
  }
  window.addEventListener('scroll',onScroll,{passive:true});
  onScroll();

  applyFilter('all');

  /* hook for the headless check: state readable as DOM, not pixels */
  window.__brief={
    visible:function(){ return body.getAttribute('data-visible'); },
    filter:function(){ return body.getAttribute('data-filter'); },
    policy:function(){ return body.getAttribute('data-policy'); },
    lensName:function(){ return body.getAttribute('data-lens'); },
    tier:function(id){ var c=cardEls[id]; return c?c.getAttribute('data-tier'):null; },
    funded:function(){ return document.getElementById('kpi-count').textContent; },
    sort:function(){ return sortState.key+(sortState.dir<0?'-':'+'); },
    order:function(){ return browRows.slice().sort(function(a,b){
      return parseFloat(a.getAttribute('transform').split(',')[1])-parseFloat(b.getAttribute('transform').split(',')[1]);
    }).map(function(g){ return g.getAttribute('data-id'); }); },
    hl:function(){ return hlId; },
    run:function(key){ applyPolicy(key); return body.getAttribute('data-policy'); },
    lens:function(name){ lens(name); return document.getElementById('legend-wave').hidden; }
  };

  // arriving from a geospatial row: open that case and mark it, briefly
  function revealTarget(){
    var id = location.hash.slice(1); if(!id) return;
    var card = document.getElementById(id); if(!card || !card.classList.contains('card')) return;
    var detail = card.querySelector('details'); if(detail) detail.open = true;
    card.classList.add('flash');
    setTimeout(function(){ card.classList.remove('flash'); }, 1800);
  }
  window.addEventListener('hashchange', revealTarget);
  revealTarget();
})();
"""



def geo_rows_html(rows: list[ScoredUseCase]) -> str:
    """The four cases where a map, not a spreadsheet, does the work."""
    short_action = {"A": "Fund now", "B": "Prove in a pilot", "C": "Park"}
    geo = sorted((r for r in rows if r.use_case.geospatial), key=lambda r: -r.npv)
    return "".join(
        f"""
      <div class="geo-row">
        <span class="geo-id">{esc(r.use_case.id)}</span>
        <div>
          <p class="geo-name"><a class="geo-link" href="#{esc(r.use_case.id)}">{esc(r.use_case.short)}</a></p>
          <p class="geo-method">{esc(r.use_case.spatial_method)}</p>
        </div>
        <span class="geo-npv">{eur(r.npv)}<span>{esc(short_action[r.tier])}</span></span>
      </div>"""
        for r in geo
    )


def render(
    portfolio: Portfolio,
    assumptions: Assumptions,
    rows: list[ScoredUseCase],
    plans: list[Workplan],
    shapes,
    markets: list[Market],
    wave_counts: dict[int, int],
) -> str:
    import json

    stats = summary(rows)
    top = sorted(markets, key=lambda m: -m.priority)[:10]
    max_priority = max(m.priority for m in markets) if markets else 1.0

    geo_rows = [r for r in rows if r.use_case.geospatial]
    geo_npv = sum(r.npv for r in geo_rows)
    total_npv = sum(r.npv for r in rows) or 1.0
    geo_share = geo_npv / total_npv

    market_rows = "".join(
        f"<tr><td>{esc(m.name)}</td><td>{m.iso3}</td><td class='num'>{m.wave}</td>"
        f"<td class='num'>{m.lpi:.1f}</td><td class='num'>{m.internet:.0f}%</td>"
        f"<td class='num'>{m.population / 1e6:.1f}m</td>"
        f"<td class='bar-cell'><div class='track'><span style='width:{m.priority / max_priority * 100:.0f}%;"
        f"background:{WAVE_COLOURS[m.wave]}'></span></div></td></tr>"
        for m in top
    )
    tier_legend = "".join(
        f'<span><i class="sw" style="background:{TIER_COLOURS[key]}"></i>{esc(assumptions.tier_labels[key])}</span>'
        for key in ("A", "B", "C")
    )

    # Everything the browser needs to re-run the decision rule lives in the page.
    case_json = json.dumps(
        [
            {
                "id": r.use_case.id,
                "npv": round(r.npv, 2),
                "build": round(r.profile.build_cost, 2),
                "payback": round(r.profile.payback_months, 2),
                "ttv": r.use_case.time_to_value_months,
                "feas": r.use_case.feasibility,
                "readi": r.use_case.data_readiness,
                "fit": r.use_case.strategic_fit,
            }
            for r in rows
        ],
        separators=(",", ":"),
    )
    preset_json = json.dumps(assumptions.policy_scenarios or {}, separators=(",", ":"))
    palette_json = json.dumps(
        {
            "tier": TIER_COLOURS,
            "wave": {str(k): v for k, v in WAVE_COLOURS.items()},
            "ramp": ["#f7ebe6", "#e8cdc1", "#c99b88", "#a86753", "#7a3830"],
            "labels": assumptions.tier_labels,
            "currency": assumptions.currency_symbol,
        },
        separators=(",", ":"),
    )
    default_policy = "base" if "base" in (assumptions.policy_scenarios or {}) else next(
        iter(assumptions.policy_scenarios or {"base": {}}), "base"
    )
    policy_buttons = "".join(
        f'<button data-policy="{key}" aria-pressed="{"true" if key == default_policy else "false"}">'
        f'{esc(spec.get("label", key))}</button>'
        for key, spec in (assumptions.policy_scenarios or {}).items()
    )
    first_spec = (assumptions.policy_scenarios or {}).get(default_policy, {})

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AI portfolio review for DHL — twelve use cases, four worth funding</title>
<style>{CSS}</style>
</head>
<body data-filter="all" data-policy="{default_policy}">

<header class="site">
  <div class="wrap">
    <a class="brand" href="#top">
      <span class="b1">Prepared for DHL Consulting</span>
      <span class="b2">AI transformation review</span>
    </a>
    <nav class="nav">
      <a href="#geospatial">Geography</a>
      <a href="#value">Value</a>
      <a href="#portrait">Portfolio</a>
      <a href="#cases">Cases</a>
      <a href="#roadmap">Roadmap</a>
      <a href="#method">Method</a>
      <a class="cta" href="portfolio.csv">Data (CSV)</a>
    </nav>
  </div>
</header>

<div class="hero" id="top">
  <div class="wrap">
    <div class="hero-grid">
      <div class="hero-main">
        <p class="hero-eyebrow">Work sample · Bonn · {esc(assumptions.currency)} · baseline {portfolio.baseline_year}</p>
        <h1>Twelve AI use cases,<br>four worth funding</h1>
        <p class="hero-lede">How I would run a Data &amp; AI portfolio review at DHL: frame the problem,
        price it on one model, decide what to fund — and say plainly what to stop.
        <strong>Where the answer depends on geography, that is my home ground.</strong></p>
      </div>
      <aside class="hero-meta">
        <p class="hm-h">The document</p>
        <dl>
          <div><dt>Client</dt><dd>DHL Group — Data &amp; AI, Bonn</dd></div>
          <div><dt>Scope</dt><dd>12 use cases · {len(markets)} markets</dd></div>
          <div><dt>Method</dt><dd>Value model + decision rule</dd></div>
          <div><dt>Evidence</dt><dd>Public data and stated assumptions only</dd></div>
        </dl>
      </aside>
    </div>
  </div>
  <div class="wrap crumbs">
    <span>Work sample</span><span class="sep">›</span><span>DHL Data &amp; AI</span>
    <span class="sep">›</span><span>Portfolio review</span>
  </div>
</div>

<main>
  <section class="intro">
    <div class="wrap">
      <p class="eyebrow">The recommendation</p>
      <h2 class="display display-lg" id="rec-headline">Four to fund, six to prove, two to stop</h2>
      <div class="figures">
        <div class="figure"><span class="n" id="kpi-npv">{eur(stats['tier_a_npv'])}</span>
          <span class="l">discounted net value from the funded cases</span></div>
        <div class="figure"><span class="n" id="kpi-build">{eur(stats['tier_a_build_cost'])}</span>
          <span class="l">build investment to release it</span></div>
        <div class="figure"><span class="n" id="kpi-count">{stats['tier_a_count']} / {stats['count']}</span>
          <span class="l">use cases that clear the funding bar</span></div>
        <div class="figure"><span class="n" id="kpi-markets">{len(markets)}</span>
          <span class="l">markets assessed for rollout sequencing</span></div>
      </div>
      <div class="narrative">{narrative(rows, len(markets), wave_counts)}</div>
    </div>
  </section>

  <div class="quote">
    <div class="wrap">
      <blockquote>The largest case is not the first one to fund.
      <span>Address quality pays back in five months and unlocks the rest.</span></blockquote>
      <cite>The sequencing argument, in one line</cite>
    </div>
  </div>

  <section id="geospatial">
    <div class="wrap">
      <p class="eyebrow">01</p>
      <h2 class="display">Where geography decides the answer</h2>
      <p class="dek">Four of the twelve cases cannot be sized without a spatial method — and they carry
      <strong>{geo_share * 100:.0f}% of the portfolio's present value</strong>. This is the part of the
      work I am personally equipped to build: geocoding and address matching, isochrone catchments,
      demand-surface clustering, and network simulation on real geometry.</p>
      <div class="geo-stats">
        <div><span class="n">{eur(geo_npv)}</span>
          <span class="l">of present value sits in cases that need a spatial method</span></div>
        <div><span class="n">{len(geo_rows)} / {len(rows)}</span>
          <span class="l">cases with a geospatial component, one of them a foundation case</span></div>
        <div><span class="n">{len(markets)}</span>
          <span class="l">markets sequenced on a readiness index rather than intuition</span></div>
      </div>
      <div class="geo-list">{geo_rows_html(rows)}</div>
      <figure>
        <div class="lens" id="lens" role="group" aria-label="Map lens">
          <button data-lens="wave" aria-pressed="true">Rollout wave</button>
          <button data-lens="priority" aria-pressed="false">Readiness</button>
          <button data-lens="population" aria-pressed="false">Population</button>
        </div>
        {world_map(shapes, markets)}
        <div class="legend" id="legend-wave">
          <span><i class="sw" style="background:{WAVE_COLOURS[1]}"></i>Wave 1 — anchor markets ({wave_counts[1]})</span>
          <span><i class="sw" style="background:{WAVE_COLOURS[2]}"></i>Wave 2 — scale ({wave_counts[2]})</span>
          <span><i class="sw" style="background:{WAVE_COLOURS[3]}"></i>Wave 3 — selective ({wave_counts[3]})</span>
          <span><i class="sw" style="background:{NODATA}"></i>Not assessed</span>
        </div>
        <div class="legend" id="legend-ramp" hidden>
          <span><i class="sw" style="background:#f7ebe6"></i>lowest fifth</span>
          <span><i class="sw" style="background:#c99b88"></i>middle</span>
          <span><i class="sw" style="background:#7a3830"></i>highest fifth</span>
          <span><i class="sw" style="background:{NODATA}"></i>Not assessed</span>
        </div>
        <div class="tablewrap">
          <table class="markets">
            <thead><tr><th>Market</th><th>ISO</th><th class="num">Wave</th><th class="num">LPI</th>
            <th class="num">Internet</th><th class="num">Population</th><th>Priority</th></tr></thead>
            <tbody>{market_rows}</tbody>
          </table>
        </div>
        <figcaption>Hover any country for its indicators, and switch the lens to change what the colour
        means: rollout wave, readiness score, or sheer population. Indicators: World Bank Open Data
        (CC BY 4.0), latest available year per country. Countries missing any input are left unassessed
        rather than imputed.</figcaption>
      </figure>
    </div>
  </section>

  <section id="value">
    <div class="wrap">
      <p class="eyebrow">02</p>
      <h2 class="display">Where the value sits — and what policy does to it</h2>
      <p class="dek">Ranked by three-year net present value, with payback printed at the right. Two cases
      destroy value as currently scoped; they are shown, not hidden. Then move the policy: the NPVs stay
      fixed, but the funding decision is a choice, so it should be a dial you can turn.</p>
      <div class="policy" role="group" aria-label="Funding policy">
        {policy_buttons}
      </div>
      <p class="policy-note"><strong id="policy-readout">{num_word(stats['tier_a_count'])} to fund ·
      {eur(stats['tier_a_npv'])}</strong><br><span id="policy-note">{esc(first_spec.get('note', ''))}</span></p>
      <figure>
        {value_bars(rows)}
        <div class="legend">{tier_legend}</div>
        <figcaption>Discount rate {assumptions.discount_rate * 100:.0f}%, benefits ramped
        {', '.join(f'{x * 100:.0f}%' for x in assumptions.ramp_curve)} over three years, run cost
        deducted every year. Switching policy re-tiers the portfolio in place; it does not touch a
        single euro of value.</figcaption>
      </figure>
    </div>
  </section>

  <section id="portrait">
    <div class="wrap">
      <p class="eyebrow">03</p>
      <h2 class="display">The portfolio at a glance</h2>
      <p class="dek">Value on the vertical axis, delivery difficulty on the horizontal. The top-left cell
      is where a case is both valuable and startable — and the single most valuable case is not in it.</p>
      <div class="filters" role="group" aria-label="Filter use cases">
        <button data-filter="all" aria-pressed="true">All twelve</button>
        <button data-filter="A" aria-pressed="false">Fund now</button>
        <button data-filter="B" aria-pressed="false">Prove in a pilot</button>
        <button data-filter="C" aria-pressed="false">Park</button>
        <button data-filter="geo" aria-pressed="false">Geospatial</button>
        <span class="count" id="count"></span>
      </div>
      <figure>
        {positioning_matrix(rows)}
        <figcaption>Each cell holds the cases that fall in it, ranked by value. Hover any case for its
        numbers. Difficulty combines delivery feasibility and data readiness on a five-point scale.</figcaption>
      </figure>
    </div>
  </section>

  <section id="cases">
    <div class="wrap">
      <p class="eyebrow">04</p>
      <h2 class="display">The twelve cases</h2>
      <p class="dek">Each card states the problem in the language of the business, the value drivers
      behind the number, what the case depends on, and what would make it fail. The division tag is the
      part that turns a good idea into somebody's programme.</p>
      <div class="cards">{''.join(case_card(row) for row in rows)}</div>
    </div>
  </section>

  <section id="roadmap">
    <div class="wrap">
      <p class="eyebrow">05</p>
      <h2 class="display">How it gets delivered</h2>
      <p class="dek">Two funded waves on one timeline, five gates each. Gate durations are derived from
      the case itself: weaker data readiness buys a longer proof phase, not a more optimistic plan.</p>
      <figure>
        {gantt(plans, rows)}
        <figcaption>G0 frame · G1 prove · G2 pilot · G3 scale · G4 run and measure. Hover a phase for its
        owner and its exit criterion. Parked cases are deliberately absent: they are a backlog, not a plan.</figcaption>
      </figure>
    </div>
  </section>

  <section id="method" class="band method">
    <div class="wrap">
      <p class="eyebrow">06</p>
      <h2 class="display">How the numbers were built</h2>
      <div class="method-grid">
        <div class="method-prose">
          <p><strong>Value.</strong> Each case is a short list of drivers — a volume times a unit value —
          multiplied by an adoption assumption, minus running cost. Nothing is a percentage-of-revenue
          guess. Every line is visible in <code>data/use_cases.json</code>.</p>
          <p><strong>Decision.</strong> Priority score = 0.40 value + 0.20 feasibility + 0.15 data readiness
          + 0.15 strategic fit + 0.10 speed. Two rules override the score: a negative NPV can never be
          funded, and a payback beyond 24 months cannot be tier A. Both are policy, not mathematics, which
          is why the policy switch in section 02 exists.</p>
          <p><strong>Plan.</strong> Phase durations are computed from data readiness and feasibility, so a
          case with weak data gets a longer proof phase. Gate G1 requires beating the baseline by 30% of the
          modelled effect on real data, or the case stops.</p>
          <p><strong>Rollout.</strong> Market readiness is a z-scored composite of three open indicators,
          scaled by population, then split into waves by share. No proprietary data, no imputation.</p>
        </div>
        <aside class="method-sheet">
          <p class="sheet-h">Assumption sheet</p>
          <dl>
            <div><dt>Discount rate</dt><dd>{assumptions.discount_rate * 100:.0f}%</dd></div>
            <div><dt>Benefit ramp</dt><dd>{' · '.join(f'{x * 100:.0f}%' for x in assumptions.ramp_curve)}</dd></div>
            <div><dt>Horizon</dt><dd>{assumptions.npv_years} years</dd></div>
            <div><dt>Funding bar</dt><dd>score ≥ {assumptions.tiers['A']:.2f}</dd></div>
            <div><dt>Payback cap</dt><dd>{int(first_spec.get('payback_cap', 24))} months</dd></div>
            <div><dt>Markets assessed</dt><dd>{len(markets)}</dd></div>
          </dl>
          <p class="sheet-note">Each line above is one value in
          <code>data/assumptions.json</code>. Change it and the page recomputes — nothing is typed twice.</p>
        </aside>
      </div>
      <p class="disclaimer">{esc(portfolio.disclaimer)}</p>
    </div>
  </section>
</main>

<footer>
  <div class="wrap">
    <span>Prepared in Bonn, December 2026 · one command rebuilds this page, no network needed.</span>
    <span>Source: <code>data/use_cases.json</code> + cached World Bank indicators</span>
  </div>
</footer>

<div id="tip"></div>
<script type="application/json" id="case-data">{case_json}</script>
<script type="application/json" id="preset-data">{preset_json}</script>
<script type="application/json" id="palette-data">{palette_json}</script>
<script>{JS}</script>
</body>
</html>
"""
