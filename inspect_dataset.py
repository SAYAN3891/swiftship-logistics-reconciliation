
from pathlib import Path
import pandas as pd

# Locate CSV files
raw_folder = Path("data/raw")
csv_files = list(raw_folder.glob("*.csv"))

if not csv_files:
    raise FileNotFoundError("No CSV file found inside data/raw/")

print(f"\nFound {len(csv_files)} CSV file(s)")

for file in csv_files:
    print("\n" + "=" * 60)
    print("FILE:", file.name)

    df = pd.read_csv(
        file,
        encoding="latin1",
        low_memory=False
    )

    print("\nDATASET SIZE:")
    print(f"Rows: {df.shape[0]}")
    print(f"Columns: {df.shape[1]}")

    print("\nCOLUMN NAMES:")
    for column in df.columns:
        print("-", column)

    print("\nFIRST 5 RECORDS:")
    print(df.head().to_string())

    print("\nMISSING VALUES:")
    print(df.isnull().sum().to_string())

    print("\nDUPLICATE ROWS:")
    print(df.duplicated().sum())

    print("\nDATA TYPES:")
    print(df.dtypes.to_string())

print("\nInspection completed!")
