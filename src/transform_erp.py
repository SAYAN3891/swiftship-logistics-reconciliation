from pathlib import Path
import pandas as pd

# --------------------------------------------------
# PATHS
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent
INPUT_FILE = PROJECT_ROOT / "data" / "raw" / "DataCoSupplyChainDataset.csv"
OUTPUT_DIR = PROJECT_ROOT / "data" / "processed"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# --------------------------------------------------
# LOAD DATA
# --------------------------------------------------

print("Loading DataCo dataset...")

df = pd.read_csv(
    INPUT_FILE,
    encoding="latin1",
    low_memory=False
)

print(f"Source rows: {len(df):,}")

# --------------------------------------------------
# PARSE DATES
# --------------------------------------------------

date_columns = [
    "order date (DateOrders)",
    "shipping date (DateOrders)"
]

for column in date_columns:
    df[column] = pd.to_datetime(
        df[column],
        errors="coerce"
    )

# --------------------------------------------------
# CLEAN IDENTIFIERS
# --------------------------------------------------

df["Order Id"] = pd.to_numeric(
    df["Order Id"],
    errors="coerce"
)

df["Order Item Id"] = pd.to_numeric(
    df["Order Item Id"],
    errors="coerce"
)

df = df.dropna(
    subset=["Order Id", "Order Item Id"]
).copy()

df["Order Id"] = df["Order Id"].astype("int64")
df["Order Item Id"] = df["Order Item Id"].astype("int64")

# --------------------------------------------------
# CREATE ORDER ITEMS TABLE
# Keep individual product-level financial records.
# --------------------------------------------------

item_columns = {
    "Order Item Id": "order_item_id",
    "Order Id": "order_id",
    "Product Card Id": "product_id",
    "Product Name": "product_name",
    "Order Item Quantity": "quantity",
    "Order Item Product Price": "unit_price",
    "Sales": "sales",
    "Order Item Total": "item_total",
    "Order Item Discount": "discount",
    "Order Profit Per Order": "order_profit"
}

items = df[list(item_columns.keys())].rename(
    columns=item_columns
).copy()

# --------------------------------------------------
# CREATE ORDERS TABLE
# One record per unique Order Id.
# --------------------------------------------------

orders = (
    df.sort_values("order date (DateOrders)")
    .groupby("Order Id", as_index=False)
    .agg(
        customer_id=("Order Customer Id", "first"),
        order_date=("order date (DateOrders)", "first"),
        shipping_date=("shipping date (DateOrders)", "first"),
        shipping_mode=("Shipping Mode", "first"),
        customer_segment=("Customer Segment", "first"),
        delivery_status=("Delivery Status", "first"),
        order_status=("Order Status", "first"),
        scheduled_shipping_days=("Days for shipment (scheduled)", "first"),
        actual_shipping_days=("Days for shipping (real)", "first"),
        item_count=("Order Item Id", "count"),
        total_sales=("Sales", "sum"),
        total_item_amount=("Order Item Total", "sum"),
        profit_per_order=("Order Profit Per Order", "first")
        
    )
    .rename(columns={"Order Id": "order_id"})
)

# --------------------------------------------------
# BASIC DATA VALIDATION
# --------------------------------------------------

assert orders["order_id"].is_unique, "Duplicate order IDs found"
assert items["order_item_id"].is_unique, "Duplicate order item IDs found"

assert set(items["order_id"]).issubset(
    set(orders["order_id"])
), "Some order items have no matching order"

# --------------------------------------------------
# SAVE PROCESSED DATA
# --------------------------------------------------

orders_file = OUTPUT_DIR / "orders.csv"
items_file = OUTPUT_DIR / "order_items.csv"

orders.to_csv(orders_file, index=False)
items.to_csv(items_file, index=False)

# --------------------------------------------------
# SUMMARY
# --------------------------------------------------

print("\nTRANSFORMATION COMPLETE")
print("-----------------------")
print(f"Orders created:      {len(orders):,}")
print(f"Order items created: {len(items):,}")
print(f"Unique order IDs:    {orders['order_id'].nunique():,}")
print(f"Unique item IDs:     {items['order_item_id'].nunique():,}")

print("\nOutput files:")
print(orders_file)
print(items_file)

print("\nOrder table preview:")
print(orders.head())

print("\nOrder item table preview:")
print(items.head())