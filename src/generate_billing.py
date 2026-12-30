
from pathlib import Path
import pandas as pd
import random

ROOT = Path(__file__).resolve().parents[1]
ORDERS_FILE = ROOT / "data/processed/orders.csv"
TRACKING_FILE = ROOT / "data/processed/tracking_events_clean.csv"
OUTPUT_DIR = ROOT / "data/synthetic"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

random.seed(42)

orders = pd.read_csv(ORDERS_FILE)
tracking = pd.read_csv(TRACKING_FILE)

orders["order_date"] = pd.to_datetime(orders["order_date"])

# Reuse real ERP order IDs represented in the tracking feed.
tracking_order_ids = (
    tracking["order_id"].drop_duplicates().astype(int).tolist()
)

cancelled = orders[
    orders["order_status"].astype(str).str.upper() == "CANCELED"
]

cancelled_ids = cancelled["order_id"].astype(int).tolist()

# Reserve five cancelled orders to guarantee cancellation-charge cases.
selected_cancelled = random.sample(cancelled_ids, 5)

remaining_tracking_ids = [
    oid for oid in tracking_order_ids
    if oid not in selected_cancelled
]

selected_ids = remaining_tracking_ids[:55] + selected_cancelled

order_lookup = orders.set_index("order_id").to_dict("index")

# Synthetic carrier contract rates, in USD.
contract_rates_usd = {
    "Same Day": 18.00,
    "First Class": 14.00,
    "Second Class": 10.00,
    "Standard Class": 7.50
}

carriers = ["SwiftEx", "BlueDart", "FastTrack"]

# Synthetic exchange rates: USD value of one currency unit.
fx_to_usd = {
    "USD": 1.00,
    "EUR": 1.08,
    "INR": 0.012
}

currencies = ["USD", "EUR", "INR"]

tracking_carriers = (
    tracking.sort_values("received_at")
    .drop_duplicates("order_id")
    .set_index("order_id")["carrier"]
    .to_dict()
)

invoices = []

for i, order_id in enumerate(selected_ids):
    order = order_lookup[order_id]

    shipping_mode = order["shipping_mode"]
    carrier = tracking_carriers.get(
        order_id, carriers[i % len(carriers)]
    )

    contract_usd = contract_rates_usd.get(
        shipping_mode, 7.50
    )

    currency = currencies[i % len(currencies)]
    fx = fx_to_usd[currency]

    # Convert the contract amount into the invoice currency.
    contracted_amount = round(contract_usd / fx, 2)

    # First 12 invoices are deliberately overcharged by 25%.
    if i < 12:
        invoiced_amount = round(contracted_amount * 1.25, 2)
    else:
        invoiced_amount = contracted_amount

    # Invoice date is synthetic and anchored to ERP order date.
    invoice_date = (
        pd.Timestamp(order["order_date"])
        + pd.Timedelta(days=3)
    )

    invoices.append({
        "invoice_id": f"INV-{i + 1:05d}",
        "invoice_number": f"BN-{i + 1:05d}",
        "order_id": int(order_id),
        "carrier": carrier,
        "shipping_mode": shipping_mode,
        "invoice_date": invoice_date,
        "currency": currency,
        "invoiced_amount": invoiced_amount,
        "contracted_amount": contracted_amount,
        "fx_to_usd": fx,
        "source": "SYNTHETIC"
    })

# Add 3 duplicate invoices with different invoice IDs,
# but the same invoice number and order ID.
for i in range(3):
    duplicate = invoices[i].copy()
    duplicate["invoice_id"] = f"INV-DUP-{i + 1:03d}"
    invoices.append(duplicate)

# Add 2 orphan invoices with nonexistent ERP order IDs.
for i in range(2):
    invoices.append({
        "invoice_id": f"INV-ORPHAN-{i + 1:03d}",
        "invoice_number": f"BN-ORPHAN-{i + 1:03d}",
        "order_id": 950000 + i,
        "carrier": carriers[i],
        "shipping_mode": "Standard Class",
        "invoice_date": pd.Timestamp("2018-02-10"),
        "currency": "USD",
        "invoiced_amount": 20.00,
        "contracted_amount": 7.50,
        "fx_to_usd": 1.00,
        "source": "SYNTHETIC"
    })

billing = pd.DataFrame(invoices)

billing.to_csv(
    OUTPUT_DIR / "invoices_raw.csv",
    index=False
)

print("\nBILLING FEED GENERATED")
print("----------------------")
print("Base invoices:", len(selected_ids))
print("Total raw invoice rows:", len(billing))
print(
    "Duplicate invoice numbers:",
    billing["invoice_number"].duplicated().sum()
)
print(
    "Orphan order IDs:",
    (~billing["order_id"].isin(orders["order_id"])).sum()
)
print(
    "Overcharged base invoices:",
    sum(
        billing["invoice_id"].str.startswith("INV-")
        & (billing["invoiced_amount"] >
           billing["contracted_amount"])
    )
)

print("\nCurrency distribution:")
print(billing["currency"].value_counts())

print("\nCarrier distribution:")
print(billing["carrier"].value_counts())

print("\nSaved to:")
print(OUTPUT_DIR / "invoices_raw.csv")
