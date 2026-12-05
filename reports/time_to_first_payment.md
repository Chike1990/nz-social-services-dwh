# Time to first payment

Answers the question in `docs/metric_contract.md`: how many days do
clients wait from grant approval to first payment, by benefit type and by
the region they lived in at approval? Generated from `rpt_time_to_first_payment`
against the synthetic `dev` dataset (500 clients, 800 grants).

**Unpaid grants are counted separately and excluded from the median** —
they are never treated as a 0-day wait or silently dropped.

## Overall

| Paid grants | Unpaid grants | Median days to first payment |
|---|---|---|
| 740 | 60 | 18.0 |

## By benefit type

| Benefit type | Paid grants | Unpaid grants | Median days |
|---|---|---|---|
| JobSeeker Support | 238 | 19 | 16.0 |
| Sole Parent Support | 250 | 21 | 18.0 |
| Supported Living Payment | 252 | 20 | 19.0 |

## By region (at approval date, not current region)

| Region | Paid grants | Unpaid grants | Median days |
|---|---|---|---|
| Auckland | 80 | 7 | 14.5 |
| Bay of Plenty | 115 | 7 | 19.0 |
| Canterbury | 83 | 7 | 17.0 |
| Northland | 84 | 11 | 19.5 |
| Otago | 105 | 4 | 17.0 |
| Southland | 103 | 4 | 18.0 |
| Waikato | 69 | 10 | 20.0 |
| Wellington | 101 | 10 | 18.0 |

## How this was produced

```bash
cd nz-social-services-dwh
source .venv/bin/activate
python data_generator/generate_data.py
python scripts/load_raw.py --dataset dev --clients-version v1
cd dbt && dbt snapshot --profiles-dir . --target dev && cd ..
python scripts/load_raw.py --dataset dev --clients-version v2
cd dbt && dbt build --profiles-dir . --target dev
```

Query (`dbt/models/marts/rpt_time_to_first_payment.sql`):

```sql
select * from rpt_time_to_first_payment order by grouping_level, group_value;
```

Verified against the hand-calculated fixture (`docs/fixture_expected_results.md`)
by `scripts/verify_report.py` before this report was generated from the
larger dataset.
