from fastapi import FastAPI, Depends, Query
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from sqlalchemy import func
from datetime import datetime, timezone, timedelta
from typing import Optional
import json

from app.db import Base, engine, get_db
from app.schemas import Employee, Shift, SyncRun
from app.sync import run_sync

app = FastAPI()

# Create tables on startup
@app.on_event("startup")
def startup():
    Base.metadata.create_all(bind=engine)

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/sync")
def trigger_sync(db: Session = Depends(get_db)):
    sync_run = run_sync(db)
    return {
        "id": sync_run.id,
        "status": sync_run.status,
        "records_read": sync_run.records_read,
        "records_inserted": sync_run.records_inserted,
        "records_updated": sync_run.records_updated,
        "records_errored": sync_run.records_errored,
        "errors": json.loads(sync_run.errors) if sync_run.errors else [],
    }

@app.get("/sync-runs")
def list_sync_runs(db: Session = Depends(get_db)):
    runs = db.query(SyncRun).order_by(SyncRun.started_at.desc()).limit(20).all()
    return [
        {
            "id": r.id,
            "started_at": r.started_at,
            "finished_at": r.finished_at,
            "status": r.status,
            "records_read": r.records_read,
            "records_inserted": r.records_inserted,
            "records_updated": r.records_updated,
            "records_errored": r.records_errored,
        }
        for r in runs
    ]

@app.get("/employees")
def list_employees(db: Session = Depends(get_db)):
    employees = db.query(Employee).all()
    result = []
    now = datetime.now(timezone.utc)
    seven_days_ago = now - timedelta(days=7)

    for emp in employees:
        last_shift = (
            db.query(Shift)
            .filter_by(employee_external_id=emp.external_id)
            .order_by(Shift.end_at.desc())
            .first()
        )
        earnings_7d = (
            db.query(func.sum(Shift.earnings_cents))
            .filter(
                Shift.employee_external_id == emp.external_id,
                Shift.end_at >= seven_days_ago,
            )
            .scalar() or 0
        )
        result.append({
            "external_id": emp.external_id,
            "first_name": emp.first_name,
            "last_name": emp.last_name,
            "email": emp.email,
            "active": emp.active,
            "last_shift_end_at": last_shift.end_at if last_shift else None,
            "total_earnings_cents_last_7_days": earnings_7d,
        })
    return result

@app.get("/employees/{external_id}/shifts")
def get_employee_shifts(
    external_id: str,
    from_: Optional[str] = Query(None, alias="from"),
    to: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    query = db.query(Shift).filter(Shift.employee_external_id == external_id)

    if from_:
        query = query.filter(Shift.start_at >= datetime.fromisoformat(from_))
    if to:
        query = query.filter(Shift.end_at <= datetime.fromisoformat(to))

    shifts = query.order_by(Shift.start_at).all()

    return {
        "employee_external_id": external_id,
        "total_shifts": len(shifts),
        "total_work_minutes": sum(s.work_minutes for s in shifts),
        "total_earnings_cents": sum(s.earnings_cents for s in shifts),
        "shifts": [
            {
                "external_id": s.external_id,
                "start_at": s.start_at,
                "end_at": s.end_at,
                "break_minutes": s.break_minutes,
                "work_minutes": s.work_minutes,
                "earnings_cents": s.earnings_cents,
            }
            for s in shifts
        ],
    }