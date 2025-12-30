import pandas as pd
from src.config import REQUIRED_SHIPMENT_COLS, REQUIRED_BID_COLS, REQUIRED_SOP_COLS

def validate_required_columns(df: pd.DataFrame, required_cols: list[str]) -> tuple[bool, list[str]]:
    missing = [c for c in required_cols if c not in df.columns]
    return (len(missing) == 0, missing)

def validate_shipments(df: pd.DataFrame) -> dict:
    results = {"ok": True, "issues": [], "summary": {}}

    ok_cols, missing = validate_required_columns(df, REQUIRED_SHIPMENT_COLS)
    if not ok_cols:
        results["ok"] = False
        results["issues"].append(f"Missing required columns: {missing}")

    # Duplicate shipment IDs
    if "shipment_id" in df.columns:
        dup = df["shipment_id"].duplicated().sum()
        if dup > 0:
            results["ok"] = False
            results["issues"].append(f"Duplicate shipment_id detected: {dup}")

    # Date sanity
    date_cols = ["scheduled_pickup", "actual_pickup", "scheduled_delivery", "actual_delivery", "tender_datetime", "accepted_datetime"]
    for c in date_cols:
        if c in df.columns:
            bad = pd.to_datetime(df[c], errors="coerce").isna().sum()
            if bad > 0:
                results["ok"] = False
                results["issues"].append(f"Invalid or missing datetime values in {c}: {bad}")

    # Negative costs
    cost_cols = ["linehaul_cost", "fuel_cost", "accessorial_cost", "total_cost", "miles"]
    for c in cost_cols:
        if c in df.columns:
            neg = (pd.to_numeric(df[c], errors="coerce") < 0).sum()
            if neg > 0:
                results["ok"] = False
                results["issues"].append(f"Negative values found in {c}: {neg}")

    results["summary"] = {
        "rows": len(df),
        "columns": len(df.columns),
        "missing_values": int(df.isna().sum().sum()),
    }
    return results

def validate_bids(df: pd.DataFrame) -> dict:
    results = {"ok": True, "issues": [], "summary": {}}
    ok_cols, missing = validate_required_columns(df, REQUIRED_BID_COLS)
    if not ok_cols:
        results["ok"] = False
        results["issues"].append(f"Missing required columns: {missing}")

    # Negative or zero capacity/rates
    for c in ["linehaul_rate", "fuel_surcharge_rate", "accessorial_flat", "capacity_per_week"]:
        if c in df.columns:
            bad = (pd.to_numeric(df[c], errors="coerce") < 0).sum()
            if bad > 0:
                results["ok"] = False
                results["issues"].append(f"Negative values found in {c}: {bad}")

    results["summary"] = {
        "rows": len(df),
        "columns": len(df.columns),
        "missing_values": int(df.isna().sum().sum()),
    }
    return results

def validate_sops(df: pd.DataFrame) -> dict:
    results = {"ok": True, "issues": [], "summary": {}}
    ok_cols, missing = validate_required_columns(df, REQUIRED_SOP_COLS)
    if not ok_cols:
        results["ok"] = False
        results["issues"].append(f"Missing required columns: {missing}")
    results["summary"] = {
        "rows": len(df),
        "columns": len(df.columns),
        "missing_values": int(df.isna().sum().sum()),
    }
    return results
