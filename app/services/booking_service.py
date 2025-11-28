# app/services/booking_service.py
from datetime import timedelta, datetime
import uuid
from ..utils.timezone import CLINIC_TZ
from .availability_service import get_duration_for_type, overlaps

# In-memory store (also mirrored to mock_db/bookings.json if desired)
BOOKINGS = []


def get_bookings_for_date(target_date):
    results = []
    for b in BOOKINGS:
        if b["start"].astimezone(CLINIC_TZ).date() == target_date:
            results.append(b)
    return results


def book_slot(appointment_type: str, start_dt: datetime, patient: dict):
    duration = timedelta(minutes=get_duration_for_type(appointment_type))
    start = start_dt.astimezone(CLINIC_TZ)
    end = start + duration

    # Working hours check (09:00-17:00)
    day_start = datetime.combine(start.date(), datetime.min.time(), tzinfo=CLINIC_TZ).replace(hour=9, minute=0)
    day_end = datetime.combine(start.date(), datetime.min.time(), tzinfo=CLINIC_TZ).replace(hour=17, minute=0)

    if start < day_start or end > day_end:
        raise ValueError("Requested slot is outside working hours")

    for b in get_bookings_for_date(start.date()):
        if overlaps(start, end, b["start"], b["end"]):
            raise ValueError("Requested slot is already booked")

    booking_id = str(uuid.uuid4())
    booking = {
        "id": booking_id,
        "appointment_type": appointment_type,
        "start": start,
        "end": end,
        "patient": patient,
    }
    BOOKINGS.append(booking)
    return booking