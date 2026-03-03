from datetime import datetime
from sqlalchemy import Integer, String, Boolean, DateTime, Text, func
from sqlalchemy.orm import Mapped, mapped_column
from app.db import Base

class Employee(Base):
    __tablename__ = "employees"

    id:                Mapped[int]           = mapped_column(Integer, primary_key=True)
    external_id:       Mapped[str]           = mapped_column(String(50), unique=True, nullable=False)
    first_name:        Mapped[str]           = mapped_column(String(100), nullable=False)
    last_name:         Mapped[str]           = mapped_column(String(100), nullable=False)
    email:             Mapped[str | None]    = mapped_column(String(200), nullable=True)
    hourly_rate_cents: Mapped[int]           = mapped_column(Integer, nullable=False)
    active:            Mapped[bool]          = mapped_column(Boolean, nullable=False, default=True)
    created_at:        Mapped[datetime]      = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at:        Mapped[datetime]      = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Shift(Base):
    __tablename__ = "shifts"

    id:                   Mapped[int]      = mapped_column(Integer, primary_key=True)
    external_id:          Mapped[str]      = mapped_column(String(50), unique=True, nullable=False)
    employee_external_id: Mapped[str]      = mapped_column(String(50), nullable=False)
    start_at:             Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_at:               Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    break_minutes:        Mapped[int]      = mapped_column(Integer, nullable=False, default=0)
    work_minutes:         Mapped[int]      = mapped_column(Integer, nullable=False)
    earnings_cents:       Mapped[int]      = mapped_column(Integer, nullable=False)
    created_at:           Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at:           Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class SyncRun(Base):
    __tablename__ = "sync_runs"

    id:               Mapped[int]           = mapped_column(Integer, primary_key=True)
    started_at:       Mapped[datetime]      = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at:      Mapped[datetime|None] = mapped_column(DateTime(timezone=True), nullable=True)
    status:           Mapped[str]           = mapped_column(String(10), nullable=False)
    source:           Mapped[str]           = mapped_column(String(50), nullable=False, default="File")
    records_read:     Mapped[int]           = mapped_column(Integer, default=0)
    records_inserted: Mapped[int]           = mapped_column(Integer, default=0)
    records_updated:  Mapped[int]           = mapped_column(Integer, default=0)
    records_errored:  Mapped[int]           = mapped_column(Integer, default=0)
    errors:           Mapped[str|None]      = mapped_column(Text, nullable=True)