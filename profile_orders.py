
import pandas as pd

FILE = "data/raw/DataCoSupplyChainDataset.csv"

df = pd.read_csv(FILE, encoding="latin1", low_memory=False)

print("\n--- ORDER PROFILE ---")

print("Total rows:", len(df))
print("Unique Order IDs:", df["Order Id"].nunique())
print("Duplicate order-item rows:", df.duplicated(
    subset=["Order Id", "Order Item Id"]
).sum())

print("\n--- ORDER ITEM DISTRIBUTION ---")
print(df.groupby("Order Id").size().describe())

print("\n--- SHIPPING MODES ---")
print(df["Shipping Mode"].value_counts())

print("\n--- CUSTOMER SEGMENTS ---")
print(df["Customer Segment"].value_counts())

print("\n--- DELIVERY STATUS ---")
print(df["Delivery Status"].value_counts())

print("\n--- ORDER STATUS ---")
print(df["Order Status"].value_counts())

print("\n--- DATE RANGE ---")
for col in ["order date (DateOrders)", "shipping date (DateOrders)"]:
    dates = pd.to_datetime(df[col], errors="coerce")
    print(col, dates.min(), "to", dates.max())

print("\n--- SAMPLE ORDER ---")
sample_id = df["Order Id"].iloc[0]
print(df[df["Order Id"] == sample_id][[
    "Order Id",
    "Order Item Id",
    "Sales",
    "Order Item Total",
    "Shipping Mode",
    "Delivery Status",
]].to_string(index=False))
