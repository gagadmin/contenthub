from __future__ import annotations

import json
import re
from typing import List, Optional, Sequence, Tuple

import pandas as pd

from .barcode_utils import digits_only, gtin_type, is_valid_gtin, normalize_gtin14, strip_leading_zero_upc_variant
from .confidence import calculate_confidence, review_status
from .families import apply_naming_convention, strip_field_label
from .models import EnrichedProduct, ProductCandidate
from .providers.base import ProductProvider
from .uom import combine_uom_sources

SOURCE_PRIORITY = [
    "Local catalog",
    "Supplier feed",
    "GS1/GDSN",
    "Open Food Facts",
    "UPCitemdb",
    "Barcode Lookup",
    "Go-UPC",
    "Internet Scraper",
]


def _rank(candidate: ProductCandidate) -> int:
    try:
        return SOURCE_PRIORITY.index(candidate.source)
    except ValueError:
        return len(SOURCE_PRIORITY)


def _clean_text(value: object) -> str:
    text = str(value or "").replace("\u00a0", " ").strip()
    text = re.sub(r"\s+", " ", text)
    return text


def _best_candidate(candidates: Sequence[ProductCandidate], field_name: str) -> Optional[ProductCandidate]:
    found = [c for c in candidates if c.found and _clean_text(getattr(c, field_name, ""))]
    if not found:
        return None
    return sorted(found, key=_rank)[0]


def _best_value(candidates: Sequence[ProductCandidate], field_name: str, fallback: str = "") -> str:
    c = _best_candidate(candidates, field_name)
    if c:
        return _clean_text(getattr(c, field_name, ""))
    return _clean_text(fallback)


def _clean_origin(value: str) -> str:
    value = _clean_text(value)
    if not value:
        return ""
    parts = []
    for part in re.split(r"[,;/|]", value):
        part = part.strip()
        if not part:
            continue
        part = re.sub(r"^[a-z]{2}:", "", part, flags=re.I)
        part = part.replace("-", " ")
        part = re.sub(r"\b(made|manufactured|produced|packed)\s+(in|at)\b", "", part, flags=re.I).strip()
        part = part.title() if part.islower() else part
        if part and part not in parts:
            parts.append(part)
    return ", ".join(parts)


def _candidate_summary(candidates: Sequence[ProductCandidate]) -> str:
    bits = []
    for c in candidates:
        status = "found" if c.found else f"not found ({c.error})" if c.error else "not found"
        bits.append(f"{c.source}: {status}")
    return "; ".join(bits)


def _source_urls(candidates: Sequence[ProductCandidate]) -> str:
    urls = []
    for c in candidates:
        if c.found and c.source_url:
            item = f"{c.source}: {c.source_url}"
            if item not in urls:
                urls.append(item)
    return " | ".join(urls)


def _candidate_json(candidates: Sequence[ProductCandidate]) -> str:
    slim = []
    for c in candidates:
        d = c.to_dict()
        d.pop("raw", None)
        slim.append(d)
    return json.dumps(slim, ensure_ascii=False)


def _lookup_all(barcode: str, providers: Sequence[ProductProvider]) -> List[ProductCandidate]:
    candidates: List[ProductCandidate] = []
    variants = [barcode]
    upc_variant = strip_leading_zero_upc_variant(barcode)
    if upc_variant:
        variants.append(upc_variant)
    for provider in providers:
        candidate = provider.lookup(variants[0])
        if (not candidate.found) and len(variants) > 1:
            second = provider.lookup(variants[1])
            if second.found:
                candidate = second
                candidate.barcode = barcode
        candidates.append(candidate)
    return candidates


