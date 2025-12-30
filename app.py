import streamlit as st
from src.ui import apply_enterprise_theme, sidebar_data_status
from src.config import APP_TITLE

st.set_page_config(
    page_title=APP_TITLE,
    page_icon="🚚",
    layout="wide",
    initial_sidebar_state="expanded",
)

apply_enterprise_theme()

st.title("🚚 Transportation Control Tower")
st.caption(
    "Internal Operations Tool • Carrier Performance • Planning • Rate Evaluation • Financial Controls • Carrier Vetting • SOP Governance"
)

sidebar_data_status()

st.markdown(
    """
### What this app does
- Upload real CSVs **or** generate realistic synthetic transportation data for demos
- Monitor **service risk** (late pickups/deliveries), **carrier scorecards**, and **at-risk loads**
- Evaluate **carrier bids** with a transparent scoring engine + what-if analysis
- Run **freight planning** workflows (coverage gaps, exceptions, planner worklist)
- Produce **weekly/monthly finance packs** with anomaly checks
- Vet prospective carriers + store decisions + generate 1-page PDF summaries
- Govern SOPs with metadata, versioning, review cadence, and status workflow

➡️ Use the left sidebar to navigate pages.
"""
)
