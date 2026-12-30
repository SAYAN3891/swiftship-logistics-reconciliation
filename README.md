# SwiftShip Logistics — Order Reconciliation System

An end-to-end reconciliation pipeline that identifies shipment exceptions, billing discrepancies, SLA breaches and stalled shipments across ERP, carrier tracking and invoice data.

## Project Overview

This project demonstrates how fragmented logistics data can be cleaned, reconciled and converted into actionable operational insights.

### Key Results

| Metric | Result |
|---|---:|
| ERP orders | 65,752 |
| ERP order items | 180,519 |
| Tracked orders | 60 |
| Clean tracking events | 216 |
| Clean invoices | 60 |
| Exception records | 62 |
| Quantified financial exposure | $93.65 |
| Quarantined records | 22 |

## Exception Categories

- 33 SLA breaches
- 12 stalled shipments
- 11 billing overcharges
- 6 cancelled shipment charges

Financial exposure is calculated using synthetic contract rates and illustrative FX conversions.

## Architecture

1. ERP transformation: extracts order and order-item information.
2. Tracking ingestion: generates and cleans carrier webhook records.
3. Billing ingestion: generates and cleans invoice records.
4. Reconciliation: detects SLA, billing, cancellation and stalled-shipment exceptions.
5. Evidence generation: joins ERP, tracking and invoice records.
6. Dashboard: provides exception filters, financial KPIs and order-level investigation.

## Technology Stack

- Python
- Pandas
- Streamlit
- CSV-based data processing
- Git and GitHub

## Run Locally

Clone the repository:

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
cd swiftship_project
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Launch the dashboard:

```bash
streamlit run dashboard/app.py
```

## Data Quality

The pipeline quarantines duplicate webhook IDs and orphan order references rather than silently discarding them.

Out-of-order tracking events are retained and the latest event is determined using event timestamps.

## Limitations

- The carrier and invoice feeds are synthetic.
- Only 60 orders have matching carrier tracking and invoice records.
- Customer tiers are simulated.
- Contract rates and currency conversion rates are illustrative.
- The $93.65 exposure is a sample-level finding, not a monthly savings estimate.

See `CUSTOMER_HANDOVER.md` for the operational diagnosis, recommendations, runbook and KPI plan.

## Disclaimer

This is a demonstration reconciliation system and is not a production financial ledger.