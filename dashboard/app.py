
from pathlib import Path

import pandas as pd
import streamlit as st


# --------------------------------------------------
# 1. Configuration
# --------------------------------------------------

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "processed"

st.set_page_config(
    page_title="SwiftShip Reconciliation",
    page_icon="📦",
    layout="wide"
)


# --------------------------------------------------
# 2. Load data
# --------------------------------------------------

@st.cache_data
def load_data():
    evidence = pd.read_csv(DATA / "exception_evidence.csv")
    orders = pd.read_csv(DATA / "orders.csv")
    tracking = pd.read_csv(DATA / "tracking_events_clean.csv")
    invoices = pd.read_csv(DATA / "invoices_clean.csv")

    tracking_q = pd.read_csv(DATA / "tracking_quarantine.csv")
    billing_q = pd.read_csv(DATA / "billing_quarantine.csv")

    return evidence, orders, tracking, invoices, tracking_q, billing_q


evidence, orders, tracking, invoices, tracking_q, billing_q = load_data()


# --------------------------------------------------
# 3. Dashboard heading
# --------------------------------------------------

st.title("📦 SwiftShip Logistics")
st.subheader("Order, Carrier & Billing Reconciliation")

st.caption(
    "Demonstration dataset: 60 tracked orders from 65,752 ERP orders. "
    "Carrier identities, contracts, FX rates and SLA tiers are synthetic."
)


# --------------------------------------------------
# 4. Sidebar filters
# --------------------------------------------------

st.sidebar.header("Filters")

carriers = ["All"] + sorted(
    evidence["carrier"].dropna().unique().tolist()
)

tiers = ["All"] + sorted(
    evidence["customer_tier"].dropna().unique().tolist()
)

types = ["All"] + sorted(
    evidence["exception_type"].dropna().unique().tolist()
)

selected_carrier = st.sidebar.selectbox("Carrier", carriers)
selected_tier = st.sidebar.selectbox("Customer tier", tiers)
selected_type = st.sidebar.selectbox("Exception type", types)


# --------------------------------------------------
# 5. Filter exception records
# --------------------------------------------------

filtered = evidence.copy()

if selected_carrier != "All":
    filtered = filtered[
        filtered["carrier"] == selected_carrier
    ]

if selected_tier != "All":
    filtered = filtered[
        filtered["customer_tier"] == selected_tier
    ]

if selected_type != "All":
    filtered = filtered[
        filtered["exception_type"] == selected_type
    ]


# --------------------------------------------------
# 6. Calculate SLA population
# --------------------------------------------------

tracking_dates = tracking.copy()

tracking_dates["event_timestamp"] = pd.to_datetime(
    tracking_dates["event_timestamp"],
    errors="coerce"
)

latest_tracking = (
    tracking_dates
    .dropna(subset=["event_timestamp"])
    .sort_values("event_timestamp")
    .drop_duplicates("order_id", keep="last")
    [["order_id", "carrier"]]
)

sla_population = orders.merge(
    latest_tracking,
    on="order_id",
    how="inner"
)

# Same synthetic customer-tier rule as reconciliation.
sla_population["customer_tier"] = (
    sla_population["customer_id"]
    .apply(
        lambda x: "Enterprise" if x % 5 == 0 else "Standard"
    )
)

# Same SLA target rule as reconciliation.
sla_population["sla_target_days"] = (
    sla_population.apply(
        lambda row: 2
        if row["customer_tier"] == "Enterprise"
        else row["scheduled_shipping_days"],
        axis=1
    )
)

# Exclude cancelled orders from SLA eligibility.
sla_population = sla_population[
    sla_population["order_status"].str.upper() != "CANCELED"
]

# Apply carrier and tier filters.
if selected_carrier != "All":
    sla_population = sla_population[
        sla_population["carrier"] == selected_carrier
    ]

if selected_tier != "All":
    sla_population = sla_population[
        sla_population["customer_tier"] == selected_tier
    ]

sla_eligible_count = len(sla_population)

sla_breached = sla_population[
    sla_population["actual_shipping_days"]
    > sla_population["sla_target_days"]
]

sla_breach_count = len(sla_breached)

sla_rate = (
    sla_breach_count / sla_eligible_count * 100
    if sla_eligible_count > 0
    else 0
)


# --------------------------------------------------
# 7. KPI calculations
# --------------------------------------------------

total_exposure = (
    filtered["financial_exposure_usd"]
    .fillna(0)
    .sum()
)

billing_types = [
    "BILLING_OVERCHARGE",
    "CANCELLED_SHIPMENT_CHARGE"
]

billing_exceptions = filtered[
    filtered["exception_type"].isin(billing_types)
]

billing_count = len(billing_exceptions)

billing_total = (
    billing_exceptions["financial_exposure_usd"]
    .fillna(0)
    .sum()
)

quarantine_count = len(tracking_q) + len(billing_q)


# --------------------------------------------------
# 8. KPI display
# --------------------------------------------------

c1, c2, c3, c4 = st.columns(4)

c1.metric(
    "Financial exposure",
    f"${total_exposure:,.2f}"
)

c2.metric(
    "ERP Shipping-Duration Overrun Rate (SLA Proxy)",
    f"{sla_rate:.2f}%",
    delta=f"{sla_breach_count} / {sla_eligible_count} eligible"
)

c3.metric(
    "Billing exceptions",
    f"{billing_count} | ${billing_total:,.2f}"
)

