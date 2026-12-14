"""Fixed rules. The same inputs always give the same answer. Have a lawyer review the mapping."""
from datetime import date, datetime

STATUSES = ("consent_recorded", "partial", "other_basis", "no_evidence", "withdrawn")
SECTIONS = {  # DPDP Act 2023
    "no_consent": "s.6 consent",
    "withdrawn": "s.6(4) withdrawal",
    "guardian_required": "s.9(1) verifiable parental consent",
    "dob_required": "s.9 age cannot be checked",
    "retention_exceeded": "s.8(7) erasure",
}


def as_date(value) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date) or value is None:
        return value
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def is_child(dob: date, today: date | None = None) -> bool:
    today = today or date.today()
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day)) < 18


def is_yes(value) -> bool:
    return str(value).strip().lower() in {"1", "true", "yes", "y", "t"}


def status(consent_purposes: list[str], latest: dict, child: bool, flag: bool) -> str:
    if not consent_purposes:
        return "other_basis"
    seen = [latest.get(p) for p in consent_purposes]
    if any(e and e["action"] == "withdrawn" for e in seen):
        return "withdrawn"
    good = [e for e in seen if e and e["action"] == "granted" and (not child or e["guardian"])]
    if len(good) == len(consent_purposes):
        return "consent_recorded"
    return "partial" if flag or any(seen) else "no_evidence"


def gate(consent_purposes: list[str], latest: dict, child: bool) -> str | None:
    """Why a new record must not be saved, or None if it may be."""
    for p in consent_purposes:
        e = latest.get(p)
        if not e:
            return "no_consent"
        if e["action"] == "withdrawn":
            return "withdrawn"
        if child and not e["guardian"]:
            return "guardian_required"
    return None
