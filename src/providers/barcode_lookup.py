from __future__ import annotations

from typing import Any, Dict, List

from .base import ProductProvider, ProviderConfig
from ..models import ProductCandidate


class BarcodeLookupProvider(ProductProvider):
    name = "Barcode Lookup"

    def __init__(self, config: ProviderConfig | None = None, endpoint: str = "https://api.barcodelookup.com/v3/products"):
        super().__init__(config)
        self.endpoint = endpoint

    def lookup(self, barcode: str) -> ProductCandidate:
        if not self.config.api_key:
            return self.not_found(barcode, "missing_BARCODELOOKUP_API_KEY")

        data = self._get_json(self.endpoint, params={"barcode": barcode, "formatted": "y", "key": self.config.api_key})
        if data.get("_error"):
            return self.not_found(barcode, data.get("_error", "error"))

        products: List[Dict[str, Any]] = data.get("products") or []
        if not products:
            return self.not_found(barcode)
        product = products[0]
        images = product.get("images") or []
        if isinstance(images, str):
            images = [images]

        return ProductCandidate(
            source=self.name,
            barcode=barcode,
            found=True,
            product_name=product.get("title") or product.get("product_name") or "",
            brand=product.get("brand") or "",
            manufacturer=product.get("manufacturer") or "",
            quantity_raw=product.get("size") or product.get("weight") or "",
            size_raw=product.get("size") or product.get("weight") or "",
            category=product.get("category") or "",
            description=product.get("description") or "",
            ingredients=product.get("ingredients") or "",
            image_url=images[0] if images else "",
            image_urls=images,
            image_rights_note="Barcode Lookup image: check provider terms/supplier approval before publishing.",
            source_url="https://www.barcodelookup.com/" + barcode,
            raw=product,
        )
