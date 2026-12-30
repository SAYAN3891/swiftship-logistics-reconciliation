
from pathlib import Path
import pandas as pd

BASE = Path(__file__).resolve().parent.parent
PROCESSED = BASE / "data" / "processed"

# Load processed datasets
exceptions = pd.read_csv(PROCESSED / "exceptions.csv")
invoices = pd.read_csv(PROCESSED / "invoices_clean.csv")
tracking = pd.read_csv(PROCESSED / "tracking_events_clean.csv")
orders = pd.read_csv(PROCESSED / "orders.csv")

# Parse timestamps
tracking["event_timestamp"] = pd.to_datetime(
    tracking["event_timestamp"], errors="coerce"
)
tracking["snapshot_at"] = pd.to_datetime(
    tracking["snapshot_at"], errors="coerce"
)

# Keep the latest event for each order
latest_events = (
    tracking.sort_values(["order_id", "event_timestamp", "received_at"])
    .groupby("order_id", as_index=False)
    .tail(1)
)

latest_events["hours_since_update"] = (
    latest_events["snapshot_at"] - latest_events["event_timestamp"]
).dt.total_seconds() / 3600

# Select useful tracking evidence
tracking_evidence = latest_events[
    [
        "order_id",
        "event_type",
        "event_timestamp",
        "snapshot_at",
        "hours_since_update",
        "carrier",
    ]
].rename(columns={"carrier": "tracking_carrier"})

# Select useful invoice evidence
invoice_evidence = invoices[
    [
        "order_id",
        "invoice_id",
        "invoice_number",
        "currency",
        "invoiced_amount",
        "contracted_amount",
        "fx_to_usd",
    ]
].copy()

invoice_evidence["invoiced_amount_usd"] = (
    invoice_evidence["invoiced_amount"] * invoice_evidence["fx_to_usd"]
)

invoice_evidence["contracted_amount_usd"] = (
    invoice_evidence["contracted_amount"] * invoice_evidence["fx_to_usd"]
)

invoice_evidence["invoice_difference_usd"] = (
    invoice_evidence["invoiced_amount_usd"]
    - invoice_evidence["contracted_amount_usd"]
)

# Add ERP evidence
erp_evidence = orders[
    [
        "order_id",
        "order_status",
        "shipping_mode",
        "delivery_status",
        "scheduled_shipping_days",
        "actual_shipping_days",
    ]
]

# Combine all evidence
evidence = exceptions.merge(
    erp_evidence, on="order_id", how="left"
)

evidence = evidence.merge(
    tracking_evidence, on="order_id", how="left"
)

evidence = evidence.merge(
    invoice_evidence,
    on="order_id",
    how="left",
    suffixes=("_exception", "_invoice")
)

if "invoice_id_invoice" in evidence.columns:
    evidence["invoice_id"] = evidence["invoice_id_invoice"].combine_first(
        evidence["invoice_id_exception"]
    )

# Add synthetic customer tier used by the reconciliation logic
evidence["customer_tier"] = evidence["order_id"].map(
    lambda x: "Enterprise" if int(x) % 5 == 0 else "Standard"
)

# Sort by financial exposure
evidence = evidence.sort_values(
    "financial_exposure_usd", ascending=False
)

output = PROCESSED / "exception_evidence.csv"
evidence.to_csv(output, index=False)

print("Exception evidence created successfully.")
print("Total exception rows:", len(evidence))
print("\nException categories:")
print(evidence["exception_type"].value_counts())

print("\nTop 10 evidence rows:")
print(
    evidence[
        [
            "order_id",
            "exception_type",
            "carrier",
            "event_type",
            "invoice_id",
            "currency",
            "invoiced_amount",
            "contracted_amount",
            "financial_exposure_usd",
        ]
    ].head(10).to_string(index=False)
)

print("\nSaved:", output)
