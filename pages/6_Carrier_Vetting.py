import streamlit as st
from datetime import datetime
from src.db import insert_record, read_records
from src.exports import to_csv_bytes
from src.pdf_snapshots import carrier_one_pager

st.title("6) Prospective Carrier Vetting Tool")
st.caption("Intake prospective carriers, run compliance checks, store decisions, and generate a one-page PDF summary.")

with st.expander("Decision policy (example)", expanded=False):
    st.markdown(
        """
<div class="kpi-def">
<b>Approved</b>: Insurance valid + capacity fit + no major risk flags.<br/>
<b>Conditional</b>: Minor gaps (e.g., limited regions or pending certificate).<br/>
<b>Rejected</b>: Insurance insufficient/expired, repeated safety issues, or severe compliance gaps.
</div>
""",
        unsafe_allow_html=True,
    )

st.subheader("Carrier Intake Form")
c1, c2 = st.columns(2)

carrier_name = c1.text_input("Carrier name", placeholder="e.g., SummitFreight")
operating_regions = c2.multiselect("Operating regions", ["West","Southwest","Midwest","South","Northeast"], default=["Midwest","South"])

equipment_types = st.multiselect("Equipment types", ["Dry Van", "Reefer", "Flatbed", "Intermodal", "Team Drivers"], default=["Reefer"])
insurance_limits = st.selectbox("Insurance limits", ["Meets requirements", "Below requirements", "Unknown"], index=0)
certifications = st.multiselect("Certifications", ["Hazmat", "Food-grade", "CTPAT", "ISO", "None"], default=["Food-grade"])

st.subheader("Compliance Checklist")
colA, colB, colC = st.columns(3)
ins_valid = colA.checkbox("Insurance certificate valid", value=True)
service_history = colB.selectbox("Service history", ["Strong", "Neutral/Unknown", "Poor"], index=1)
capacity_fit = colC.selectbox("Capacity fit", ["Good fit", "Partial fit", "Not a fit"], index=0)

risk_flags = st.multiselect("Risk flags", ["High claims history", "Frequent service failures", "Limited coverage", "Equipment mismatch", "Compliance gap"], default=[])

decision = st.radio("Decision", ["Approved", "Conditional", "Rejected"], horizontal=True)
notes = st.text_area("Notes", placeholder="Add context, mitigation plan, or follow-up requirements...")

save = st.button("Save vetting record", type="primary", disabled=(carrier_name.strip() == ""))

if save:
    record = {
        "carrier_name": carrier_name.strip(),
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "operating_regions": ",".join(operating_regions),
        "equipment_types": ",".join(equipment_types),
        "insurance_limits": insurance_limits + (" | valid" if ins_valid else " | NOT valid"),
        "certifications": ",".join(certifications),
        "risk_flags": ",".join(risk_flags),
        "decision": decision,
        "notes": notes,
    }
    insert_record(record)
    st.success("Record saved to local DB (data/carrier_vetting.db).")

st.markdown("---")
st.subheader("Vetting History")
hist = read_records()
st.dataframe(hist, use_container_width=True, height=320)

st.download_button("Download Vetting History CSV", data=to_csv_bytes(hist), file_name="carrier_vetting_history.csv", mime="text/csv")

st.markdown("---")
st.subheader("Generate Carrier One-Page PDF")
if carrier_name.strip():
    pdf = carrier_one_pager(
        carrier_name.strip(),
        {
            "Decision": decision,
            "Operating regions": ", ".join(operating_regions),
            "Equipment": ", ".join(equipment_types),
            "Insurance": insurance_limits + (" (valid)" if ins_valid else " (NOT valid)"),
            "Service history": service_history,
            "Capacity fit": capacity_fit,
            "Certifications": ", ".join(certifications),
            "Risk flags": ", ".join(risk_flags) if risk_flags else "None",
            "Notes": notes[:500] if notes else "",
        },
    )
    st.download_button("Download Carrier Summary PDF", data=pdf, file_name=f"carrier_summary_{carrier_name.strip()}.pdf", mime="application/pdf")
else:
    st.info("Enter a carrier name above to generate a one-page PDF.")
