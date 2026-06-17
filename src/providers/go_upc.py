from __future__ import annotations

from typing import Any, Dict, List

from .base import ProductProvider, ProviderConfig
from ..models import ProductCandidate


class GoUPCProvider(ProductProvider):
    name = "Go-UPC"

    def __init__(self, config: ProviderConfig | None = None, endpoint: str = "https://go-upc.com/api/v1/code"):
        super().__init__(config)
        self.endpoint = endpoint.rstrip("/")

    def lookup(self, barcode: str) -> ProductCandidate:
        if not self.config.api_key:
            return self.not_found(barcode, "missing_GOUPC_API_KEY")

        headers = {"Authorization": f"Bearer {self.config.api_key}"}
        data = self._get_json(f"{self.endpoint}/{barcode}", headers=headers)
        if data.get("_error"):
            return self.not_found(barcode, data.get("_error", "error"))

        product: Dict[str, Any] = data.get("product") or {}
        if not product:
            return self.not_found(barcode)

        specs = product.get("specs") or []
        spec_texts = []
        if isinstance(specs, list):
            for row in specs:
                if isinstance(row, list) and len(row) >= 2:
                    spec_texts.append(f"{row[0]}: {row[1]}")
        image = product.get("imageUrl") or ""
        images = [image] if image else []

        return ProductCandidate(
            source=self.name,
            barcode=barcode,
            found=True,
            product_name=product.get("name") or "",
            brand=product.get("brand") or "",
            manufacturer=product.get("manufacturer") or "",
            quantity_raw=product.get("size") or "",
            size_raw=product.get("size") or " ".join(spec_texts),
            category=product.get("category") or " > ".join(product.get("categoryPath") or []),
            description=product.get("description") or "",
            ingredients=", ".join(product.get("ingredients") or []) if isinstance(product.get("ingredients"), list) else str(product.get("ingredients") or ""),
            image_url=image,
            image_urls=images,
            image_rights_note="Go-UPC image: check provider terms/supplier approval before publishing.",
            source_url=data.get("barcodeUrl") or f"https://go-upc.com/search?q={barcode}",
            raw=product,
        )
