# Social Services Data Warehouse

A Kimball-style cloud data warehouse for a simulated social services agency, built on **Snowflake** and **dbt**,that answers one operational question end to end: *how long do clients wait between benefit grant approval and their first payment, and does that vary by benefit type or region?*

**Status:** core warehouse complete and verified — **68 automated dbt checks passing identically on local DuckDB and a real Snowflake account**, including a full SCD Type 2 client-history rebuild and a reconciled business report. No synthetic or real personal data is used anywhere (see [Privacy](#privacy)).

## The business question

> How many days do clients wait from grant approval to first payment, by benefit type and by the region they lived in **at the time of approval** (not their current region which may be different from their region when they applied?)

This single question drives every design decision in this repository. The full contract — grain, tie-break rules, how unpaid grants are handled, how duplicates are resolved — is written down before any SQL exists, in [`docs/metric_contract.md`](docs/metric_contract.md).

## Architecture

```mermaid
flowchart LR
    subgraph Source
        GEN["Python + Faker\nsynthetic data generator"]
    end
    subgraph Raw["RAW schema"]
        RC[("clients\n(mutable, re-extracted)")]
        RG[("grants")]
        RP[("payments")]
    end
    subgraph History
        SNAP["dbt snapshot\n(SCD Type 2, timestamp strategy)"]
    end
    subgraph Marts["MARTS schema — star schema"]
        DC["dim_client (SCD2)"]
        DR["dim_region"]
        DB["dim_benefit_type"]
        DD["dim_date"]
        FP["fct_benefit_payments"]
        FG["fct_benefit_grants"]
        RPT["rpt_time_to_first_payment"]
    end

    GEN --> RC & RG & RP
    RC --> SNAP --> DC
    RC -- stg_clients --> Marts
    RG -- stg_grants --> FG
    RP -- stg_payments (deduplicated) --> FP
    FP --> FG
    DC --> FG
    FG --> RPT
```

Two interchangeable dbt targets read from the **same model code**: `dev`/`fixture` (local DuckDB, zero setup) and `snowflake` (the real warehouse). Nothing in `models/` or `snapshots/` is warehouse-specific — the only files that differ per target are `profiles.yml` (credentials, gitignored) and the two loader scripts (`scripts/load_raw.py` for DuckDB, `scripts/load_raw_snowflake.py` for Snowflake).

## Data model

```mermaid
erDiagram
    dim_client ||--o{ fct_benefit_grants : "client_id (valid at approval date)"
    dim_region ||--o{ fct_benefit_grants : "region_at_approval"
    fct_benefit_grants ||--o| fct_benefit_payments : "first payment"

    dim_client {
        string client_key PK
        int client_id
        string region
        timestamp valid_from
        timestamp valid_to
        bool is_current
    }
    fct_benefit_grants {
        int grant_id PK
        int client_id FK
        string benefit_type
        string region_at_approval
        date approved_date
        int days_to_first_payment
        bool is_unpaid
    }
    fct_benefit_payments {
        int payment_id PK
        int grant_id FK
        bigint amount_cents
        date payment_date
    }
```

`dim_client` is the one dimension with real history: a client's region on their grant's approval date is resolved from the version of `dim_client` that was valid at that date, never their current record.

## Business rules, enforced as tests

| Rule | Enforced by |
|---|---|
| A payment loaded twice must never be counted twice | `stg_payments.sql` dedup (`qualify row_number() ... = 1`) |
| A client's historical region never changes after they move | `dim_client.sql` SCD2 + `assert_no_overlapping_client_history.sql` |
| An unpaid grant is counted, never silently dropped or treated as a 0-day wait | `fct_benefit_grants.sql` (`is_unpaid` flag, `days_to_first_payment` stays `null`) |
| Same-day payments resolve deterministically (lowest `payment_id` wins) | `fct_benefit_grants.sql` `row_number() over (... order by payment_date, payment_id)` |
| A payment can't predate its own grant's approval | `assert_payments_not_before_approval.sql` |
| A payment amount must be positive | `assert_payments_positive_amount.sql` |
| Client history dates must fall within a plausible range | `assert_client_history_dates_are_plausible.sql` |

## Sample output

`rpt_time_to_first_payment`, run against 800 synthetic grants:

| Grouping | Value | Paid grants | Unpaid grants | Median days to first payment |
|---|---|---|---|---|
| Overall | All | 740 | 60 | 18.0 |
| Benefit type | JobSeeker Support | 238 | 19 | 16.0 |
| Benefit type | Sole Parent Support | 250 | 21 | 18.0 |
| Benefit type | Supported Living Payment | 252 | 20 | 19.0 |
| Region (at approval) | Auckland | 80 | 7 | 14.5 |
| Region (at approval) | Waikato | 69 | 10 | 20.0 |

Full breakdown, reproduction steps, and the underlying query: [`reports/time_to_first_payment.md`](reports/time_to_first_payment.md).

## Design decisions

- **Dedup lives in staging, exactly once.** `stg_payments` is the only place a duplicate payment is ever handled, so every downstream model — today's and any added later — inherits clean data without re-solving the same problem.
- **SCD2 via dbt snapshot, timestamp strategy.** Chosen over the more common `check` strategy specifically because this project's synthetic business dates and the pipeline's actual run time don't align — `timestamp` strategy derives `valid_from`/`valid_to` from the source's own `updated_at` column, not wall-clock time, so history stays anchored to *when the business event happened*, not when a job happened to run.
- **Left joins, not inner joins, where grain matters.** `fct_benefit_grants` joins to `dim_client` with a `left join` plus a `not_null` test on the result, rather than an `inner join`. An inner join can silently drop a row with no matching history; the left join + test combination turns the same situation into a loud, specific test failure instead of a quietly undercounted report.
- **Cross-warehouse portability was verified, not assumed.** Every model runs unmodified on DuckDB and Snowflake. Getting there surfaced several real, warehouse-specific bugs (date functions that exist on one engine and not the other, and a data-loading library that silently mis-serialized a timestamp on one platform) — all caught by actually running the pipeline on both targets and comparing output, not by code review alone.
- **Money is stored as integer cents**, never floats, so aggregated totals never drift from floating-point rounding.

## How to run it

Requires Python 3.11+ and (optionally) a Snowflake account — the whole pipeline runs locally on DuckDB with no account at all.

```bash
git clone https://github.com/Chike1990/nz-social-services-dwh.git
cd nz-social-services-dwh
python3.11 -m venv .venv && source .venv/bin/activate
pip install dbt-core dbt-duckdb duckdb pandas Faker

# 1. Generate synthetic data
python data_generator/generate_data.py

# 2. Load it (two passes capture the client-move history for SCD2)
python scripts/load_raw.py --dataset dev --clients-version v1
cd dbt && dbt snapshot --profiles-dir . --target dev && cd ..
python scripts/load_raw.py --dataset dev --clients-version v2

# 3. Build and test everything
cd dbt && dbt build --profiles-dir . --target dev
```

To point at Snowflake instead, copy `dbt/profiles.yml.example` to `dbt/profiles.yml`, set `SNOWFLAKE_ACCOUNT`/`SNOWFLAKE_USER`/`SNOWFLAKE_PASSWORD` as environment variables, and swap `--target dev` for `--target snowflake` (see `scripts/load_raw_snowflake.py` for the equivalent loader).

## Tech stack

| Layer | Tool |
|---|---|
| Data generation | Python 3.11, Faker, pandas |
| Warehouse | Snowflake (and DuckDB for local development) |
| Transformation, history, testing | dbt Core, dbt-snowflake / dbt-duckdb, dbt_utils |
| Repo / CI | GitHub, pull-request-per-change workflow |

## Repository layout

```
data_generator/   synthetic data generator (Python + Faker)
fixtures/         10-row hand-calculated fixture, the correctness oracle for every test
dbt/
  models/staging/   clean, deduplicate, cast raw extracts
  models/marts/     star schema: dimensions, facts, the final report model
  snapshots/        SCD Type 2 client history
  tests/            business-rule singular tests
scripts/          data loaders (DuckDB and Snowflake) and standalone verification scripts
reports/          the business-facing report artifact
docs/             metric contract and hand-calculated expected results
```

## What's next

Not yet built, and not claimed as done:
- **Orchestration** (Airflow) and **CI** (Azure DevOps / GitHub Actions) to run this on a schedule and gate merges automatically.
- **Power BI** semantic model and report on top of the `MARTS` schema.
- Scaling the synthetic dataset to the ~5,000 client / 40,000 payment volumes of a production-sized extract (currently 500 / ~800 for fast local iteration — the generator's scale is a single CLI flag).

## Privacy

All data in this repository is synthetic, generated by `data_generator/generate_data.py` with a fixed random seed. No real client, payment, or case data is used or referenced anywhere in this project.
