import sqlite3
from pathlib import Path
import pandas as pd

DB_PATH = Path("data") / "carrier_vetting.db"

def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as con:
        con.execute(
            """
            CREATE TABLE IF NOT EXISTS carrier_vetting (
                carrier_name TEXT,
                created_at TEXT,
                operating_regions TEXT,
                equipment_types TEXT,
                insurance_limits TEXT,
                certifications TEXT,
                risk_flags TEXT,
                decision TEXT,
                notes TEXT
            )
            """
        )
        con.commit()

def insert_record(record: dict):
    init_db()
    with sqlite3.connect(DB_PATH) as con:
        con.execute(
            """
            INSERT INTO carrier_vetting
            (carrier_name, created_at, operating_regions, equipment_types, insurance_limits, certifications, risk_flags, decision, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record.get("carrier_name"),
                record.get("created_at"),
                record.get("operating_regions"),
                record.get("equipment_types"),
                record.get("insurance_limits"),
                record.get("certifications"),
                record.get("risk_flags"),
                record.get("decision"),
                record.get("notes"),
            ),
        )
        con.commit()

def read_records() -> pd.DataFrame:
    init_db()
    with sqlite3.connect(DB_PATH) as con:
        df = pd.read_sql_query("SELECT * FROM carrier_vetting ORDER BY created_at DESC", con)
    return df
