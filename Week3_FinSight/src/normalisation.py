"""Task 1: number, unit and financial-year normalisation, plus the record schema."""
import math
import re
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, field_validator

# A statement dash, blank or NA marker is NOT silently turned into zero.
MISSING_MARKERS = {"", "-", "--", "\u2013", "\u2014", "na", "n/a", "nil", "none",
                   "not available", "not disclosed", "nan"}

# Multiplier that converts a value in the given unit into INR crore.
UNIT_TO_CRORE = {
    "inr crore": 1.0, "crore": 1.0, "crores": 1.0, "cr": 1.0, "inr in crores": 1.0,
    "inr lakh": 0.01, "lakh": 0.01, "lakhs": 0.01, "lac": 0.01,
    "inr million": 0.1, "million": 0.1, "mn": 0.1,
    "inr billion": 100.0, "billion": 100.0, "bn": 100.0,
    "inr thousand": 0.0001, "thousand": 0.0001,
    "inr": 1e-7, "rupees": 1e-7,
}


def normalise_number(raw) -> Optional[float]:
    """'1,234.50' -> 1234.5, '(55.25)' -> -55.25, '-' -> None."""
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        return None if math.isnan(raw) else float(raw)
    text = str(raw).strip()
    if text.lower() in MISSING_MARKERS:
        return None
    text = re.sub(r"^(\u20b9|rs\.?|inr)\s*", "", text, flags=re.I)
    negative = text.startswith("(") and text.endswith(")")
    if negative:
        text = text[1:-1].strip()
    text = text.replace(",", "").replace("\u2212", "-")
    if not re.fullmatch(r"-?\d+(\.\d+)?", text):
        raise ValueError(f"Not a number: {raw!r}")
    value = float(text)
    return -value if negative else value


def to_inr_crore(value: Optional[float], unit: str) -> Optional[float]:
    """Convert a monetary value to INR crore. Unknown units raise an error."""
    key = unit.strip().lower().replace("\u20b9", "inr").replace("rs.", "inr")
    if key not in UNIT_TO_CRORE:
        raise ValueError(f"Unsupported monetary unit: {unit!r}")
    return None if value is None else round(value * UNIT_TO_CRORE[key], 6)


def label_financial_year(text) -> tuple[Optional[str], bool]:
    """Return (label, is_ambiguous). Indian FY runs 1 April to 31 March.

    'FY2025-26' is labelled from '2025-26', 'FY26' or 'March 31, 2026'.
    A bare year such as '2025' or 'current year' is ambiguous.
    """
    s = str(text or "").strip()
    m = re.search(r"(?<!\d)(20\d{2})\s*[-\u2013/]\s*(20\d{2}|\d{2})(?!\d)", s)
    if m:
        start, end = int(m.group(1)), int(m.group(2)) % 100
        if end == (start + 1) % 100:
            return f"FY{start}-{end:02d}", False
        return None, True
    m = re.search(r"(?:March\s+31,?\s*|31(?:st)?\s+March,?\s*)(20\d{2})", s, re.I)
    if m:
        year = int(m.group(1))
        return f"FY{year - 1}-{year % 100:02d}", False
    m = re.fullmatch(r"FY\s*'?(\d{2})", s, re.I)
    if m:
        year = 2000 + int(m.group(1))
        return f"FY{year - 1}-{year % 100:02d}", False
    return None, True


class FinancialRecord(BaseModel):
    """One financial value together with the context needed to audit it."""
    model_config = ConfigDict(extra="forbid")

    company: str
    metric: str
    value: Optional[float]          # INR crore; None means explicitly unavailable
    unit: Literal["INR crore"] = "INR crore"
    financial_year: str
    statement_scope: Literal["consolidated", "standalone", "unknown"]
    report_page: Optional[int]
    statement_section: str
    verification_status: str
    raw_value: str = ""

    @field_validator("company", "metric")
    @classmethod
    def not_blank(cls, v):
        if not v.strip():
            raise ValueError("must not be blank")
        return v

    @field_validator("financial_year")
    @classmethod
    def consistent_year(cls, v):
        if not re.fullmatch(r"FY20\d{2}-\d{2}", v):
            raise ValueError(f"inconsistent financial-year label: {v}")
        return v
