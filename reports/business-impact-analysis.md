# Business Impact Analysis and Recommendations

Recommendations below use independently audited values. Scenario amounts are gross eligible transaction value or assumed avoided costs, not realized profit. No causal effects are claimed.

## Observed facts

- Gross eligible value: INR 9,435,680,995.46, ex-GST/pre-refund; 1,809,384 eligible rows.
- Revenue growth: -0.247% in 2023 and 0.260% in 2024.
- Return fields disagree on 650,413 rows; 424,805 status-returned rows have no return date.
- Delivery: mean 9.00 days for 1,567,973 valid durations; no SLA exists.
- Two top states account for 27.04% of gross eligible value; mean annual COD count is 111,374.
- Customer repeat rate is 92.98% using 2+ transactions; YES/NO loyalty association p=0.837.

## Statistical evidence and interpretation

The seven tested relationships have no Holm-significant results and very small effects. Category behavior is similar on observed returns. Revenue flatness and regional concentration are descriptions, not causes. Return disagreement is an operational measurement issue; its financial loss cannot be computed from these fields.

## Plausible interpretations

- Nearly flat annual value suggests the observed business is not growing materially in this period; available data do not identify the cause.
- Revenue concentration may justify testing geographic resilience, but state volume is not population-adjusted opportunity.
- High repeat activity shows customers transact repeatedly; the loyalty association does not explain or cause that behavior.
- Return-label conflicts plausibly reflect process or integration gaps; confirm with operational source systems before remediation decisions.

## Business assumptions

- COD scenarios assume that 20% of average annual COD orders shift incrementally and that INR 50/75/100 is a realized avoided cost before incentives and fees.
- Growth sensitivities assume incremental value without cannibalization; they are not forecasts or profit.
- The return sensitivity assumes an illustrative one-percentage-point absolute reduction and full retention of average flagged-order gross value; it is not an estimated treatment effect.
- Delivery has no monetized benefit until promised dates and costs of delay are available.

## Prioritized recommendations

### P0: Reconcile return event, status, and return date

**Problem and evidence:** Return indicators disagree and status returns lack dates. 225,608 flag-only; 424,805 status-only; 424,805 status-returned rows lack dates.

**Intervention and benefit:** Define source-of-truth event transitions; reconcile historical rows; monitor completeness. Reliable official return, reason, and refund KPIs.

**Financial impact:** INR 3,070,953,823 eligible gross transaction value attached to discrepant rows; exposure to reconcile, not loss/savings.

**Method and assumptions:** Independent sum of eligible value on rows where the two return labels disagree. No source field assumed authoritative.

**Risks and KPIs:** Requires operations/finance event rules; do not infer a loss from this gross amount. KPIs: Flag/status concordance; date completeness; refund linkage.

### P1: Run a randomized return-reason intervention pilot

**Problem and evidence:** Flag return rate is 15.03% but source return signals conflict. 300,549 flag returns; mean eligible gross order value on these rows INR 4,701.65; category rates 14.93%-15.15%.

**Intervention and benefit:** After data reconciliation, test targeted product information, expectation-setting, and support changes with holdouts. Measure preventable return reasons and any retained order value.

**Financial impact:** Scenario: INR 94,032,940 gross order value for 1 pp absolute return-rate reduction (20,000 records), assuming each avoided return retains average flagged-order value; not net savings.

**Method and assumptions:** 2,000,000 x 1% x (eligible gross value on flag returns / 300,549). 1 pp is only a sensitivity assumption; full mean value retained is assumed.

**Risks and KPIs:** No causal effect established; refunds and source mismatch prevent translating this to net benefit. KPIs: Validated return rate/reason; randomized treatment-control lift; net refund value.

### P1: Pilot a COD-to-UPI incentive with a holdout

**Problem and evidence:** COD represents a meaningful payment choice; actual handling-cost savings are unavailable. Mean observed COD volume 111,374/year; 20% shift = 22,275.

**Intervention and benefit:** Test limited incentive or checkout nudge against control; track switching, completion, fees, and costs. Potential avoided COD cost if switching is incremental and benefit exceeds fees/incentive.

