from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional


@dataclass
class UOMParseResult:
    raw_text: str = ""
    display_size: str = ""
    pack_count: Optional[int] = None
    net_content_value: Optional[float] = None
    net_content_unit: str = ""
    total_content_value: Optional[float] = None
    total_content_unit: str = ""
    price_comparison_unit: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ProductCandidate:
    source: str
    barcode: str
    found: bool = False
    product_name: str = ""
    brand: str = ""
    manufacturer: str = ""
    quantity_raw: str = ""
    size_raw: str = ""
    category: str = ""
    description: str = ""
    ingredients: str = ""
    country_of_origin_raw: str = ""
    countries_sold_raw: str = ""
    image_url: str = ""
    image_urls: List[str] = field(default_factory=list)
    image_rights_note: str = ""
    source_url: str = ""
    error: str = ""
    raw: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class EnrichedProduct:
    input_barcode: str
    input_name: str = ""
    cleaned_barcode: str = ""
    gtin14: str = ""
    gtin_type: str = ""
    valid_gtin: bool = False
    product_name: str = ""
    enhanced_product_name: str = ""
    source_product_name: str = ""
    family: str = ""
    naming_convention_applied: str = ""
    brand: str = ""
    manufacturer: str = ""
    category: str = ""
    selling_uom: str = "EA"
    display_size: str = ""
    pack_count: Optional[int] = None
    net_content_value: Optional[float] = None
    net_content_unit: str = ""
    total_content_value: Optional[float] = None
    total_content_unit: str = ""
    price_comparison_unit: str = ""
    country_of_origin: str = ""
    image_url: str = ""
    image_source_url: str = ""
    image_rights_note: str = ""
    country_origin_source_url: str = ""
    source_summary: str = ""
    source_urls: str = ""
    confidence: int = 0
    review_status: str = ""
    warnings: str = ""
    source_candidates_json: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
