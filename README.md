# AI Transformation Workbench

From business problem to funded AI use case, with the arithmetic visible.

Twelve candidate AI use cases, each owned by a real DHL division, one value model, an
explicit decision rule that can be re-tuned in front of you, a gate-based delivery plan and
a market rollout sequence mapped country by country. One command rebuilds the whole review
as a single, offline HTML brief.

**[Open the brief](https://caoqyqianyi.github.io/ai-transformation-workbench/)** · no network needed once loaded

![The generated brief](docs/preview.png)

---

## Why this exists

I built this as a work sample for the *Consultant AI Transformation* role in DHL Data & AI
(Bonn). The role is not about building models. It is about turning a vague business
problem into a structured use case with a number attached, deciding what gets funded, and
keeping delivery honest through gates and stakeholder narratives.

So rather than a model or a dashboard, this is the working method itself, encoded: the
judgement calls are written down as rules, the numbers are traceable line by line, and the
output is the artefact a steering committee would actually read.

**This is not a DHL project.** No non-public DHL data is used, and every monetary input is
an illustrative assumption, clearly labelled as such. The method is the point.

The visual language follows DHL Group's brand system — DHL red `#D40511`, DHL yellow
`#FFCC00`, a 1280px grid, square corners, no gradients. The proprietary *Delivery*
typeface is not redistributed here; the brief falls back to the same stack DHL's own
site declares, `Helvetica Neue, Helvetica, Arial`. Nothing is fetched at runtime, so the
page still opens from a USB stick.

## How it maps to the role

| What the job asks for | Where it lives here |
| --- | --- |
| Capture business needs, facilitate problem framing | `G0 Frame` gate: signed-off problem statement, value hypothesis, data inventory (`workplan.py`) |
| Translate needs into use cases with objectives, value, priorities and initial plans | `value.py` (six-line business case), `scoring.py` (weighted priority with hard guard rails), `workplan.py` (phased plan per case) |
| Keep use cases anchored in a real business owner | Every case carries a `division` field (Express, Post & Parcel Germany, Supply Chain, Global Forwarding, eCommerce, Group functions); the brief shows it on the card, so a good idea is attached to somebody's programme |
| Steer delivery with technical teams, hold scope and priorities | Gate exit criteria derived from the case itself; G1 fails the case if it cannot beat the baseline by 30% of the modelled effect |
| Support adoption and rollout with clear narratives | Adoption assumption per case, G3/G4 phases, and the market map in section 03: which markets first, and why |
| Contribute internal standards, templates and playbooks | The whole repository is the playbook: `data/*.json` are the templates, the rules are code, the brief is the output |
| Board and steering materials for senior stakeholders | Sections 01–02: the portfolio on one page, value ranked, an explicit "stop these two" recommendation — plus the policy switch, which is exactly the slide a steering committee argues with |

## What it produces

```
python run.py report
```

```
brief     docs/index.html  (291 KB)
portfolio docs/portfolio.csv  (12 cases)

4 to fund, 6 to prove, 2 to park  ·  funded NPV 24.0m on 13.1m build
markets   147 assessed  ·  waves 37/59/51
```

The brief has six sections, and three of them are interactive:

1. **The portfolio at a glance** — value against delivery difficulty; filter by decision or by
   spatial dependency and every number downstream of the filter follows
2. **Where the value sits** — ranked by NPV with payback, plus a **policy switch**: *as written*,
   *tight capital*, *growth*. The NPVs never move; the funding calls recompute live, because
   in a real review the budget envelope is a choice, not a fact
3. **Where geography decides the answer** — the four cases that cannot be sized without a
   spatial method, worth €18.2m (57% of portfolio NPV), over a **three-lens market map**:
   rollout wave, readiness score, or sheer population
4. **The twelve cases** — division, problem, value drivers, the spatial method where one applies,
   dependencies, risks, and the binding constraint for each
5. **How it gets delivered** — five gates per case, durations derived from data readiness
6. **How the numbers were built** — the method in prose plus the assumption sheet it reads from,
   stated plainly enough to be argued with

## The numbers

| | |
| --- | --- |
| Cases assessed | 12 |
| Fund now / prove / park | 4 / 6 / 2 |
| Funded NPV (3 years, 8% discount) | €24.0m |
| Build investment to release it | €13.1m |
| Fastest payback | 5.6 months (address quality) |
| Largest single case | €11.4m NPV (route optimisation) |
| Cases that need a spatial method | 4, carrying €18.2m — 57% of portfolio NPV |
| Markets assessed for sequencing | 147, in 3 waves |

The interesting result is not the €24m. It is that **the largest case is not the first thing
to do**: route optimisation carries the most value but depends on an address foundation that
pays back in under six months. Sequencing beats ranking.

## Quickstart

No dependencies, no virtualenv, Python 3.10+.

```bash
python run.py report        # rebuild docs/index.html and docs/portfolio.csv
python run.py list          # ranked portfolio in the terminal
python run.py plan UC-03    # full gate-by-gate workplan for one case
python run.py check         # validate the data files
```

Or as a package:

```bash
pip install -e .
python -m aitw report
```

Tests (51, standard library `unittest`):

```bash
python -m unittest discover -s tests -t .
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
  assumptions.json  discount rate, weights, tier cut-offs, rollout policy, policy scenarios
  cache/            World Bank snapshot, world geometry, ISO country codes
scripts/
  fetch_market_data.py   refresh the World Bank snapshot
tests/                  51 tests, no test framework required
docs/index.html         the generated brief (this is also the Pages site)
CASE_STUDY.md           the same analysis written as a client deliverable
docs/method.md          the method in full, including its weaknesses
```

## Where the geospatial work sits

My background is geospatial analysis and visualisation, and logistics is a location problem
before it is a modelling problem: where parcels are handed over, how stops are batched, how
addresses resolve, where a hub sits. That is not a footnote in this review — it is a sixth of
the portfolio by count and **57% of it by value (€18.2m of €31.7m)**.

The four spatial cases each name the method they need, not just the outcome:

- **Address quality** — batch geocoding and reference matching, conflating three geometry
  sources into one canonical location, so downstream joins stop silently dropping parcels
- **Route optimisation** — road-graph routing with distance-time matrices over ~40k stops,
  then spatial partitioning of the delivery day into batches
- **Pickup-point siting** — isochrone catchments and demand-surface clustering on a hex grid,
  then a siting optimiser over candidate parcel points
- **Network simulation** — graph simulation on the real network with a geospatial overlay, so
  closing a depot is answered as a geometry question rather than a spreadsheet question

Section 03 then does the same thing to the rollout itself: a readiness index built from open
indicators, mapped, and ranked into three waves — with a lens switch between rollout wave,
readiness score and sheer population, because "where first" depends on which question you are
asking.

The map is generated as inline SVG from a 110 m TopoJSON, with own projection code and an
antimeridian split. No tile server, no map library, no network call: it has to survive being
opened on a plane and printed on A4.

## Data and honesty

| Source | Used for | Licence |
| --- | --- | --- |
| World Bank Open Data | LPI, internet penetration, GDP per capita, population | CC BY 4.0 |
| `world-atlas` 110m countries (Natural Earth derived) | map geometry | public domain |
| `datasets/country-codes` | ISO numeric ↔ alpha-3 join | public domain |

- The **indicators are real** and cached, so the numbers reproduce exactly offline.
- The **money is invented**, deliberately and visibly, at the scale of a global parcel operator.
- Countries missing any indicator are **left unassessed**, not imputed.
- Tier cut-offs are a management decision, not a data-derived result, and the brief says so.

## What I would change with real data

- Replace illustrative volumes with scan-event and invoice-line distributions, and re-base the
  benefit ramp on actual adoption curves rather than a three-point assumption.
- Add a second, adversarial sizing pass per case: what has to be true for this number to be
  half of what we claim.
- Track realised value against the business case monthly; a portfolio review that never
  updates its own numbers is theatre.

## Licence

MIT. See [LICENSE](LICENSE).
