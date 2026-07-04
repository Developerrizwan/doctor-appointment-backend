"""Slot-time canonicalization.

Booking slots come from the frontend as human strings ("10:30 AM"). To make the
double-booking uniqueness constraint reliable, every slot_time is normalized to
a single canonical representation on save and during validation, so that
"10:30 AM", "10:30am", "10:30 a.m." and "1030" can't sneak past the constraint
as distinct strings for the same real time.

Canonical form: 12-hour clock, zero-padded, uppercase meridiem — e.g. "10:30 AM".
"""

from datetime import datetime

# Input formats we accept and coerce into the canonical form.
_ACCEPTED_FORMATS = (
    "%I:%M %p",   # 10:30 AM
    "%I:%M%p",    # 10:30AM
    "%I %p",      # 10 AM
    "%H:%M",      # 22:30 (24-hour)
    "%H",         # 22
)

CANONICAL_FORMAT = "%I:%M %p"


def normalize_slot_time(value: str) -> str:
    """
    Return the canonical "HH:MM AM/PM" form of a slot-time string.

    Raises ValueError if the value cannot be parsed as a time.
    """
    if value is None:
        raise ValueError("slot_time is required.")

    # Collapse whitespace and strip stray punctuation like "a.m." -> "am".
    cleaned = " ".join(str(value).strip().split())
    cleaned = cleaned.replace(".", "").upper()

    for fmt in _ACCEPTED_FORMATS:
        try:
            parsed = datetime.strptime(cleaned, fmt)
        except ValueError:
            continue
        # strptime with %I..%p gives a correct time; %H formats too.
        return parsed.strftime(CANONICAL_FORMAT)

    raise ValueError(
        f"'{value}' is not a recognizable time. "
        "Use a form like '10:30 AM' or '14:30'."
    )
