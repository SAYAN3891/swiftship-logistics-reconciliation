from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"
OUTPUT = ROOT / "data" / "processed"

# --------------------------------------------------
# 1. Load processed source data
# --------------------------------------------------

orders = pd.read_csv(DATA / "orders.csv")
items = pd.read_csv(DATA / "order_items.csv")
tracking = pd.read_csv(DATA / "tracking_events_clean.csv")
invoices = pd.read_csv(DATA / "invoices_clean.csv")

orders["order_id"] = pd.to_numeric(orders["order_id"], errors="raise").astype(int)
tracking["order_id"] = pd.to_numeric(tracking["order_id"], errors="raise").astype(int)
invoices["order_id"] = pd.to_numeric(invoices["order_id"], errors="raise").astype(int)

for col in ["event_timestamp", "received_at", "snapshot_at"]:
    tracking[col] = pd.to_datetime(tracking[col], errors="coerce")

# --------------------------------------------------
# 2. Build synthetic customer tier and SLA mapping
# --------------------------------------------------
# These are assignment-demo assumptions, not source-system fields.
# Enterprise = customer_id divisible by 5; otherwise Standard.
# Enterprise SLA = 2 days; Standard SLA = scheduled shipping days.

orders["customer_tier"] = orders["customer_id"].apply(
    lambda customer_id: "Enterprise"
    if int(customer_id) % 5 == 0
    else "Standard"
)

orders["sla_target_days"] = orders.apply(
    lambda row: 2
    if row["customer_tier"] == "Enterprise"
    else row["scheduled_shipping_days"],
    axis=1,
)

# --------------------------------------------------
# 3. Find latest carrier event per order
# --------------------------------------------------

tracking_sorted = tracking.sort_values(
    ["order_id", "event_timestamp", "received_at"]
)

latest_events = (
    tracking_sorted.groupby("order_id", as_index=False)
    .tail(1)[
        [
            "order_id",
            "carrier",
            "event_type",
            "event_timestamp",
            "snapshot_at",
        ]
    ]
    .copy()
)

latest_events["hours_since_update"] = (
    latest_events["snapshot_at"] - latest_events["event_timestamp"]
).dt.total_seconds() / 3600

tracked_order_ids = set(tracking["order_id"].astype(int))

tracked_orders = orders[
    orders["order_id"].isin(tracked_order_ids)
].copy()

base = tracked_orders.merge(
    latest_events,
    on="order_id",
    how="left",
)

print("\n--- STALLED SHIPMENT DEBUG ---")

print("\nLatest event status counts:")
print(base["event_type"].value_counts(dropna=False))

print("\nHours since latest event:")
print(
    base[
        [
            "order_id",
            "event_type",
            "event_timestamp",
            "snapshot_at",
            "hours_since_update",
        ]
    ]
    .sort_values("hours_since_update", ascending=False)
    .head(15)
    .to_string(index=False)
)

active_statuses = ["IN_TRANSIT"]

stalled_rows = base[
    base["event_type"].isin(active_statuses)
    & base["hours_since_update"].notna()
    & (base["hours_since_update"] > 48)
].copy()

print("\nActive shipments idle over 48 hours:")
if stalled_rows.empty:
    print("None")
else:
    print(
        stalled_rows[
            ["order_id", "event_type", "hours_since_update"]
        ].to_string(index=False)
    )

print("\nTRACKING COVERAGE")
print("-----------------")
print("ERP orders:", len(orders))
print("Orders with tracking:", len(base))
print("Orders without tracking:", len(orders) - len(base))

base["carrier"] = base["carrier"].fillna("Unknown")

# --------------------------------------------------
# 4. Exception helper
# --------------------------------------------------

exceptions = []


