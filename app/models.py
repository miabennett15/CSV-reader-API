from pydantic import BaseModel, field_validator
from datetime import datetime
from typing import Optional

class EmployeeRow(BaseModel):
    '''
    Validating and parsing the employee CSV rows. The hourly_rate is stored 
    as a string to allow for validation and conversion to cents.'''
    external_id: str
    first_name: str
    last_name: str
    email: Optional[str]
    hourly_rate: str        # comes in as a decimal string e.g. "15.25"
    active: str

    hourly_rate_cents: int = 0   # computed after parsing

    @field_validator("external_id", "first_name", "last_name")
    @classmethod
    def must_not_be_empty(cls, v):
        if not v or not v.strip():
            raise ValueError("cannot be empty")
        return v.strip()

    @field_validator("email", mode="before")
    @classmethod
    def normalise_email(cls, v):
        if not v or not v.strip():
            return None
        return v.strip().lower()

    def model_post_init(self, __context):
        rate = float(self.hourly_rate)
        if rate <= 0:
            raise ValueError(f"hourly_rate must be positive, got {rate}")
        self.hourly_rate_cents = round(rate * 100)

    def to_active_bool(self) -> bool:
        return self.active.strip().lower() == "true"


class ShiftRow(BaseModel):
    '''
    Validating and parsing the shift CSV rows. The break_minutes is stored as a string to allow for validation and conversion to an integer.
    '''
    external_id: str
    employee_external_id: str
    start_at: datetime
    end_at: datetime
    break_minutes: int = 0

    @field_validator("external_id", "employee_external_id")
    @classmethod
    def must_not_be_empty(cls, v):
        if not v or not v.strip():
            raise ValueError("cannot be empty")
        return v.strip()

    @field_validator("break_minutes", mode="before")
    @classmethod
    def parse_break(cls, v):
        if v is None or str(v).strip() == "":
            return 0
        return int(v)

    @field_validator("end_at")
    @classmethod
    def end_after_start(cls, v, info):
        start = info.data.get("start_at")
        if start and v <= start:
            raise ValueError("end_at must be after start_at")
        return v

    def compute_derived(self, hourly_rate_cents: int) -> tuple[int, int]:
        duration = int((self.end_at - self.start_at).total_seconds() / 60)
        work_minutes = max(0, duration - self.break_minutes)
        earnings_cents = round(work_minutes * hourly_rate_cents / 60)
        return work_minutes, earnings_cents