from __future__ import annotations

import re
from typing import Optional, Tuple

from .models import UOMParseResult

UNIT_ALIASES = {
    "g": "g",
    "gm": "g",
    "gms": "g",
    "gram": "g",
    "grams": "g",
    "kg": "kg",
    "kgs": "kg",
    "kilogram": "kg",
    "kilograms": "kg",
    "ml": "ml",
    "millilitre": "ml",
    "milliliter": "ml",
    "millilitres": "ml",
    "milliliters": "ml",
    "l": "L",
    "lt": "L",
    "ltr": "L",
    "litre": "L",
    "liter": "L",
    "litres": "L",
    "liters": "L",
    "cl": "cl",
    "oz": "oz",
    "lb": "lb",
    "lbs": "lb",
    "pc": "pc",
    "pcs": "pc",
    "piece": "pc",
    "pieces": "pc",
    "tablet": "pc",
    "tablets": "pc",
    "capsule": "pc",
    "capsules": "pc",
    "sachet": "pc",
    "sachets": "pc",
}

UNIT_PATTERN = r"kg|kgs|kilograms?|g|gms?|grams?|ml|millilit(?:re|er)s?|lit(?:re|er)s?|ltr|lt|l|cl|oz|lbs?|pcs?|pieces?|tablets?|capsules?|sachets?"
NUMBER_PATTERN = r"\d+(?:[\.,]\d+)?"


def _to_float(value: str) -> Optional[float]:
    try:
        return float(value.replace(",", "."))
    except Exception:
        return None


def normalize_unit(unit: str) -> str:
    unit = (unit or "").strip().lower().replace(".", "")
    return UNIT_ALIASES.get(unit, unit)


def compact_number(value: Optional[float]) -> str:
    if value is None:
        return ""
    if abs(value - int(value)) < 1e-9:
        return str(int(value))
    return (f"{value:.3f}").rstrip("0").rstrip(".")


def _convert_to_base(value: Optional[float], unit: str) -> Tuple[Optional[float], str]:
    """Convert mass to g and volume to ml for total calculations."""
    if value is None:
        return None, unit
    if unit == "kg":
        return value * 1000, "g"
    if unit == "L":
        return value * 1000, "ml"
    if unit == "cl":
        return value * 10, "ml"
    return value, unit


def _price_comparison_unit(unit: str) -> str:
    if unit in {"g", "kg", "oz", "lb"}:
        return "kg"
    if unit in {"ml", "L", "cl"}:
        return "L"
    if unit == "pc":
        return "EA"
    return ""


def _display(value: Optional[float], unit: str, pack_count: Optional[int] = None) -> str:
    if value is None or not unit:
        return ""
    unit_display = unit
    text = f"{compact_number(value)}{unit_display}"
    if pack_count and pack_count > 1:
        return f"{pack_count} × {text}"
    return text


def parse_uom(text: str) -> UOMParseResult:
    """
    Extract pack count and net content from grocery product text.

    Handles examples such as:
    - "6 x 200ml"
    - "330 ml x 6"
    - "Pack of 6 500g"
    - "1.5L"
    - "500 gm"
    """
    raw = str(text or "")
    result = UOMParseResult(raw_text=raw)
    if not raw.strip():
        return result

    normalized = raw.lower()
    normalized = normalized.replace("×", "x").replace("*", "x")
    normalized = re.sub(r"(?<=\d),(?=\d)", ".", normalized)

    # Pattern: 6 x 200ml, 6x200 ml, pack of 6 x 200ml
    pack_first = re.search(
        rf"(?:pack\s*of\s*)?(?P<count>\d{{1,3}})\s*(?:x|×|\*)\s*(?P<value>{NUMBER_PATTERN})\s*(?P<unit>{UNIT_PATTERN})\b",
        normalized,
        flags=re.I,
    )
    if pack_first:
        pack_count = int(pack_first.group("count"))
        value = _to_float(pack_first.group("value"))
        unit = normalize_unit(pack_first.group("unit"))
        base_value, base_unit = _convert_to_base(value, unit)
        total_value = base_value * pack_count if base_value is not None else None
        result.pack_count = pack_count
        result.net_content_value = value
        result.net_content_unit = unit
        result.total_content_value = total_value
        result.total_content_unit = base_unit
        result.price_comparison_unit = _price_comparison_unit(unit)
        result.display_size = _display(value, unit, pack_count)
        return result

    # Pattern: 330ml x 6
    unit_first = re.search(
        rf"(?P<value>{NUMBER_PATTERN})\s*(?P<unit>{UNIT_PATTERN})\s*(?:x|×|\*)\s*(?P<count>\d{{1,3}})\b",
        normalized,
        flags=re.I,
    )
    if unit_first:
        pack_count = int(unit_first.group("count"))
        value = _to_float(unit_first.group("value"))
        unit = normalize_unit(unit_first.group("unit"))
        base_value, base_unit = _convert_to_base(value, unit)
        total_value = base_value * pack_count if base_value is not None else None
        result.pack_count = pack_count
        result.net_content_value = value
        result.net_content_unit = unit
        result.total_content_value = total_value
        result.total_content_unit = base_unit
        result.price_comparison_unit = _price_comparison_unit(unit)
        result.display_size = _display(value, unit, pack_count)
        return result

    # Pattern: pack of 6 500g
    pack_of = re.search(
        rf"pack\s*of\s*(?P<count>\d{{1,3}}).*?(?P<value>{NUMBER_PATTERN})\s*(?P<unit>{UNIT_PATTERN})\b",
        normalized,
        flags=re.I,
    )
    if pack_of:
        pack_count = int(pack_of.group("count"))
        value = _to_float(pack_of.group("value"))
        unit = normalize_unit(pack_of.group("unit"))
        base_value, base_unit = _convert_to_base(value, unit)
        total_value = base_value * pack_count if base_value is not None else None
        result.pack_count = pack_count
        result.net_content_value = value
        result.net_content_unit = unit
        result.total_content_value = total_value
        result.total_content_unit = base_unit
        result.price_comparison_unit = _price_comparison_unit(unit)
        result.display_size = _display(value, unit, pack_count)
        return result

    # Pattern: simple size 500g, 1.5 L, 24 pcs.
    simple = re.search(rf"(?P<value>{NUMBER_PATTERN})\s*(?P<unit>{UNIT_PATTERN})\b", normalized, flags=re.I)
    if simple:
        value = _to_float(simple.group("value"))
        unit = normalize_unit(simple.group("unit"))
        base_value, base_unit = _convert_to_base(value, unit)
        result.pack_count = 1
        result.net_content_value = value
        result.net_content_unit = unit
        result.total_content_value = base_value
        result.total_content_unit = base_unit
        result.price_comparison_unit = _price_comparison_unit(unit)
        result.display_size = _display(value, unit)
        return result

    return result


def combine_uom_sources(*texts: str) -> UOMParseResult:
    """Try multiple text sources and return the first useful UOM parse result."""
    for text in texts:
        parsed = parse_uom(text or "")
        if parsed.display_size:
            return parsed
    return UOMParseResult(raw_text=" | ".join([t for t in texts if t]))
