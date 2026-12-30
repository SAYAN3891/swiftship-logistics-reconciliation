from pathlib import Path
import pandas as pd

BASE = Path(__file__).resolve().parent.parent
PROCESSED = BASE / "data" / "processed"

# --------------------------------------------------
# 1. Load source datasets
# --------------------------------------------------

exceptions = pd.read_csv(PROCESSED / "exceptions.csv")
invoices = pd.read_csv(PROCESSED / "invoices_clean.csv")
tracking = pd.read_csv(PROCESSED / "tracking_events_clean.csv")
orders = pd.read_csv(PROCESSED / "orders.csv")

tracking_quarantine = pd.read_csv(
    PROCESSED / "tracking_quarantine.csv"
)
billing_quarantine = pd.read_csv(
    PROCESSED / "billing_quarantine.csv"
)

# Normalize join keys.
for frame in [exceptions, invoices, tracking, orders]:
    if "order_id" in frame.columns:
        frame["order_id"] = pd.to_numeric(
            frame["order_id"], errors="coerce"
        ).astype("Int64")

for col in ["event_timestamp", "received_at", "snapshot_at"]:
    if col in tracking.columns:
        tracking[col] = pd.to_datetime(
            tracking[col], errors="coerce"
        )

for col in ["event_timestamp", "received_at", "snapshot_at"]:
    if col in tracking_quarantine.columns:
        tracking_quarantine[col] = pd.to_datetime(
            tracking_quarantine[col], errors="coerce"
        )

# --------------------------------------------------
# 2. Latest accepted tracking event per ERP order
# --------------------------------------------------

latest_events = (
    tracking.sort_values(
        ["order_id", "event_timestamp", "received_at"]
    )
    .groupby("order_id", as_index=False)
    .tail(1)
    .copy()
)

latest_events["hours_since_update"] = (
    latest_events["snapshot_at"] - latest_events["event_timestamp"]
).dt.total_seconds() / 3600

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

# --------------------------------------------------
# 3. Accepted invoice evidence and USD calculations
# --------------------------------------------------

invoice_columns = [
    "order_id",
    "invoice_id",
    "invoice_number",
    "currency",
    "invoiced_amount",
    "contracted_amount",
    "fx_to_usd",
]

invoice_evidence = invoices[invoice_columns].copy()

invoice_evidence["invoiced_amount_usd"] = (
    pd.to_numeric(invoice_evidence["invoiced_amount"], errors="coerce")
    * pd.to_numeric(invoice_evidence["fx_to_usd"], errors="coerce")
)

invoice_evidence["contracted_amount_usd"] = (
    pd.to_numeric(invoice_evidence["contracted_amount"], errors="coerce")
    * pd.to_numeric(invoice_evidence["fx_to_usd"], errors="coerce")
)

invoice_evidence["invoice_difference_usd"] = (
    invoice_evidence["invoiced_amount_usd"]
    - invoice_evidence["contracted_amount_usd"]
)

invoice_evidence = invoice_evidence.rename(
    columns={
        "invoice_id": "clean_invoice_id",
        "invoice_number": "clean_invoice_number",
        "currency": "clean_currency",
        "invoiced_amount": "clean_invoiced_amount",
        "contracted_amount": "clean_contracted_amount",
        "fx_to_usd": "clean_fx_to_usd",
    }
)

# --------------------------------------------------
# 4. ERP evidence
# --------------------------------------------------

erp_columns = [
    "order_id",
    "customer_id",
    "order_status",
    "shipping_mode",
    "delivery_status",
    "scheduled_shipping_days",
    "actual_shipping_days",
]

erp_evidence = orders[erp_columns].copy()

# Use the same synthetic tier rule as reconcile.py:
# customer_id divisible by 5 = Enterprise; otherwise Standard.
erp_evidence["customer_tier"] = erp_evidence["customer_id"].apply(
    lambda value: (
        "Enterprise"
        if pd.notna(value) and int(value) % 5 == 0
        else "Standard"
    )
)

# --------------------------------------------------
# 5. Start one evidence row per exception
# --------------------------------------------------

evidence = exceptions.rename(
    columns={"invoice_id": "exception_invoice_id"}
).copy()

evidence = evidence.merge(
    erp_evidence,
    on="order_id",
    how="left",
)

evidence = evidence.merge(
    tracking_evidence,
    on="order_id",
    how="left",
)

evidence = evidence.merge(
    invoice_evidence,
    on="order_id",
    how="left",
)

# Prefer the invoice linked directly to the exception; otherwise use
# the accepted invoice matched to the ERP order.
evidence["invoice_id"] = (
    evidence["exception_invoice_id"]
    .combine_first(evidence["clean_invoice_id"])
)

# --------------------------------------------------
# 6. Add quarantined tracking evidence
# --------------------------------------------------

tracking_quarantine_columns = [
    "order_id",
    "webhook_event_id",
    "event_type",
    "event_timestamp",
    "received_at",
    "snapshot_at",
    "quarantine_reason",
]

available_tracking_q_columns = [
    col for col in tracking_quarantine_columns
    if col in tracking_quarantine.columns
]

tracking_q_evidence = tracking_quarantine[
    available_tracking_q_columns
].copy()

tracking_q_evidence = tracking_q_evidence.rename(
    columns={
        "webhook_event_id": "quarantined_webhook_event_id",
        "event_type": "quarantined_event_type",
        "event_timestamp": "quarantined_event_timestamp",
        "received_at": "quarantined_received_at",
        "snapshot_at": "quarantined_snapshot_at",
        "quarantine_reason": "tracking_quarantine_reason",
    }
)

