import pandas as pd
import numpy as np

def normalize_minmax(s: pd.Series, higher_is_better: bool = True) -> pd.Series:
    s2 = pd.to_numeric(s, errors="coerce")
    if s2.nunique(dropna=True) <= 1:
        return pd.Series([0.5] * len(s2), index=s2.index)
    mn, mx = s2.min(), s2.max()
    norm = (s2 - mn) / (mx - mn)
    return norm if higher_is_better else (1 - norm)

def score_bids(bids: pd.DataFrame, carrier_service: pd.DataFrame, w_cost: float, w_service: float, w_capacity: float) -> pd.DataFrame:
    df = bids.copy()

    # All-in cost per load
    df["all_in_cost"] = df["linehaul_rate"] + df["fuel_surcharge_rate"] + df["accessorial_flat"]

    # Merge service KPIs if available (carrier scorecard output)
    if carrier_service is not None and not carrier_service.empty and "carrier" in carrier_service.columns:
        svc = carrier_service[["carrier", "service_score", "otp", "otd", "tender_accept", "claims_rate"]].copy()
        df = df.merge(svc, on="carrier", how="left")
    else:
        df["service_score"] = np.nan
        df["otp"] = np.nan
        df["otd"] = np.nan
        df["tender_accept"] = np.nan
        df["claims_rate"] = np.nan

    # Fill missing service with neutral midpoint
    df["service_score"] = df["service_score"].fillna(df["service_score"].median() if df["service_score"].notna().any() else 85)

    # Normalized components
    df["cost_component"] = normalize_minmax(df["all_in_cost"], higher_is_better=False)
    df["service_component"] = normalize_minmax(df["service_score"], higher_is_better=True)
    df["capacity_component"] = normalize_minmax(df["capacity_per_week"], higher_is_better=True)

    # Weighted composite
    total = w_cost + w_service + w_capacity
    w_cost, w_service, w_capacity = w_cost / total, w_service / total, w_capacity / total

    df["composite_score"] = (
        w_cost * df["cost_component"] +
        w_service * df["service_component"] +
        w_capacity * df["capacity_component"]
    ).round(4)

    return df.sort_values(["lane", "composite_score"], ascending=[True, False])

def recommended_award_split(scored: pd.DataFrame) -> pd.DataFrame:
    """
    For each lane:
    - Pick top 2 carriers
    - If score gap is large, award 80/20 else 70/30
    """
    rows = []
    for lane, g in scored.groupby("lane"):
        g2 = g.head(2).copy()
        if len(g2) == 0:
            continue
        if len(g2) == 1:
            rows.append({"lane": lane, "primary_carrier": g2.iloc[0]["carrier"], "backup_carrier": None, "primary_share": 1.0, "backup_share": 0.0})
            continue

        gap = float(g2.iloc[0]["composite_score"] - g2.iloc[1]["composite_score"])
        primary_share = 0.80 if gap >= 0.12 else 0.70
        rows.append(
            {
                "lane": lane,
                "primary_carrier": g2.iloc[0]["carrier"],
                "backup_carrier": g2.iloc[1]["carrier"],
                "primary_share": primary_share,
                "backup_share": 1 - primary_share,
            }
        )
    return pd.DataFrame(rows)
