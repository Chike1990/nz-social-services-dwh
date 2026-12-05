# Metric contract: time to first payment

## Business question

How many days do clients wait from benefit grant approval to first payment,
by benefit type and by the region they lived in at approval?

This is the one question the whole warehouse exists to answer. Everything
upstream (staging, history, facts) is built so this number is trustworthy
and reproducible.

## Grain

One row per grant, in `fct_benefit_grants`, with a column `days_to_first_payment`.

## Metric

The **median** wait in days, grouped by `benefit_type` and `region_at_approval`.

- Grants with at least one payment contribute `days_to_first_payment` to the
  median.
- Grants with **no payment yet** are counted and shown separately (an
  "unpaid grants" count per group) and are **excluded** from the median. They
  must never silently disappear and must never be treated as a 0-day or
  null wait that drags the median down.

## Tie-break

If two payments on the same grant fall on the same calendar day, the payment
with the **lowest `payment_id`** counts as the first payment. This makes the
"first payment" choice deterministic even when the clock alone can't decide.

## Region

The client's region **on the grant's approval date**, taken from `dim_client`'s
Type 2 history (the region that was in effect on that date) — not the
client's current region. A client who moves region after approval must not
change the historical result for that grant.

## Duplicates

If the same payment is loaded twice (same `payment_id` appearing more than
once in a raw extract, e.g. from a re-run or duplicate file), it must be
deduplicated to exactly one row before it reaches `fct_benefit_payments`.
A duplicate load must never change total paid amounts or which payment
counts as "first".

## Money

Payment amounts are stored as **integer cents**, never floats, so sums never
drift from rounding.

## Acceptance checks (traced to this contract)

1. Exactly one row per grant in `fct_benefit_grants`, one row per distinct
   payment in `fct_benefit_payments`.
2. Duplicate source rows (same `payment_id` loaded twice) leave totals and
   the median unchanged.
3. Grants with no payment yet stay visible and are counted separately, never
   folded into the median.
4. A client's later region move does not change the historical regional
   breakdown for grants approved before the move.
5. The tiny fixture's hand-calculated totals and median match what the
   pipeline computes (see `fixtures/README.md` and
   `docs/fixture_expected_results.md`).
