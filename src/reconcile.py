
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/processed"
OUTPUT = ROOT / "data/processed"

orders = pd.read_csv(DATA / "orders.csv")
items = pd.read_csv(DATA / "order_items.csv")
tracking = pd.read_csv(DATA / "tracking_events_clean.csv")
invoices = pd.read_csv(DATA / "invoices_clean.csv")

orders["order_id"] = orders["order_id"].astype(int)
tracking["order_id"] = tracking["order_id"].astype(int)
invoices["order_id"] = invoices["order_id"].astype(int)

for col in ["event_timestamp", "received_at", "snapshot_at"]:
    tracking[col] = pd.to_datetime(tracking[col], errors="coerce")

# --------------------------------------------------
# 1. Build synthetic customer tier mapping
# --------------------------------------------------

orders["customer_tier"] = orders["customer_id"].apply(
    lambda customer_id:
        "Enterprise" if int(customer_id) % 5 == 0 else "Standard"
)

# Synthetic SLA targets:
# Enterprise = 2 days
# Standard = ERP scheduled shipping days
orders["sla_target_days"] = orders.apply(
    lambda row: 2 if row["customer_tier"] == "Enterprise"
    else row["scheduled_shipping_days"],
    axis=1
)

# --------------------------------------------------
# 2. Latest carrier event per order
# --------------------------------------------------

tracking_sorted = tracking.sort_values(
    ["order_id", "event_timestamp", "received_at"]
)

latest_events = (
    tracking_sorted.groupby("order_id", as_index=False)
    .tail(1)
    [["order_id", "carrier", "event_type",
      "event_timestamp", "snapshot_at"]]
    .copy()
)

latest_events["hours_since_update"] = (
    latest_events["snapshot_at"] -
    latest_events["event_timestamp"]
).dt.total_seconds() / 3600

# --------------------------------------------------
# 3. Merge operational data
# --------------------------------------------------

# Only evaluate carrier SLA for orders represented
# in the available synthetic tracking feed.
tracked_order_ids = set(tracking["order_id"].astype(int))

tracked_orders = orders[
    orders["order_id"].isin(tracked_order_ids)
].copy()

base = tracked_orders.merge(
    latest_events,
    on="order_id",
    how="left"
)


print("\n--- STALLED SHIPMENT DEBUG ---")

print("\nLatest event status counts:")
print(base["event_type"].value_counts(dropna=False))

print("\nHours since latest event:")
print(
    base[
        ["order_id", "event_type", "event_timestamp",
         "snapshot_at", "hours_since_update"]
    ].sort_values("hours_since_update", ascending=False)
    .head(15)
    .to_string(index=False)
)

print("\nActive shipments idle over 48 hours:")
print(
    base[
        base["event_type"].isin(
            ["LABEL_CREATED", "PICKED_UP", "IN_TRANSIT"]
        )
        & (base["hours_since_update"] > 48)
    ][
        ["order_id", "event_type", "hours_since_update"]
    ].to_string(index=False)
)


print("\nTRACKING COVERAGE")
print("-----------------")
print("ERP orders:", len(orders))
print("Orders with tracking:", len(base))
print("Orders without tracking:", len(orders) - len(base))


base["carrier"] = base["carrier"].fillna("Unknown")

exceptions = []

def add_exception(
    order_id,
    exception_type,
    carrier,
    details,
    financial_exposure_usd=0.0,
    invoice_id=None
):
    exceptions.append({
        "order_id": int(order_id),
        "exception_type": exception_type,
        "carrier": carrier,
        "details": details,
        "financial_exposure_usd": round(
            float(financial_exposure_usd), 2
        ),
        "invoice_id": invoice_id
    })

# --------------------------------------------------
# 4. SLA breach detection
# --------------------------------------------------

for _, row in base.iterrows():
    if str(row["order_status"]).upper() == "CANCELED":
        continue

    actual = row["actual_shipping_days"]
    target = row["sla_target_days"]

    if pd.notna(actual) and pd.notna(target) and actual > target:
        add_exception(
            row["order_id"],
            "SLA_BREACH",
            row["carrier"],
            (
                f"{row['customer_tier']} tier: "
                f"actual {actual} days vs target {target} days"
            )
        )

