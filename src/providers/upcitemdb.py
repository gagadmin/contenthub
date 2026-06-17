from __future__ import annotations

from typing import Any, Dict, List

from .base import ProductProvider, ProviderConfig
from ..models import ProductCandidate


class UPCItemDBProvider(ProductProvider):
    name = "UPCitemdb"

    def __init__(
        self,
        config: ProviderConfig | None = None,
        endpoint: str = "https://api.upcitemdb.com/prod/trial/lookup",
    ):
        super().__init__(config)
        self.endpoint = endpoint

    def lookup(self, barcode: str) -> ProductCandidate:
        headers = {}
        # UPCitemdb paid plans use user_key authentication. The trial endpoint works without a key.
        if self.config.api_key:
            headers["user_key"] = self.config.api_key

        data = self._get_json(self.endpoint, params={"upc": barcode}, headers=headers)
        if data.get("_error"):
            return self.not_found(barcode, data.get("_error", "error"))
        if str(data.get("code", "")).upper() not in {"OK", "SUCCESS"}:
            return self.not_found(barcode, data.get("message") or data.get("code") or "not_found")

        items: List[Dict[str, Any]] = data.get("items") or []
        if not items:
            return self.not_found(barcode)
        item = items[0]
        images = item.get("images") or []

        return ProductCandidate(
            source=self.name,
            barcode=barcode,
            found=True,
            product_name=item.get("title") or "",
            brand=item.get("brand") or "",
            manufacturer=item.get("manufacturer") or "",
            quantity_raw=item.get("size") or item.get("weight") or "",
            size_raw=item.get("size") or item.get("dimension") or item.get("weight") or "",
            category=item.get("category") or "",
            description=item.get("description") or "",
            image_url=images[0] if images else "",
            image_urls=images,
            image_rights_note="UPCitemdb image: check provider terms/supplier approval before publishing.",
            source_url=f"https://www.upcitemdb.com/upc/{barcode}",
            raw=item,
        )
