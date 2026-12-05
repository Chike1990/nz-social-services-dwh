# Fixture: hand-calculated expected results

Worked by hand from `fixtures/*.csv`, before any code ran. These numbers are
the reference answer for every later milestone's tests.

## Step 1 — deduplicate payments

`payments_raw.csv` has 11 rows but only 10 distinct `payment_id`s —
`1009` (grant 8) is loaded twice, identically. After dedup there are
**10 payments**.

## Step 2 — pick the first payment per grant (with tie-break)

| grant_id | client | approved_date | payments (date, id, cents) | first payment | days_to_first_payment |
|---|---|---|---|---|---|
| 1 | Alice | 2026-01-05 | (01-10, 1001, 28000) | 1001 | **5** |
| 2 | Bob | 2026-01-07 | (01-07, 1002, 30000) | 1002 | **0** |
| 3 | Carol | 2026-02-10 | (02-20, 1003, 25000) | 1003 | **10** |
| 4 | Dave | 2026-01-15 | (01-25, 1004, 28000) | 1004 | **10** |
| 5 | Eve | 2026-01-20 | *(none)* | — | **unpaid** |
| 6 | Frank | 2026-02-01 | (02-08, 1006, 28000) | 1006 | **7** |
| 7 | Grace | 2026-02-05 | (02-20, 1007, 10000), (02-20, 1008, 5000) | **1007** (lower id wins the same-day tie) | **15** |
| 8 | Heidi | 2026-01-25 | (02-01, 1009, 28000) ×2 → deduped to 1 | 1009 | **7** |
| 9 | Ivan | 2026-02-12 | (02-12, 1010, 30000) | 1010 | **0** |
| 10 | Judy | 2026-01-30 | (02-14, 1011, 25000) | 1011 | **15** |

Unpaid grants: **1** (grant 5, Eve).

## Step 3 — region at approval (not current region)

Only grant 3 (Carol) is affected by the move. Her move happened 2026-03-01;
her grant was approved 2026-02-10 — **before** the move. Her
`region_at_approval` must be **Canterbury** (the `clients_v1.csv` value),
not Auckland (the `clients_v2.csv` value).

All other clients don't move between `v1` and `v2`, so their region is the
same either way.

## Step 4 — overall median (all 9 paid grants)

Values: `5, 0, 10, 10, 7, 15, 7, 0, 15`
Sorted: `0, 0, 5, 7, 7, 10, 10, 15, 15`
n = 9 (odd) → median = the 5th value = **7 days**

## Step 5 — median by benefit_type

- **JobSeeker** (grants 1,2,4,6,8,9): `5,0,10,7,7,0` → sorted `0,0,5,7,7,10`
  → n=6 (even) → median = avg(5,7) = **6 days**
- **SoleParent** (grants 3,7,10 paid; grant 5 unpaid, excluded): `10,15,15`
  → median = **15 days**; unpaid count = **1**

## Step 6 — median by region_at_approval

- **Auckland** (grants 1,6): `5,7` → median = **6**
- **Wellington** (grants 2,7): `0,15` → median = **7.5**
- **Canterbury** (grants 3,8 — grant 3 counts here, not Auckland): `10,7`
  → median = **8.5**
- **Waikato** (grants 4,9): `10,0` → median = **5**
- **Otago** (grant 10 paid; grant 5 unpaid, excluded): `15` → median = **15**;
  unpaid count = **1**

## Step 7 — total paid (deduplication check)

Sum of the 10 distinct payments' `amount_cents`:
`28000+30000+25000+28000+28000+10000+5000+28000+30000+25000 = 237000` cents
= **$2,370.00**.

If the duplicate `1009` row were *not* deduplicated, the (wrong) total would
be `237000 + 28000 = 265000` cents = $2,650.00. This wrong number must never
appear anywhere downstream — it's the canary for a broken dedup.
