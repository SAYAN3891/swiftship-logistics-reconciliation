# SwiftShip Logistics - Order Reconciliation System

An end-to-end logistics reconciliation system that identifies shipment exceptions, billing discrepancies, ERP shipping-duration overruns and stalled shipments across ERP, carrier tracking and invoice data.

## Project Overview

This project demonstrates how fragmented logistics data can be cleaned, validated, reconciled and converted into actionable operational insights.

### Key Results

| Metric | Result |
|---|---:|
| ERP orders | 65,752 |
| ERP order items | 180,519 |
| Tracked orders | 60 |
| Raw tracking events | 233 |
| Clean tracking events | 216 |
| Quarantined tracking records | 17 |
| Raw invoices | 65 |
| Clean invoices | 60 |
| Quarantined billing records | 5 |
| Total exception records | 68 |
| Quantified financial exposure | $93.65 |
| Total quarantined records | 22 |

## Exception Categories

| Category | Cases | Financial exposure |
|---|---:|---:|
| ERP shipping-duration overruns (SLA proxy) | 33 | Not quantified |
| Billing exceptions | 17 | $93.65 |
| Stalled shipments | 10 | Not quantified |
| Orphan / conflict | 8 | Not quantified |
| **Total** | **68** | **$93.65** |

Billing exceptions comprise:
- 11 rate-based overcharges: $28.77.
- 6 cancelled-shipment charges: $64.88.

### Financial Exposure by Carrier

| Carrier | Exposure |
|---|---:|
| FastTrack | $35.76 |
| BlueDart | $32.25 |
| SwiftEx | $25.64 |
| **Total** | **$93.65** |

All financial calculations are performed in Python using illustrative contract rates and synthetic FX conversion rates.

## Architecture

1. **ERP transformation:** Extracts and transforms order and order-item information.
2. **Tracking ingestion:** Generates and cleans carrier webhook records, handling duplicates, out-of-order events and orphan references.
3. **Billing ingestion:** Processes invoice records, normalises currencies and identifies duplicate and orphan invoices.
4. **Reconciliation:** Detects ERP shipping-duration overruns, billing discrepancies, cancelled-shipment charges, stalled shipments and orphan/conflicting records.
5. **Evidence generation:** Combines ERP, tracking and invoice information for exception investigation.
6. **Dashboard:** Provides operational KPIs, filters, carrier summaries and order-level investigation.

## Technology Stack

- Python
- Pandas
- Streamlit
- CSV-based data processing
- Git and GitHub

## Repository Structure

```text
swiftship-logistics-reconciliation/
|
|-- dashboard/
|   |-- app.py
|
|-- data/
|   |-- processed/
|   |-- raw/
|   |-- synthetic/
|
|-- src/
|   |-- transform_erp.py
|   |-- validate_erp.py
|   |-- generate_tracking.py
|   |-- clean_tracking.py
|   |-- generate_billing.py
|   |-- clean_billing.py
|   |-- reconcile.py
|   |-- build_case_evidence.py
|
|-- CUSTOMER_HANDOVER.md
|-- requirements.txt
|-- README.md
```

## Run Locally

Clone the repository:

```bash
git clone https://github.com/SAYAN3891/swiftship-logistics-reconciliation.git
cd swiftship-logistics-reconciliation
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Launch the dashboard:

```bash
streamlit run dashboard/app.py
```

## Data Quality and Validation

- Duplicate webhook IDs are detected and quarantined.
- Orphan tracking and billing records are quarantined with rejection reasons.
- Out-of-order tracking events are retained.
- Latest tracking status is determined using event timestamps.
- Duplicate invoices are identified during billing cleaning.
- Reconciliation and financial calculations are performed programmatically.
- Re-running the pipeline regenerates outputs rather than appending duplicate exception records.

## Limitations and Assumptions

- Carrier identities and invoice feeds are synthetic.
- Only 60 orders have matching carrier tracking and invoice records.
- Enterprise and Standard customer tiers are simulated.
- Contract rates and currency conversion rates are illustrative.
- The $93.65 exposure is a sample-level finding, not confirmed recovery or a monthly savings estimate.
- The 33 ERP shipping-duration overruns compare ERP-reported actual shipping days against configured SLA targets. This is an SLA proxy, not independent confirmation of carrier-tracking delivery delays.
- The 55.93% overrun rate uses 33 cases out of 59 eligible tracked ERP orders, excluding one cancelled order.

See `CUSTOMER_HANDOVER.md` for the operational diagnosis, priority actions, root-cause evidence, customer communication drafts, runbook and 30-day KPI plan.

## Disclaimer

This is a demonstration reconciliation system, not a production financial ledger. Production deployment requires validated ERP, carrier and billing integrations, actual contractual rates and approved currency conversion sources.