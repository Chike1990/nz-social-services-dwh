"""
Verify dim_client's SCD Type 2 history against the fixture, independently of
any later fact-table model. Queries the dbt-built fixture warehouse
directly.

Requires dbt build (or at least dbt snapshot + dbt build for stg_grants/
dim_client) to have already run against the fixture target. 

Run: python scripts/verify_client_history.py
"""
from pathlib import Path

import duckdb

DB_PATH = Path(__file__).resolve().parent.parent / "warehouse" / "fixture.duckdb"


def main() -> None:
    con = duckdb.connect(str(DB_PATH))

    # Exactly one client (Carol, client_id=3) should have two history rows;
    # everyone else should have exactly one.
    counts = con.execute(
        "select client_id, count(*) as n from main.dim_client group by 1 order by 1"
    ).fetchall()
    multi_version_clients = [c for c, n in counts if n > 1]
    assert multi_version_clients == [3], (
        f"expected only client 3 (Carol) to have multiple versions, got {multi_version_clients}"
    )
    assert len(counts) == 10, f"expected 10 distinct clients, got {len(counts)}"

    # Join each grant to the dim_client version that was valid on its
    # approved_date — this is the same join fct_benefit_grants uses
    # (Milestone 4). A client's earliest known version has valid_from =
    # null, meaning "valid since before our history began" (see
    # dim_client.sql) — treated as unbounded here too.
    region_at_approval = con.execute(
        """
        select g.grant_id, g.client_id, g.approved_date, c.region as region_at_approval
        from main.stg_grants g
        join main.dim_client c
          on g.client_id = c.client_id
         and (c.valid_from is null or g.approved_date >= c.valid_from)
         and (c.valid_to is null or g.approved_date < c.valid_to)
        order by g.grant_id
        """
    ).fetchall()

    assert len(region_at_approval) == 10, f"expected 10 grants resolved, got {len(region_at_approval)}"

    carol_grant = next(r for r in region_at_approval if r[1] == 3)
    assert carol_grant[3] == "Canterbury", (
        f"Carol's grant (approved {carol_grant[2]}, before her 2026-03-01 move) "
        f"should resolve to Canterbury, got {carol_grant[3]}"
    )

    # And her CURRENT region (today) really is Auckland, to be sure the test
    # isn't passing by accident (e.g. because the move never actually took).
    carol_current = con.execute(
        "select region from main.dim_client where client_id = 3 and is_current"
    ).fetchone()[0]
    assert carol_current == "Auckland", f"Carol's current region should be Auckland, got {carol_current}"

    print("All client-history checks passed.")
    print(f"  Clients with >1 version       : {multi_version_clients} (expected: [3])")
    print(f"  Carol's grant region-at-approval: {carol_grant[3]} (expected: Canterbury)")
    print(f"  Carol's current region          : {carol_current} (expected: Auckland)")


if __name__ == "__main__":
    main()
