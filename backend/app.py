import os
import sqlite3
import uuid
from datetime import datetime
from typing import List, Optional

from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel

app = FastAPI(title="Monitoring Alert Approval Backend")

DB_PATH = os.environ.get("DATABASE_URL", "sqlite:///app/data/alerts.db").replace("sqlite://", "")

def get_db_connection():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = get_db_connection()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS alerts (
            id TEXT PRIMARY KEY,
            alertname TEXT NOT NULL,
            instance TEXT,
            severity TEXT,
            status TEXT,
            summary TEXT,
            description TEXT,
            startsAt TEXT,
            endsAt TEXT,
            created_at TEXT,
            updated_at TEXT,
            alertmanager_status TEXT
        )
        """
    )
    conn.commit()
    conn.close()


class AlertItem(BaseModel):
    id: str
    alertname: str
    instance: Optional[str] = None
    severity: Optional[str] = None
    status: str
    summary: Optional[str] = None
    description: Optional[str] = None
    startsAt: Optional[str] = None
    endsAt: Optional[str] = None
    created_at: str
    updated_at: str
    alertmanager_status: Optional[str] = None


class AppriseState(BaseModel):
    action: str


@app.on_event("startup")
def startup_event():
    init_db()


@app.get("/api/health")
def health_check():
    return {"status": "ok"}


@app.post("/api/alerts/webhook", status_code=status.HTTP_202_ACCEPTED)
def alertmanager_webhook(payload: dict):
    if "alerts" not in payload:
        raise HTTPException(status_code=400, detail="Invalid payload: missing alerts")

    conn = get_db_connection()
    saved = []

    for entry in payload.get("alerts", []):
        alertname = entry.get("labels", {}).get("alertname")
        instance = entry.get("labels", {}).get("instance")
        severity = entry.get("labels", {}).get("severity")
        status = entry.get("status")
        startsAt = entry.get("startsAt")
        endsAt = entry.get("endsAt")
        summary = entry.get("annotations", {}).get("summary")
        description = entry.get("annotations", {}).get("description")

        alert_id = str(uuid.uuid4())
        now = datetime.utcnow().isoformat() + "Z"

        conn.execute(
            "INSERT INTO alerts (id, alertname, instance, severity, status, summary, description, startsAt, endsAt, created_at, updated_at, alertmanager_status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (alert_id, alertname, instance, severity, "pending", summary, description, startsAt, endsAt, now, now, status),
        )
        saved.append(alert_id)

    conn.commit()
    conn.close()

    return {"message": "alerts queued for approval", "alert_ids": saved}


@app.get("/api/alerts", response_model=List[AlertItem])
def list_alerts():
    conn = get_db_connection()
    rows = conn.execute("SELECT * FROM alerts ORDER BY created_at DESC").fetchall()
    conn.close()

    return [AlertItem(**dict(row)) for row in rows]


@app.get("/api/alerts/{alert_id}", response_model=AlertItem)
def get_alert(alert_id: str):
    conn = get_db_connection()
    row = conn.execute("SELECT * FROM alerts WHERE id = ?", (alert_id,)).fetchone()
    conn.close()

    if row is None:
        raise HTTPException(status_code=404, detail="Alert not found")

    return AlertItem(**dict(row))


def update_alert_status(alert_id: str, new_status: str):
    conn = get_db_connection()
    now = datetime.utcnow().isoformat() + "Z"
    res = conn.execute(
        "UPDATE alerts SET status = ?, updated_at = ? WHERE id = ?",
        (new_status, now, alert_id),
    )
    conn.commit()
    conn.close()
    return res.rowcount


@app.post("/api/alerts/{alert_id}/approve")
def approve_alert(alert_id: str):
    row = get_db_connection().execute("SELECT * FROM alerts WHERE id = ?", (alert_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    if row["status"] in ["resolved", "denied"]:
        raise HTTPException(status_code=400, detail="Alert already finalized")

    updated = update_alert_status(alert_id, "approved")
    if updated != 1:
        raise HTTPException(status_code=500, detail="Failed to update alert")

    # Placeholder for action (e.g., restart service, scale pods)
    # In this demo we only mark as resolved after approval
    update_alert_status(alert_id, "resolved")

    return {"message": "Alert approved and resolved by user"}


@app.post("/api/alerts/{alert_id}/deny")
def deny_alert(alert_id: str):
    row = get_db_connection().execute("SELECT * FROM alerts WHERE id = ?", (alert_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    if row["status"] in ["resolved", "denied"]:
        raise HTTPException(status_code=400, detail="Alert already finalized")

    updated = update_alert_status(alert_id, "denied")
    if updated != 1:
        raise HTTPException(status_code=500, detail="Failed to update alert")

    return {"message": "Alert denied by user"}
