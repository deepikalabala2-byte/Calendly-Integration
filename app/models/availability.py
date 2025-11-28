# app/models/availability.py
from pydantic import BaseModel
from datetime import datetime
from typing import List

class AvailabilitySlot(BaseModel):
    start: datetime
    end: datetime
    available: bool

class AvailabilityResponse(BaseModel):
    date: str
    appointment_type: str
    slots: List[AvailabilitySlot]