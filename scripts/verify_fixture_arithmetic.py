"""
Independently recompute the fixture's expected results straight from the raw
CSVs, and assert they match the numbers hand-calculated in
docs/fixture_expected_results.md.

This script does not use dbt or a warehouse. Its only job is to catch a
mistake in the hand arithmetic before that mistake becomes the reference
answer that later milestones are tested against.

Run: python scripts/verify_fixture_arithmetic.py
"""
import statistics
from pathlib import Path

import pandas as pd

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"


def region_at_approval(client_id: int, approved_date: pd.Timestamp,
                        clients_v1: pd.DataFrame, clients_v2: pd.DataFrame) -> str:
    v1 = clients_v1.set_index("client_id").loc[client_id]
    v2 = clients_v2.set_index("client_id").loc[client_id]
    # v2's source_updated_at is when that region became effective.
    # If the grant was approved before that date, the client was still
    # living at the v1 region.
    if approved_date < v2["source_updated_at"]:
        return v1["region"]
    return v2["region"]


def main() -> None:
    clients_v1 = pd.read_csv(FIXTURES / "clients_v1.csv", parse_dates=["source_updated_at"])
    clients_v2 = pd.read_csv(FIXTURES / "clients_v2.csv", parse_dates=["source_updated_at"])
    grants = pd.read_csv(FIXTURES / "grants.csv", parse_dates=["approved_date"])
    payments_raw = pd.read_csv(FIXTURES / "payments_raw.csv", parse_dates=["payment_date"])

    assert len(payments_raw) == 11, f"expected 11 raw payment rows, got {len(payments_raw)}"

    # Step 1: dedup on payment_id (exact duplicate rows collapse to one)
    payments = payments_raw.drop_duplicates(subset=["payment_id"]).copy()
    assert len(payments) == 10, f"expected 10 distinct payments after dedup, got {len(payments)}"

    # Step 2: pick first payment per grant — order by date, then by
    # payment_id ascending as the tie-break, and take the first row.
    payments_sorted = payments.sort_values(["grant_id", "payment_date", "payment_id"])
    first_payment = payments_sorted.groupby("grant_id").first().reset_index()
    first_payment = first_payment.rename(columns={"payment_date": "first_payment_date"})

    grants_with_region = grants.copy()
    grants_with_region["region_at_approval"] = grants_with_region.apply(
        lambda r: region_at_approval(r["client_id"], r["approved_date"], clients_v1, clients_v2),
        axis=1,
    )

    merged = grants_with_region.merge(
        first_payment[["grant_id", "first_payment_date"]], on="grant_id", how="left"
    )
    merged["days_to_first_payment"] = (
        merged["first_payment_date"] - merged["approved_date"]
    ).dt.days

    paid = merged.dropna(subset=["days_to_first_payment"])
    unpaid = merged[merged["days_to_first_payment"].isna()]

    assert len(unpaid) == 1, f"expected 1 unpaid grant, got {len(unpaid)}"
    assert set(unpaid["grant_id"]) == {5}, f"expected grant 5 unpaid, got {set(unpaid['grant_id'])}"

    # Spot-check individual grants against the hand-worked table
    expected_days = {1: 5, 2: 0, 3: 10, 4: 10, 6: 7, 7: 15, 8: 7, 9: 0, 10: 15}
    actual_days = dict(zip(paid["grant_id"], paid["days_to_first_payment"].astype(int)))
    assert actual_days == expected_days, f"per-grant mismatch: {actual_days} != {expected_days}"

    # Carol's grant (3) must keep her PRE-move region (Canterbury), not her
    # current region (Auckland).
    carol_region = merged.loc[merged["grant_id"] == 3, "region_at_approval"].iloc[0]
    assert carol_region == "Canterbury", f"Carol's grant should be Canterbury, got {carol_region}"

    overall_median = statistics.median(paid["days_to_first_payment"])
    assert overall_median == 7, f"expected overall median 7, got {overall_median}"

    by_type = paid.groupby("benefit_type")["days_to_first_payment"].apply(list).to_dict()
    jobseeker_median = statistics.median(by_type["JobSeeker"])
    soleparent_median = statistics.median(by_type["SoleParent"])
    assert jobseeker_median == 6, f"expected JobSeeker median 6, got {jobseeker_median}"
    assert soleparent_median == 15, f"expected SoleParent median 15, got {soleparent_median}"

    by_region = paid.groupby("region_at_approval")["days_to_first_payment"].apply(list).to_dict()
    expected_region_medians = {
        "Auckland": 6, "Wellington": 7.5, "Canterbury": 8.5, "Waikato": 5, "Otago": 15,
    }
    for region, expected in expected_region_medians.items():
        actual = statistics.median(by_region[region])
        assert actual == expected, f"{region}: expected median {expected}, got {actual}"

    total_paid_cents = int(payments["amount_cents"].sum())
    assert total_paid_cents == 237000, f"expected total 237000 cents, got {total_paid_cents}"

    total_paid_cents_if_dup_not_removed = int(payments_raw["amount_cents"].sum())
    assert total_paid_cents_if_dup_not_removed == 265000

    print("All fixture arithmetic checks passed.")
    print(f"  Distinct payments after dedup : 10 (raw had 11)")
    print(f"  Unpaid grants                 : 1 (grant_id=5)")
    print(f"  Overall median days           : {overall_median}")
    print(f"  JobSeeker median / SoleParent : {jobseeker_median} / {soleparent_median}")
    print(f"  Region medians                : {by_region and expected_region_medians}")
    print(f"  Carol's grant region          : {carol_region} (pre-move, correct)")
    print(f"  Total paid (deduped)          : {total_paid_cents} cents ($ {total_paid_cents/100:.2f})")


if __name__ == "__main__":
    main()