# There can be multiple quarantined records for one order. The generated
# orphan tracking IDs are unique; aggregate defensively to retain one row.
if not tracking_q_evidence.empty:
    tracking_q_evidence = (
        tracking_q_evidence.groupby("order_id", dropna=False)
        .agg(
            quarantined_webhook_event_id=(
                "quarantined_webhook_event_id",
                lambda values: "; ".join(
                    values.dropna().astype(str).unique()
                ),
            ),
            quarantined_event_type=(
                "quarantined_event_type",
                lambda values: "; ".join(
                    values.dropna().astype(str).unique()
                ),
            ),
            quarantined_event_timestamp=(
                "quarantined_event_timestamp",
                lambda values: "; ".join(
                    values.dropna().astype(str).unique()
                ),
            ),
            quarantined_received_at=(
                "quarantined_received_at",
                lambda values: "; ".join(
                    values.dropna().astype(str).unique()
                ),
            ),
            quarantined_snapshot_at=(
                "quarantined_snapshot_at",
                lambda values: "; ".join(
                    values.dropna().astype(str).unique()
                ),
            ),
            tracking_quarantine_reason=(
                "tracking_quarantine_reason",
                lambda values: "; ".join(
                    values.dropna().astype(str).unique()
                ),
            ),
        )
        .reset_index()
    )

    evidence = evidence.merge(
        tracking_q_evidence,
        on="order_id",
        how="left",
    )

# --------------------------------------------------
# 7. Add quarantined billing evidence by invoice ID
# --------------------------------------------------

billing_q_columns = [
    "invoice_id",
    "invoice_number",
    "order_id",
    "currency",
    "invoiced_amount",
    "contracted_amount",
    "fx_to_usd",
    "quarantine_reason",
]

available_billing_q_columns = [
    col for col in billing_q_columns
    if col in billing_quarantine.columns
]

billing_q_evidence = billing_quarantine[
    available_billing_q_columns
].copy()

billing_q_evidence = billing_q_evidence.rename(
    columns={
        "invoice_id": "quarantined_invoice_id",
        "invoice_number": "quarantined_invoice_number",
        "order_id": "quarantined_invoice_order_id",
        "currency": "quarantined_currency",
        "invoiced_amount": "quarantined_invoiced_amount",
        "contracted_amount": "quarantined_contracted_amount",
        "fx_to_usd": "quarantined_fx_to_usd",
        "quarantine_reason": "billing_quarantine_reason",
    }
)

# Join by the invoice ID carried by the exception. This preserves
# orphan invoice values even though there is no matching ERP order.
evidence = evidence.merge(
    billing_q_evidence,
    left_on="invoice_id",
    right_on="quarantined_invoice_id",
    how="left",
)

# For orphan invoices, expose the quarantined amounts in the standard
# invoice evidence columns when no accepted invoice exists.
evidence["currency"] = evidence["clean_currency"].combine_first(
    evidence["quarantined_currency"]
)
evidence["invoiced_amount"] = evidence[
    "clean_invoiced_amount"
].combine_first(evidence["quarantined_invoiced_amount"])
evidence["contracted_amount"] = evidence[
    "clean_contracted_amount"
].combine_first(evidence["quarantined_contracted_amount"])
evidence["fx_to_usd"] = evidence["clean_fx_to_usd"].combine_first(
    evidence["quarantined_fx_to_usd"]
)

# Calculate USD values for quarantined invoices too, when source FX is
# available. This is evidence only; it does not add exposure to exceptions.
evidence["invoiced_amount_usd"] = (
    pd.to_numeric(evidence["invoiced_amount"], errors="coerce")
    * pd.to_numeric(evidence["fx_to_usd"], errors="coerce")
)
evidence["contracted_amount_usd"] = (
    pd.to_numeric(evidence["contracted_amount"], errors="coerce")
    * pd.to_numeric(evidence["fx_to_usd"], errors="coerce")
)
evidence["invoice_difference_usd"] = (
    evidence["invoiced_amount_usd"]
    - evidence["contracted_amount_usd"]
)

# --------------------------------------------------
# 8. Correct customer tier for missing ERP records
# --------------------------------------------------

# No matching ERP order means no customer_id and no defensible tier.
evidence["customer_tier"] = evidence["customer_tier"].fillna("Unknown")

# --------------------------------------------------
# 9. Sort and save
# --------------------------------------------------

evidence = evidence.sort_values(
    "financial_exposure_usd",
    ascending=False,
).reset_index(drop=True)

output = PROCESSED / "exception_evidence.csv"
evidence.to_csv(output, index=False)

print("Exception evidence created successfully.")
print("Total exception rows:", len(evidence))

print("\nException categories:")
print(evidence["exception_type"].value_counts())

print("\nOrphan/conflict evidence:")
orphan_columns = [
    "order_id",
    "exception_type",
    "details",
    "customer_tier",
    "quarantined_webhook_event_id",
    "quarantined_invoice_id",
    "currency",
    "invoiced_amount",
    "contracted_amount",
    "billing_quarantine_reason",
    "tracking_quarantine_reason",
]
orphan_columns = [
    col for col in orphan_columns if col in evidence.columns
]

print(
    evidence.loc[
        evidence["exception_type"] == "ORPHAN_OR_CONFLICT",
        orphan_columns,
    ].to_string(index=False)
)

print("\nTop 10 evidence rows:")
top_columns = [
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
top_columns = [col for col in top_columns if col in evidence.columns]

print(evidence[top_columns].head(10).to_string(index=False))

print("\nSaved:", output)
