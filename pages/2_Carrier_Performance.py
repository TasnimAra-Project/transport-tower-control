import streamlit as st
import pandas as pd
import plotly.express as px
from src.kpi import add_derived_fields, kpi_summary, carrier_scorecard, at_risk_loads
from src.exports import to_csv_bytes, to_excel_bytes
from src.pdf_snapshots import pdf_summary

st.title("2) Carrier Performance Scorecard & At-Risk Loads Monitor")
st.caption("Pickup/delivery status reporting, service metric analysis, and rules-based risk alerts.")

if "shipments" not in st.session_state:
    st.warning("No shipments loaded. Go to Page 1 and upload or generate data.")
    st.stop()

ship = add_derived_fields(st.session_state["shipments"])

# Filters
with st.sidebar:
    st.markdown("### Filters")
    region = st.multiselect("Region", sorted(ship["region"].dropna().unique()), default=sorted(ship["region"].dropna().unique()))
    mode = st.multiselect("Mode", sorted(ship["mode"].dropna().unique()), default=sorted(ship["mode"].dropna().unique()))
    carrier = st.multiselect("Carrier", sorted(ship["carrier"].dropna().unique()), default=sorted(ship["carrier"].dropna().unique()))

df = ship[
    ship["region"].isin(region) &
    ship["mode"].isin(mode) &
    ship["carrier"].isin(carrier)
].copy()

with st.expander("KPI definitions & assumptions", expanded=False):
    st.markdown(
        """
<div class="kpi-def">
<b>On-Time Pickup % (OTP)</b>: actual_pickup ≤ scheduled_pickup + 15 minutes<br/>
<b>On-Time Delivery % (OTD)</b>: actual_delivery ≤ scheduled_delivery + 30 minutes<br/>
<b>Avg Pickup Delay</b>: average minutes late vs scheduled pickup (late only increases value)<br/>
<b>Tender Acceptance %</b>: accepted within 120 minutes of tender_datetime<br/>
<b>Claims Rate</b>: claims_flag / total loads (if claims_flag missing, assumes 0)<br/><br/>
<b>At-Risk logic</b> (rules-based): combines dwell_hours, historical carrier OTP/OTD, tender acceptance lag, transit_days, and late pickup signal into a 0–100 risk score.
</div>
""",
        unsafe_allow_html=True,
    )

kpis = kpi_summary(df)
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("On-Time Pickup %", kpis.get("On-Time Pickup %", 0))
c2.metric("On-Time Delivery %", kpis.get("On-Time Delivery %", 0))
c3.metric("Avg Pickup Delay (min)", kpis.get("Avg Pickup Delay (min)", 0))
c4.metric("Tender Acceptance %", kpis.get("Tender Acceptance %", 0))
c5.metric("Claims Rate %", kpis.get("Claims Rate %", 0))

st.markdown("---")

# Carrier scorecard table
score = carrier_scorecard(df)
st.subheader("Carrier Scorecards")
st.dataframe(score, use_container_width=True, height=320)

# Trend lines last 8 weeks
st.subheader("Service Trends (Last 8 Weeks)")
trend = (
    df.groupby(["week_start"], as_index=False)
    .agg(otp=("pickup_on_time","mean"), otd=("delivery_on_time","mean"), loads=("shipment_id","count"))
)
trend = trend.sort_values("week_start").tail(8)
trend["otp"] = (trend["otp"] * 100).round(2)
trend["otd"] = (trend["otd"] * 100).round(2)

fig1 = px.line(trend, x="week_start", y="otp", markers=True, title="On-Time Pickup % (weekly)")
st.plotly_chart(fig1, use_container_width=True)
fig2 = px.line(trend, x="week_start", y="otd", markers=True, title="On-Time Delivery % (weekly)")
st.plotly_chart(fig2, use_container_width=True)

st.markdown("---")

# At-risk loads
st.subheader("At-Risk Loads Monitor (Shipment-level)")
risk = at_risk_loads(df)

# Basic alert panel (rules-based examples)
st.subheader("Alert Panel (Rules-Based)")
alert_rules = []

# Example rule: carrier OTP < 95% AND weekly volume > 50
car_week = (
    df.groupby(["carrier","week_start"], as_index=False)
    .agg(otp=("pickup_on_time","mean"), vol=("shipment_id","count"))
)
car_week["otp_pct"] = (car_week["otp"] * 100)
bad = car_week[(car_week["otp_pct"] < 95) & (car_week["vol"] > 50)]
for _, r in bad.head(12).iterrows():
    alert_rules.append(f"Carrier {r['carrier']} OTP {r['otp_pct']:.1f}% with weekly volume {int(r['vol'])} (week of {pd.to_datetime(r['week_start']).date()})")

# Repeat delay lanes
lane_delay = df.assign(lane=df["origin_plant"] + "→" + df["destination_dc"]).groupby("lane").agg(
    avg_del=("delivery_delay_min","mean"),
    late_cnt=("delivery_on_time", lambda s: int((~s).sum())),
    loads=("shipment_id","count"),
)
lane_delay = lane_delay[(lane_delay["loads"] >= 40) & (lane_delay["late_cnt"] >= 12)].sort_values("avg_del", ascending=False)
for lane, r in lane_delay.head(10).iterrows():
    alert_rules.append(f"Lane {lane}: {r['late_cnt']} late deliveries out of {r['loads']} loads (avg delay {r['avg_del']:.0f} min)")

if alert_rules:
    st.error("Exceptions detected that may require escalation:")
    for a in alert_rules[:12]:
        st.write(f"• {a}")
else:
    st.success("No alert rules triggered under current filters.")

# Risk table view
show_only = st.selectbox("Show", ["All loads", "Only At-Risk (>=70)"], index=1)
view = risk.copy()
if show_only.startswith("Only"):
    view = view[(view["pickup_risk_score"] >= 70) | (view["delivery_risk_score"] >= 70)]

cols = [
    "shipment_id","carrier","region","mode","origin_plant","destination_dc",
    "scheduled_pickup","actual_pickup","scheduled_delivery","actual_delivery",
    "pickup_delay_min","delivery_delay_min","pickup_risk_score","delivery_risk_score","risk_flag","late_reason","total_cost"
]
st.dataframe(view[cols].head(800), use_container_width=True, height=420)

st.markdown("---")
st.subheader("Exports")
cA, cB, cC = st.columns([1,1,1])

with cA:
    st.download_button("Download Carrier Scorecards CSV", data=to_csv_bytes(score), file_name="carrier_scorecards.csv", mime="text/csv")
with cB:
    xls = to_excel_bytes({"carrier_scorecards": score, "at_risk_loads": view[cols]})
    st.download_button("Download Excel Pack", data=xls, file_name="carrier_performance_pack.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
with cC:
    pdf = pdf_summary("Carrier Performance Snapshot", [
        f"Filters: region={len(region)} mode={len(mode)} carrier={len(carrier)}",
        f"OTP: {kpis.get('On-Time Pickup %',0)}%",
        f"OTD: {kpis.get('On-Time Delivery %',0)}%",
        f"Tender Acceptance: {kpis.get('Tender Acceptance %',0)}%",
        f"Claims Rate: {kpis.get('Claims Rate %',0)}%",
        f"At-risk rows shown: {len(view)}",
    ])
    st.download_button("Download PDF Snapshot", data=pdf, file_name="carrier_performance_snapshot.pdf", mime="application/pdf")

# Store scorecard for Rate Evaluation page
st.session_state["carrier_scorecard"] = score
