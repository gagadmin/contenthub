from __future__ import annotations

from typing import Iterable, List

from .models import ProductCandidate, EnrichedProduct

SOURCE_WEIGHTS = {
    "Local catalog": 60,
    "Manual override": 60,
    "Supplier feed": 55,
    "GS1/GDSN": 55,
    "Open Food Facts": 28,
    "UPCitemdb": 26,
    "Barcode Lookup": 26,
    "Go-UPC": 26,
    "Internet Scraper": 28,
}


def _nonempty(value: object) -> bool:
    return bool(str(value or "").strip())


def calculate_confidence(product: EnrichedProduct, candidates: Iterable[ProductCandidate]) -> int:
    score = 0
    candidates = list(candidates)
    found_candidates = [c for c in candidates if c.found]

    if product.valid_gtin:
        score += 20
    else:
        return 0

    if found_candidates:
        score += min(35, sum(SOURCE_WEIGHTS.get(c.source, 10) for c in found_candidates) // 2)

    if _nonempty(product.product_name) or _nonempty(getattr(product, "enhanced_product_name", "")):
        score += 12
    if _nonempty(product.brand):
        score += 8
    if _nonempty(product.display_size):
        score += 10
    if _nonempty(product.country_of_origin):
        score += 8
    if _nonempty(product.image_url):
        score += 7
    if _nonempty(product.category):
        score += 5
    if _nonempty(getattr(product, "family", "")):
        score += 3

    # Agreement bonus when at least two sources have similar brand or name tokens.
    brands = {c.brand.strip().lower() for c in found_candidates if _nonempty(c.brand)}
    if product.brand and len(brands) >= 2 and product.brand.strip().lower() in brands:
        score += 5

    # Penalize source disagreement on obvious sizes.
    quantities = {str(c.quantity_raw or c.size_raw).strip().lower() for c in found_candidates if _nonempty(c.quantity_raw or c.size_raw)}
    if len(quantities) > 1:
        score -= 6

    warnings = product.warnings.lower()
    if "invalid" in warnings:
        score -= 40
    if "origin not found" in warnings:
        score -= 4
    if "image rights" in warnings:
        score -= 5

    return max(0, min(100, int(score)))


def review_status(confidence: int, valid_gtin: bool) -> str:
    if not valid_gtin:
        return "INVALID_BARCODE"
    if confidence >= 90:
        return "AUTO_APPROVE"
    if confidence >= 70:
        return "REVIEW"
    if confidence >= 45:
        return "MANUAL_CHECK"
    return "INSUFFICIENT_DATA"