def add_exception(
    order_id,
    exception_type,
    carrier,
    details,
    financial_exposure_usd=0.0,
    invoice_id=None,
):
    exceptions.append(
        {
            "order_id": int(order_id),
            "exception_type": exception_type,
            "carrier": carrier if pd.notna(carrier) else "Unknown",
            "details": str(details),
            "financial_exposure_usd": round(
                float(financial_exposure_usd), 2
            ),
            "invoice_id": invoice_id,
        }
    )


# --------------------------------------------------
# 5. SLA breach detection
# --------------------------------------------------

for _, row in base.iterrows():
    if str(row["order_status"]).upper() == "CANCELED":
        continue

    actual = row["actual_shipping_days"]
    target = row["sla_target_days"]

    if pd.notna(actual) and pd.notna(target) and actual > target:
        add_exception(
            order_id=row["order_id"],
            exception_type="SLA_BREACH",
            carrier=row["carrier"],
            details=(
                f"{row['customer_tier']} tier: "
                f"actual {actual} days vs target {target} days"
            ),
        )

# --------------------------------------------------
# 6. Stalled shipment detection
# --------------------------------------------------

print("\nStalled shipments identified:", len(stalled_rows))

for _, row in stalled_rows.iterrows():
    add_exception(
        order_id=row["order_id"],
        exception_type="STALLED_SHIPMENT",
        carrier=row["carrier"],
        details=(
            f"Status: {row['event_type']}; "
            f"No update for {row['hours_since_update']:.1f} hours"
        ),
    )

# --------------------------------------------------
# 7. Billing reconciliation
# --------------------------------------------------

cancelled_ids = set(
    orders.loc[
        orders["order_status"].astype(str).str.upper() == "CANCELED",
        "order_id",
    ].astype(int)
)

for _, invoice in invoices.iterrows():
    order_id = int(invoice["order_id"])
    carrier = invoice["carrier"]

    amount_usd = (
        float(invoice["invoiced_amount"]) * float(invoice["fx_to_usd"])
    )
    contract_usd = (
        float(invoice["contracted_amount"]) * float(invoice["fx_to_usd"])
    )

    # Cancellation takes priority to avoid double-counting the same invoice.
    if order_id in cancelled_ids:
        add_exception(
            order_id=order_id,
            exception_type="CANCELLED_SHIPMENT_CHARGE",
            carrier=carrier,
            details="Invoice issued for a cancelled ERP order",
            financial_exposure_usd=amount_usd,
            invoice_id=invoice["invoice_id"],
        )
        continue

    overcharge_usd = amount_usd - contract_usd

    # $0.50 USD tolerance for currency-conversion/rounding differences.
    if overcharge_usd > 0.50:
        add_exception(
            order_id=order_id,
            exception_type="BILLING_OVERCHARGE",
            carrier=carrier,
            details=(
                f"Invoiced ${amount_usd:.2f} USD; "
                f"contracted ${contract_usd:.2f} USD"
            ),
            financial_exposure_usd=overcharge_usd,
            invoice_id=invoice["invoice_id"],
        )

# --------------------------------------------------
# 8. Orphan records and contradictory status checks
# --------------------------------------------------

tracking_quarantine_path = DATA / "tracking_quarantine.csv"
billing_quarantine_path = DATA / "billing_quarantine.csv"

tracking_quarantine = pd.read_csv(tracking_quarantine_path)
billing_quarantine = pd.read_csv(billing_quarantine_path)

# A. Orphan tracking records
orphan_tracking = tracking_quarantine[
    tracking_quarantine["quarantine_reason"].astype(str).str.upper()
    == "ORPHAN_ORDER_ID"
]

for _, row in orphan_tracking.iterrows():
    add_exception(
        order_id=row["order_id"],
        exception_type="ORPHAN_OR_CONFLICT",
        carrier=row.get("carrier", "Unknown"),
        details=(
            f"Orphan tracking record: {row.get('webhook_event_id', 'Unknown')}; "
            "no matching ERP order"
        ),
    )

