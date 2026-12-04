# Independent Analytical Audit

## Scope and method

Independently scanned 2,000,000 cleaned rows in bounded Pandas chunks. Recomputed revenue from price, discount, and quantity; return lags and delivery duration from parsed dates; and annual, state, category, and user-level metrics. No source file was changed.

## Schema audit

The cleaned file has 124 columns: 30 original fields plus 94 added parse, normalized, reporting, derived, and validation fields. The ordered header exactly matches `reports/eda/cleaned-dataset-schema.csv`.

**Original source columns (30):**

transaction_id, user_id, product_id, product_category, sub_category, product_price, discount_percent, final_price, quantity, transaction_date, payment_mode, order_status, delivery_date, delivery_days, return_flag, return_reason, return_date, seller_rating, customer_rating, buyer_state, seller_state, customer_segment, gst_amount, shipping_cost, refund_amount, device_type, browser_type, session_duration_min, has_reviews, loyalty_member

**Added fields (94), exact names:**

user_id_numeric, user_id_parse_invalid_flag, product_price_numeric, product_price_parse_invalid_flag, discount_percent_numeric, discount_percent_parse_invalid_flag, final_price_numeric, final_price_parse_invalid_flag, quantity_numeric, quantity_parse_invalid_flag, delivery_days_numeric, delivery_days_parse_invalid_flag, seller_rating_numeric, seller_rating_parse_invalid_flag, customer_rating_numeric, customer_rating_parse_invalid_flag, gst_amount_numeric, gst_amount_parse_invalid_flag, shipping_cost_numeric, shipping_cost_parse_invalid_flag, refund_amount_numeric, refund_amount_parse_invalid_flag, session_duration_min_numeric, session_duration_min_parse_invalid_flag, transaction_date_parsed, transaction_date_parse_invalid_flag, delivery_date_parsed, delivery_date_parse_invalid_flag, return_date_parsed, return_date_parse_invalid_flag, product_category_normalized, product_category_reporting, sub_category_normalized, sub_category_reporting, payment_mode_normalized, payment_mode_reporting, order_status_normalized, order_status_reporting, return_reason_normalized, return_reason_reporting, buyer_state_normalized, buyer_state_reporting, seller_state_normalized, seller_state_reporting, customer_segment_normalized, customer_segment_reporting, device_type_normalized, device_type_reporting, browser_type_normalized, browser_type_reporting, loyalty_member_normalized, loyalty_member_reporting, return_flag_normalized, return_flag_invalid_flag, has_reviews_normalized, has_reviews_invalid_flag, discount_below_zero_flag, discount_above_100_flag, product_price_invalid_flag, final_price_invalid_flag, quantity_invalid_flag, final_price_validation_eligible, derived_final_price, final_price_mismatch_flag, final_price_mismatch_eligible_flag, derived_revenue_amount, delivery_before_transaction_flag, delivery_duration_validation_eligible, delivery_days_recalculated, delivery_days_mismatch_flag, negative_delivery_days_flag, return_reason_without_flag_flag, return_date_without_flag_flag, returned_missing_reason_flag, returned_missing_date_flag, return_before_transaction_flag, seller_rating_invalid_flag, customer_rating_invalid_flag, negative_shipping_cost_flag, shipping_cost_over_500_flag, negative_refund_flag, negative_gst_flag, zero_gst_flag, session_over_600_minutes_flag, user_id_negative_flag, product_id_format_invalid_flag, transaction_id_format_invalid_flag, product_price_over_200k_flag, product_price_over_500k_flag, quantity_over_100_flag, delivery_over_30_days_flag, gst_rate_validation_eligible, gst_rate_mismatch_flag, refund_amount_mismatch_over_3pct_flag

The added columns are not extra source measurements. They contain numeric/date parsing and parse flags, normalized/reporting categories, derived price/revenue, eligibility, and validation flags. The schema CSV contains origin and sample type for each field. Original source columns remain in the cleaned export.

## Return metric audit

| Definition | Count | Rate of 2,000,000 |
|---|---:|---:|
| `return_flag_normalized = TRUE` | 300,549 | 15.027% |
| `order_status_reporting = RETURNED` | 499,746 | 24.987% |
| Both fields agree returned | 74,941 | 3.747% |

