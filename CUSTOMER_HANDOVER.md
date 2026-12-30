# SwiftShip Logistics - Reconciliation & Exception Handover

**Prepared for:** VP, Operations
**Project:** Order, Carrier Tracking & Billing Reconciliation
**Status:** Demonstration / Pilot Analysis

## 1. Executive Summary

The reconciliation pipeline analysed 65,752 ERP orders, 180,519 order-item records, 216 cleaned carrier tracking events and 60 cleaned invoices.

The 60-order synthetic carrier and billing sample produced **68 exception records across four required categories**. Quantified financial exposure is **$93.65**:

- Rate-based billing overcharges: $28.77 across 11 cases.
- Cancelled-shipment charges: $64.88 across 6 cases.
- ERP shipping-duration overruns (SLA proxy): 33 cases; financial impact not quantified.
- Stalled shipments: 10 cases; financial impact not quantified.
- Orphan/conflict records: 8 cases; financial impact not quantified.

The ERP shipping-duration overrun rate is **55.93% (33 of 59 eligible tracked ERP orders)**, excluding one cancelled order. This compares ERP-reported actual shipping days against configured SLA targets. It is an SLA proxy, not independent confirmation of carrier-tracking delivery delays.

The $93.65 is sample-level flagged exposure, not confirmed recovery or a monthly savings estimate.

## 2. Exception Findings

| Required category | Cases | Quantified exposure |
|---|---:|---:|
| ERP shipping-duration overruns (SLA proxy) | 33 | Not quantified |
| Billing exceptions | 17 | $93.65 |
| Stalled shipments | 10 | Not quantified |
| Orphan / conflict | 8 | Not quantified |
| **Total** | **68** | **$93.65** |

Billing exception breakdown:

- 11 rate-based overcharges: $28.77.
- 6 cancelled-shipment charges: $64.88.

The eight orphan/conflict records comprise five tracking records with orphan order IDs, two billing records with orphan order IDs and one ERP/carrier status conflict.

### Financial exposure by carrier

| Carrier | Exposure |
|---|---:|
| FastTrack | $35.76 |
| BlueDart | $32.25 |
| SwiftEx | $25.64 |
| **Total** | **$93.65** |

Carrier identities, invoice records, contract rates, FX rates and customer tiers are synthetic demonstration data.

## 3. Priority Actions and Root-Cause Evidence

**Priority 1 - Investigate cancelled-shipment charges ($64.88)**

Six invoices were associated with cancelled ERP orders. Confirm whether the carrier actually performed the service before accepting or disputing these charges.

**Priority 2 - Validate rate-based billing overcharges ($28.77)**

Eleven invoices exceeded the illustrative contracted rate. Check each discrepancy against the applicable signed contract and request credit notes where confirmed.

**Priority 3 - Resolve shipment and data-quality exceptions**

Review 33 ERP shipping-duration overruns and 10 stalled shipments. The stalled-shipment rule identifies shipments whose latest accepted tracking status is IN_TRANSIT and whose last update is more than 48 hours old. Review the eight orphan/conflict records separately to correct missing mappings and status inconsistencies.

### Three highest-exposure individual cases

| Order ID | Carrier | Invoice ID | Invoice timestamp | Invoiced | Contracted | USD exposure |
|---|---|---|---|---:|---:|---:|
| 13108 | FastTrack | INV-00057 | 2015-07-14 07:57:00 | INR 1,166.67 | INR 1,166.67 | $14.00 |
| 74613 | BlueDart | INV-00056 | 2017-12-28 03:54:00 | EUR 12.96 | EUR 12.96 | $14.00 |
| 28752 | FastTrack | INV-00060 | 2016-02-27 16:45:00 | INR 833.33 | INR 833.33 | $10.00 |

All three ERP orders have a `CANCELED` status. Their invoice amounts match their recorded contracted amounts, so these are cancellation-related charges, not rate-based overcharges. No accepted tracking events were found for these three orders in the supplied feed.

The invoice timestamps are financial-event timestamps, not carrier pickup or delivery timestamps. Carrier service evidence is required before determining whether the charges are recoverable.

## 4. Monthly Savings Opportunity

A reliable monthly savings estimate cannot be calculated from this pilot because the carrier and invoice sample covers only 60 orders, its representativeness as a monthly sample is unproven, and actual carrier contracts and production FX rates are unavailable. Financial impacts from ERP shipping-duration overruns and stalled shipments are also unquantified.

**Recommended calculation:** Confirmed monthly invoice discrepancies plus confirmed invalid cancellation charges.

Collect a complete month of production ERP, carrier and invoice data before setting a monthly savings target.

## 5. Operational Action Plan

