import streamlit as st
import pandas as pd
import numpy as np
from src.kpi import add_derived_fields, at_risk_loads
from src.exports import to_excel_bytes, to_csv_bytes

st.title("4) Freight Planning Support Dashboard")
st.caption("Regional planning, coverage monitoring, uncovered queue, exception tracker, and planner worklist.")

if "shipments" not in st.session_state:
    st.warning("No shipments loaded. Go to Page 1.")
    st.stop()

ship = add_derived_fields(st.session_state["shipments"])

with st.expander("KPI definitions & assumptions", expanded=False):
    st.markdown(
        """
<div class="kpi-def">
<b>Planned vs Covered</b>: assumes shipments with carrier assigned are “covered”. Missing/blank carrier indicates uncovered.<br/>
<b>Exceptions</b>: missed appointment (late), late tender (accept > 120 min), no carrier assigned.<br/>
<b>Priority score</b>: weighted blend of service risk, volume context, and delivery window urgency.
</div>
""",
        unsafe_allow_html=True,
    )

# Filters
with st.sidebar:
    st.markdown("### Filters")
    region = st.multiselect("Region", sorted(ship["region"].dropna().unique()), default=sorted(ship["region"].dropna().unique()))
    plant = st.multiselect("Origin Plant", sorted(ship["origin_plant"].dropna().unique()), default=sorted(ship["origin_plant"].dropna().unique()))
    dc = st.multiselect("Destination DC", sorted(ship["destination_dc"].dropna().unique()), default=sorted(ship["destination_dc"].dropna().unique()))
    mode = st.multiselect("Mode", sorted(ship["mode"].dropna().unique()), default=sorted(ship["mode"].dropna().unique()))

df = ship[
    ship["region"].isin(region) &
    ship["origin_plant"].isin(plant) &
    ship["destination_dc"].isin(dc) &
    ship["mode"].isin(mode)
].copy()

risk = at_risk_loads(df)

# Coverage
st.subheader("Planned vs Covered Loads")
df["date"] = df["scheduled_pickup"].dt.date
covered = df["carrier"].notna() & (df["carrier"].astype(str).str.len() > 0)
cov = df.groupby("date", as_index=False).agg(planned=("shipment_id","count"), covered=("shipment_id", lambda s: int(covered.loc[s.index].sum())))
cov["uncovered"] = cov["planned"] - cov["covered"]

c1, c2, c3 = st.columns(3)
c1.metric("Planned (filtered)", int(cov["planned"].sum()))
c2.metric("Covered", int(cov["covered"].sum()))
c3.metric("Uncovered", int(cov["uncovered"].sum()))

st.dataframe(cov.sort_values("date", ascending=False).head(14), use_container_width=True, height=240)

st.markdown("---")
st.subheader("Uncovered Load Queue")
uncovered_df = df[~covered].copy()
if uncovered_df.empty:
    st.success("No uncovered loads under current filters.")
else:
    st.warning(f"Uncovered loads: {len(uncovered_df)}")
    st.dataframe(uncovered_df[["shipment_id","region","mode","origin_plant","destination_dc","scheduled_pickup","scheduled_delivery","miles","total_cost"]].head(800),
                 use_container_width=True, height=360)

st.markdown("---")
st.subheader("Exception Tracker + Planner Worklist")

ex = risk.copy()
ex["exception_no_carrier"] = (~covered.loc[ex.index]).astype(int) if len(ex.index) == len(covered.loc[ex.index]) else 0
ex["exception_missed_appt"] = (ex["delivery_on_time"] == False).astype(int)
ex["exception_late_tender"] = (ex["tender_accept_min"] > 120).astype(int)

# Priority score
# Delivery window urgency: nearer scheduled delivery gets higher urgency
hours_to_delivery = (ex["scheduled_delivery"] - pd.Timestamp.now()).dt.total_seconds() / 3600.0
urg = (1 - (hours_to_delivery / 120.0)).clip(0, 1)  # within 5 days becomes urgent

service_risk = (ex["delivery_risk_score"] / 100.0).clip(0, 1)
exceptions = (ex["exception_no_carrier"] + ex["exception_missed_appt"] + ex["exception_late_tender"]).clip(0, 3) / 3.0

ex["priority_score"] = (0.55 * service_risk + 0.30 * urg + 0.15 * exceptions).round(3)

worklist = ex.sort_values("priority_score", ascending=False)
show_cols = [
    "shipment_id","carrier","region","mode","origin_plant","destination_dc",
    "scheduled_pickup","scheduled_delivery",
    "risk_flag","delivery_risk_score","pickup_risk_score",
    "exception_no_carrier","exception_missed_appt","exception_late_tender",
    "priority_score","late_reason"
]
st.dataframe(worklist[show_cols].head(600), use_container_width=True, height=420)

st.markdown("---")
st.subheader("Exports")
xls = to_excel_bytes({"coverage": cov, "worklist": worklist[show_cols]})
st.download_button("Download Planning Pack (Excel)", data=xls, file_name="freight_planning_pack.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
st.download_button("Download Worklist CSV", data=to_csv_bytes(worklist[show_cols]), file_name="planner_worklist.csv", mime="text/csv")
