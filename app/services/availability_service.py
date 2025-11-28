# app/services/availability_service.py
from datetime import datetime, time, timedelta
from typing import List
from ..utils.timezone import CLINIC_TZ
from ..models.availability import AvailabilitySlot

# Config
WORK_START = time(9, 0)
WORK_END = time(17, 0)
SLOT_STEP_MINUTES = 15

APPOINTMENT_TYPES = {
    "Consultation": 30,
    "Follow-up": 15,
    "Physical": 45,
    "Therapy": 60,
}

# Bookings will be passed in as aware datetimes (from booking service or DB)

def get_duration_for_type(appointment_type: str) -> int:
    if appointment_type not in APPOINTMENT_TYPES:
        raise ValueError(f"Unknown appointment_type '{appointment_type}'. Valid: {list(APPOINTMENT_TYPES.keys())}")
    return APPOINTMENT_TYPES[appointment_type]


def overlaps(start1: datetime, end1: datetime, start2: datetime, end2: datetime) -> bool:
    return start1 < end2 and start2 < end1


def generate_slots_for_date(target_date, existing_bookings: List[dict], appointment_type: str):
    duration_min = get_duration_for_type(appointment_type)
    duration = timedelta(minutes=duration_min)

    day_start = datetime.combine(target_date, WORK_START, tzinfo=CLINIC_TZ)
    day_end = datetime.combine(target_date, WORK_END, tzinfo=CLINIC_TZ)

    slots = []
    cursor = day_start
    while cursor + duration <= day_end:
        slot_start = cursor
        slot_end = cursor + duration

        is_available = True
        for b in existing_bookings:
            bstart = b["start"]
            bend = b["end"]
            if overlaps(slot_start, slot_end, bstart, bend):
                is_available = False
                break

        slots.append(AvailabilitySlot(start=slot_start, end=slot_end, available=is_available))
        cursor += timedelta(minutes=SLOT_STEP_MINUTES)

    return slots