import streamlit as st
import pandas as pd
from datetime import datetime
from src.exports import to_csv_bytes, to_excel_bytes

st.title("7) Transportation Ops Process Center")
st.caption("SOP Library with metadata, versioning, review cadence, and status workflow (Draft / Approved / Archived).")

if "sops" not in st.session_state or st.session_state["sops"].empty:
    st.warning("No SOPs loaded. Go to Page 1 and upload or generate SOP data.")
    st.stop()

sops = st.session_state["sops"].copy()

with st.expander("Governance rules (example)", expanded=False):
    st.markdown(
        """
<div class="kpi-def">
<b>Owner</b> is accountable for SOP accuracy and review cadence.<br/>
<b>Last reviewed</b> and <b>Next review</b> enforce freshness.<br/>
<b>Version + change log</b> create auditability.<br/>
<b>Status</b> controls usage: Draft (in progress), Approved (official), Archived (do not use).
</div>
""",
        unsafe_allow_html=True,
    )

# Filters
with st.sidebar:
    st.markdown("### Filters")
    status = st.multiselect("Status", sorted(sops["status"].unique()), default=sorted(sops["status"].unique()))
    function = st.multiselect("Function", sorted(sops["function"].unique()), default=sorted(sops["function"].unique()))

f = sops[sops["status"].isin(status) & sops["function"].isin(function)].copy()

st.subheader("SOP Library")
st.dataframe(
    f[["sop_id","title","owner","function","tags","version","status","last_reviewed_date","next_review_date"]],
    use_container_width=True,
    height=320
)

st.markdown("---")
st.subheader("SOP Detail View")
pick = st.selectbox("Select SOP", f["sop_id"].tolist(), index=0)
row = f[f["sop_id"] == pick].iloc[0]

c1, c2, c3, c4 = st.columns(4)
c1.metric("Status", row["status"])
c2.metric("Owner", row["owner"])
c3.metric("Version", str(row["version"]))
c4.metric("Next Review", pd.to_datetime(row["next_review_date"]).strftime("%Y-%m-%d"))


st.markdown("**Change log**")
st.write(row["change_log"])
st.markdown("**Content**")
st.code(str(row["content"]), language="markdown")

st.markdown("---")
st.subheader("Create / Update SOP (writes to session only)")
with st.form("sop_form"):
    new_id = st.text_input("SOP ID", value=str(row["sop_id"]))
    new_title = st.text_input("Title", value=str(row["title"]))
    new_owner = st.text_input("Owner", value=str(row["owner"]))
    new_function = st.text_input("Function", value=str(row["function"]))
    new_tags = st.text_input("Tags (comma-separated)", value=str(row["tags"]))
    new_version = st.text_input("Version", value=str(row["version"]))
    new_status = st.selectbox("Status", ["Draft","Approved","Archived"], index=["Draft","Approved","Archived"].index(row["status"]))
    last_rev = st.date_input("Last reviewed date", value=pd.to_datetime(row["last_reviewed_date"]).date())
    next_rev = st.date_input("Next review date", value=pd.to_datetime(row["next_review_date"]).date())
    new_changelog = st.text_area("Change log", value=str(row["change_log"]))
    new_content = st.text_area("Content", value=str(row["content"]), height=200)
    submitted = st.form_submit_button("Apply changes to session")

if submitted:
    sops.loc[sops["sop_id"] == pick, :] = [
        new_id, new_title, new_owner, row["region"], new_function,
        new_tags, new_version, new_status,
        pd.to_datetime(last_rev), pd.to_datetime(next_rev),
        new_changelog, new_content
    ]
    st.session_state["sops"] = sops
    st.success("Updated in session. Use exports below to download the updated library.")

st.markdown("---")
st.subheader("Exports")
st.download_button("Download SOP Library CSV", data=to_csv_bytes(st.session_state["sops"]), file_name="sop_library.csv", mime="text/csv")
xls = to_excel_bytes({"sop_library": st.session_state["sops"]})
st.download_button("Download SOP Library Excel", data=xls, file_name="sop_library.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
