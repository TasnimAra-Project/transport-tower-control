import streamlit as st
import pandas as pd
from src.exports import to_csv_bytes, to_excel_bytes
from src.scoring import score_bids, recommended_award_split

st.title("3) Carrier Rate Evaluation Sandbox")
st.caption("Evaluate carrier bids with normalized cost, service, and capacity scoring. Run what-if analysis and generate award splits.")

if "bids" not in st.session_state or st.session_state["bids"].empty:
    st.warning("No bids loaded. Go to Page 1 and upload or generate bid data.")
    st.stop()

bids = st.session_state["bids"].copy()
svc = st.session_state.get("carrier_scorecard", pd.DataFrame())

with st.expander("KPI definitions & assumptions", expanded=False):
    st.markdown(
        """
<div class="kpi-def">
<b>All-in cost</b> = linehaul_rate + fuel_surcharge_rate + accessorial_flat (per load)<br/>
<b>Service score</b>: pulled from Carrier Performance scorecard if available; otherwise uses neutral baseline.<br/>
<b>Capacity</b>: capacity_per_week (higher = better)<br/><br/>
<b>Composite scoring</b>: min-max normalization by lane, then weighted average across Cost (lower better), Service (higher better), Capacity (higher better).
</div>
""",
        unsafe_allow_html=True,
    )

# Filters
with st.sidebar:
    st.markdown("### Filters")
    mode = st.multiselect("Mode", sorted(bids["mode"].dropna().unique()), default=sorted(bids["mode"].dropna().unique()))
    lane = st.selectbox("Lane", sorted(bids["lane"].dropna().unique()))

df = bids[(bids["mode"].isin(mode)) & (bids["lane"] == lane)].copy()
if df.empty:
    st.info("No bids match the current filters.")
    st.stop()

st.subheader("Weighted Scoring Engine")
c1, c2, c3 = st.columns(3)
w_cost = c1.slider("Weight: Cost", 0.0, 1.0, 0.45, 0.05)
w_service = c2.slider("Weight: Service", 0.0, 1.0, 0.40, 0.05)
w_capacity = c3.slider("Weight: Capacity", 0.0, 1.0, 0.15, 0.05)

st.markdown("---")
st.subheader("What-If Analysis")
cA, cB = st.columns(2)
fuel_adj = cA.slider("Fuel surcharge adjustment (%)", -30, 30, 0, 5)
service_target_tighten = cB.slider("Service target tighten (penalize low service) (%)", 0, 30, 0, 5)

tmp = df.copy()
tmp["fuel_surcharge_rate"] = tmp["fuel_surcharge_rate"] * (1 + fuel_adj / 100.0)

# Optional service tightening: reduce service_score if below lane median
if "service_score" in svc.columns and not svc.empty:
    pass

scored = score_bids(tmp, svc, w_cost=w_cost, w_service=w_service, w_capacity=w_capacity)

# Apply service tightening as a transparent post-step
if service_target_tighten > 0:
    med = scored["service_score"].median()
    penalty = (service_target_tighten / 100.0)
    scored.loc[scored["service_score"] < med, "composite_score"] = (scored["composite_score"] * (1 - penalty)).round(4)

st.subheader("Ranked Bids (Lane)")
show_cols = [
    "carrier","lane","mode","all_in_cost","capacity_per_week","transit_days_bid",
    "service_score","otp","otd","tender_accept","claims_rate",
    "cost_component","service_component","capacity_component","composite_score"
]
st.dataframe(scored[show_cols].sort_values("composite_score", ascending=False), use_container_width=True, height=360)

award = recommended_award_split(scored)
st.subheader("Recommended Award Split")
st.dataframe(award, use_container_width=True, height=200)

st.markdown("---")
st.subheader("Exports")
cX, cY = st.columns(2)
with cX:
    st.download_button("Download Scored Bids CSV", data=to_csv_bytes(scored), file_name=f"scored_bids_{lane.replace('>','')}.csv", mime="text/csv")
with cY:
    xls = to_excel_bytes({"scored_bids": scored, "award_split": award})
    st.download_button("Download Excel Pack", data=xls, file_name=f"rate_eval_pack_{lane.replace('>','')}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
