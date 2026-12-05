"""
Generate a synthetic social-services dataset: clients (two time-separated
snapshots, to drive SCD2 history), benefit grants, raw payments (with
injected duplicates and same-day ties), and case contacts.

All data is synthetic (Faker), seeded for reproducibility. No real client
data is used anywhere in this project.

Run: python data_generator/generate_data.py [--n-clients 500] [--seed 42]
Output: CSVs under data_generator/output/
"""
import argparse
import random
from pathlib import Path

import pandas as pd
from faker import Faker

REGIONS = [
    "Northland", "Auckland", "Waikato", "Bay of Plenty",
    "Wellington", "Canterbury", "Otago", "Southland",
]
BENEFIT_TYPES = ["JobSeeker Support", "Sole Parent Support", "Supported Living Payment"]

V1_AS_OF = pd.Timestamp("2026-01-01")
V2_AS_OF = pd.Timestamp("2026-06-01")
APPROVED_DATE_START = pd.Timestamp("2025-11-01")
APPROVED_DATE_END = pd.Timestamp("2026-08-01")

CONTACT_TYPES = ["phone call", "office visit", "letter", "case review"]
CONTACT_CHANNELS = ["phone", "in-person", "mail", "online"]


def generate_clients(fake: Faker, n_clients: int, mover_fraction: float):
    v1_rows, v2_rows = [], []
    for client_id in range(1, n_clients + 1):
        full_name = fake.name()
        region = random.choice(REGIONS)
        v1_rows.append(
            {"client_id": client_id, "full_name": full_name, "region": region,
             "source_updated_at": V1_AS_OF}
        )
        if random.random() < mover_fraction:
            new_region = random.choice([r for r in REGIONS if r != region])
            new_updated_at = V2_AS_OF  # source only stamps a new timestamp on an actual change
        else:
            new_region = region
            new_updated_at = V1_AS_OF
        v2_rows.append(
            {"client_id": client_id, "full_name": full_name, "region": new_region,
             "source_updated_at": new_updated_at}
        )
    return pd.DataFrame(v1_rows), pd.DataFrame(v2_rows)


def random_date(start: pd.Timestamp, end: pd.Timestamp) -> pd.Timestamp:
    delta_days = (end - start).days
    return start + pd.Timedelta(days=random.randint(0, delta_days))


def generate_grants(n_clients: int, n_grants: int):
    rows = []
    for grant_id in range(1, n_grants + 1):
        rows.append(
            {
                "grant_id": grant_id,
                "client_id": random.randint(1, n_clients),
                "benefit_type": random.choice(BENEFIT_TYPES),
                "approved_date": random_date(APPROVED_DATE_START, APPROVED_DATE_END),
            }
        )
    return pd.DataFrame(rows)


def generate_payments(grants: pd.DataFrame, duplicate_fraction: float):
    rows = []
    payment_id = 10000
    for _, grant in grants.iterrows():
        roll = random.random()
        if roll < 0.08:
            n_payments = 0  # unpaid grant
        elif roll < 0.95:
            n_payments = 1
        else:
            n_payments = 2  # same-day or near-day tie case

        if n_payments == 0:
            continue

        first_offset = random.randint(1, 35)
        first_date = grant["approved_date"] + pd.Timedelta(days=first_offset)
        amount_cents = random.randint(5000, 60000)  # $50.00 - $600.00

        payment_id += 1
        rows.append(
            {"payment_id": payment_id, "grant_id": grant["grant_id"],
             "amount_cents": amount_cents, "payment_date": first_date}
        )

        if n_payments == 2:
            # A second payment landing the same day or a few days later,
            # exercising the tie-break / "first payment" selection logic.
            second_date = first_date + pd.Timedelta(days=random.choice([0, 0, 1, 2]))
            payment_id += 1
            rows.append(
                {"payment_id": payment_id, "grant_id": grant["grant_id"],
                 "amount_cents": random.randint(5000, 60000), "payment_date": second_date}
            )

    payments = pd.DataFrame(rows)

    # Inject exact-duplicate raw rows to simulate a re-run/duplicate load.
    n_duplicates = max(1, int(len(payments) * duplicate_fraction))
    duplicate_rows = payments.sample(n=n_duplicates, random_state=1).copy()
    payments_with_dupes = pd.concat([payments, duplicate_rows], ignore_index=True)
    payments_with_dupes = payments_with_dupes.sample(frac=1, random_state=2).reset_index(drop=True)
    return payments_with_dupes, n_duplicates


def generate_case_contacts(fake: Faker, n_clients: int, n_contacts: int):
    rows = []
    for contact_id in range(1, n_contacts + 1):
        rows.append(
            {
                "contact_id": contact_id,
                "client_id": random.randint(1, n_clients),
                "contact_date": random_date(APPROVED_DATE_START, APPROVED_DATE_END),
                "contact_type": random.choice(CONTACT_TYPES),
                "channel": random.choice(CONTACT_CHANNELS),
            }
        )
    return pd.DataFrame(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--n-clients", type=int, default=500)
    parser.add_argument("--n-grants", type=int, default=800)
    parser.add_argument("--n-case-contacts", type=int, default=1000)
    parser.add_argument("--mover-fraction", type=float, default=0.10)
    parser.add_argument("--duplicate-fraction", type=float, default=0.01)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out-dir", type=str, default=None)
    args = parser.parse_args()

    random.seed(args.seed)
    fake = Faker()
    Faker.seed(args.seed)

    out_dir = Path(args.out_dir) if args.out_dir else Path(__file__).resolve().parent / "output"
    out_dir.mkdir(parents=True, exist_ok=True)

    clients_v1, clients_v2 = generate_clients(fake, args.n_clients, args.mover_fraction)
    grants = generate_grants(args.n_clients, args.n_grants)
    payments, n_duplicates = generate_payments(grants, args.duplicate_fraction)
    case_contacts = generate_case_contacts(fake, args.n_clients, args.n_case_contacts)

    clients_v1.to_csv(out_dir / "clients_v1.csv", index=False)
    clients_v2.to_csv(out_dir / "clients_v2.csv", index=False)
    grants.to_csv(out_dir / "grants.csv", index=False)
    payments.to_csv(out_dir / "payments_raw.csv", index=False)
    case_contacts.to_csv(out_dir / "case_contacts.csv", index=False)

    n_movers = int((clients_v1["region"].values != clients_v2["region"].values).sum())

    print(f"Wrote CSVs to {out_dir}")
    print(f"  clients        : {args.n_clients} ({n_movers} moved region between v1 and v2)")
    print(f"  grants         : {args.n_grants}")
    print(f"  payments (raw) : {len(payments)} rows ({n_duplicates} are exact-duplicate injections)")
    print(f"  case_contacts  : {args.n_case_contacts}")


if __name__ == "__main__":
    main()
