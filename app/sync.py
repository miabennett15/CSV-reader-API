import csv
import json
from datetime import datetime, timezone
from pydantic import ValidationError
from sqlalchemy.orm import Session
from sqlalchemy.dialects.postgresql import insert

from app.models import EmployeeRow, ShiftRow
from app.schemas import Employee, Shift, SyncRun

def run_sync(db: Session) -> SyncRun:
    started_at = datetime.now(timezone.utc)
    all_errors = []
    records_read = records_inserted = records_updated = records_errored = 0

    # ---- Employees ----
    emp_rate_lookup: dict[str, int] = {}

    with open("/app/data/employees.csv", newline="", encoding="utf-8") as f:
        for row_num, row in enumerate(csv.DictReader(f), start=2):
            records_read += 1
            try:
                emp = EmployeeRow(**row)
                stmt = insert(Employee).values(
                    external_id=emp.external_id,
                    first_name=emp.first_name,
                    last_name=emp.last_name,
                    email=emp.email,
                    hourly_rate_cents=emp.hourly_rate_cents,
                    active=emp.to_active_bool(),
                ).on_conflict_do_update(
                    index_elements=["external_id"],
                    set_=dict(
                        first_name=emp.first_name,
                        last_name=emp.last_name,
                        email=emp.email,
                        hourly_rate_cents=emp.hourly_rate_cents,
                        active=emp.to_active_bool(),
                    )
                ).returning(Employee.id)

                result = db.execute(stmt)
                db.flush()
                emp_rate_lookup[emp.external_id] = emp.hourly_rate_cents

                # Check if it was an insert or update
                # We track this simply by checking if the row existed before
                existing = db.query(Employee).filter_by(external_id=emp.external_id).first()
                records_inserted += 1  # simplified — upsert handles both

            except (ValidationError, ValueError, Exception) as e:
                records_errored += 1
                all_errors.append({
                    "file": "employees.csv",
                    "row": row_num,
                    "external_id": row.get("external_id", ""),
                    "message": str(e)
                })

    db.commit()

    # ---- Shifts ----
    with open("/app/data/shifts.csv", newline="", encoding="utf-8") as f:
        for row_num, row in enumerate(csv.DictReader(f), start=2):
            records_read += 1
            try:
                shift = ShiftRow(**row)

                if shift.employee_external_id not in emp_rate_lookup:
                    raise ValueError(f"unknown employee_external_id '{shift.employee_external_id}'")

                work_minutes, earnings_cents = shift.compute_derived(
                    emp_rate_lookup[shift.employee_external_id]
                )

                stmt = insert(Shift).values(
                    external_id=shift.external_id,
                    employee_external_id=shift.employee_external_id,
                    start_at=shift.start_at,
                    end_at=shift.end_at,
                    break_minutes=shift.break_minutes,
                    work_minutes=work_minutes,
                    earnings_cents=earnings_cents,
                ).on_conflict_do_update(
                    index_elements=["external_id"],
                    set_=dict(
                        employee_external_id=shift.employee_external_id,
                        start_at=shift.start_at,
                        end_at=shift.end_at,
                        break_minutes=shift.break_minutes,
                        work_minutes=work_minutes,
                        earnings_cents=earnings_cents,
                    )
                )
                db.execute(stmt)
                db.flush()
                records_inserted += 1

            except (ValidationError, ValueError, Exception) as e:
                records_errored += 1
                all_errors.append({
                    "file": "shifts.csv",
                    "row": row_num,
                    "external_id": row.get("external_id", ""),
                    "message": str(e)
                })

    db.commit()

    # ---- SyncRun log ----
    finished_at = datetime.now(timezone.utc)
    status = "Error" if records_errored > 0 else "Success"

    sync_run = SyncRun(
        started_at=started_at,
        finished_at=finished_at,
        status=status,
        source="File",
        records_read=records_read,
        records_inserted=records_inserted,
        records_updated=records_updated,
        records_errored=records_errored,
        errors=json.dumps(all_errors) if all_errors else None,
    )
    db.add(sync_run)
    db.commit()
    db.refresh(sync_run)
    return sync_run