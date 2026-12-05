"""
Load CSVs into the RAW schema of a local DuckDB file, standing in for
Snowflake's COPY INTO step while there's no Snowflake trial connected yet.

Two datasets are supported, loaded into two separate DuckDB files so the
same dbt models can be pointed at either one:
  --dataset fixture  -> fixtures/*.csv            (10 clients, hand-verified)
  --dataset dev       -> data_generator/output/*.csv (synthetic, larger scale)

Run:
  python scripts/load_raw.py --dataset fixture
  python scripts/load_raw.py --dataset dev
"""
import argparse
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent

TABLES = ["clients_v1", "clients_v2", "grants", "payments_raw", "case_contacts"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", choices=["fixture", "dev"], required=True)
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
    for table in TABLES:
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