# B. Orphan billing records
orphan_billing = billing_quarantine[
    billing_quarantine["quarantine_reason"].astype(str).str.upper()
    == "ORPHAN_ORDER_ID"
]

for _, row in orphan_billing.iterrows():
    add_exception(
        order_id=row["order_id"],
        exception_type="ORPHAN_OR_CONFLICT",
        carrier=row.get("carrier", "Unknown"),
        details=(
            f"Orphan invoice: {row.get('invoice_id', 'Unknown')}; "
            "no matching ERP order"
        ),
        invoice_id=row.get("invoice_id"),
    )

# C. Contradictory status:
# ERP says CANCELED but a carrier tracking event exists.
# This is flagged for investigation, not treated as proof of a carrier error.
cancelled_tracked = base[
    base["order_status"].astype(str).str.upper() == "CANCELED"
]

for _, row in cancelled_tracked.iterrows():
    add_exception(
        order_id=row["order_id"],
        exception_type="ORPHAN_OR_CONFLICT",
        carrier=row["carrier"],
        details=(
            "Status conflict: ERP order is CANCELED, but carrier's latest "
            f"event is {row['event_type']} at {row['event_timestamp']}"
        ),
    )

# --------------------------------------------------
# 9. Build and save exception-level data
# --------------------------------------------------

exception_df = pd.DataFrame(
    exceptions,
    columns=[
        "order_id",
        "exception_type",
        "carrier",
        "details",
        "financial_exposure_usd",
        "invoice_id",
    ],
)

exceptions_path = OUTPUT / "exceptions.csv"
exception_df.to_csv(exceptions_path, index=False)

# --------------------------------------------------
# 10. Reconciliation report
# --------------------------------------------------

print("\nSWIFTSHIP RECONCILIATION REPORT")
print("===============================")

print("\nTotal ERP orders:", len(orders))
print("Orders evaluated for carrier exceptions:", len(base))
print("Order items analysed:", len(items))
print("Clean tracking events:", len(tracking))
print("Clean invoices:", len(invoices))

print("\nEXCEPTION COUNTS")
print("----------------")
if not exception_df.empty:
    print(
        exception_df["exception_type"]
        .value_counts()
        .to_string()
    )
else:
    print("No exceptions detected.")

print("\nFINANCIAL EXPOSURE BY TYPE (USD)")
print("--------------------------------")
if not exception_df.empty:
    exposure = (
        exception_df.groupby("exception_type")["financial_exposure_usd"]
        .sum()
        .sort_values(ascending=False)
    )
    print(exposure.to_string())

    print(
        "\nTotal quantified financial exposure: "
        f"${exception_df['financial_exposure_usd'].sum():,.2f}"
    )
else:
    print("No quantified financial exposure.")

# --------------------------------------------------
# 11. Exposure by carrier
# --------------------------------------------------

print("\nFINANCIAL EXPOSURE BY CARRIER (USD)")
print("-----------------------------------")

if not exception_df.empty:
    carrier_exposure = (
        exception_df.groupby("carrier")["financial_exposure_usd"]
        .sum()
        .sort_values(ascending=False)
    )
    print(carrier_exposure.to_string())
else:
    print("No carrier exposure.")

# --------------------------------------------------
# 12. Top 3 priority fixes
# --------------------------------------------------

print("\nTOP 3 PRIORITY FIXES")
print("--------------------")

if not exception_df.empty:
    priorities = (
        exception_df.groupby("exception_type")
        .agg(
            exception_count=("order_id", "count"),
            financial_exposure_usd=("financial_exposure_usd", "sum"),
        )
        .sort_values(
            ["financial_exposure_usd", "exception_count"],
            ascending=False,
        )
        .head(3)
    )
    print(priorities.to_string())
else:
    print("No priority fixes: no exceptions detected.")

print("\nSaved exception report:")
print(exceptions_path)
print("Total exception rows:", len(exception_df))
