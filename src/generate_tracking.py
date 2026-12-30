
from pathlib import Path
import pandas as pd
import random

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "data/processed/orders.csv"
OUTPUT_DIR = ROOT / "data/synthetic"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

random.seed(42)

print("Loading processed ERP orders...")
orders = pd.read_csv(INPUT)
orders["shipping_date"] = pd.to_datetime(
    orders["shipping_date"], errors="coerce"
)

orders = orders.dropna(subset=["shipping_date"])
orders = orders.sort_values("order_id")

# Select 60 real ERP order IDs for the synthetic carrier feed.
sample = orders.sample(n=60, random_state=42).reset_index(drop=True)

carriers = ["SwiftEx", "BlueDart", "FastTrack"]
events = []
event_number = 1

for i, order in sample.iterrows():
    order_id = int(order["order_id"])
    ship_date = order["shipping_date"]
    carrier = carriers[i % len(carriers)]

    # 12 stalled, 12 currently in transit, 36 delivered.
    if i < 12:
        shipment_type = "STALLED"
        statuses = ["LABEL_CREATED", "PICKED_UP", "IN_TRANSIT"]
    elif i < 24:
        shipment_type = "IN_TRANSIT"
        statuses = ["LABEL_CREATED", "PICKED_UP", "IN_TRANSIT"]
    else:
        shipment_type = "DELIVERED"
        statuses = [
            "LABEL_CREATED",
            "PICKED_UP",
            "IN_TRANSIT",
            "DELIVERED"
        ]

    offsets = [0, 5, 24, 48]

    for step, status in enumerate(statuses):
        event_time = ship_date + pd.Timedelta(hours=offsets[step])

        # Deliberately make selected events arrive out of timestamp order.
        if i % 6 == 0 and step == 2:
            event_time = ship_date + pd.Timedelta(hours=3)

        received_time = ship_date + pd.Timedelta(
            hours=offsets[step] + 1
        )

        if shipment_type == "STALLED":
            snapshot_time = ship_date + pd.Timedelta(hours=96)
        elif shipment_type == "IN_TRANSIT":
            snapshot_time = ship_date + pd.Timedelta(hours=36)
        else:
            snapshot_time = ship_date + pd.Timedelta(hours=60)

        events.append({
            "webhook_event_id": f"WH-{event_number:05d}",
            "order_id": order_id,
            "carrier": carrier,
            "event_type": status,
            "event_timestamp": event_time,
            "received_at": received_time,
            "snapshot_at": snapshot_time,
            "source": "SYNTHETIC"
        })

        event_number += 1

# Add 12 duplicate webhook deliveries.
# These reuse the exact same webhook_event_id.
duplicates = random.sample(events, 12)

for original in duplicates:
    duplicate = original.copy()
    duplicate["received_at"] = (
        pd.Timestamp(duplicate["received_at"])
        + pd.Timedelta(minutes=2)
    )
    events.append(duplicate)

# Add 5 orphan records referencing nonexistent ERP orders.
for i in range(5):
    events.append({
        "webhook_event_id": f"WH-ORPHAN-{i + 1:03d}",
        "order_id": 900000 + i,
        "carrier": carriers[i % len(carriers)],
        "event_type": "IN_TRANSIT",
        "event_timestamp": pd.Timestamp("2018-02-10 10:00:00"),
        "received_at": pd.Timestamp("2018-02-10 10:05:00"),
        "snapshot_at": pd.Timestamp("2018-02-14 10:00:00"),
        "source": "SYNTHETIC"
    })

tracking = pd.DataFrame(events)

# Preserve ingestion order. Do not sort by event_timestamp:
# that would hide the out-of-order webhook problem.
tracking.to_csv(
    OUTPUT_DIR / "tracking_events_raw.csv",
    index=False
)

print("\nTRACKING FEED GENERATED")
print("-----------------------")
print("ERP orders selected:", len(sample))
print("Tracking events:", len(tracking))
print("Unique webhook IDs:", tracking["webhook_event_id"].nunique())
print(
    "Duplicate webhook rows:",
    tracking["webhook_event_id"].duplicated().sum()
)
print(
    "Orphan order IDs:",
    (~tracking["order_id"].isin(orders["order_id"])).sum()
)
print("\nEvent types:")
print(tracking["event_type"].value_counts())

print("\nCarrier distribution:")
print(tracking["carrier"].value_counts())

print("\nSaved to:")
print(OUTPUT_DIR / "tracking_events_raw.csv")