### Day 1

1. Review all six cancelled-shipment invoices.
2. Request pickup, delivery or service-completion evidence from carriers.
3. Validate the 11 rate-based overcharges against contracts.
4. Escalate the 10 stalled shipments to the relevant carrier teams.
5. Review all 22 quarantined records and their rejection reasons.
6. Investigate the eight orphan/conflict records.
7. Assign owners and track each exception through resolution.

### Next 30 Days

- **Week 1:** Establish an exception review process with Operations and Finance. Prioritise disputed invoices and unresolved shipments.
- **Weeks 2-4:** Obtain IT/ERP access and production feed credentials. Integrate carrier tracking and billing feeds, validate order mappings, and establish automated SLA and stalled-shipment alerts.
- Review carrier discrepancies and confirmed credit notes weekly.
- Maintain an auditable record of exceptions, corrections and recoveries.

## 6. Operational Runbook

### Scenario A - Carrier feed unavailable

1. Check API/webhook connectivity, authentication and endpoint availability.
2. Check the last successful ingestion timestamp.
3. Preserve incoming payloads for replay.
4. Notify the integration owner and Operations.
5. Replay events using webhook IDs to prevent duplicate processing.
6. Verify event counts and order coverage after recovery.

### Scenario B - Quarantine backlog increasing

1. Group rejected records by rejection reason.
2. Separate duplicate webhook IDs from orphan order IDs.
3. Verify orphan orders against ERP.
4. Correct source data or mapping issues where appropriate.
5. Replay corrected records through the idempotent pipeline.
6. Retain an audit trail of rejected, corrected and replayed records.

Never silently discard invalid records or overwrite original source data.

## 7. 30-Day KPIs

| KPI | Measurement |
|---|---|
| Tracking coverage | Orders with valid tracking / eligible ERP orders |
| Duplicate webhook rate | Duplicate events / received events |
| Quarantine rate | Quarantined records / received records |
| ERP duration overrun rate (SLA proxy) | ERP-reported duration overruns / eligible tracked ERP orders |
| Billing discrepancy rate | Discrepant invoices / invoices processed |
| Recovery rate | Confirmed recovered amount / confirmed disputed amount |
| Stalled shipment resolution | Time from detection to resolution |

The pilot ERP duration overrun proxy is 55.93% (33/59). Establish a production baseline before setting numerical targets. Do not interpret this pilot proxy as a carrier-confirmed delivery SLA rate.

## 8. Communication Drafts

### A. Carrier dispute email

**Subject: Request for Service Evidence - Cancelled-Order Invoice Review**

Dear [Carrier Contact],

During our reconciliation review, we identified three priority invoices associated with ERP orders marked as cancelled:

| Order ID | Invoice ID | Invoice amount |
|---|---|---:|
| 13108 | INV-00057 | INR 1,166.67 |
| 74613 | INV-00056 | EUR 12.96 |
| 28752 | INV-00060 | INR 833.33 |

The recorded invoice amounts match the contracted amounts. However, the ERP records show cancelled orders, and no accepted tracking events were found for these three orders in the supplied feed.

Please provide the relevant pickup, delivery or service-completion evidence and confirm whether these charges are valid.

If the services were not performed, please advise on the applicable invoice cancellation or credit-note process.

Regards,
[Your Name]
Operations Reconciliation Team

### B. Customer update email

**Subject: Update on Your Shipment Reconciliation Review**

Dear [Customer Name],

We are reviewing shipment and billing records to ensure that order statuses and associated charges are correctly reconciled.

Our review identified discrepancies between certain order records and associated carrier billing information. We are checking the relevant records with the carrier before confirming the outcome.

We will share a further update once verification is complete.

Thank you for your patience.

Regards,
[Your Name]
Customer Operations Team

## 9. Data and Methodology Limitations

- The ERP source is historical DataCo supply-chain data.
- Carrier identities and invoice records are synthetic.
- Enterprise/Standard tiers are simulated using a deterministic customer-ID rule.
- FX conversion rates and contract prices are illustrative, not live market or contractual values.
- Out-of-order tracking events are retained; latest status is selected using event timestamps.
- Duplicate webhook IDs and orphan records are quarantined with rejection reasons.
- The pilot covers 60 tracked orders out of 65,752 ERP orders.
- Financial calculations are performed by the Python reconciliation pipeline.
- The dashboard is an analytical demonstration, not a production financial ledger.

## 10. Recommendation

Proceed with a controlled production-data pilot integrating ERP, carrier tracking and billing feeds. Validate carrier service evidence, confirm recoverable billing discrepancies, and establish a reliable production baseline before committing to a monthly savings target.
