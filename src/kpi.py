import pandas as pd
import numpy as np

def add_derived_fields(ship: pd.DataFrame) -> pd.DataFrame:
    df = ship.copy()

    # Ensure datetime
    dt_cols = ["scheduled_pickup", "actual_pickup", "scheduled_delivery", "actual_delivery", "tender_datetime", "accepted_datetime"]
    for c in dt_cols:
        df[c] = pd.to_datetime(df[c], errors="coerce")

    df["pickup_delay_min"] = (df["actual_pickup"] - df["scheduled_pickup"]).dt.total_seconds() / 60.0
    df["delivery_delay_min"] = (df["actual_delivery"] - df["scheduled_delivery"]).dt.total_seconds() / 60.0

    # Definitions (business-friendly thresholds)
    df["pickup_on_time"] = df["pickup_delay_min"] <= 15
    df["delivery_on_time"] = df["delivery_delay_min"] <= 30

    # Tender acceptance: accepted within 2 hours of tender
    df["tender_accept_min"] = (df["accepted_datetime"] - df["tender_datetime"]).dt.total_seconds() / 60.0
    df["tender_accepted"] = df["tender_accept_min"].between(0, 120, inclusive="both")

    # Claims rate: expects claims_flag exists; if not, create 0
    if "claims_flag" not in df.columns:
        df["claims_flag"] = 0

    # Week bucket for trending
    df["week_start"] = df["scheduled_pickup"].dt.to_period("W").apply(lambda r: r.start_time)

    return df

def kpi_summary(df: pd.DataFrame) -> dict:
    if df.empty:
        return {}

    on_time_pickup = float(df["pickup_on_time"].mean() * 100)
    on_time_delivery = float(df["delivery_on_time"].mean() * 100)
    avg_delay = float(np.nanmean(np.maximum(df["pickup_delay_min"], 0)))
    tender_accept = float(df["tender_accepted"].mean() * 100)
    claims_rate = float(df["claims_flag"].mean() * 100)

    return {
        "On-Time Pickup %": round(on_time_pickup, 2),
        "On-Time Delivery %": round(on_time_delivery, 2),
        "Avg Pickup Delay (min)": round(avg_delay, 1),
        "Tender Acceptance %": round(tender_accept, 2),
        "Claims Rate %": round(claims_rate, 2),
    }

def carrier_scorecard(df: pd.DataFrame) -> pd.DataFrame:
    g = df.groupby("carrier", dropna=False)
    out = g.agg(
        loads=("shipment_id", "count"),
        otp=("pickup_on_time", "mean"),
        otd=("delivery_on_time", "mean"),
        avg_pickup_delay=("pickup_delay_min", "mean"),
        tender_accept=("tender_accepted", "mean"),
        claims_rate=("claims_flag", "mean"),
        avg_cpm=("total_cost", lambda x: float(x.sum()) / max(1.0, df.loc[x.index, "miles"].sum())),
    ).reset_index()

    # Format
    out["otp"] = (out["otp"] * 100).round(2)
    out["otd"] = (out["otd"] * 100).round(2)
    out["tender_accept"] = (out["tender_accept"] * 100).round(2)
    out["claims_rate"] = (out["claims_rate"] * 100).round(2)
    out["avg_pickup_delay"] = out["avg_pickup_delay"].round(1)
    out["avg_cpm"] = out["avg_cpm"].round(2)

    # Composite service score (simple, explainable)
    out["service_score"] = (
        0.45 * out["otp"]
        + 0.45 * out["otd"]
        + 0.10 * out["tender_accept"]
        - 2.0 * out["claims_rate"]
    ).round(2)

    return out.sort_values(["service_score", "loads"], ascending=[False, False])

def at_risk_loads(df: pd.DataFrame) -> pd.DataFrame:
    """
    At-risk logic (rules-based):
    - Pickup at risk if dwell_hours is high OR carrier OTP historically low OR tender acceptance slow
    - Delivery at risk if transit is long + carrier OTD low + already late at pickup
    """
    carrier_hist = df.groupby("carrier").agg(
        hist_otp=("pickup_on_time", "mean"),
        hist_otd=("delivery_on_time", "mean"),
    )
    carrier_hist["hist_otp"] = carrier_hist["hist_otp"].fillna(0.95)
    carrier_hist["hist_otd"] = carrier_hist["hist_otd"].fillna(0.95)

    tmp = df.join(carrier_hist, on="carrier")

    # Normalize drivers into 0..1
    dwell = tmp["dwell_hours"].astype(float).clip(lower=0) if "dwell_hours" in tmp.columns else 0.0

    dwell_n = (dwell / 10.0).clip(0, 1)

    otp_risk = (1 - tmp["hist_otp"]).clip(0, 1)
    accept = tmp["tender_accept_min"].astype(float).fillna(1200)
    accept_n = (accept / 240.0).clip(0, 1)

    pickup_risk = (0.45 * dwell_n + 0.45 * otp_risk + 0.10 * accept_n).clip(0, 1)

    transit = tmp["transit_days"].astype(float).fillna(2)
    transit_n = (transit / 6.0).clip(0, 1)
    otd_risk = (1 - tmp["hist_otd"]).clip(0, 1)
    already_late_pickup = (tmp["pickup_delay_min"] > 15).astype(int)

    delivery_risk = (0.35 * transit_n + 0.45 * otd_risk + 0.20 * already_late_pickup).clip(0, 1)

    tmp["pickup_risk_score"] = (pickup_risk * 100).round(1)
    tmp["delivery_risk_score"] = (delivery_risk * 100).round(1)

    tmp["risk_flag"] = "OK"
    tmp.loc[tmp["pickup_risk_score"] >= 70, "risk_flag"] = "Pickup At Risk"
    tmp.loc[tmp["delivery_risk_score"] >= 70, "risk_flag"] = "Delivery At Risk"
    tmp.loc[(tmp["pickup_risk_score"] >= 70) & (tmp["delivery_risk_score"] >= 70), "risk_flag"] = "Pickup + Delivery At Risk"

    return tmp.sort_values(["delivery_risk_score", "pickup_risk_score"], ascending=False)
