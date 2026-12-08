"""
Load CSVs into the RAW schema of a local DuckDB file. Mirrors Snowflake's
COPY INTO step for fast, credential-free local development — see
scripts/load_raw_snowflake.py for the Snowflake-targeting equivalent.

Two datasets are supported, loaded into two separate DuckDB files so the
same dbt models can be pointed at either one:
  --dataset fixture  -> fixtures/*.csv               (10 clients, hand-verified)
  --dataset dev      -> data_generator/output/*.csv   (synthetic, larger scale)

raw.clients is loaded from --clients-version (v1 or v2), overwriting
whatever was there before. This is deliberate: it simulates the legacy
source table being mutated in place. Running the loader once with v1, then
again with v2, against the SAME duckdb file, gives dbt's snapshot mechanism
something real to detect a change against (see dbt/snapshots/). Loading
both versions into permanently separate tables would hide that problem
instead of solving it.

Run:
  python scripts/load_raw.py --dataset fixture --clients-version v1
  python scripts/load_raw.py --dataset dev     --clients-version v1
"""
import argparse
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent

STATIC_TABLES = ["grants", "payments_raw", "case_contacts"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", choices=["fixture", "dev"], required=True)
    parser.add_argument("--clients-version", choices=["v1", "v2"], default="v1")
    args = parser.parse_args()

    if args.dataset == "fixture":
        source_dir = ROOT / "fixtures"
    else:
        source_dir = ROOT / "data_generator" / "output"

    warehouse_dir = ROOT / "warehouse"
    warehouse_dir.mkdir(exist_ok=True)
    db_path = warehouse_dir / f"{args.dataset}.duckdb"

    con = duckdb.connect(str(db_path))
    con.execute("CREATE SCHEMA IF NOT EXISTS raw")

    print(f"Loading '{args.dataset}' dataset from {source_dir} into {db_path}")

    clients_csv = source_dir / f"clients_{args.clients_version}.csv"
    con.execute(
        "CREATE OR REPLACE TABLE raw.clients AS "
        f"SELECT * FROM read_csv_auto('{clients_csv.as_posix()}')"
    )
    row_count = con.execute("SELECT COUNT(*) FROM raw.clients").fetchone()[0]
    print(f"  raw.clients        {row_count} rows  (source: clients_{args.clients_version}.csv)")

    for table in STATIC_TABLES:
        csv_path = source_dir / f"{table}.csv"
        if not csv_path.exists():
            print(f"  raw.{table:<14} skipped (no {csv_path.name} in this dataset)")
            continue
        target_table = "payments" if table == "payments_raw" else table
        con.execute(
            f"CREATE OR REPLACE TABLE raw.{target_table} AS "
            f"SELECT * FROM read_csv_auto('{csv_path.as_posix()}')"
        )
        row_count = con.execute(f"SELECT COUNT(*) FROM raw.{target_table}").fetchone()[0]
        print(f"  raw.{target_table:<14} {row_count} rows")

    con.close()


if __name__ == "__main__":
    main()
