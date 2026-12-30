
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

RAW_FILE = ROOT / "data/synthetic/invoices_raw.csv"
ORDERS_FILE = ROOT / "data/processed/orders.csv"
OUTPUT_DIR = ROOT / "data/processed"

raw = pd.read_csv(RAW_FILE)
orders = pd.read_csv(ORDERS_FILE)

raw.insert(0, "source_row_number", range(1, len(raw) + 1))

valid_order_ids = set(orders["order_id"].astype(int))
valid_currencies = {"USD", "EUR", "INR"}

accepted = []
quarantined = []
seen_invoice_numbers = set()

required = [
    "invoice_id",
    "invoice_number",
    "order_id",
    "carrier",
    "currency",
    "invoiced_amount",
    "contracted_amount",
    "fx_to_usd"
]

for _, row in raw.iterrows():
    reason = None

    # Required fields
    for field in required:
        if pd.isna(row[field]) or str(row[field]).strip() == "":
            reason = f"MISSING_REQUIRED_FIELD:{field}"
            break

    # Numeric validation
    if reason is None:
        for field in [
            "invoiced_amount",
            "contracted_amount",
            "fx_to_usd"
        ]:
            try:
                value = float(row[field])
                if value < 0:
                    reason = f"NEGATIVE_AMOUNT:{field}"
                    break
            except (ValueError, TypeError):
                reason = f"INVALID_AMOUNT:{field}"
                break

    # Currency validation
    if reason is None and row["currency"] not in valid_currencies:
        reason = "UNSUPPORTED_CURRENCY"

    # Order existence validation
    if reason is None:
        try:
            order_id = int(row["order_id"])
        except (ValueError, TypeError):
            reason = "INVALID_ORDER_ID"
        else:
            if order_id not in valid_order_ids:
                reason = "ORPHAN_ORDER_ID"

    # Invoice number idempotency / duplicate check
    invoice_number = str(row["invoice_number"]).strip()

    if reason is None and invoice_number in seen_invoice_numbers:
        reason = "DUPLICATE_INVOICE_NUMBER"

    if reason is None:
        seen_invoice_numbers.add(invoice_number)
        accepted.append(row)
    else:
        rejected = row.copy()
        rejected["quarantine_reason"] = reason
        quarantined.append(rejected)

clean = pd.DataFrame(accepted)
quarantine = pd.DataFrame(quarantined)

if not clean.empty:
    clean["order_id"] = clean["order_id"].astype(int)

clean.to_csv(
    OUTPUT_DIR / "invoices_clean.csv",
    index=False
)

quarantine.to_csv(
    OUTPUT_DIR / "billing_quarantine.csv",
    index=False
)

print("\nBILLING CLEANING COMPLETE")
print("-------------------------")
print("Raw invoices:", len(raw))
print("Accepted invoices:", len(clean))
print("Quarantined invoices:", len(quarantine))

print("\nQuarantine reasons:")
if not quarantine.empty:
    print(quarantine["quarantine_reason"].value_counts())

print("\nDuplicate invoice numbers remaining:",
      clean["invoice_number"].duplicated().sum())

print("\nAccepted invoice business exceptions:")
if not clean.empty:
    print(
        "Overcharged invoices:",
        (clean["invoiced_amount"] > clean["contracted_amount"]).sum()
    )

    cancelled_ids = set(
        orders.loc[
            orders["order_status"].astype(str).str.upper() == "CANCELED",
            "order_id"
        ].astype(int)
    )

    print(
        "Invoices against cancelled orders:",
        clean["order_id"].isin(cancelled_ids).sum()
    )

print("\nOutput files:")
print(OUTPUT_DIR / "invoices_clean.csv")
print(OUTPUT_DIR / "billing_quarantine.csv")
