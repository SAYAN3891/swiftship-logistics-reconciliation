
from pathlib import Path
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parents[1]

raw = pd.read_csv(
    ROOT / "data/raw/DataCoSupplyChainDataset.csv",
    encoding="latin1",
    low_memory=False
)

orders = pd.read_csv(ROOT / "data/processed/orders.csv")
items = pd.read_csv(ROOT / "data/processed/order_items.csv")

print("\n--- ERP VALIDATION ---")

# 1. Row counts
print("Raw rows:", len(raw))
print("Processed orders:", len(orders))
print("Processed items:", len(items))

# 2. Duplicate checks
print("\nDuplicate order IDs:", orders["order_id"].duplicated().sum())
print("Duplicate item IDs:", items["order_item_id"].duplicated().sum())

# 3. Check every item refers to an existing order
missing_orders = ~items["order_id"].isin(orders["order_id"])
print("Items with missing parent order:", missing_orders.sum())

# 4. Reconcile financial totals against original data
raw_totals = raw.groupby("Order Id").agg(
    expected_sales=("Sales", "sum"),
    expected_item_amount=("Order Item Total", "sum")
).reset_index()

comparison = orders.merge(
    raw_totals,
    left_on="order_id",
    right_on="Order Id",
    how="outer",
    indicator=True
)

print("\nOrders missing from reconciliation:", 
      (comparison["_merge"] != "both").sum())

sales_ok = np.isclose(
    comparison["total_sales"],
    comparison["expected_sales"],
    atol=0.02
)

amount_ok = np.isclose(
    comparison["total_item_amount"],
    comparison["expected_item_amount"],
    atol=0.02
)

print("Sales totals mismatched:", (~sales_ok).sum())
print("Item amounts mismatched:", (~amount_ok).sum())

print("\n--- RESULT ---")

if (
    len(raw) == len(items)
    and orders["order_id"].is_unique
    and items["order_item_id"].is_unique
    and missing_orders.sum() == 0
    and (comparison["_merge"] != "both").sum() == 0
    and sales_ok.all()
    and amount_ok.all()
):
    print("PASS: ERP transformation validated.")
else:
    print("FAIL: Investigate the mismatches before proceeding.")
