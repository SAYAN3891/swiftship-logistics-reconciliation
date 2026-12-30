
from pathlib import Path
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "processed"

st.set_page_config(
    page_title="SwiftShip Reconciliation",
    page_icon="📦",
    layout="wide"
)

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

st.title("📦 SwiftShip Logistics")
st.subheader("Order, Carrier & Billing Reconciliation")
st.caption(
    "Demonstration dataset: 60 tracked orders from 65,752 ERP orders. "
    "Carrier identities, contracts and SLA tiers are synthetic."
)

# Sidebar filters
st.sidebar.header("Filters")

carriers = ["All"] + sorted(evidence["carrier"].dropna().unique().tolist())
selected_carrier = st.sidebar.selectbox("Carrier", carriers)

tiers = ["All"] + sorted(evidence["customer_tier"].dropna().unique().tolist())
selected_tier = st.sidebar.selectbox("Customer tier", tiers)

types = ["All"] + sorted(evidence["exception_type"].dropna().unique().tolist())
selected_type = st.sidebar.selectbox("Exception type", types)

filtered = evidence.copy()

if selected_carrier != "All":
    filtered = filtered[filtered["carrier"] == selected_carrier]

if selected_tier != "All":
    filtered = filtered[filtered["customer_tier"] == selected_tier]

if selected_type != "All":
    filtered = filtered[filtered["exception_type"] == selected_type]

# KPI calculations
total_exposure = filtered["financial_exposure_usd"].fillna(0).sum()

sla_count = len(
    filtered[filtered["exception_type"] == "SLA_BREACH"]
)

overcharge_total = filtered.loc[
    filtered["exception_type"] == "BILLING_OVERCHARGE",
    "financial_exposure_usd"
].sum()

quarantine_count = len(tracking_q) + len(billing_q)

c1, c2, c3, c4 = st.columns(4)

c1.metric("Financial exposure", f"${total_exposure:,.2f}")
c2.metric("SLA breaches", sla_count)
c3.metric("Billing overcharges", f"${overcharge_total:,.2f}")
c4.metric("Quarantined records", quarantine_count)

st.divider()

st.subheader("Exception overview")

if filtered.empty:
    st.info("No exceptions match the selected filters.")
else:
    summary = (
        filtered.groupby("exception_type")
        .agg(
            exception_count=("order_id", "count"),
            exposure_usd=("financial_exposure_usd", "sum")
        )
        .reset_index()
    )

    st.dataframe(summary, use_container_width=True, hide_index=True)

st.subheader("Exceptions by carrier")

carrier_summary = (
    filtered.groupby("carrier")
    .agg(
        exceptions=("order_id", "count"),
        exposure_usd=("financial_exposure_usd", "sum")
    )
    .reset_index()
)

st.dataframe(carrier_summary, use_container_width=True, hide_index=True)

st.divider()

st.subheader("Exception investigation")

display_columns = [
    "order_id",
    "exception_type",
    "carrier",
    "customer_tier",
    "invoice_id",
    "financial_exposure_usd",
    "event_type"
]

display_columns = [
    col for col in display_columns if col in filtered.columns
]

st.dataframe(
    filtered[display_columns],
    use_container_width=True,
    hide_index=True,
    on_select="rerun",
    selection_mode="single-row",
    key="exception_table"
)

selection = []

if "exception_table" in st.session_state:
    selection = st.session_state["exception_table"]["selection"]["rows"]

if selection:
    selected = filtered.iloc[selection[0]]

    order_id = selected["order_id"]

    st.subheader(f"Order investigation: {int(order_id)}")

    erp_record = orders[orders["order_id"] == order_id]
    tracking_record = tracking[tracking["order_id"] == order_id]
    invoice_record = invoices[invoices["order_id"] == order_id]

    left, middle, right = st.columns(3)

    with left:
        st.markdown("**ERP order**")
        st.dataframe(erp_record, use_container_width=True, hide_index=True)

    with middle:
        st.markdown("**Carrier tracking**")
        st.dataframe(tracking_record, use_container_width=True, hide_index=True)

    with right:
        st.markdown("**Invoice**")
        st.dataframe(invoice_record, use_container_width=True, hide_index=True)

    st.markdown("**Exception details**")
    st.write(selected["details"])

    st.metric(
        "Financial exposure (USD)",
        f"${selected['financial_exposure_usd']:,.2f}"
    )

st.divider()

st.subheader("Data quality")

q1, q2 = st.columns(2)

q1.metric("Tracking records quarantined", len(tracking_q))
q2.metric("Billing records quarantined", len(billing_q))

st.caption(
    "Financial figures use synthetic FX conversion and synthetic contract rates. "
    "This dashboard is an analytical demonstration, not a production financial ledger."
)
