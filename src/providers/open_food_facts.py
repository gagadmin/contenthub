from __future__ import annotations

from typing import Any, Dict, List

from .base import ProductProvider, ProviderConfig
from ..models import ProductCandidate

OFF_FIELDS = ",".join([
    "code",
    "product_name",
    "product_name_en",
    "generic_name",
    "brands",
    "quantity",
    "product_quantity",
    "product_quantity_unit",
    "countries",
    "origins",
    "manufacturing_places",
    "categories",
    "categories_tags",
    "image_url",
    "image_front_url",
    "ingredients_text",
    "labels",
    "stores",
])


class OpenFoodFactsProvider(ProductProvider):
    name = "Open Food Facts"

    def __init__(self, config: ProviderConfig | None = None, endpoint: str = "https://world.openfoodfacts.org/api/v2/product"):
        super().__init__(config)
        self.endpoint = endpoint.rstrip("/")

    def lookup(self, barcode: str) -> ProductCandidate:
        url = f"{self.endpoint}/{barcode}.json"
        data = self._get_json(url, params={"fields": OFF_FIELDS})
        if data.get("_error"):
            return self.not_found(barcode, data.get("_error", "error"))

        product: Dict[str, Any] = data.get("product") or {}
        status = data.get("status")
        if not product or status in {0, "0", "not_found"}:
            return self.not_found(barcode)

        product_name = product.get("product_name_en") or product.get("product_name") or product.get("generic_name") or ""
        quantity_raw = product.get("quantity") or ""
        pq = product.get("product_quantity")
        pqu = product.get("product_quantity_unit")
        if not quantity_raw and pq and pqu:
            quantity_raw = f"{pq}{pqu}"

        image_urls: List[str] = []
        for key in ("image_front_url", "image_url"):
            if product.get(key) and product.get(key) not in image_urls:
                image_urls.append(product.get(key))

        return ProductCandidate(
            source=self.name,
            barcode=barcode,
            found=True,
            product_name=product_name,
            brand=product.get("brands") or "",
            quantity_raw=quantity_raw,
            size_raw=quantity_raw,
            category=product.get("categories") or ", ".join(product.get("categories_tags") or []),
            ingredients=product.get("ingredients_text") or "",
            country_of_origin_raw=product.get("origins") or product.get("manufacturing_places") or "",
            countries_sold_raw=product.get("countries") or "",
            image_url=image_urls[0] if image_urls else "",
            image_urls=image_urls,
            image_rights_note="Open Food Facts image: CC BY-SA; verify packaging artwork/trademark usage before publishing.",
            source_url=f"https://world.openfoodfacts.org/product/{barcode}",
            raw=product,
        )
