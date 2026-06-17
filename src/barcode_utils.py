from __future__ import annotations

import re
from typing import Optional

GTIN_LENGTHS = {8: "GTIN-8", 12: "GTIN-12 / UPC-A", 13: "GTIN-13 / EAN-13", 14: "GTIN-14"}


def digits_only(value: object) -> str:
    """Return only numeric characters from a barcode-like input."""
    return re.sub(r"\D", "", str(value or "")).strip()


def gtin_type(code: str) -> str:
    code = digits_only(code)
    return GTIN_LENGTHS.get(len(code), "Unsupported / unknown")


def calculate_check_digit_without_check_digit(body: str) -> Optional[int]:
    """
    Calculate GS1 modulo-10 check digit from the digits before the check digit.

    Works for GTIN-8, GTIN-12, GTIN-13 and GTIN-14 bodies.
    """
    body = digits_only(body)
    if not body or not body.isdigit():
        return None

    total = 0
    # Starting from the rightmost body digit: multiply alternating digits by 3 and 1.
    for i, char in enumerate(reversed(body)):
        weight = 3 if i % 2 == 0 else 1
        total += int(char) * weight
    return (10 - (total % 10)) % 10


def is_valid_gtin(code: str) -> bool:
    code = digits_only(code)
    if len(code) not in GTIN_LENGTHS:
        return False
    check = calculate_check_digit_without_check_digit(code[:-1])
    return check is not None and check == int(code[-1])


def normalize_gtin14(code: str) -> str:
    code = digits_only(code)
    if not is_valid_gtin(code):
        return ""
    return code.zfill(14)


def strip_leading_zero_upc_variant(code: str) -> str:
    """
    Some APIs store UPC-A while suppliers send EAN-13 with leading 0.
    Return the UPC-A variant when applicable, else empty string.
    """
    code = digits_only(code)
    if len(code) == 13 and code.startswith("0") and is_valid_gtin(code[1:]):
        return code[1:]
    return ""
