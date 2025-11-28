# main.py
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, EmailStr
from typing import List, Dict, Optional
from datetime import datetime, date, time, timedelta
import json
from pathlib import Path
import uuid

app = FastAPI(title="Calendly Mock API", version="1.0")

# ---------------- Configuration ----------------
BOOKINGS_FILE = Path("bookings.json")   # file will be created in the working directory
WORK_START = time(9, 0)
WORK_END = time(17, 0)
SLOT_STEP_MINUTES = 15  # how much to move the cursor when generating candidate slots

# Appointment types and durations (minutes)
APPOINTMENT_TYPES: Dict[str, int] = {
    "Consultation": 30,
    "Follow-up": 15,
    "Physical": 45,
    "Therapy": 60,
}

# ---------------- Models ----------------
class Patient(BaseModel):
    name: str
    email: EmailStr
    phone: Optional[str] = None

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

# Internal shape used when returning availability
class SlotOut(BaseModel):
    start: datetime
    end: datetime
    available: bool
    # booking_form is a template clients can copy & fill to POST /api/calendly/book
    booking_form: Optional[Dict] = None

class AvailabilityOut(BaseModel):
    date: date
    appointment_type: str
    slots: List[SlotOut]

# ---------------- Persistence Utilities ----------------
def load_bookings() -> List[Dict]:
    if BOOKINGS_FILE.exists():
        try:
            data = json.loads(BOOKINGS_FILE.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return data
        except Exception:
            pass
    # default empty list
    return []

def save_bookings(bookings: List[Dict]):
    BOOKINGS_FILE.write_text(json.dumps(bookings, default=str, indent=2), encoding="utf-8")

# On-start load
BOOKINGS: List[Dict] = load_bookings()

# ---------------- Helpers ----------------
def parse_date_str(s: str) -> Optional[date]:
    """
    Accept common formats: YYYY-MM-DD or DD/MM/YYYY
    """
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except Exception:
            continue
    return None

def minutes_to_timedelta(m: int) -> timedelta:
    return timedelta(minutes=m)

def overlaps(start1: datetime, end1: datetime, start2: datetime, end2: datetime) -> bool:
    return start1 < end2 and start2 < end1

def bookings_for_date(target_date: date) -> List[Dict]:
    """
    Return list of bookings for given date with start/end as datetime objects.
    Bookings stored in JSON use ISO strings for start/end.
    """
    out = []
    for b in BOOKINGS:
        try:
            bstart = datetime.fromisoformat(b["start"])
            bend = datetime.fromisoformat(b["end"])
        except Exception:
            # skip malformed entries
            continue
        if bstart.date() == target_date:
            out.append({
                "id": b.get("id"),
                "appointment_type": b.get("appointment_type"),
                "start": bstart,
                "end": bend,
                "patient": b.get("patient")
            })
    return out

def generate_slots_for_date(target_date: date, appointment_type: str) -> List[Dict]:
    """
    Generate candidate slots for the day, each with start/end and availability.
    Steps with SLOT_STEP_MINUTES; slot length = appointment duration.
    """
    if appointment_type not in APPOINTMENT_TYPES:
        raise ValueError(f"Unknown appointment_type '{appointment_type}'. Valid: {list(APPOINTMENT_TYPES.keys())}")

    duration = minutes_to_timedelta(APPOINTMENT_TYPES[appointment_type])

    day_start = datetime.combine(target_date, WORK_START)
    day_end = datetime.combine(target_date, WORK_END)

    existing = bookings_for_date(target_date)

    slots = []
    cursor = day_start
    while cursor + duration <= day_end:
        slot_start = cursor
        slot_end = cursor + duration

        # check overlap with existing bookings
        available = True
        for ex in existing:
            if overlaps(slot_start, slot_end, ex["start"], ex["end"]):
                available = False
                break

        slots.append({
            "start": slot_start,
            "end": slot_end,
            "available": available
        })

        cursor += timedelta(minutes=SLOT_STEP_MINUTES)

    return slots

# ---------------- Routes ----------------

@app.get("/api/calendly/availability", response_model=AvailabilityOut)
def get_availability(date: str = Query(..., description="Date in YYYY-MM-DD or DD/MM/YYYY"),
                     appointment_type: str = Query(..., description="Appointment type")):
    """
    Returns slots for the requested date and appointment type.
    Each slot contains `start`, `end`, `available` and a ready-to-use `booking_form` template.
    """
    parsed = parse_date_str(date)
    if not parsed:
        raise HTTPException(status_code=400, detail="date must be in YYYY-MM-DD or DD/MM/YYYY format")

    # normalize appointment type: match case-insensitively to allowed types
    matched = None
    for k in APPOINTMENT_TYPES.keys():
        if k.lower() == appointment_type.lower():
            matched = k
            break
    if not matched:
        raise HTTPException(status_code=400, detail=f"Unknown appointment_type '{appointment_type}'. Valid: {list(APPOINTMENT_TYPES.keys())}")

    slots_raw = generate_slots_for_date(parsed, matched)

    slots_out: List[SlotOut] = []
    any_available = False
    for s in slots_raw:
        bform = None
        if s["available"]:
            any_available = True
            bform = {
                "appointment_type": matched,
                "start": s["start"].isoformat(),
                "patient": {"name": "", "email": "", "phone": ""}
            }
        slots_out.append(SlotOut(start=s["start"], end=s["end"], available=s["available"], booking_form=bform))

    # If no slots available, slots list will have available=False entries; we still return them
    return AvailabilityOut(date=parsed, appointment_type=matched, slots=slots_out)

@app.post("/api/calendly/book", response_model=BookingResponse)
def book(req: BookingRequest):
    """
    Book a slot. Request must match BookingRequest schema.
    Validates appointment_type, slot within working hours, and no overlap.
    Persists to bookings.json.
    """
    # validate appointment type (case-insensitive allowed)
    matched = None
    for k in APPOINTMENT_TYPES.keys():
        if k.lower() == req.appointment_type.lower():
            matched = k
            break
    if not matched:
        raise HTTPException(status_code=400, detail=f"Unknown appointment_type '{req.appointment_type}'. Valid: {list(APPOINTMENT_TYPES.keys())}")

    # compute end time
    duration = minutes_to_timedelta(APPOINTMENT_TYPES[matched])
    start = req.start
    end = start + duration

    # check working hours
    day_start = datetime.combine(start.date(), WORK_START)
    day_end = datetime.combine(start.date(), WORK_END)
    if start < day_start or end > day_end:
        raise HTTPException(status_code=400, detail="Requested slot is outside working hours")

    # check overlaps with existing bookings for that date
    for b in bookings_for_date(start.date()):
        if overlaps(start, end, b["start"], b["end"]):
            raise HTTPException(status_code=409, detail="Requested slot is already booked")

    # create booking and persist
    booking_id = str(uuid.uuid4())
    new_booking = {
        "id": booking_id,
        "appointment_type": matched,
        "start": start.isoformat(),
        "end": end.isoformat(),
        "patient": req.patient.dict()
    }
    BOOKINGS.append(new_booking)
    save_bookings(BOOKINGS)

    return BookingResponse(
        booking_id=booking_id,
        appointment_type=matched,
        start=start,
        end=end,
        patient=req.patient
    )

@app.get("/api/calendly/bookings")
def list_bookings():
    """
    Return all persisted bookings (with parsed datetimes).
    """
    out = []
    for b in BOOKINGS:
        try:
            out.append({
                "id": b["id"],
                "appointment_type": b["appointment_type"],
                "start": datetime.fromisoformat(b["start"]),
                "end": datetime.fromisoformat(b["end"]),
                "patient": b.get("patient")
            })
        except Exception:
            continue
    return {"bookings": out}

@app.get("/health")
def health():
    return {"status": "ok"}
