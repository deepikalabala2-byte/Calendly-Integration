# app/utils/timezone.py
from datetime import timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

# Clinic timezone name
CLINIC_TZ_NAME = "Asia/Kolkata"

try:
    CLINIC_TZ = ZoneInfo(CLINIC_TZ_NAME)
except ZoneInfoNotFoundError:
    # Fallback to fixed offset +05:30 if tzdata not available
    CLINIC_TZ = timezone(timedelta(hours=5, minutes=30))