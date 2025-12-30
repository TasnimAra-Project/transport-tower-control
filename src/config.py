from dataclasses import dataclass

APP_TITLE = "Transportation Control Tower"

REQUIRED_SHIPMENT_COLS = [
    "shipment_id",
    "origin_plant",
    "destination_dc",
    "region",
    "mode",
    "carrier",
    "scheduled_pickup",
    "actual_pickup",
    "scheduled_delivery",
    "actual_delivery",
    "tender_datetime",
    "accepted_datetime",
    "transit_days",
    "miles",
    "linehaul_cost",
    "fuel_cost",
    "accessorial_cost",
    "total_cost",
    "invoice_id",
    "status",
    "late_reason",
]

REQUIRED_BID_COLS = [
    "carrier",
    "lane",
    "origin_plant",
    "destination_dc",
    "mode",
    "linehaul_rate",
    "fuel_surcharge_rate",
    "accessorial_flat",
    "transit_days_bid",
    "capacity_per_week",
]

REQUIRED_SOP_COLS = [
    "sop_id",
    "title",
    "owner",
    "region",
    "function",
    "tags",
    "version",
    "status",
    "last_reviewed_date",
    "next_review_date",
    "change_log",
    "content",
]

STATUS_COLORS = {
    "On Time": "#2E7D32",
    "Late": "#C62828",
    "At Risk": "#EF6C00",
    "Draft": "#616161",
    "Approved": "#2E7D32",
    "Archived": "#455A64",
}
