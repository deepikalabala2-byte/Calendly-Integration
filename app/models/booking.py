# app/models/booking.py
from pydantic import BaseModel, EmailStr, Field
from datetime import datetime
from typing import Optional

class Patient(BaseModel):
    name: str = Field(..., example="John Doe")
    email: EmailStr
    phone: Optional[str] = Field(None, example="+911234567890")

class BookingRequest(BaseModel):
    appointment_type: str
    start: datetime
    patient: Patient

class BookingResponse(BaseModel):
    booking_id: str
    appointment_type: str
    start: datetime
    end: datetime
    patient: Patient