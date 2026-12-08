"""
The master integration check: confirm the dbt-built fact models reproduce
the hand-calculated numbers in docs/fixture_expected_results.md exactly,
from the fixture warehouse.

If this script passes, every rule in docs/metric_contract.md — dedup,
tie-break, region-at-approval, unpaid handling — has been correctly
implemented in dbt, not just in the standalone arithmetic check.

Run: python scripts/verify_fact_models.py
"""
import statistics
from pathlib import Path

import duckdb

DB_PATH = Path(__file__).resolve().parent.parent / "warehouse" / "fixture.duckdb"

EXPECTED_DAYS = {1: 5, 2: 0, 3: 10, 4: 10, 6: 7, 7: 15, 8: 7, 9: 0, 10: 15}
EXPECTED_OVERALL_MEDIAN = 7
EXPECTED_JOBSEEKER_MEDIAN = 6
EXPECTED_SOLEPARENT_MEDIAN = 15
EXPECTED_REGION_MEDIANS = {
    "Auckland": 6, "Wellington": 7.5, "Canterbury": 8.5, "Waikato": 5, "Otago": 15,
}
EXPECTED_TOTAL_PAID_CENTS = 237000


def main() -> None:
    con = duckdb.connect(str(DB_PATH))

    grants = con.execute(
        "select grant_id, client_id, benefit_type, region_at_approval, "
        "days_to_first_payment, is_unpaid, first_payment_id "
        "from main.fct_benefit_grants order by grant_id"
    ).fetchall()
    cols = ["grant_id", "client_id", "benefit_type", "region_at_approval",
            "days_to_first_payment", "is_unpaid", "first_payment_id"]
    grants = [dict(zip(cols, row)) for row in grants]

    assert len(grants) == 10, f"expected 10 grants (grain check), got {len(grants)}"

    unpaid = [g for g in grants if g["is_unpaid"]]
    paid = [g for g in grants if not g["is_unpaid"]]
    assert [g["grant_id"] for g in unpaid] == [5], f"expected only grant 5 unpaid, got {[g['grant_id'] for g in unpaid]}"
    assert len(paid) == 9

    actual_days = {g["grant_id"]: int(g["days_to_first_payment"]) for g in paid}
    assert actual_days == EXPECTED_DAYS, f"per-grant days mismatch: {actual_days} != {EXPECTED_DAYS}"

    # Tie-break: grant 7 must pick payment 1007 (lower id), not 1008.
    grant_7 = next(g for g in grants if g["grant_id"] == 7)
    assert grant_7["first_payment_id"] == 1007, (
        f"grant 7's tie-break should pick payment_id 1007, got {grant_7['first_payment_id']}"
    )

    # Carol's grant (3) must show her PRE-move region.
    grant_3 = next(g for g in grants if g["grant_id"] == 3)
    assert grant_3["region_at_approval"] == "Canterbury", (
        f"grant 3 (Carol) should resolve to Canterbury, got {grant_3['region_at_approval']}"
    )

    overall_median = statistics.median(g["days_to_first_payment"] for g in paid)
    assert overall_median == EXPECTED_OVERALL_MEDIAN, f"overall median {overall_median} != {EXPECTED_OVERALL_MEDIAN}"

    jobseeker_days = [g["days_to_first_payment"] for g in paid if g["benefit_type"] == "JobSeeker"]
    soleparent_days = [g["days_to_first_payment"] for g in paid if g["benefit_type"] == "SoleParent"]
    assert statistics.median(jobseeker_days) == EXPECTED_JOBSEEKER_MEDIAN
    assert statistics.median(soleparent_days) == EXPECTED_SOLEPARENT_MEDIAN

    for region, expected_median in EXPECTED_REGION_MEDIANS.items():
        region_days = [g["days_to_first_payment"] for g in paid if g["region_at_approval"] == region]
        actual_median = statistics.median(region_days)
        assert actual_median == expected_median, f"{region} median {actual_median} != {expected_median}"

    total_paid = con.execute("select sum(amount_cents) from main.fct_benefit_payments").fetchone()[0]
    assert total_paid == EXPECTED_TOTAL_PAID_CENTS, f"total paid {total_paid} != {EXPECTED_TOTAL_PAID_CENTS}"

    payment_count = con.execute("select count(*) from main.fct_benefit_payments").fetchone()[0]
    assert payment_count == 10, f"expected 10 distinct payments, got {payment_count}"

    print("All fact-model checks passed — dbt output matches the hand-calculated fixture exactly.")
    print(f"  Grants (grain)        : {len(grants)} (1 unpaid: grant 5)")
    print(f"  Tie-break (grant 7)   : first_payment_id = {grant_7['first_payment_id']} (expected 1007)")
    print(f"  Carol's grant region  : {grant_3['region_at_approval']} (expected Canterbury)")
    print(f"  Overall median        : {overall_median} days")
    print(f"  JobSeeker / SoleParent: {statistics.median(jobseeker_days)} / {statistics.median(soleparent_days)}")
    print(f"  Total paid (deduped)  : {total_paid} cents (${total_paid/100:.2f})")


if __name__ == "__main__":
    main()
