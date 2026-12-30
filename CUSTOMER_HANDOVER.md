# SwiftShip Logistics — Reconciliation & Exception Handover

**Prepared for:** VP, Operations  
**Project:** Order, Carrier Tracking & Billing Reconciliation  
**Status:** Demonstration / Pilot Analysis

## 1. Executive Summary

The reconciliation pipeline analysed 65,752 ERP orders, 180,519 order-item records, 216 cleaned carrier tracking events and 60 cleaned invoices.

The synthetic carrier feed covers only 60 orders. Within this sample, the pipeline identified **62 exception records** across four categories.

Total quantified financial exposure is **$93.65**:

- Cancelled shipment charges: $64.88
- Billing overcharges: $28.77
- SLA breaches: 33 cases, financial impact not quantified.
- Stalled shipments: 12 cases, financial impact not quantified.

This is a sample-level finding, not a verified monthly loss estimate.

## 2. Key Findings

| Exception | Cases | Quantified exposure |
|---|---:|---:|
| Cancelled shipment charges | 6 | $64.88 |
| Billing overcharges | 11 | $28.77 |
| SLA breaches | 33 | Not quantified |
| Stalled shipments | 12 | Not quantified |
| **Total** | **62** | **$93.65** |

### Financial exposure by carrier

| Carrier | Exposure |
|---|---:|
| FastTrack | $35.76 |
| BlueDart | $32.25 |
| SwiftEx | $25.64 |

Carrier names and contracted rates are synthetic demonstration data.

## 3. Three Priority Actions

**Priority 1 — Investigate cancelled shipment charges**

Six invoices were associated with cancelled ERP orders, representing $64.88 in exposure.

Request carrier pickup and delivery evidence before approving these charges. Five of the six orders have no matching tracking event in the supplied feed.

**Priority 2 — Dispute billing overcharges**

Eleven invoices exceeded the synthetic contracted rate, creating $28.77 in identified overcharges.

Validate invoice calculations against the applicable contract and request credit notes where discrepancies are confirmed.

**Priority 3 — Resolve SLA and stalled shipments**

Thirty-three SLA breaches and twelve shipments with no update for more than 48 hours were detected.

Escalate stalled shipments to the relevant carrier and introduce automated SLA alerts.

## 4. Priority Case Evidence

| Order | Exception | Carrier | Invoice | Exposure |
|---|---|---|---|---:|
| 13108 | Cancelled shipment | FastTrack | INV-00057 | $14.00 |
| 74613 | Cancelled shipment | BlueDart | INV-00056 | $14.00 |
| 28752 | Cancelled shipment | FastTrack | INV-00060 | $10.00 |

The above cancellation charges are based on full invoice values converted using synthetic FX rates. The evidence does not establish that the carriers failed to collect these shipments.

## 5. Monthly Savings Opportunity

A defensible monthly savings estimate cannot be calculated from the current sample because:

- Carrier invoices cover only 60 orders.
- The dataset is not demonstrated to be a representative monthly sample.
- Actual carrier contracts and production FX rates are unavailable.
- SLA and stalled-shipment financial impacts have not been quantified.

**Recommended calculation:**

Monthly recoverable billing value = Confirmed monthly invoice discrepancies + Confirmed invalid cancellation charges.

Collect at least one complete month of production ERP, carrier and invoice data before publishing a monthly savings target.

## 6. Operational Action Plan

### Day 1

1. Review the six cancelled-shipment invoices.
2. Request carrier evidence for the five cases without matching tracking events.
3. Validate the eleven overcharge invoices against signed contracts.
4. Escalate twelve stalled shipments.
5. Review the quarantine queue and confirm duplicate/orphan reasons.

### Next 30 Days

- Integrate production carrier webhook feeds.
- Establish a central order-to-invoice reconciliation process.
- Automate SLA and stalled-shipment alerts.
- Introduce carrier billing exception reports.
- Track confirmed credits and recoveries.
- Review exception trends weekly with Operations and Finance.

## 7. Operational Runbook

### Scenario A — Carrier feed unavailable

1. Confirm carrier API or webhook connectivity.
2. Check authentication, endpoint availability and recent ingestion timestamps.
3. Preserve incoming payloads for replay.
4. Notify the integration owner and Operations.
5. Replay events using webhook event IDs to prevent duplicates.
6. Validate event counts and order coverage after recovery.

### Scenario B — Quarantine backlog increasing

1. Review quarantine records by rejection reason.
2. Separate duplicate webhook IDs from orphan order IDs.
3. Check whether orphan orders exist in ERP.
4. Correct mapping or source data where appropriate.
5. Replay corrected records through the idempotent cleaning pipeline.
6. Maintain an audit trail of rejected and replayed records.

Never silently discard invalid records or overwrite original source data.

## 8. 30-Day KPIs

| KPI | Measurement |
|---|---|
| Tracking coverage | Orders with valid tracking / eligible ERP orders |
| Duplicate webhook rate | Duplicate events / received events |
| Quarantine rate | Quarantined records / received records |
| SLA breach rate | Breached eligible shipments / eligible shipments |
| Billing discrepancy rate | Discrepant invoices / invoices processed |
| Recovery rate | Confirmed recovered amount / confirmed disputed amount |
| Stalled shipment resolution | Time from detection to resolution |

Set numerical targets after collecting a reliable production baseline.

## 9. Data and Methodology Limitations

- The ERP source is historical DataCo supply-chain data.
- Carrier identities and invoice records are synthetic.
- Enterprise/Standard tiers are simulated using a deterministic customer-ID rule.
- FX conversion rates and contract prices are illustrative, not live market or contractual values.
- Out-of-order tracking events are retained and latest status is selected using event timestamps.
- Duplicate webhook IDs and orphan records are quarantined with rejection reasons.
- The current pilot has 60 tracked orders out of 65,752 ERP orders.

The dashboard is an analytical demonstration, not a production financial ledger.

**Recommendation:** Proceed with a controlled production-data pilot integrating ERP, carrier tracking and billing feeds before committing to a monthly savings target.