# --------------------------------------------------
# 5. Stalled shipment detection
# --------------------------------------------------

active_statuses = [
    "LABEL_CREATED",
    "PICKED_UP",
    "IN_TRANSIT"
]

stalled_rows = base[
    base["event_type"].isin(active_statuses)
    & base["hours_since_update"].notna()
    & (base["hours_since_update"] > 48)
].copy()

print("\nStalled shipments identified:", len(stalled_rows))

for _, row in stalled_rows.iterrows():
    add_exception(
        order_id=row["order_id"],
        exception_type="STALLED_SHIPMENT",
        carrier=row["carrier"],
        details=(
            f"Status: {row['event_type']}; "
            f"No update for "
            f"{row['hours_since_update']:.1f} hours"
        )
    )


# --------------------------------------------------
# 6. Billing reconciliation
# --------------------------------------------------

cancelled_ids = set(
    orders.loc[
        orders["order_status"].astype(str).str.upper() == "CANCELED",
        "order_id"
    ].astype(int)
)

for _, invoice in invoices.iterrows():
    order_id = int(invoice["order_id"])
    carrier = invoice["carrier"]

    amount_usd = (
        float(invoice["invoiced_amount"]) *
        float(invoice["fx_to_usd"])
    )

    contract_usd = (
        float(invoice["contracted_amount"]) *
        float(invoice["fx_to_usd"])
    )

    # Cancellation takes priority to prevent double-counting.
    if order_id in cancelled_ids:
        add_exception(
            order_id,
            "CANCELLED_SHIPMENT_CHARGE",
            carrier,
            "Invoice issued for a cancelled ERP order",
            amount_usd,
            invoice["invoice_id"]
        )
        continue

    overcharge_usd = amount_usd - contract_usd

    # $0.50 USD tolerance for rounding differences.
    if overcharge_usd > 0.50:
        add_exception(
            order_id,
            "BILLING_OVERCHARGE",
            carrier,
            (
                f"Invoiced ${amount_usd:.2f} USD; "
                f"contracted ${contract_usd:.2f} USD"
            ),
            overcharge_usd,
            invoice["invoice_id"]
        )

# --------------------------------------------------
# 7. Save exception-level data
# --------------------------------------------------

exception_df = pd.DataFrame(exceptions)

if exception_df.empty:
    exception_df = pd.DataFrame(columns=[
        "order_id",
        "exception_type",
        "carrier",
        "details",
        "financial_exposure_usd",
        "invoice_id"
    ])

exception_df.to_csv(
    OUTPUT / "exceptions.csv",
    index=False
)

# --------------------------------------------------
# 8. Financial exposure by exception type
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
    print(exception_df["exception_type"].value_counts())
else:
    print("No exceptions detected.")

print("\nFINANCIAL EXPOSURE BY TYPE (USD)")
print("--------------------------------")

if not exception_df.empty:
    exposure = (
        exception_df.groupby("exception_type")
        ["financial_exposure_usd"].sum()
        .sort_values(ascending=False)
    )
    print(exposure.to_string())

    print(
        "\nTotal quantified financial exposure: "
        f"${exception_df['financial_exposure_usd'].sum():,.2f}"
    )

# --------------------------------------------------
# 9. Exposure by carrier
# --------------------------------------------------

print("\nFINANCIAL EXPOSURE BY CARRIER (USD)")
print("-----------------------------------")

if not exception_df.empty:
    carrier_exposure = (
        exception_df.groupby("carrier")
        ["financial_exposure_usd"].sum()
        .sort_values(ascending=False)
    )
    print(carrier_exposure.to_string())

# --------------------------------------------------
# 10. Top 3 fixes
# --------------------------------------------------

print("\nTOP 3 PRIORITY FIXES")
print("--------------------")

if not exception_df.empty:
    priorities = (
        exception_df.groupby("exception_type")
        .agg(
            exception_count=("order_id", "count"),
            financial_exposure_usd=(
                "financial_exposure_usd", "sum"
            )
        )
        .sort_values(
            ["financial_exposure_usd", "exception_count"],
            ascending=False
        )
        .head(3)
    )

    print(priorities.to_string())

print("\nSaved exception report:")
print(OUTPUT / "exceptions.csv")
