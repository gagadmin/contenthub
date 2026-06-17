from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Dict, Optional

import requests

from ..models import ProductCandidate


@dataclass
class ProviderConfig:
    timeout_seconds: int = 20
    user_agent: str = "GrandContentHub/3.0 (contact@example.com)"
    api_key: str = ""
    enabled: bool = True
    min_delay_seconds: float = 0.0


class ProductProvider:
    name = "Base"

    def __init__(self, config: Optional[ProviderConfig] = None):
        self.config = config or ProviderConfig()
        self._last_call_at = 0.0

    def lookup(self, barcode: str) -> ProductCandidate:
        raise NotImplementedError

    def _headers(self) -> Dict[str, str]:
        return {
            "User-Agent": self.config.user_agent,
            "Accept": "application/json",
        }

    def _respect_delay(self) -> None:
        if self.config.min_delay_seconds <= 0:
            return
        elapsed = time.monotonic() - self._last_call_at
        wait_for = self.config.min_delay_seconds - elapsed
        if wait_for > 0:
            time.sleep(wait_for)

    def _get_json(self, url: str, *, params: Optional[Dict[str, Any]] = None, headers: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        self._respect_delay()
        merged_headers = self._headers()
        if headers:
            merged_headers.update(headers)
        try:
            response = requests.get(url, params=params, headers=merged_headers, timeout=self.config.timeout_seconds)
            self._last_call_at = time.monotonic()
            if response.status_code == 404:
                return {"_http_status": 404, "_error": "not_found"}
            if response.status_code == 429:
                return {"_http_status": 429, "_error": "rate_limited"}
            if response.status_code >= 400:
                return {"_http_status": response.status_code, "_error": response.text[:300]}
            return response.json()
        except requests.RequestException as exc:
            return {"_error": f"request_error: {exc}"}
        except ValueError as exc:
            return {"_error": f"json_error: {exc}"}

    def not_found(self, barcode: str, error: str = "not_found") -> ProductCandidate:
        return ProductCandidate(source=self.name, barcode=barcode, found=False, error=error)
