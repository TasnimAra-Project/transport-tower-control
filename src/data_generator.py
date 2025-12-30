from __future__ import annotations
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
import random

REGIONS = ["West", "Southwest", "Midwest", "South", "Northeast"]
MODES = ["TL", "LTL", "Intermodal", "Reefer TL"]
PLANTS = ["PHX01", "PHX02", "DAL01", "CHI01", "DEN01", "ATL01"]
DCS = ["DC_PHO", "DC_LAX", "DC_DFW", "DC_ORD", "DC_DEN", "DC_ATL", "DC_NYC"]
CARRIERS = ["SwiftLine", "BlueHaul", "PrairieTrans", "SummitFreight", "CanyonLogix", "IronRoad"]
LATE_REASONS = ["Traffic", "Weather", "Facility Delay", "Capacity", "Mechanical", "Driver Hours", ""]

def _rand_dt(start: datetime, end: datetime) -> datetime:
    delta = end - start
    seconds = int(delta.total_seconds())
    return start + timedelta(seconds=np.random.randint(0, max(1, seconds)))

def generate_shipments(n: int = 6000, weeks: int = 16, seed: int = 7) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    random.seed(seed)

    now = datetime.now()
    start = now - timedelta(weeks=weeks)
    end = now

    rows = []
    for i in range(n):
        shipment_id = f"SHP{100000+i}"
        region = rng.choice(REGIONS, p=[0.16, 0.18, 0.24, 0.20, 0.22])
        mode = rng.choice(MODES, p=[0.55, 0.18, 0.12, 0.15])

        origin = rng.choice(PLANTS)
        dest = rng.choice(DCS)

        carrier = rng.choice(CARRIERS, p=[0.20, 0.16, 0.18, 0.17, 0.14, 0.15])

        # Tender & accept times
        tender_dt = _rand_dt(start, end - timedelta(days=2))
        accept_lag_min = int(max(5, rng.normal(90, 45)))
        accepted = tender_dt + timedelta(minutes=accept_lag_min)

        # Miles + transit baseline
        miles = int(max(50, rng.normal(850, 420)))
        transit_days = int(max(1, np.round(miles / 500.0 + rng.normal(0.2, 0.6))))

        # Schedule pickup/delivery
        scheduled_pickup = tender_dt + timedelta(hours=int(max(6, rng.normal(20, 8))))
        scheduled_delivery = scheduled_pickup + timedelta(days=transit_days, hours=int(max(0, rng.normal(2, 6))))

        # Carrier “service tendency”
        carrier_service_factor = {
            "SwiftLine": 0.15,
            "BlueHaul": 0.22,
            "PrairieTrans": 0.18,
            "SummitFreight": 0.12,
            "CanyonLogix": 0.28,
            "IronRoad": 0.20,
        }[carrier]

        # Facility dwell time (affects pickup delay risk)
        dwell_hours = max(0.5, rng.normal(3.5, 2.0))
        dwell_risk = min(1.0, dwell_hours / 8.0)

        # Probabilities of lateness
        p_late_pickup = min(0.65, 0.06 + carrier_service_factor + 0.18 * dwell_risk)
        p_late_delivery = min(0.70, 0.07 + carrier_service_factor + 0.10 * (transit_days / 4.0))

        late_pickup = rng.random() < p_late_pickup
        late_delivery = rng.random() < p_late_delivery

        pickup_delay_min = int(max(0, rng.normal(0, 25) + (rng.integers(30, 240) if late_pickup else 0)))
        delivery_delay_min = int(max(0, rng.normal(0, 35) + (rng.integers(30, 360) if late_delivery else 0)))

        actual_pickup = scheduled_pickup + timedelta(minutes=pickup_delay_min)
        actual_delivery = scheduled_delivery + timedelta(minutes=delivery_delay_min)

        # Costs
        linehaul_cost = float(max(250, rng.normal(1.85, 0.25) * miles))
        fuel_cost = float(max(30, rng.normal(0.42, 0.12) * miles))
        accessorial_cost = float(max(0, rng.normal(55, 60)))
        total_cost = float(linehaul_cost + fuel_cost + accessorial_cost)

        # Status
        pickup_on_time = pickup_delay_min <= 15
        delivery_on_time = delivery_delay_min <= 30

        if delivery_on_time and pickup_on_time:
            status = "On Time"
        elif (pickup_delay_min > 15) or (delivery_delay_min > 30):
            status = "Late"
        else:
            status = "At Risk"

        # Claims: small probability, higher if late & accessorial spike
        claims_prob = 0.003 + (0.01 if status == "Late" else 0.0) + (0.006 if accessorial_cost > 180 else 0.0)
        claims = rng.random() < claims_prob

        late_reason = rng.choice(LATE_REASONS, p=[0.26, 0.16, 0.22, 0.18, 0.10, 0.06, 0.02]) if status != "On Time" else ""

        invoice_id = f"INV{200000+i}"

        rows.append(
            {
                "shipment_id": shipment_id,
                "origin_plant": origin,
                "destination_dc": dest,
                "region": region,
                "mode": mode,
                "carrier": carrier,
                "scheduled_pickup": scheduled_pickup,
                "actual_pickup": actual_pickup,
                "scheduled_delivery": scheduled_delivery,
                "actual_delivery": actual_delivery,
                "tender_datetime": tender_dt,
                "accepted_datetime": accepted,
                "transit_days": transit_days,
                "miles": miles,
                "linehaul_cost": round(linehaul_cost, 2),
                "fuel_cost": round(fuel_cost, 2),
                "accessorial_cost": round(accessorial_cost, 2),
                "total_cost": round(total_cost, 2),
                "invoice_id": invoice_id,
                "status": status,
                "late_reason": late_reason,
                "claims_flag": int(claims),
                "dwell_hours": round(dwell_hours, 2),
            }
        )

    df = pd.DataFrame(rows)

    # Ensure datetime types
    dt_cols = ["scheduled_pickup", "actual_pickup", "scheduled_delivery", "actual_delivery", "tender_datetime", "accepted_datetime"]
    for c in dt_cols:
        df[c] = pd.to_datetime(df[c])

    return df

