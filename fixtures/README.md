# Tiny fixture: the answer key

10 clients, 10 grants, 11 raw payment rows. Small enough to check by hand,
built specifically to exercise the four trickiest rules in the metric
contract:

| File | Role |
|---|---|
| `clients_v1.csv` | Source system state as of 2026-01-01 (before any move) |
| `clients_v2.csv` | Source system state after client 3 (Carol) moved from Canterbury to Auckland. Only her `source_updated_at` advances to 2026-03-01 — everyone else keeps their `v1` timestamp, unchanged, since nothing about them changed |
| `grants.csv` | One row per grant: who, what benefit, when approved |
| `payments_raw.csv` | Raw (unclean) payment extract — 11 rows for 10 distinct payments |

`clients_v1.csv` / `clients_v2.csv` stand in for two snapshots of the same
mutable source table, taken two months apart. `dbt snapshot` runs against
each in turn to build real SCD Type 2 history, the same way a scheduled
orchestration job would do it one extract at a time in production.

## The four cases planted in this fixture

1. **A client who moved** — Carol (`client_id=3`) is in Canterbury in `v1`
   and Auckland in `v2`. Her grant (`grant_id=3`) was approved 2026-02-10,
   *before* the 2026-03-01 move. The contract says her grant's region must
   stay Canterbury forever, even after her `v2` row says Auckland.
2. **A duplicate payment** — `payment_id=1009` (grant 8, Heidi) appears
   **twice**, byte-for-byte identical, in `payments_raw.csv`. This simulates
   a re-run or duplicate file landing in the raw layer. It must collapse to
   one row before it reaches the fact table.
3. **A same-day tie-break** — grant 7 (Grace) has two distinct payments
   (`1007` and `1008`), both dated 2026-02-20. Per the contract, the lower
   `payment_id` (1007) counts as "first", regardless of amount.
4. **An unpaid grant** — grant 5 (Eve) has no row in `payments_raw.csv` at
   all. It must still appear in `fct_benefit_grants`, flagged as unpaid, and
   excluded from the median — never silently dropped, never treated as a
   0-day wait.

Expected numbers worked out by hand are in `docs/fixture_expected_results.md`,
and independently re-derived by `scripts/verify_fixture_arithmetic.py` so a
hand-arithmetic mistake doesn't become the reference answer. Every later
milestone's dbt output is checked against these same numbers.