**Financial impact:** Annualized scenarios: INR 1,113,737 / 1,670,605 / 2,227,473 at INR 50/75/100 per shifted order; not realized savings.

**Method and assumptions:** Average annual COD count x 20% assumed incremental shift x assumed cost saving/order. Annual volume is mean of 2022-24; assumed savings are before incentives/fees.

**Risks and KPIs:** Need measured COD handling cost and UPI fees; customer conversion may change. KPIs: Incremental UPI share vs holdout; net cost per completed order; conversion.

### P1: Diagnose flat revenue and test incremental growth levers

**Problem and evidence:** Eligible gross transaction value is flat across 2022-2024. YoY: -0.247% (2023) and 0.260% (2024); 2024 baseline INR 3,148,076,036.

**Intervention and benefit:** Analyze funnel, cohorts, and basket size; experiment with channel/retention offers. Measured incremental sales rather than untested broad discounts.

**Financial impact:** 1% of 2024 gross value = INR 31,480,760 scenario gross transaction value, not profit or forecast.

**Method and assumptions:** 2024 eligible value x illustrative 1% lift. Assumes incrementality/no cannibalization; ignores COGS and operating costs.

**Risks and KPIs:** Only three annual observations; no causal growth driver can be inferred. KPIs: Incremental value vs control; conversion; repeat rate; net sales after refunds.

### P2: Test state growth outside Maharashtra and Delhi

**Problem and evidence:** Two states contribute 27.04% of eligible value. Top two gross value INR 2,551,569,889; remaining states INR 6,884,111,107.

**Intervention and benefit:** Run localized assortment or marketing tests with matched control markets. Potential geographic diversification, measured with incremental outcomes.

**Financial impact:** 1% lift on non-top-two baseline = INR 68,841,111 scenario gross transaction value, not profit.

**Method and assumptions:** Non-top-two eligible value x illustrative 1%. No substitution; comparable control and measurement; scenario only.

**Risks and KPIs:** State codes are not population-adjusted opportunity; no causal lift known. KPIs: Incremental value/customer acquisition cost by state; concentration share.

### P1: Instrument promised and actual delivery events

**Problem and evidence:** Duration coverage is incomplete and no SLA is available. Valid duration 1,567,973, mean 9.00 days; missing dates 399,817; early dates excluded 32,210.

**Intervention and benefit:** Capture promised and actual timestamps, carrier and service level; monitor completeness and durations. Reliable delivery diagnostics and later service-level management.

**Financial impact:** INR impact not estimable from available fields.

**Method and assumptions:** Requires promised dates and delay/complaint cost to monetize. Cannot infer on-time rate, distance, or savings from shorter duration.

**Risks and KPIs:** Date completeness; valid duration coverage; future SLA adherence. KPIs: nan

### P2: Monitor category outcomes; avoid unsupported category cuts

**Problem and evidence:** Observed category return rates are tightly grouped. Range 14.93%-15.15%; H1 p=0.286, bias-corrected Cramer's V=0.00088.

**Intervention and benefit:** Track category and item-level reasons with intervals after return data reconciliation. Avoids spending on unsupported category differences; focuses on verified item issues.

**Financial impact:** INR impact not quantifiable; no intervention effect established.

**Method and assumptions:** No financial value assigned absent a supported effect. Source inconsistencies may mask finer item patterns.

**Risks and KPIs:** Category return confidence intervals; valid return-reason coverage. KPIs: nan

### P2: Test loyalty interventions using customer-level randomization

**Problem and evidence:** High repeat rate does not demonstrate loyalty-program impact. 448,084/481,901 customers repeat; consistent YES/NO repeat rates 87.95%/87.98%, p=0.837.

**Intervention and benefit:** Randomize a specific loyalty benefit and compare incremental repeat purchase after program cost. Identifies whether an intervention changes repeat behavior economically.

**Financial impact:** INR impact not quantifiable from association or historical LTV alone.

**Method and assumptions:** Only monetize after treatment-control incremental orders x realized order contribution. Mixed membership history and selection effects; historical spend includes returns, is pre-refund.

**Risks and KPIs:** Incremental repeat; incremental net sales/customer; program cost per incremental order. KPIs: nan
