# Method

The brief is only worth reading if you can attack the numbers in it. This note sets out
every rule the code applies, and then the places where the method is weak.

---

## 1. Framing a case

Each use case is one record in `data/use_cases.json`. The fields exist to force four
questions before anyone talks about models:

- **What is the problem, in the language of the business?** One paragraph, no technology.
- **Who feels it?** Named users, not "the organisation".
- **What is the value, as volume × unit value?** A short list of drivers. No
  percentage-of-revenue heuristics, because those cannot be argued with.
- **What does it depend on, and what would make it fail?** Data dependencies and named risks,
  both shown on the card.

## 2. Value model

For a case with value drivers $d_i$ (a volume $v_i$ times a unit value $u_i$), an adoption
assumption $a$, running cost $c_{\text{run}}$, build cost $c_{\text{build}}$, and a ramp
$r_y$ for year $y$:

$$B_{\text{gross}} = \sum_i v_i u_i \qquad B_{\text{real}} = a \cdot B_{\text{gross}}
\qquad N = B_{\text{real}} - c_{\text{run}}$$

$$\text{payback (months)} = \frac{c_{\text{build}}}{N / 12}$$

$$\text{NPV} = -c_{\text{build}} + \sum_{y=1}^{3} \frac{N \cdot r_y}{(1 + d)^y}$$

with $d = 8\%$ and $r = (0.35,\,0.75,\,1.0)$. ROI over the horizon is undiscounted
benefit divided by total cost, minus one.

The ramp is the most consequential assumption in the model and the least evidenced. It says
that in year one we realise 35% of the at-scale benefit. A case that survives a slower ramp
is a good case; a case that only works at 100% adoption in year one is a slide, not a plan.

## 3. Decision rule

$$\text{score} = 0.40\,V + 0.20\,F + 0.15\,D + 0.15\,S + 0.10\,T$$

| Term | Meaning | Scale |
| --- | --- | --- |
| $V$ | value — log-scaled NPV, min–max normalised **within the portfolio** | 0–1 |
| $F$ | delivery feasibility, as assessed | 1–5 → 0–1 |
| $D$ | data readiness | 1–5 → 0–1 |
| $S$ | strategic fit | 1–5 → 0–1 |
| $T$ | speed — months to first value against an 18-month horizon | 0–1 |

Two rules override the score:

1. **Negative NPV can never be tier A**, whatever it scores on fit or speed.
2. **Payback beyond 24 months cannot be tier A** — it becomes a pilot instead.

Tier cut-offs (0.79 for A, 0.68 for B) are a management decision. They are a parameter in
`assumptions.json`, not a derived quantity, and the brief says so on the page.

Every case also carries the **division** that would own it (Express, Post & Parcel Germany,
Supply Chain, Global Forwarding, eCommerce, Group functions), and the four spatial cases carry
the **spatial method** they need. Two fields, but they are the difference between a portfolio
of ideas and a portfolio of programmes.

Log-scaling value before normalising matters: one €11m case would otherwise compress every
other case into the bottom fifth of the range and the matrix would say nothing.

### 3.1 Policy scenarios

The NPVs are a fact about the business case; the funding call is a choice. Three settings are
declared in `assumptions.json` and can be switched in section 02 of the brief:

| Scenario | Weights (V / F / D / S / T) | Payback cap | Tier A | Tier B |
| --- | --- | --- | --- | --- |
| As written | 0.40 / 0.20 / 0.15 / 0.15 / 0.10 | 24 months | 0.79 | 0.68 |
| Tight capital | 0.35 / 0.25 / 0.15 / 0.15 / 0.10 | 12 months | 0.80 | 0.72 |
| Growth | 0.50 / 0.15 / 0.10 / 0.15 / 0.10 | 36 months | 0.78 | 0.66 |

Switching a scenario re-tiers the portfolio and changes the funded set — as written 4 cases,
tight capital 3, growth 6 — without touching a single euro of value. The browser recomputes the
same rule the Python module applies; `tests/test_render.py` and a headless probe check that the
two agree case by case, so the interactive page is not a second, private implementation.

## 4. Delivery plan

Five gates: **G0 frame → G1 prove → G2 pilot → G3 scale → G4 run and measure.**

Durations are computed, not typed:

- G0 = 2 weeks, fixed
- G1 = 4 + 1.5 × (5 − data readiness) + 1.0 × (5 − feasibility)
- G2 = 6 + 1.5 × (5 − feasibility)
- G3 = 8 + 2.0 × (5 − feasibility)
- G4 = 4 weeks, rolling

So a case with poor data and high delivery risk gets a proof phase of ~14 weeks instead of ~6.
The gate criteria are written to be falsifiable: **G1 passes only if the measured effect on
real data reaches 30% of the modelled effect**, otherwise the case stops. That single rule is
what separates a portfolio from a wish list.

Scheduling: wave 1 starts at week 0 and staggers by 3 weeks, because the same platform team
cannot start four things in the same week. Wave 2 starts at week 20. Tier C cases are **not
scheduled at all** — they are a backlog, and drawing them on a roadmap would imply a
commitment nobody made.

## 5. Rollout

Markets are scored on a readiness index built from three World Bank indicators
(LPI, internet penetration, GDP per capita), each z-scored then min–max normalised to 0–1
and combined 0.4 / 0.3 / 0.3, then blended with population scale at 0.65 / 0.35. The ranked
list is cut into waves by share: 25% / 40% / 35%.

Only countries with all four indicators are assessed. Everything else is drawn as
*not assessed* rather than imputed, because a readiness index built on guesses is worse than
an honest gap.

The map carries three lenses over the same geometry: **rollout wave** (the decision), readiness
score (a five-step quantile ramp), and population (also quantile). The lens switch exists
because "where first" is three different questions, and a single choropleth quietly answers
only one of them.

## 6. Where this method is weak

Stated plainly, because a method that hides its weaknesses is not a method:

1. **Benefits are gross.** No cannibalisation, no offsetting cost in the business, no
   double-counting check between cases that share a benefit (for example, ETA prediction and
   contact deflection both claim fewer contacts).
2. **The adoption ramp is a guess.** Three points, no evidence behind them. The right fix is a
   reference class of comparable deployments, which I do not have.
3. **One discount rate for all cases.** A regulated reporting case and a novel optimisation
   case do not carry the same risk and should not be discounted the same.
4. **The readiness index is a proxy.** LPI measures a country's logistics environment, not our
   delivery capability in it. A real assessment would use our own operational data.
5. **Interdependencies are narrative, not modelled.** The sequencing argument (address quality
   before route optimisation) is visible in the roadmap but is not enforced by the code.
6. **Single currency, no FX, no inflation.** Fine for a first-pass portfolio, not for a
   five-year investment case.

## 7. Reproducibility

- The World Bank snapshot is cached in `data/cache/`, so `python run.py report` produces an
  identical brief with no network access.
- `scripts/fetch_market_data.py` refreshes the snapshot and records the indicator vintage.
- 51 tests cover the arithmetic, the guard rails, the scheduling logic, the projection
  (including the antimeridian split) and the rendered output.
- The HTML is generated with the standard library only — no template engine, no chart library,
  no build step. If it renders on my machine it renders on yours.