Of true return flags, 225,608 have non-Returned status. Of Returned statuses, 424,805 lack a true flag. The disagreement sets are disjoint, totaling 650,413 rows. Do not choose one field as authoritative without source-system reconciliation.

### 30-day claim and eligible denominator

For the flag-based measure the eligible denominator is 300,549 transactions where the normalized flag is true. Return dates are present and parseable for 300,549; missing dates 0; missing transaction dates 0; nonnegative lags 300,549; negative lags 0. Thus lag coverage is 100.0%. Within 30 days: 300,549/300,549 = 100.0%; over 30 days: 0.

But 225,608 flag-true rows disagree with order status. The concordant cohort has 74,941 transactions, 74,941 valid lags and 74,941 within 30 days. The status-based cohort is 499,746, but 424,805 lack a return date; only 74,941/499,746 (15.0%) have dates. All concordant cohort dates fall within 30 days, but this is a restricted cohort. Therefore 100% within 30 days is true for the observed flag-based valid-lag denominator, not a complete status-based returns claim.

The analysis did not discard records: the flag-based lag cohort has full valid-date coverage in this export. The status-based estimate excludes missing dates and cannot support a population-wide 30-day statement.

## Revenue and time-series audit

Independent eligibility: price >= 0, discount from 0 to 100 inclusive, quantity > 0. Formula = `product_price * (1 - discount_percent/100) * quantity`; it is ex-GST, before refunds, and includes every status unless separately filtered. Eligible rows independently computed: 1,809,384; exported: 1,809,384; differences > INR 0.01: 0. Independent total INR 9,435,680,995.46; exported INR 9,435,680,995.46; delta INR 0.000000.

| Year | Transactions | Gross eligible value (INR) | YoY growth | COD orders |
|---:|---:|---:|---:|---:|
| 2022 | 666,100 | 3,147,686,062.86 | n/a | 111,379 |
| 2023 | 666,537 | 3,139,918,896.51 | -0.247% | 111,245 |
| 2024 | 667,363 | 3,148,076,036.10 | 0.260% | 111,497 |

## Regional, payment, and customer audit

The independently recomputed top two states are MH (INR 1,419,619,691.47; 15.05%) and DL (INR 1,131,950,197.38; 12.00%); combined share 27.04%.

Annual COD counts are 2022: 111,379, 2023: 111,245, 2024: 111,497; average 111,373.67. A 20% shift implies 22,274.73 orders and assumed annual savings of INR 1,113,736.67 / INR 1,670,605.00 / INR 2,227,473.33 at the three requested savings rates. These are annualized scenarios, not historical savings.

Independent customer grouping finds 481,901 users and 448,084 with 2+ transactions (92.98%). Historical eligible spend totals INR 9,435,680,995.46; average per spender INR 19,739.13; user totals reconcile to transaction value within floating point precision. Customer-segment summaries use each user's modal BASIC/STANDARD/PREMIUM segment; ties/missing groups are MIXED. Historical value is cumulative eligible gross spend, not future LTV or net cash: it includes return-flag orders and does not net refunds.

For users with consistent observed loyalty YES/NO labels, repeat rates are 87.95% vs 87.98%, n=187,297, chi-square p=0.837. Mixed/missing membership is excluded; this association is not causal.

## Coverage, data quality, and corrections

Valid delivery durations: 1,567,973, mean 9.00 days; missing delivery dates 399,817; early dates excluded 32,210. Confirmed flags: 95,205 negative discounts; 95,411 above 100%; 100,073 price mismatches; 90,718 negative GST; 10,003 negative shipping; 13,708 negative refund; 0 refund mismatches >3%.

- Report both return definitions until the transaction event system is reconciled; the status-based return date completeness is only 15.0%.
- Label sales as eligible gross transaction value, ex-GST and pre-refund; it is not net revenue or profit.
- COD savings depend on incremental switching and real per-order cost savings after incentives/fees.
- Do not claim on-time delivery (no SLA/promised dates), profit (no COGS), market penetration (no population denominator), or causal returns/loyalty improvements.
- Return and refund reconciliation is needed before estimating net return loss or recovered revenue.

Independent machine-readable totals: `reports/eda/analytical-audit.json`. Raw file SHA-256 recorded: `f4b5941ede20b438209378c38f408f5e574aa733ff4e72258a936aa47e9d85db`.
