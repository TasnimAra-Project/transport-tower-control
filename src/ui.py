import streamlit as st
import pandas as pd

def apply_enterprise_theme():
    st.markdown(
        """
<style>
/* Neutral enterprise UI */
:root {
  --bg: #0b0f14;
  --panel: #111827;
  --panel2: #0f172a;
  --text: #e5e7eb;
  --muted: #9ca3af;
  --accent: #2563eb;
  --danger: #dc2626;
  --warn: #f59e0b;
  --good: #16a34a;
  --border: rgba(255,255,255,0.08);
}
.block-container { padding-top: 1.2rem; }
div[data-testid="stMetric"]{
  background: linear-gradient(180deg, rgba(255,255,255,0.04), rgba(255,255,255,0.02));
  border: 1px solid var(--border);
  border-radius: 14px;
  padding: 12px 14px;
}
div[data-testid="stDataFrame"], .stTable {
  border: 1px solid var(--border) !important;
  border-radius: 14px !important;
}
div[data-testid="stAlert"]{
  border-radius: 14px;
}
hr { border: 0; border-top: 1px solid var(--border); margin: 1rem 0; }
.small-muted { color: var(--muted); font-size: 0.92rem; }
.kpi-def { color: var(--muted); font-size: 0.9rem; line-height: 1.25rem; }
.badge {
  display:inline-block; padding: 2px 10px; border-radius: 999px;
  border: 1px solid var(--border); font-size: 0.82rem; color: var(--text);
}
</style>
        """,
        unsafe_allow_html=True,
    )

def sidebar_data_status():
    st.sidebar.markdown("### Data Status")
    has_ship = "shipments" in st.session_state and isinstance(st.session_state["shipments"], pd.DataFrame)
    has_bids = "bids" in st.session_state and isinstance(st.session_state["bids"], pd.DataFrame)
    has_sops = "sops" in st.session_state and isinstance(st.session_state["sops"], pd.DataFrame)

    st.sidebar.write(f"• Shipments: {'✅' if has_ship else '—'}")
    st.sidebar.write(f"• Bids: {'✅' if has_bids else '—'}")
    st.sidebar.write(f"• SOPs: {'✅' if has_sops else '—'}")

    st.sidebar.markdown("---")
    st.sidebar.markdown("### Exports")
    st.sidebar.caption("Exports appear as download buttons on each page when data is available.")