c4.metric(
    "Quarantined records",
    quarantine_count
)

st.divider()


# --------------------------------------------------
# 9. Exception overview - Four main categories
# --------------------------------------------------

st.subheader("Exception overview")

if filtered.empty:
    st.info("No exceptions match the selected filters.")

else:
    overview_data = filtered.copy()

    overview_data["display_exception_type"] = (
        overview_data["exception_type"].replace({
            "BILLING_OVERCHARGE": "BILLING EXCEPTIONS",
            "CANCELLED_SHIPMENT_CHARGE": "BILLING EXCEPTIONS",
            "SLA_BREACH": "ERP DURATION OVERRUN (SLA PROXY)",
            "STALLED_SHIPMENT": "STALLED SHIPMENT",
            "ORPHAN_OR_CONFLICT": "ORPHAN / CONFLICT"
        })
    )

    summary = (
        overview_data
        .groupby("display_exception_type", as_index=False)
        .agg(
            exception_count=("exception_type", "size"),
            exposure_usd=("financial_exposure_usd", "sum")
        )
        .sort_values(
            by=["exposure_usd", "exception_count"],
            ascending=[False, False]
        )
    )

    st.dataframe(
        summary,
        use_container_width=True,
        hide_index=True
    )

    # Billing subtype breakdown
    billing_breakdown = (
        filtered[
            filtered["exception_type"].isin(billing_types)
        ]
        .groupby("exception_type", as_index=False)
        .agg(
            exception_count=("order_id", "count"),
            exposure_usd=("financial_exposure_usd", "sum")
        )
    )

    if not billing_breakdown.empty:
        st.caption(
            "Billing breakdown: "
            + " | ".join(
                f"{row['exception_type']}: "
                f"{int(row['exception_count'])} "
                f"(${row['exposure_usd']:,.2f})"
                for _, row in billing_breakdown.iterrows()
            )
        )


# --------------------------------------------------
# 10. Exceptions by carrier
# --------------------------------------------------

st.subheader("Exceptions by carrier")

if filtered.empty:
    st.info("No carrier exceptions available for these filters.")

else:
    carrier_summary = (
        filtered.groupby("carrier", dropna=False)
        .agg(
            exceptions=("order_id", "count"),
            exposure_usd=("financial_exposure_usd", "sum")
        )
        .reset_index()
        .sort_values(
            "exposure_usd",
            ascending=False
        )
    )

    st.dataframe(
        carrier_summary,
        use_container_width=True,
        hide_index=True
    )

st.divider()


# --------------------------------------------------
# 11. Exception investigation
# --------------------------------------------------

st.subheader("Exception investigation")

display_columns = [
    "order_id",
    "exception_type",
    "carrier",
    "customer_tier",
    "invoice_id",
    "financial_exposure_usd",
    "event_type",
    "details"
]

display_columns = [
    col for col in display_columns
    if col in filtered.columns
]

if filtered.empty:
    st.info("No exceptions available for investigation.")

else:
    st.dataframe(
        filtered[display_columns],
        use_container_width=True,
        hide_index=True,
        on_select="rerun",
        selection_mode="single-row",
        key="exception_table"
    )

    selection = st.session_state[
        "exception_table"
    ]["selection"]["rows"]

    if selection:
        selected = filtered.iloc[selection[0]]
        order_id = selected["order_id"]

        st.subheader(
            f"Order investigation: {int(order_id)}"
        )

        erp_record = orders[
            orders["order_id"] == order_id
        ]

        tracking_record = tracking[
            tracking["order_id"] == order_id
        ].sort_values("event_timestamp")

        invoice_record = invoices[
            invoices["order_id"] == order_id
        ]

        left, middle, right = st.columns(3)

        with left:
            st.markdown("**ERP order**")

            if erp_record.empty:
                st.info(
                    "No matching ERP order. Possible orphan record."
                )
            else:
                st.dataframe(
                    erp_record,
                    use_container_width=True,
                    hide_index=True
                )

        with middle:
            st.markdown("**Carrier tracking**")

            if tracking_record.empty:
                st.info(
                    "No accepted tracking event available."
                )
            else:
                st.dataframe(
                    tracking_record,
                    use_container_width=True,
                    hide_index=True
                )

        with right:
            st.markdown("**Invoice**")

            if invoice_record.empty:
                st.info(
                    "No accepted invoice available."
                )
            else:
                st.dataframe(
                    invoice_record,
                    use_container_width=True,
                    hide_index=True
                )

        st.markdown("**Exception details**")
        st.write(selected["details"])

        st.metric(
            "Financial exposure (USD)",
            f"${selected['financial_exposure_usd']:,.2f}"
        )

st.divider()


# --------------------------------------------------
# 12. Data quality
# --------------------------------------------------

st.subheader("Data quality")

q1, q2 = st.columns(2)

q1.metric(
    "Tracking records quarantined",
    len(tracking_q)
)

q2.metric(
    "Billing records quarantined",
    len(billing_q)
)

st.caption(
    "Financial figures use synthetic FX conversion and synthetic contract "
    "rates. Carrier identities and customer tiers are simulated. "
    "The ERP shipping-duration overrun rate is an SLA proxy. It compares "
    "ERP-reported actual shipping days against the configured SLA target "
    "for eligible tracked ERP orders and excludes cancelled orders. "
    "It does not independently confirm carrier-tracking delivery delays. "
    "This dashboard is an analytical demonstration, not a production "
    "financial ledger."
)
