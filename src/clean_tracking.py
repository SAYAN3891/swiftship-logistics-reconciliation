
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

RAW_FILE = ROOT / "data/synthetic/tracking_events_raw.csv"
ORDERS_FILE = ROOT / "data/processed/orders.csv"
OUTPUT_DIR = ROOT / "data/processed"

raw = pd.read_csv(RAW_FILE)
orders = pd.read_csv(ORDERS_FILE)

print("Loading raw tracking feed...")

# Preserve original ingestion order.
raw.insert(0, "source_row_number", range(1, len(raw) + 1))

raw["event_timestamp"] = pd.to_datetime(
    raw["event_timestamp"], errors="coerce"
)
raw["received_at"] = pd.to_datetime(
    raw["received_at"], errors="coerce"
)
raw["snapshot_at"] = pd.to_datetime(
    raw["snapshot_at"], errors="coerce"
)

valid_order_ids = set(orders["order_id"].dropna().astype(int))
accepted = []
quarantined = []

required_fields = [
    "webhook_event_id",
    "order_id",
    "carrier",
    "event_type",
    "event_timestamp",
    "received_at",
    "snapshot_at"
]

seen_webhook_ids = set()

for _, row in raw.iterrows():
    reason = None

    # Required field validation
    for field in required_fields:
        if pd.isna(row[field]) or str(row[field]).strip() == "":
            reason = f"MISSING_REQUIRED_FIELD:{field}"
            break

    # Timestamp validation
    if reason is None:
        for field in [
            "event_timestamp",
            "received_at",
            "snapshot_at"
        ]:
            if pd.isna(row[field]):
                reason = f"INVALID_TIMESTAMP:{field}"
                break

    # Order existence validation
    if reason is None:
        try:
            order_id = int(row["order_id"])
        except (ValueError, TypeError):
            reason = "INVALID_ORDER_ID"
        else:
            if order_id not in valid_order_ids:
                reason = "ORPHAN_ORDER_ID"

    # Webhook idempotency check
    webhook_id = str(row["webhook_event_id"]).strip()

    if reason is None and webhook_id in seen_webhook_ids:
        reason = "DUPLICATE_WEBHOOK_EVENT_ID"

    if reason is None:
        seen_webhook_ids.add(webhook_id)
        accepted.append(row)
    else:
        rejected = row.copy()
        rejected["quarantine_reason"] = reason
        quarantined.append(rejected)

clean_df = pd.DataFrame(accepted)
quarantine_df = pd.DataFrame(quarantined)

# Convert order IDs to integer for consistent joins.
if not clean_df.empty:
    clean_df["order_id"] = clean_df["order_id"].astype(int)

clean_df.to_csv(
    OUTPUT_DIR / "tracking_events_clean.csv",
    index=False
)

quarantine_df.to_csv(
    OUTPUT_DIR / "tracking_quarantine.csv",
    index=False
)

print("\nTRACKING CLEANING COMPLETE")
print("--------------------------")
print("Raw rows:", len(raw))
print("Accepted rows:", len(clean_df))
print("Quarantined rows:", len(quarantine_df))

print("\nQuarantine reasons:")
if not quarantine_df.empty:
    print(quarantine_df["quarantine_reason"].value_counts())

print("\nDuplicate IDs remaining in clean feed:",
      clean_df["webhook_event_id"].duplicated().sum())

print("\nOut-of-order analysis:")
if not clean_df.empty:
    ordered = clean_df.sort_values(
        ["order_id", "received_at"]
    )
    ordered["previous_event_time"] = (
        ordered.groupby("order_id")["event_timestamp"].shift(1)
    )
    out_of_order = (
        ordered["event_timestamp"] < ordered["previous_event_time"]
    )
    print("Out-of-order events detected:", int(out_of_order.sum()))

print("\nOutput files:")
print(OUTPUT_DIR / "tracking_events_clean.csv")
print(OUTPUT_DIR / "tracking_quarantine.csv")