def generate_bids(shipments: pd.DataFrame, seed: int = 7) -> pd.DataFrame:
    rng = np.random.default_rng(seed)

    lanes = shipments[["origin_plant", "destination_dc", "mode"]].drop_duplicates()
    carriers = shipments["carrier"].drop_duplicates().tolist()

    bid_rows = []
    for _, lane in lanes.sample(min(80, len(lanes)), random_state=seed).iterrows():
        origin = lane["origin_plant"]
        dest = lane["destination_dc"]
        mode = lane["mode"]
        lane_id = f"{origin}->{dest}"

        base_miles = float(
            shipments[(shipments["origin_plant"] == origin) & (shipments["destination_dc"] == dest)]["miles"].median()
            if ((shipments["origin_plant"] == origin) & (shipments["destination_dc"] == dest)).any()
            else rng.normal(800, 250)
        )

        for carrier in rng.choice(carriers, size=min(4, len(carriers)), replace=False):
            # rate variability
            rate = max(1.35, rng.normal(1.85, 0.22)) * base_miles
            fuel = max(0.05, rng.normal(0.18, 0.05)) * base_miles
            access = max(0, rng.normal(50, 40))
            tdays = int(max(1, np.round(base_miles / 550 + rng.normal(0.2, 0.5))))
            cap = int(max(5, rng.normal(35, 15)))

            bid_rows.append(
                {
                    "carrier": carrier,
                    "lane": lane_id,
                    "origin_plant": origin,
                    "destination_dc": dest,
                    "mode": mode,
                    "linehaul_rate": round(rate, 2),
                    "fuel_surcharge_rate": round(fuel, 2),
                    "accessorial_flat": round(access, 2),
                    "transit_days_bid": tdays,
                    "capacity_per_week": cap,
                }
            )

    return pd.DataFrame(bid_rows)

def generate_sops(seed: int = 7) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    templates = [
        ("SOP-001", "Tendering & Load Acceptance", "Transportation Ops", "Tendering", "tender, edi, acceptance", "1.0"),
        ("SOP-002", "Exception Handling & Escalation", "Transportation Ops", "Exceptions", "late, escalation, tracking", "2.1"),
        ("SOP-003", "Accessorial Review & Approval", "Transportation Finance", "Finance", "accessorial, audit, approval", "1.3"),
        ("SOP-004", "Claims Management", "Transportation Ops", "Claims", "claims, damage, recovery", "1.1"),
        ("SOP-005", "Carrier Onboarding & Compliance", "Carrier Management", "Vetting", "insurance, compliance, safety", "3.0"),
    ]

    statuses = ["Draft", "Approved", "Archived"]
    rows = []
    base = pd.Timestamp.today().normalize()

    for sop_id, title, owner, function, tags, version in templates:
        last = base - pd.Timedelta(days=int(rng.integers(10, 120)))
        nextd = last + pd.Timedelta(days=90)
        status = rng.choice(statuses, p=[0.25, 0.65, 0.10])
        content = f"""
Purpose:
- Define standard process for {title}.

Scope:
- Applies to Transportation & Logistics teams and impacted stakeholders.

Steps:
1) Intake / trigger event
2) Validate required fields
3) Execute workflow
4) Document outcome + KPIs
5) Escalate when thresholds are breached

Controls:
- Ownership, review cadence, and audit trail required.
"""
        rows.append(
            {
                "sop_id": sop_id,
                "title": title,
                "owner": owner,
                "region": "All",
                "function": function,
                "tags": tags,
                "version": version,
                "status": status,
                "last_reviewed_date": last,
                "next_review_date": nextd,
                "change_log": "Initial baseline; minor formatting updates.",
                "content": content.strip(),
            }
        )

    df = pd.DataFrame(rows)
    df["last_reviewed_date"] = pd.to_datetime(df["last_reviewed_date"])
    df["next_review_date"] = pd.to_datetime(df["next_review_date"])
    return df
