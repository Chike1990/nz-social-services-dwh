"""
Verify rpt_time_to_first_payment — the business deliverable — against the
hand-calculated numbers in docs/fixture_expected_results.md, read straight
from the fixture warehouse.

Run: python scripts/verify_report.py
"""
from pathlib import Path

import duckdb

DB_PATH = Path(__file__).resolve().parent.parent / "warehouse" / "fixture.duckdb"

# (grouping_level, group_value) -> (paid_grants, unpaid_grants, median_days)
EXPECTED = {
    ("overall", "All"): (9, 1, 7.0),
    ("benefit_type", "JobSeeker"): (6, 0, 6.0),
    ("benefit_type", "SoleParent"): (3, 1, 15.0),
    ("region_at_approval", "Auckland"): (2, 0, 6.0),
    ("region_at_approval", "Wellington"): (2, 0, 7.5),
    ("region_at_approval", "Canterbury"): (2, 0, 8.5),
    ("region_at_approval", "Waikato"): (2, 0, 5.0),
    ("region_at_approval", "Otago"): (1, 1, 15.0),
}


def main() -> None:
    con = duckdb.connect(str(DB_PATH))
    rows = con.execute(
        "select grouping_level, group_value, paid_grants, unpaid_grants, "
        "median_days_to_first_payment from main.rpt_time_to_first_payment"
    ).fetchall()

    actual = {(r[0], r[1]): (r[2], r[3], float(r[4])) for r in rows}

    assert len(actual) == len(EXPECTED), (
        f"expected {len(EXPECTED)} report rows, got {len(actual)}: {sorted(actual)}"
    )

    for key, expected_values in EXPECTED.items():
        assert key in actual, f"missing report row for {key}"
        assert actual[key] == expected_values, (
            f"{key}: expected (paid, unpaid, median)={expected_values}, got {actual[key]}"
        )

    print("Report matches the hand-calculated fixture exactly, at every grouping level.")
    for key in sorted(actual):
        paid, unpaid, median = actual[key]
        print(f"  {key[0]:<20} {key[1]:<12} paid={paid:<3} unpaid={unpaid:<3} median={median}")


if __name__ == "__main__":
    main()
