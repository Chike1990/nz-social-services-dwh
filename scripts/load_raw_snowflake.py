"""
Load CSVs into Snowflake's RAW schema. Same role as scripts/load_raw.py,
targeting a real Snowflake warehouse instead of a local DuckDB file.

Credentials come only from environment variables (the same ones
dbt/profiles.yml's snowflake target reads): SNOWFLAKE_ACCOUNT,
SNOWFLAKE_USER, SNOWFLAKE_PASSWORD, SNOWFLAKE_ROLE, SNOWFLAKE_WAREHOUSE,
and optionally SNOWFLAKE_DATABASE (defaults to SOCIAL_DWH). Nothing is
hardcoded or logged.

Run (after `dbt debug --target snowflake` passes):
  python scripts/load_raw_snowflake.py --dataset dev --clients-version v1
"""
import argparse
import os
from pathlib import Path

import pandas as pd
import snowflake.connector
from snowflake.connector.pandas_tools import write_pandas

ROOT = Path(__file__).resolve().parent.parent

# Explicit column types, rather than letting write_pandas infer them from
# pandas dtypes via auto_create_table. Auto-inference from pandas
# datetime64 columns is known to be unreliable (it can land as a raw
# number instead of DATE/TIMESTAMP) — explicit DDL avoids that entirely.
TABLE_DDL = {
    # source_updated_at is DATE, not TIMESTAMP_NTZ: this data has no
    # sub-day precision, and write_pandas's serialization of native
    # datetime.datetime objects proved unreliable here (it silently wrote
    # a garbage far-future instant instead of raising an error), in a way
    # datetime.date objects are not. Matches what DuckDB's read_csv_auto
    # infers for the same CSV, too.
    "CLIENTS": "(client_id NUMBER, full_name VARCHAR, region VARCHAR, source_updated_at DATE)",
    "GRANTS": "(grant_id NUMBER, client_id NUMBER, benefit_type VARCHAR, approved_date DATE)",
    "PAYMENTS": "(payment_id NUMBER, grant_id NUMBER, amount_cents NUMBER, payment_date DATE)",
    "CASE_CONTACTS": "(contact_id NUMBER, client_id NUMBER, contact_date DATE, contact_type VARCHAR, channel VARCHAR)",
}

STATIC_TABLES = {
    "grants": ("GRANTS", ["approved_date"]),
    "payments_raw": ("PAYMENTS", ["payment_date"]),
    "case_contacts": ("CASE_CONTACTS", ["contact_date"]),
}


def get_connection():
    required = ["SNOWFLAKE_ACCOUNT", "SNOWFLAKE_USER", "SNOWFLAKE_PASSWORD"]
    missing = [v for v in required if not os.environ.get(v)]
    if missing:
        raise SystemExit(f"Missing required environment variable(s): {', '.join(missing)}")

    return snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        role=os.environ.get("SNOWFLAKE_ROLE", "SYSADMIN"),
        warehouse=os.environ.get("SNOWFLAKE_WAREHOUSE", "COMPUTE_WH"),
        database=os.environ.get("SNOWFLAKE_DATABASE", "SOCIAL_DWH"),
        schema="RAW",
    )


def load_table(con, df: pd.DataFrame, table_name: str) -> None:
    cur = con.cursor()
    cur.execute(f"CREATE OR REPLACE TABLE {table_name} {TABLE_DDL[table_name]}")
    cur.close()
    write_pandas(con, df, table_name, quote_identifiers=False)
    print(f"  RAW.{table_name:<14} {len(df)} rows")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", choices=["fixture", "dev"], required=True)
    parser.add_argument("--clients-version", choices=["v1", "v2"], default="v1")
    args = parser.parse_args()

    source_dir = ROOT / ("fixtures" if args.dataset == "fixture" else "data_generator/output")

    con = get_connection()
    print(f"Loading '{args.dataset}' dataset from {source_dir} into Snowflake RAW schema")

    clients_csv = source_dir / f"clients_{args.clients_version}.csv"
    clients_df = pd.read_csv(clients_csv, parse_dates=["source_updated_at"])
    # Same write_pandas datetime64 serialization bug as the other date
    # columns below. .dt.to_pydatetime() (native datetime.datetime
    # objects) was tried first and still produced garbage (year ~56
    # million) — only .dt.date (datetime.date objects, matching Arrow's
    # date32 type) has proven reliable here.
    clients_df["source_updated_at"] = clients_df["source_updated_at"].dt.date
    load_table(con, clients_df, "CLIENTS")

    for file_stem, (table_name, date_cols) in STATIC_TABLES.items():
        csv_path = source_dir / f"{file_stem}.csv"
        if not csv_path.exists():
            print(f"  skipped {table_name} (no {csv_path.name} in this dataset)")
            continue
        df = pd.read_csv(csv_path, parse_dates=date_cols)
        # write_pandas serializes datetime64 columns as an epoch-microsecond
        # integer, which Snowflake's DATE column can't cast directly.
        # Converting to plain python date objects avoids that entirely.
        for col in date_cols:
            df[col] = df[col].dt.date
        load_table(con, df, table_name)

    con.close()


if __name__ == "__main__":
    main()