def enrich_one(
    input_barcode: object,
    input_name: object = "",
    providers: Sequence[ProductProvider] = (),
    family_rules: Optional[object] = None,
) -> EnrichedProduct:
    original = str(input_barcode or "").strip()
    commercial_name = _clean_text(input_name)
    cleaned = digits_only(original)
    valid = is_valid_gtin(cleaned)
    product = EnrichedProduct(
        input_barcode=original,
        input_name=commercial_name,
        cleaned_barcode=cleaned,
        gtin14=normalize_gtin14(cleaned),
        gtin_type=gtin_type(cleaned),
        valid_gtin=valid,
    )
    warnings: List[str] = []
    candidates: List[ProductCandidate] = []
    if not valid:
        warnings.append("Invalid or unsupported barcode/check digit.")
        naming = apply_naming_convention(commercial_name, "", "", "", family_rules)
        product.source_product_name = commercial_name
        product.enhanced_product_name = naming["enhanced_name"]
        product.product_name = product.enhanced_product_name
        product.family = naming["family"]
        product.naming_convention_applied = naming["naming_convention"]
        product.warnings = " | ".join(warnings)
        product.confidence = calculate_confidence(product, candidates)
        product.review_status = review_status(product.confidence, valid)
        return product

    candidates = _lookup_all(cleaned, providers) if providers else []
    found = [c for c in candidates if c.found]
    if not found:
        warnings.append("No external source returned product data.")

    best_name = _best_value(found, "product_name", commercial_name)
    brand = strip_field_label(_best_value(found, "brand"))
    manufacturer = _best_value(found, "manufacturer")
    category = _best_value(found, "category")

    uom_inputs: List[str] = []
    for c in sorted(found, key=_rank):
        uom_inputs.extend([c.quantity_raw, c.size_raw, c.product_name, c.description])
    uom_inputs.append(commercial_name)
    uom = combine_uom_sources(*uom_inputs)

    image_candidate = _best_candidate(found, "image_url")
    origin_candidate = _best_candidate(found, "country_of_origin_raw")

    product.brand = brand
    product.manufacturer = manufacturer
    product.category = category
    product.display_size = uom.display_size
    product.pack_count = uom.pack_count
    product.net_content_value = uom.net_content_value
    product.net_content_unit = uom.net_content_unit
    product.total_content_value = uom.total_content_value
    product.total_content_unit = uom.total_content_unit
    product.price_comparison_unit = uom.price_comparison_unit
    product.country_of_origin = _clean_origin(origin_candidate.country_of_origin_raw) if origin_candidate else ""
    product.country_origin_source_url = origin_candidate.source_url if origin_candidate else ""
    product.image_url = image_candidate.image_url if image_candidate else ""
    product.image_source_url = image_candidate.source_url if image_candidate else ""
    product.image_rights_note = image_candidate.image_rights_note if image_candidate else ""
    product.source_summary = _candidate_summary(candidates)
    product.source_urls = _source_urls(candidates)
    product.source_candidates_json = _candidate_json(candidates)
    product.source_product_name = best_name

    naming = apply_naming_convention(best_name or commercial_name, brand, category, product.display_size, family_rules)
    product.enhanced_product_name = naming["enhanced_name"]
    product.product_name = product.enhanced_product_name
    product.family = naming["family"]
    product.naming_convention_applied = naming["naming_convention"]

    if not product.product_name:
        warnings.append("Product name not found.")
    if not product.display_size:
        warnings.append("UOM/size not detected.")
    if not product.country_of_origin:
        warnings.append("Origin not found; not inferred from barcode prefix.")
    if product.image_url and product.image_rights_note:
        warnings.append("Image rights need verification before publishing.")
    if not product.image_url:
        warnings.append("Image not found.")

    product.warnings = " | ".join(warnings)
    product.confidence = calculate_confidence(product, candidates)
    product.review_status = review_status(product.confidence, valid)
    # Providers were queried but every one returned nothing — distinguish from
    # "barcode valid but no providers configured" (INSUFFICIENT_DATA).
    if valid and candidates and not found:
        product.review_status = "NOT_FOUND"
    return product


def enrich_dataframe(
    df: pd.DataFrame,
    providers: Sequence[ProductProvider],
    barcode_col: str = "barcode",
    name_col: str = "commercial_name",
    limit: Optional[int] = None,
    family_rules: Optional[object] = None,
) -> pd.DataFrame:
    rows = []
    work = df.copy()
    if limit:
        work = work.head(limit)
    for _, row in work.iterrows():
        enriched = enrich_one(row.get(barcode_col, ""), row.get(name_col, ""), providers, family_rules=family_rules)
        rows.append(enriched.to_dict())
    return pd.DataFrame(rows)


def detect_columns(df: pd.DataFrame) -> Tuple[str, str]:
    cols = list(df.columns)
    normalized = {str(c).strip().lower(): c for c in cols}
    barcode_candidates = ["barcode", "bar code", "ean", "upc", "gtin", "sku_barcode", "item barcode"]
    name_candidates = ["commercial_name", "name", "product name", "item name", "description", "product_description"]
    barcode_col = ""
    name_col = ""
    for candidate in barcode_candidates:
        if candidate in normalized:
            barcode_col = normalized[candidate]
            break
    if not barcode_col:
        barcode_col = cols[0] if cols else "barcode"
    for candidate in name_candidates:
        if candidate in normalized:
            name_col = normalized[candidate]
            break
    if not name_col:
        name_col = cols[1] if len(cols) > 1 else barcode_col
    return barcode_col, name_col
