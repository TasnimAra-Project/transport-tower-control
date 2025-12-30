import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
from src.kpi import add_derived_fields
from src.exports import to_excel_bytes
from src.pdf_snapshots import pdf_summary

st.title("5) Transportation Financial Reporting Pack")
st.caption("Weekly/monthly spend reporting, cost per mile trends, baseline variance, and anomaly detection.")

if "shipments" not in st.session_state:
    st.warning("No shipments loaded. Go to Page 1.")
    st.stop()

df = add_derived_fields(st.session_state["shipments"]).copy()
df["lane"] = df["origin_plant"] + "→" + df["destination_dc"]
df["month"] = df["scheduled_pickup"].dt.to_period("M").astype(str)

with st.expander("KPI definitions & assumptions", expanded=False):
    st.markdown(
        """
<div class="kpi-def">
<b>Spend</b>: sum(total_cost)<br/>
<b>Cost per mile (CPM)</b>: sum(total_cost) / sum(miles)<br/>
<b>Baseline variance</b>: baseline = previous month average CPM (overall or by grouping)<br/>
<b>Anomalies</b>: duplicate invoices, unusually high CPM, accessorial spikes
</div>
""",
        unsafe_allow_html=True,
    )

# Filters
with st.sidebar:
    st.markdown("### Filters")
    month = st.selectbox("Month", sorted(df["month"].unique()), index=len(sorted(df["month"].unique()))-1)
    region = st.multiselect("Region", sorted(df["region"].unique()), default=sorted(df["region"].unique()))
    mode = st.multiselect("Mode", sorted(df["mode"].unique()), default=sorted(df["mode"].unique()))

f = df[(df["month"] == month) & (df["region"].isin(region)) & (df["mode"].isin(mode))].copy()

# Spend by dimensions
st.subheader("Spend Breakdown")
c1, c2, c3 = st.columns(3)
c1.metric("Loads", int(f["shipment_id"].nunique()))
c2.metric("Spend ($)", f"{f['total_cost'].sum():,.0f}")
c3.metric("CPM ($/mile)", f"{(f['total_cost'].sum()/max(1,f['miles'].sum())):,.2f}")

grp_choice = st.selectbox("Group spend by", ["region", "carrier", "mode", "lane"], index=1)
spend = f.groupby(grp_choice, as_index=False).agg(spend=("total_cost","sum"), miles=("miles","sum"), loads=("shipment_id","count"))
spend["cpm"] = (spend["spend"] / spend["miles"].replace(0, np.nan)).round(2)
spend = spend.sort_values("spend", ascending=False)

fig = px.bar(spend.head(20), x=grp_choice, y="spend", title=f"Spend by {grp_choice} (Top 20)")
st.plotly_chart(fig, use_container_width=True)
st.dataframe(spend, use_container_width=True, height=320)

st.markdown("---")
st.subheader("Cost per Mile Trends (Last 6 Months)")
trend = df[df["region"].isin(region) & df["mode"].isin(mode)].copy()
trend = trend.groupby("month", as_index=False).agg(spend=("total_cost","sum"), miles=("miles","sum"))
trend["cpm"] = (trend["spend"] / trend["miles"].replace(0, np.nan)).round(2)
trend = trend.sort_values("month").tail(6)

fig2 = px.line(trend, x="month", y="cpm", markers=True, title="CPM trend")
st.plotly_chart(fig2, use_container_width=True)

st.markdown("---")
st.subheader("Actual vs Baseline Variance (Baseline = Previous Month Avg CPM)")
months_sorted = sorted(df["month"].unique())
idx = months_sorted.index(month) if month in months_sorted else len(months_sorted)-1
prev_month = months_sorted[idx-1] if idx > 0 else None

baseline_cpm = None
if prev_month:
    prev = df[(df["month"] == prev_month) & (df["region"].isin(region)) & (df["mode"].isin(mode))]
    baseline_cpm = prev["total_cost"].sum() / max(1, prev["miles"].sum())
else:
    baseline_cpm = df["total_cost"].sum() / max(1, df["miles"].sum())

actual_cpm = f["total_cost"].sum() / max(1, f["miles"].sum())
variance_pct = (actual_cpm / baseline_cpm - 1) * 100

cA, cB, cC = st.columns(3)
cA.metric("Baseline CPM", f"{baseline_cpm:,.2f}")
cB.metric("Actual CPM", f"{actual_cpm:,.2f}")
cC.metric("Variance %", f"{variance_pct:,.2f}%")

st.markdown("---")
st.subheader("Anomaly Detection")

# Duplicate invoices
dup_inv = f[f["invoice_id"].duplicated(keep=False)].sort_values("invoice_id")
# Unusually high CPM (row-level)
row_cpm = (f["total_cost"] / f["miles"].replace(0, np.nan))
high_cpm = f[row_cpm > row_cpm.quantile(0.99)].copy()
high_cpm["row_cpm"] = (high_cpm["total_cost"] / high_cpm["miles"].replace(0, np.nan)).round(2)

# Accessorial spikes
acc = f[f["accessorial_cost"] > f["accessorial_cost"].quantile(0.99)].copy()

tab1, tab2, tab3 = st.tabs(["Duplicate invoices", "High CPM", "Accessorial spikes"])

with tab1:
    if dup_inv.empty:
        st.success("No duplicate invoices detected.")
    else:
        st.error(f"Duplicate invoice records: {len(dup_inv)}")
        st.dataframe(dup_inv[["invoice_id","shipment_id","carrier","lane","total_cost","miles"]].head(800), use_container_width=True, height=360)

with tab2:
    if high_cpm.empty:
        st.success("No high CPM outliers detected at the 99th percentile threshold.")
    else:
        st.warning(f"High CPM outliers: {len(high_cpm)}")
        st.dataframe(high_cpm[["shipment_id","carrier","lane","row_cpm","total_cost","miles","late_reason"]].head(800), use_container_width=True, height=360)

with tab3:
    if acc.empty:
        st.success("No accessorial spikes detected at the 99th percentile threshold.")
    else:
        st.warning(f"Accessorial spikes: {len(acc)}")
        st.dataframe(acc[["shipment_id","carrier","lane","accessorial_cost","total_cost","late_reason"]].head(800), use_container_width=True, height=360)

st.markdown("---")
st.subheader("Exports")
pack = {
    "spend_summary": spend,
    "cpm_trend": trend,
    "duplicate_invoices": dup_inv if not dup_inv.empty else pd.DataFrame(),
    "high_cpm_outliers": high_cpm if not high_cpm.empty else pd.DataFrame(),
    "accessorial_spikes": acc if not acc.empty else pd.DataFrame(),
}
xls = to_excel_bytes(pack)
st.download_button("Download Finance Pack (Excel)", data=xls, file_name=f"finance_pack_{month}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

pdf = pdf_summary("Transportation Finance Snapshot", [
    f"Month: {month}",
    f"Loads: {int(f['shipment_id'].nunique())}",
    f"Spend: ${f['total_cost'].sum():,.0f}",
    f"Actual CPM: {actual_cpm:,.2f}",
    f"Baseline CPM: {baseline_cpm:,.2f}",
    f"Variance: {variance_pct:,.2f}%",
    f"Duplicate invoices: {len(dup_inv)}",
    f"High CPM outliers: {len(high_cpm)}",
    f"Accessorial spikes: {len(acc)}",
])
st.download_button("Download PDF Summary Snapshot", data=pdf, file_name=f"finance_snapshot_{month}.pdf", mime="application/pdf")
