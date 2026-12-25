# Decision memo: where to put the next euro of AI investment

**Work sample.** Written as the one-page memo that would accompany the
[interactive brief](docs/index.html). Figures come from `data/use_cases.json`; all monetary
inputs are illustrative and calibrated to the scale of a global parcel and logistics
operator. No non-public company data is used.

---

**To** Data & AI leadership, with the business sponsors
**From** Portfolio review
**Subject** Twelve use cases assessed; recommend funding four, piloting six, stopping two

### The question we were asked

We have more AI ideas than capacity. Which ones do we fund in the next cycle, which do we
test cheaply, and which do we stop before they consume a team?

### What we did

Every candidate was written up in the same shape: the business problem, who feels it, the
value drivers as volume × unit value, the adoption we are prepared to assume, the build and
run cost, and what the solution depends on. Twelve cases went through one value model, one
decision rule and one delivery template, so the comparison is between cases rather than
between the enthusiasm of their sponsors. Each case also names the division that would own
it, and — where the answer depends on geography — the spatial method it requires. A value
number nobody can deliver is not a value number.

Two rules were fixed before the numbers were seen: **nothing with a negative NPV can be
funded**, and **nothing that takes longer than 24 months to pay back can be funded
immediately**, whatever it scores.

### What we found

**1. The portfolio is not short of value; it is short of sequencing.** The four funded cases
need €13.1m of build investment and return €24.0m of discounted net value over three years.
But the largest single case — route optimisation at €11.4m — depends on an address foundation
that pays back in 5.6 months. Ranking by value would start the wrong project first.

**2. Six cases are genuinely uncertain, not merely lower value.** They have positive NPVs and
plausible technology, but rely on data that does not exist in usable form yet, or on adoption
we cannot yet evidence. They are worth a pilot with a hard stop, not a programme.

**3. Two cases should be stopped.** Customs documentation automation and network scenario
simulation both fail on money, not on technology: one has a 22-month payback because document
variability is regulatory rather than technical, the other is a multi-year capability build
that cannot return its cost inside the horizon. Stopping them is the cheapest decision
available this quarter.

### Recommendation

| | Cases | What happens next |
| --- | --- | --- |
| **Fund now** | Address quality · Invoice audit · ETA prediction · Route optimisation | Wave 1, staggered starts, G1 gate at week 6–11 |
| **Prove** | Emissions reporting · Pickup-point siting · Hub forecasting · SME churn · Agent copilot · Claims | Wave 2, PoC on real data, stop if G1 misses |
| **Stop** | Customs automation · Network simulation | Re-scope or park; revisit next cycle |

Wave 1 is deliberately front-loaded with the two cases that create reusable foundations —
address quality and invoice line data — because four of the remaining cases consume them.

### If the envelope changes

The four calls above are correct at a 24-month payback tolerance and the stated weights. They
are not the only defensible answer, which is why the brief lets the reader move the dial:

- **Tight capital** (12-month payback tolerance, feasibility weighted higher) funds **three** cases:
  route optimisation drops to "prove" because its value lands late, while address quality —
  5.6-month payback, foundation for the rest — stays in.
- **Growth** (tolerance doubled, value weighted lower) funds **six**: the pilot cases with
  decent economics come in, and the two negative-NPV cases stay out under every setting.

What never moves is the two cases that destroy value, and what always moves first is the
foundation case. That is the point of writing the rule down: the argument becomes about the
envelope, not about whose idea is better.

### Where geography decides the answer

Four of the twelve cases cannot be sized without a spatial method — address resolution,
isochrone catchments, demand-surface clustering, network simulation — and they carry 57% of
the portfolio's value. The rollout is the same argument at country scale: 147 markets scored
on logistics readiness, mapped, and cut into three waves (37 / 59 / 51), so "where first" is
answered with a map rather than a hunch.

### What would change our mind

- If route optimisation's value depends on driver-hour savings we cannot actually realise
  under existing shift agreements, its business case halves and it drops to wave two.
- If address data proves cleaner than assumed, the foundation case shrinks and route
  optimisation moves forward.
- If pickup-point volume data turns out to be address-complete in three markets, the siting
  case becomes a wave-one candidate instead of a pilot.

### Next 90 days

1. Confirm the two foundation cases with finance and name a business owner for each (week 2).
2. Run G1 proofs on real data for both; the test is whether we beat the baseline by 30% of the
   modelled effect, not whether the model trains.
3. Bring the six pilot candidates back with a data inventory attached, so the next review
   argues about evidence rather than estimates.
4. Publish the decision rule and the value template as the standing method, so the next
   twenty ideas arrive already in a comparable shape.

---

The full analysis, including every assumption, is in the [brief](docs/index.html). Every
number traces to one line in `data/use_cases.json`; change the line, re-run
`python run.py report`, and the recommendation re-sorts.
