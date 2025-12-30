import streamlit as st
import pandas as pd
from src.data_generator import generate_shipments, generate_bids, generate_sops
from src.validators import validate_shipments, validate_bids, validate_sops
from src.exports import to_csv_bytes, to_excel_bytes

st.title("1) Data Upload & Validation")
st.caption("Upload CSVs or generate synthetic datasets. Runs validation checks and provides a data quality summary.")

with st.expander("KPI definitions & assumptions", expanded=False):
    st.markdown(
        """
<div class="kpi-def">
<b>Shipment dataset expectations</b><br/>
• Datetimes are parseable (scheduled/actual pickup & delivery, tender, accept)<br/>
• Costs and miles are non-negative<br/>
• shipment_id is unique<br/><br/>
<b>Validation checks</b><br/>
• Missing required columns<br/>
• Duplicate shipment IDs<br/>
• Invalid dates (unparseable)<br/>
• Negative costs / miles<br/>
</div>
""",
        unsafe_allow_html=True,
    )

st.markdown("---")

colA, colB = st.columns([1.2, 1.0], gap="large")

with colA:
    st.subheader("Upload CSVs")
    ship_file = st.file_uploader("Shipments CSV", type=["csv"], key="ship_up")
    bids_file = st.file_uploader("Carrier Bids CSV", type=["csv"], key="bids_up")
    sops_file = st.file_uploader("SOP Library CSV", type=["csv"], key="sops_up")

    if ship_file is not None:
        df = pd.read_csv(ship_file)
        st.session_state["shipments_raw"] = df
        st.success("Shipments file loaded.")
    if bids_file is not None:
        df = pd.read_csv(bids_file)
        st.session_state["bids_raw"] = df
        st.success("Bids file loaded.")
    if sops_file is not None:
        df = pd.read_csv(sops_file)
        st.session_state["sops_raw"] = df
        st.success("SOPs file loaded.")

with colB:
    st.subheader("Generate Synthetic Data")
    n = st.slider("Shipments rows", 1000, 20000, 6000, step=500)
    weeks = st.slider("History window (weeks)", 8, 26, 16, step=1)
    seed = st.number_input("Random seed", min_value=1, max_value=9999, value=7)

    if st.button("Generate datasets", type="primary"):
        ship = generate_shipments(n=n, weeks=weeks, seed=seed)
        bids = generate_bids(ship, seed=seed)
        sops = generate_sops(seed=seed)

        st.session_state["shipments_raw"] = ship
        st.session_state["bids_raw"] = bids
        st.session_state["sops_raw"] = sops

        st.success("Synthetic datasets generated and loaded into session.")

st.markdown("---")

def _coerce_shipments(df: pd.DataFrame) -> pd.DataFrame:
    d = df.copy()
    # Parse datetimes
    for c in ["scheduled_pickup","actual_pickup","scheduled_delivery","actual_delivery","tender_datetime","accepted_datetime"]:
        if c in d.columns:
            d[c] = pd.to_datetime(d[c], errors="coerce")
    # Numerics
    for c in ["miles","linehaul_cost","fuel_cost","accessorial_cost","total_cost","transit_days"]:
        if c in d.columns:
            d[c] = pd.to_numeric(d[c], errors="coerce")
    return d

if "shipments_raw" in st.session_state:
    st.subheader("Data Quality Summary")

    ship_raw = st.session_state["shipments_raw"]
    bids_raw = st.session_state.get("bids_raw", pd.DataFrame())
    sops_raw = st.session_state.get("sops_raw", pd.DataFrame())

    # Coerce shipments to correct types for downstream pages
    ship = _coerce_shipments(ship_raw)
    st.session_state["shipments"] = ship
    st.session_state["bids"] = bids_raw
    st.session_state["sops"] = sops_raw

    v_ship = validate_shipments(ship_raw)
    v_bids = validate_bids(bids_raw) if not bids_raw.empty else {"ok": True, "issues": [], "summary": {"rows": 0, "columns": 0, "missing_values": 0}}
    v_sops = validate_sops(sops_raw) if not sops_raw.empty else {"ok": True, "issues": [], "summary": {"rows": 0, "columns": 0, "missing_values": 0}}

    c1, c2, c3 = st.columns(3)
    c1.metric("Shipments rows", v_ship["summary"]["rows"])
    c2.metric("Shipments missing values", v_ship["summary"]["missing_values"])
    c3.metric("Shipments columns", v_ship["summary"]["columns"])

    if v_ship["issues"]:
        st.error("Shipments validation issues found:")
        for i in v_ship["issues"]:
            st.write(f"• {i}")
    else:
        st.success("Shipments validation passed.")

    if not bids_raw.empty:
        if v_bids["issues"]:
            st.warning("Bids validation issues found:")
            for i in v_bids["issues"]:
                st.write(f"• {i}")
        else:
            st.success("Bids validation passed.")

    if not sops_raw.empty:
        if v_sops["issues"]:
            st.warning("SOP validation issues found:")
            for i in v_sops["issues"]:
                st.write(f"• {i}")
        else:
            st.success("SOP validation passed.")

    st.markdown("#### Preview (first 200 rows)")
    st.dataframe(ship.head(200), use_container_width=True, height=360)

    st.markdown("---")
    st.subheader("Download sample datasets")
    if st.button("Prepare demo download bundle"):
        xls = to_excel_bytes(
            {
                "shipments": ship,
                "bids": bids_raw if not bids_raw.empty else pd.DataFrame(),
                "sops": sops_raw if not sops_raw.empty else pd.DataFrame(),
            }
        )
        st.download_button("Download Excel bundle", data=xls, file_name="transport_control_tower_demo_data.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

        st.download_button("Download Shipments CSV", data=to_csv_bytes(ship), file_name="shipments.csv", mime="text/csv")
        if not bids_raw.empty:
            st.download_button("Download Bids CSV", data=to_csv_bytes(bids_raw), file_name="bids.csv", mime="text/csv")
        if not sops_raw.empty:
            st.download_button("Download SOPs CSV", data=to_csv_bytes(sops_raw), file_name="sops.csv", mime="text/csv")

else:
    st.info("Load Shipments data (upload or generate) to enable validation and downstream pages.")
