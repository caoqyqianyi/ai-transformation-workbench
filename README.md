# AI Transformation Workbench

Twelve AI use cases, one value model, one decision rule — and a map that says where to start.

A work sample for the *Consultant AI Transformation* role in DHL Data & AI (Bonn). It does
what the role does: take a pile of candidate ideas, price them on a single model, decide what
gets funded, and keep delivery honest with gates.

**[Open the brief →](https://caoqyqianyi.github.io/ai-transformation-workbench/)** · no network needed once loaded

<p align="center">
  <img src="docs/preview.png" alt="The brief: hero, recommendation and headline figures" width="100%">
</p>

<p align="center"><sub>The brief is one self-contained HTML file. Nothing is fetched at runtime.</sub></p>

## What it is

Not a model and not a dashboard — the working method, written down as rules and arithmetic:

- **Twelve use cases**, each owned by a real division (Express, Post & Parcel Germany, Supply
  Chain, Global Forwarding, eCommerce, Group functions), each with value drivers, build and run
  cost, dependencies and a named failure mode.
- **One value model.** Volume × unit value × adoption, minus running cost, discounted over three
  years. Every euro traces to a line in `data/use_cases.json`.
- **One decision rule** that can be re-tuned in front of you — three funding policies, live.
- **A spatial spine.** Four cases cannot be sized without a spatial method, and they carry 57%
  of the portfolio's value. It is section 01 of the brief, on purpose: I open with the part
  of the work I can build myself.

## The numbers

| | |
| --- | --- |
| Cases assessed | 12 |
| Fund now / prove / park | **4 / 6 / 2** |
| Funded NPV (3 years, 8% discount) | **€24.0m** on €13.1m of build |
| Fastest payback | 5.6 months — address quality |
| Largest single case | €11.4m — route optimisation, and it is *not* first |
| Cases needing a spatial method | 4, carrying €18.2m (57%) |
| Markets sequenced | 147, in three waves (37 / 59 / 51) |

## What you can move on the page

The same twelve cases appear four times — as pills in the matrix, bars in the value chart, rows in
the delivery timeline, cards in the register. They are wired to each other: hover a case anywhere
and it marks itself in the other three views, click it and the card opens where you are standing.

### 1. The geography — section 01

Four cases name the spatial method they need — batch geocoding and reference matching, road-graph
routing over ~40k stops, isochrone catchments on a hex grid, network simulation on real geometry.
Under them, the rollout itself: 147 markets scored on open indicators and cut into three waves,
with a lens switch between **rollout wave**, **readiness score** and **population**, because
"where first" is three different questions.

<p align="center">
  <img src="docs/shot-map.png" alt="Rollout waves by market, with lens switch" width="100%">
</p>

### 2. The decision rule — section 02

The NPVs are a fact about the business case; the funding call is a choice. Switch policy and the
portfolio re-tiers in place — *as written* funds four, *tight capital* three, *growth* six — and
the headline, the bars and every case card follow. Click the `3-year net present value` or
`payback` column header and the table re-ranks itself: payback order is a different order of
business, and seeing both is the point.

<p align="center">
  <img src="docs/shot-policy.png" alt="Value ranked by NPV with the policy switch" width="100%">
</p>

### 3. The delivery plan — section 05

Five gates per case. Durations are computed from data readiness and feasibility, so a weak case
buys a longer proof phase instead of a more optimistic plan. Parked cases are deliberately absent:
they are a backlog, not a roadmap.

<p align="center">
  <img src="docs/shot-gantt.png" alt="Gate-based delivery timeline by wave" width="100%">
</p>

## How it maps to the role

| What the job asks for | Where it lives here |
| --- | --- |
| Frame business needs, facilitate workshops | `G0 Frame` gate: signed-off problem statement, value hypothesis, data inventory |
| Turn needs into use cases with value, priority and a plan | `value.py` (business case), `scoring.py` (weighted rule + guard rails), `workplan.py` |
| Keep a case anchored to a business owner | `division` field on every case, shown on the card |
| Steer delivery, hold scope | Gate exit criteria derived from the case; G1 fails it if it cannot beat baseline by 30% of the modelled effect |
| Support adoption with clear narratives | Adoption assumption per case, plus the market map in section 01 |
| Board and steering materials | Sections 02–03: portfolio on one page, value ranked, an explicit "stop these two" — and the policy slide a committee actually argues with |

## Where the geospatial work sits

Logistics is a location problem before it is a modelling problem: where parcels are handed over,
how stops are batched, how addresses resolve, where a hub sits. That is not a footnote here — it
is a sixth of the portfolio by count and **57% of it by value**.

- **Address quality** — batch geocoding and reference matching, conflating three geometry sources
  into one canonical location, so downstream joins stop silently dropping parcels
- **Route optimisation** — road-graph routing with distance-time matrices over ~40k stops, then
  spatial partitioning of the delivery day into batches
- **Pickup-point siting** — isochrone catchments and demand-surface clustering on a hex grid, then
  a siting optimiser over candidate parcel points
- **Network simulation** — graph simulation on the real network with a geospatial overlay, so
  closing a depot is answered as a geometry question

The map is generated as inline SVG from a 110 m TopoJSON, with its own projection code and an
antimeridian split — no tile server, no map library, no network call. It has to survive being
opened on a plane and printed on A4.

## Run it

No dependencies, no virtualenv, Python 3.10+.

```bash
python run.py report        # rebuild docs/index.html and docs/portfolio.csv
python run.py list          # ranked portfolio in the terminal
python run.py plan UC-03    # full gate-by-gate workplan for one case
python run.py check         # validate the data files
```

```
brief     docs/index.html  (291 KB)
portfolio docs/portfolio.csv  (12 cases)

4 to fund, 6 to prove, 2 to park  ·  funded NPV 24.0m on 13.1m build
markets   147 assessed  ·  waves 37/59/51
```

Tests (51, standard library `unittest`):

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -t .
```

## Repository map

```
src/aitw/
  models.py     data model, validation, loading
  value.py      business case arithmetic: benefit, payback, NPV, ROI
  scoring.py    weighted prioritisation, tiering, guard rails
  workplan.py   gate-based delivery plan, durations from data readiness
  market.py     rollout readiness index and wave assignment
  geo.py        TopoJSON reader, equirectangular projection, SVG paths
  render.py     the whole brief, as one self-contained HTML file
  cli.py        report / list / plan / check
data/
  use_cases.json    the twelve cases, every assumption visible
  assumptions.json  discount rate, weights, tier cut-offs, policy scenarios
  cache/            World Bank snapshot, world geometry, ISO country codes
docs/index.html     the generated brief (this is also the Pages site)
CASE_STUDY.md       the same analysis written as a client memo
docs/method.md      the method in full, including its weaknesses
tests/              51 tests, no test framework required
```

## Data and honesty

| Source | Used for | Licence |
| --- | --- | --- |
| World Bank Open Data | LPI, internet penetration, GDP per capita, population | CC BY 4.0 |
| `world-atlas` 110m countries | map geometry | public domain |
| `datasets/country-codes` | ISO numeric ↔ alpha-3 join | public domain |

- The **indicators are real** and cached, so the numbers reproduce exactly offline.
- The **money is invented**, deliberately and visibly, at the scale of a global parcel operator.
  No non-public DHL data is used and this is not a DHL project.
- Countries missing any indicator are **left unassessed**, not imputed.
- Tier cut-offs are a management decision, not a data-derived result, and the brief says so.

The layout borrows DHL Group's structure — the yellow hero band, a 1280 px grid, square corners,
no gradients, hairline rules — and then turns the volume down. The band is butter `#F6E5BC` instead
of `#FFCC00`; DHL red becomes a muted brick `#96493D` that carries the eyebrows, the links and the
funded value; the map steps `#A15A46` → `#C89A7C` → `#EDD8BE`, with warm greys `#6F6A63` and
`#C6BFB5` for the tiers beneath A and neutral grey for markets left unassessed. Nothing on the page
is saturated enough to shout, and negative money stays grey on purpose. The proprietary *Delivery*
typeface is not redistributed; the brief uses the fallback stack DHL's own site declares,
`Helvetica Neue, Helvetica, Arial`.

## What I would change with real data

- Replace illustrative volumes with scan-event and invoice-line distributions, and re-base the
  benefit ramp on actual adoption curves rather than a three-point assumption.
- Add an adversarial sizing pass per case: what has to be true for this number to be half of what
  we claim.
- Track realised value against the business case monthly. A portfolio review that never updates
  its own numbers is theatre.

## Licence

MIT. See [LICENSE](LICENSE).
