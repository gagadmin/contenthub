from __future__ import annotations

import re
from typing import Any, Dict, Iterable, Optional

import pandas as pd

from ..barcode_utils import digits_only, normalize_gtin14
from ..models import ProductCandidate
from .base import ProductProvider, ProviderConfig


def _clean(value: object) -> str:
    text = str(value or "").replace("\u00a0", " ").strip()
    return re.sub(r"\s+", " ", text)


def _first_value(row: Dict[str, Any], *names: str) -> str:
    for name in names:
        key = name.lower().strip()
        if key in row:
            value = _clean(row.get(key, ""))
            if value:
                return value
    return ""


class LocalCatalogProvider(ProductProvider):
    """
    Offline provider for your approved/internal catalog.

    Accepts a pandas DataFrame with flexible column names. Matching is performed
    on cleaned numeric barcode and normalized GTIN-14 when available.
    """

    name = "Local catalog"

    def __init__(self, catalog_df: Optional[pd.DataFrame] = None, config: Optional[ProviderConfig] = None):
        super().__init__(config)
        self._records: Dict[str, Dict[str, Any]] = {}
        if catalog_df is not None and not catalog_df.empty:
            self.load_dataframe(catalog_df)

    def load_dataframe(self, catalog_df: pd.DataFrame) -> None:
        self._records = {}
        df = catalog_df.copy().fillna("")
        normalized_cols = {col: str(col).strip().lower() for col in df.columns}
        df = df.rename(columns=normalized_cols)

        barcode_columns = [
            "barcode", "bar code", "ean", "upc", "gtin", "item barcode",
            "sku_barcode", "barcode number", "gtin14", "gtin_14"
        ]
        available_barcode_cols = [col for col in barcode_columns if col in df.columns]
        if not available_barcode_cols:
            return

        for _, row in df.iterrows():
            row_dict = {str(k).lower().strip(): v for k, v in row.to_dict().items()}
            raw_barcode = ""
            for col in available_barcode_cols:
                raw_barcode = digits_only(row_dict.get(col, ""))
                if raw_barcode:
                    break
            if not raw_barcode:
                continue
            gtin14 = normalize_gtin14(raw_barcode)
            row_dict["_cleaned_barcode"] = raw_barcode
            row_dict["_gtin14"] = gtin14
            self._records[raw_barcode] = row_dict
            if gtin14:
                self._records[gtin14] = row_dict

    def lookup(self, barcode: str) -> ProductCandidate:
        cleaned = digits_only(barcode)
        gtin14 = normalize_gtin14(cleaned)
        row = self._records.get(cleaned) or (self._records.get(gtin14) if gtin14 else None)
        if not row:
            return self.not_found(barcode, "not_found_in_local_catalog")

        product_name = _first_value(row, "product_name", "final_name", "approved_name", "name", "item_name", "title", "description", "commercial_name")
        brand = _first_value(row, "brand", "brand_name")
        manufacturer = _first_value(row, "manufacturer", "manufacturer_name", "supplier", "vendor")
        quantity = _first_value(row, "quantity", "size", "display_size", "net_content", "uom", "unit", "pack_size")
        category = _first_value(row, "category", "category_name", "department", "class", "subclass")
        origin = _first_value(row, "country_of_origin", "origin", "country origin", "made_in", "manufacturing_country", "coo")
        image_url = _first_value(row, "image_url", "image", "image link", "image_link", "photo_url")
        source_url = _first_value(row, "source_url", "url", "product_url")

        return ProductCandidate(
            source=self.name,
            barcode=barcode,
            found=True,
            product_name=product_name,
            brand=brand,
            manufacturer=manufacturer,
            quantity_raw=quantity,
            size_raw=quantity,
            category=category,
            description=_first_value(row, "description", "long_description", "short_description"),
            country_of_origin_raw=origin,
            image_url=image_url,
            image_urls=[image_url] if image_url else [],
            image_rights_note="Internal/local catalog image. Verify your company has usage rights before publishing." if image_url else "",
            source_url=source_url,
            raw={k: _clean(v) for k, v in row.items() if not str(k).startswith("_")},
        )
