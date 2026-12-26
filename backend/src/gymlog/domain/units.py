"""Unit conversion: decimals on the wire, whole grams/millimetres in storage."""

from decimal import Decimal
from decimal import InvalidOperation

GRAMS_IN_KG = 1000
MM_IN_CM = 10
MAX_LOAD_G = 2_000_000


def _scaled(raw: object, factor: int, unit: str) -> int:
    if isinstance(raw, bool | float) or not isinstance(raw, str | int | Decimal):
        msg = f"{unit} must be a decimal string"
        raise ValueError(msg)  # noqa: TRY004 -- pydantic maps ValueError to 422
    try:
        value = Decimal(str(raw).strip().replace(",", "."))
    except InvalidOperation as exc:
        msg = f"{unit} must be a decimal number"
        raise ValueError(msg) from exc
    if not value.is_finite() or value < 0:
        msg = f"{unit} must be zero or more"
        raise ValueError(msg)
    scaled = value * factor
    if scaled != scaled.to_integral_value():
        msg = f"{unit} has too many decimal places"
        raise ValueError(msg)
    return int(scaled)


def kg_to_g(raw: object) -> int:
    """Parse kilograms into whole grams; extra precision is rejected."""
    grams = _scaled(raw, GRAMS_IN_KG, "kg")
    if grams > MAX_LOAD_G:
        msg = "kg is out of range"
        raise ValueError(msg)
    return grams


def cm_to_mm(raw: object) -> int:
    """Parse centimetres into whole millimetres; extra precision is rejected."""
    return _scaled(raw, MM_IN_CM, "cm")


def _plain(value: Decimal) -> str:
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def g_to_kg(grams: int | None) -> str | None:
    """Format grams as a kilogram decimal string."""
    return None if grams is None else _plain(Decimal(grams) / GRAMS_IN_KG)


def mm_to_cm(mm: int | None) -> str | None:
    """Format millimetres as a centimetre decimal string."""
    return None if mm is None else _plain(Decimal(mm) / MM_IN_CM)
