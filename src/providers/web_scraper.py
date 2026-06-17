from __future__ import annotations

import json
import re
from html import unescape
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple
from urllib.parse import parse_qs, unquote, urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from ..models import ProductCandidate
from ..uom import parse_uom
from ..families import strip_field_label
from .base import ProductProvider, ProviderConfig

# Bypass broken system/corporate HTTP proxies that block outbound enrichment calls.
_HTTP = requests.Session()
_HTTP.trust_env = False

DEFAULT_SCRAPE_DOMAINS = "gcc.luluhypermarket.com,www.carrefouruae.com"

PRODUCT_TYPE_NAMES = {"product", "schema:product"}
BLOCKED_EXTENSIONS = (".pdf", ".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".zip")
DEFAULT_BLOCKED_DOMAINS = {
    "facebook.com", "instagram.com", "tiktok.com", "youtube.com", "linkedin.com", "twitter.com", "x.com",
    "pinterest.com", "reddit.com", "whatsapp.com", "google.com", "bing.com", "duckduckgo.com",
}
CATALOG_DOMAINS = {
    "world.openfoodfacts.org",
    "openfoodfacts.org",
    "www.upcitemdb.com",
    "upcitemdb.com",
    "www.barcodelookup.com",
    "barcodelookup.com",
}
DIRECT_CATALOG_URLS = (
    "https://world.openfoodfacts.org/product/{barcode}",
    "https://www.upcitemdb.com/upc/{barcode}",
    "https://www.barcodelookup.com/{barcode}",
)
ORIGIN_PATTERNS = [
    re.compile(r"country\s+of\s+origin\s*[:\-–]?\s*([A-Za-z][A-Za-z\s,&.'()/-]{1,80})", re.I),
    re.compile(r"origin\s*[:\-–]?\s*([A-Za-z][A-Za-z\s,&.'()/-]{1,70})", re.I),
    re.compile(r"made\s+in\s+([A-Za-z][A-Za-z\s,&.'()/-]{1,60})", re.I),
    re.compile(r"manufactured\s+in\s+([A-Za-z][A-Za-z\s,&.'()/-]{1,60})", re.I),
    re.compile(r"product\s+of\s+([A-Za-z][A-Za-z\s,&.'()/-]{1,60})", re.I),
]
STOP_AFTER_ORIGIN = re.compile(
    r"\b(?:ingredients|nutrition|storage|brand|manufacturer|imported|packed|distributed|barcode|sku|ean|upc|net\s+weight|description|category|allergen|price|vat)\b",
    re.I,
)


def _clean(value: object) -> str:
    text = str(value or "").replace("\u00a0", " ").strip()
    text = re.sub(r"\s+", " ", text)
    return text


def _domain(url: str) -> str:
    host = urlparse(url).netloc.lower()
    return host[4:] if host.startswith("www.") else host


def _is_catalog_url(url: str) -> bool:
    host = _domain(url)
    return any(host == d or host.endswith("." + d) for d in CATALOG_DOMAINS)


def _allowed_domain(url: str, allowed_domains: Sequence[str], blocked_domains: Sequence[str]) -> bool:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        return False
    if parsed.path.lower().endswith(BLOCKED_EXTENSIONS):
        return False
    host = _domain(url)
    if any(host == d or host.endswith("." + d) for d in blocked_domains if d):
        return False
    if not allowed_domains:
        return True
    return any(host == d or host.endswith("." + d) for d in allowed_domains if d)


def _decode_ddg_url(href: str) -> str:
    href = unescape(href or "")
    if not href:
        return ""
    parsed = urlparse(href)
    if "duckduckgo" in parsed.netloc and parsed.path.startswith("/l/"):
        qs = parse_qs(parsed.query)
        if qs.get("uddg"):
            return unquote(qs["uddg"][0])
    if href.startswith("//"):
        return "https:" + href
    return href


def _json_loads_loose(text: str) -> Any:
    text = (text or "").strip()
    if not text:
        return None
    for candidate in (text, unescape(text)):
        try:
            return json.loads(candidate)
        except Exception:
            pass
    return None


def _iter_jsonld_objects(data: Any) -> Iterable[Dict[str, Any]]:
    if isinstance(data, dict):
        if "@graph" in data and isinstance(data["@graph"], list):
            for item in data["@graph"]:
                yield from _iter_jsonld_objects(item)
        yield data
    elif isinstance(data, list):
        for item in data:
            yield from _iter_jsonld_objects(item)


def _is_product_jsonld(obj: Dict[str, Any]) -> bool:
    typ = obj.get("@type") or obj.get("type") or ""
    types = {str(t).lower() for t in typ} if isinstance(typ, list) else {str(typ).lower()}
    return bool(types & PRODUCT_TYPE_NAMES)


def _extract_brand(value: Any) -> str:
    if isinstance(value, dict):
        return _clean(value.get("name") or value.get("@id") or "")
    if isinstance(value, list):
        return _clean(", ".join(_extract_brand(v) for v in value if _extract_brand(v)))
    return _clean(value)


def _extract_image(value: Any, base_url: str) -> List[str]:
    images: List[str] = []
    if isinstance(value, str):
        if value.strip():
            images.append(urljoin(base_url, value.strip()))
    elif isinstance(value, dict):
        for key in ("url", "contentUrl", "thumbnailUrl"):
            if value.get(key):
                images.extend(_extract_image(value.get(key), base_url))
    elif isinstance(value, list):
        for item in value:
            images.extend(_extract_image(item, base_url))
    out: List[str] = []
    for img in images:
        if img and img not in out:
            out.append(img)
    return out


def _jsonld_gtin_matches(obj: Dict[str, Any], barcode: str) -> bool:
    for key in ("gtin", "gtin8", "gtin12", "gtin13", "gtin14", "upc", "sku", "mpn"):
        value = str(obj.get(key) or "")
        digits = re.sub(r"\D", "", value)
        if digits and (digits == barcode or digits.endswith(barcode) or barcode.endswith(digits)):
            return True
    return False


def _extract_origin(text: str) -> str:
    text = _clean(text)
    if not text:
        return ""
    for pattern in ORIGIN_PATTERNS:
        match = pattern.search(text)
        if not match:
            continue
        origin = _clean(match.group(1))
        origin = STOP_AFTER_ORIGIN.split(origin)[0]
        origin = re.split(r"[|•<>\n\r]", origin)[0]
        origin = origin.strip(" .,:;-/()")
        words = origin.split()
        if len(words) > 8:
            origin = " ".join(words[:8])
        if origin:
            return origin
    return ""


def _extract_from_jsonld(soup: BeautifulSoup, page_url: str, barcode: str) -> Dict[str, Any]:
    product_objects: List[Dict[str, Any]] = []
    breadcrumb_names: List[str] = []
    for script in soup.find_all("script", attrs={"type": re.compile("ld\\+json", re.I)}):
        data = _json_loads_loose(script.string or script.get_text(" "))
        for obj in _iter_jsonld_objects(data):
            if not isinstance(obj, dict):
                continue
            typ = obj.get("@type") or obj.get("type") or ""
            typ_lower = ",".join(typ).lower() if isinstance(typ, list) else str(typ).lower()
            if "breadcrumb" in typ_lower:
                items = obj.get("itemListElement") or []
                if isinstance(items, list):
                    for item in items:
                        if isinstance(item, dict):
                            name = item.get("name") or ""
                            nested_item = item.get("item")
                            if not name and isinstance(nested_item, dict):
                                name = nested_item.get("name") or ""
                            if name:
                                breadcrumb_names.append(_clean(name))
            if _is_product_jsonld(obj):
                product_objects.append(obj)
    if not product_objects:
        return {}
    product = next((obj for obj in product_objects if _jsonld_gtin_matches(obj, barcode)), product_objects[0])
    images = _extract_image(product.get("image"), page_url)
    additional_properties = product.get("additionalProperty") or []
    props_text = ""
    if isinstance(additional_properties, list):
        bits = []
        for prop in additional_properties:
            if isinstance(prop, dict):
                bits.append(f"{prop.get('name', '')}: {prop.get('value', '')}")
        props_text = " | ".join(bits)
    origin = _clean(product.get("countryOfOrigin") or product.get("country_of_origin") or "")
    if not origin and props_text:
        origin = _extract_origin(props_text)
    description = _clean(product.get("description") or "")
    parsed = parse_uom(" ".join([_clean(product.get("name")), description, props_text]))
    return {
        "name": _clean(product.get("name") or product.get("title") or ""),
        "brand": _extract_brand(product.get("brand") or product.get("manufacturer")),
        "manufacturer": _extract_brand(product.get("manufacturer")),
        "description": description,
        "category": _clean(product.get("category") or " > ".join(breadcrumb_names)),
        "image_urls": images,
        "country_of_origin": origin,
        "quantity": parsed.display_size,
        "jsonld_gtin_match": _jsonld_gtin_matches(product, barcode),
        "raw_jsonld": {k: product.get(k) for k in ("@type", "name", "brand", "manufacturer", "category", "gtin", "gtin8", "gtin12", "gtin13", "gtin14", "sku", "mpn")},
    }


def _meta(soup: BeautifulSoup, *names: str) -> str:
    for name in names:
        tag = soup.find("meta", attrs={"property": name}) or soup.find("meta", attrs={"name": name})
        if tag and tag.get("content"):
            return _clean(tag["content"])
    return ""


def _meta_image(soup: BeautifulSoup, page_url: str) -> str:
    image = _meta(soup, "og:image", "twitter:image", "image")
    return urljoin(page_url, image) if image else ""


def _is_product_image_url(url: str) -> bool:
    if not url:
        return False
    low = url.lower()
    blocked = ("logo", "/icons/", "placeholder", "pixel.gif", "spacer", "avatar", "favicon", "social-media-preview")
    return not any(token in low for token in blocked)


def _normalize_image_url(url: str, base_url: str = "") -> str:
    url = urljoin(base_url, _clean(url))
    if not url:
        return ""
    if "images.openfoodfacts.org/images/products" in url and not re.search(r"\.(jpg|jpeg|png|webp)(?:\?|$)", url, re.I):
        url = f"{url}.jpg"
    return url


def _extract_openfoodfacts_images(soup: BeautifulSoup, page_url: str) -> List[str]:
    images: List[str] = []
    for img in soup.find_all("img", src=True):
        src = _normalize_image_url(img.get("src", ""), page_url)
        if not src or not _is_product_image_url(src):
            continue
        if "/images/products/" not in src:
            continue
        if src not in images:
            if "front" in src.lower():
                images.insert(0, src)
            else:
                images.append(src)
    return images


def _extract_openfoodfacts(soup: BeautifulSoup, page_url: str, barcode: str) -> Dict[str, Any]:
    title = strip_field_label(_meta(soup, "og:title", "twitter:title") or _clean(soup.find("h1").get_text(" ") if soup.find("h1") else ""))
    description = _meta(soup, "og:description", "description", "twitter:description")
    brand = ""
    for selector in ("#field_brands", ".field_brands"):
        tag = soup.select_one(selector)
        if tag:
            brand = strip_field_label(tag.get_text(" "))
            if brand:
                break
    if not brand:
        for tag in soup.find_all("a", href=True):
            href = tag.get("href", "")
            if "/brand/" in href or "/brands/" in href:
                brand = strip_field_label(tag.get_text(" "))
                if brand:
                    break
    image_urls = _extract_openfoodfacts_images(soup, page_url)
    meta_image = _normalize_image_url(_meta_image(soup, page_url), page_url)
    if meta_image and _is_product_image_url(meta_image) and meta_image not in image_urls:
        image_urls.append(meta_image)
    quantity = ""
    for selector in ("#field_quantity", ".field_quantity"):
        tag = soup.select_one(selector)
        if tag:
            quantity = _clean(tag.get_text(" "))
            if quantity:
                break
    if not quantity:
        quantity = parse_uom(" ".join([title, description])).display_size
    visible_text = _clean(soup.get_text(" "))
    origin = _extract_origin(visible_text[:20000])
    for label in soup.find_all(["dt", "th", "span", "div"]):
        label_text = _clean(label.get_text(" "))
        if label_text.lower() in {"origins", "manufacturing or processing places", "countries where sold"}:
            sibling = label.find_next(["dd", "td", "span", "div"])
            if sibling:
                origin = _clean(sibling.get_text(" ")) or origin
                if origin:
                    break
    return {
        "name": title,
        "brand": brand,
        "description": description,
        "category": "",
        "image_urls": image_urls,
        "country_of_origin": origin,
        "quantity": quantity,
        "jsonld_gtin_match": barcode in re.sub(r"\D", "", visible_text),
    }


def _extract_page_candidate(page_url: str, html: str, barcode: str) -> ProductCandidate:
    soup = BeautifulSoup(html, "html.parser")
    jsonld = _extract_from_jsonld(soup, page_url, barcode)
    if "openfoodfacts.org" in page_url:
        off = _extract_openfoodfacts(soup, page_url, barcode)
        jsonld = {**off, **{k: v for k, v in jsonld.items() if v}}
    title = _meta(soup, "og:title", "twitter:title") or _clean(soup.title.string if soup.title else "")
    description = jsonld.get("description") or _meta(soup, "og:description", "description", "twitter:description")
    image_urls = list(jsonld.get("image_urls") or [])
    meta_img = _normalize_image_url(_meta_image(soup, page_url), page_url)
    if meta_img and _is_product_image_url(meta_img) and meta_img not in image_urls:
        image_urls.append(meta_img)
    image_urls = [url for url in image_urls if _is_product_image_url(url)]
    for tag in soup(["script", "style", "noscript", "svg"]):
        tag.decompose()
    visible_text = _clean(soup.get_text(" "))
    name = jsonld.get("name") or title
    origin = jsonld.get("country_of_origin") or _extract_origin(visible_text[:20000])
    quantity = jsonld.get("quantity") or parse_uom(" ".join([name, description, visible_text[:2000]])).display_size
    barcode_digits = re.sub(r"\D", "", visible_text + " " + page_url)
    barcode_match = barcode in barcode_digits or jsonld.get("jsonld_gtin_match", False)
    has_product_page = bool(jsonld.get("name") or jsonld.get("brand") or description)
    if not name or (not barcode_match and not has_product_page and not image_urls):
        return ProductCandidate(source="Internet Scraper", barcode=barcode, found=False, error="no_product_evidence", source_url=page_url)
    return ProductCandidate(
        source="Internet Scraper",
        barcode=barcode,
        found=True,
        product_name=_clean(re.sub(r"\s*[|–—-]\s*Buy.*$", "", strip_field_label(name), flags=re.I)),
        brand=strip_field_label(jsonld.get("brand") or ""),
        manufacturer=jsonld.get("manufacturer") or "",
        quantity_raw=quantity or "",
        size_raw=quantity or "",
        category=jsonld.get("category") or "",
        description=description or "",
        country_of_origin_raw=origin or "",
        image_url=image_urls[0] if image_urls else "",
        image_urls=image_urls,
        image_rights_note="Internet scraped image. Do not publish unless supplier/source usage rights are approved.",
        source_url=page_url,
        raw={"title": title, "jsonld": jsonld.get("raw_jsonld", {}), "barcode_match": bool(barcode_match)},
    )


class InternetScraperProvider(ProductProvider):
    name = "Internet Scraper"

    def __init__(
        self,
        config: Optional[ProviderConfig] = None,
        *,
        max_search_results: int = 6,
        max_pages_to_scrape: int = 3,
        allowed_domains: Optional[Sequence[str]] = None,
        blocked_domains: Optional[Sequence[str]] = None,
        extra_query_terms: str = "product grocery",
    ):
        super().__init__(config)
        self.max_search_results = max(1, int(max_search_results))
        self.max_pages_to_scrape = max(1, int(max_pages_to_scrape))
        self.allowed_domains = [d.strip().lower().replace("www.", "") for d in (allowed_domains or []) if d.strip()]
        blocked = set(DEFAULT_BLOCKED_DOMAINS)
        blocked.update(d.strip().lower().replace("www.", "") for d in (blocked_domains or []) if d.strip())
        self.blocked_domains = sorted(blocked)
        self.extra_query_terms = extra_query_terms

    def _get_html(self, url: str, *, params: Optional[Dict[str, Any]] = None) -> Tuple[str, str]:
        self._respect_delay()
        headers = {
            "User-Agent": self.config.user_agent,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        }
        try:
            response = _HTTP.get(url, params=params, headers=headers, timeout=self.config.timeout_seconds, allow_redirects=True)
            self._last_call_at = __import__("time").monotonic()
            content_type = response.headers.get("content-type", "").lower()
            if response.status_code >= 400:
                if response.status_code in {404, 410} and "html" in content_type and len(response.text) > 500:
                    return response.text, ""
                return "", f"HTTP {response.status_code}"
            if "html" not in content_type and response.text.strip().startswith("{"):
                return "", "non_html_response"
            return response.text, ""
        except requests.RequestException as exc:
            return "", f"request_error: {exc}"

    def _collect_urls_from_html(self, html: str, urls: List[str]) -> List[str]:
        soup = BeautifulSoup(html, "html.parser")
        for anchor in soup.find_all("a", href=True):
            cls = " ".join(anchor.get("class") or [])
            href = anchor.get("href", "")
            if "result__a" in cls or "/l/?" in href or "uddg=" in href:
                url = _decode_ddg_url(href)
            elif "b_algo" in cls or anchor.find_parent("li", class_=re.compile(r"\bb_algo\b")):
                url = href
            else:
                continue
            if href.startswith("/") and not href.startswith("//"):
                continue
            url = _decode_ddg_url(url) if "duckduckgo" in url else url
            if not url or not url.startswith("http"):
                continue
            if _allowed_domain(url, self.allowed_domains, self.blocked_domains) and url not in urls:
                urls.append(url)
            if len(urls) >= self.max_search_results:
                break
        return urls

    def _direct_catalog_urls(self, barcode: str) -> List[str]:
        return [template.format(barcode=barcode) for template in DIRECT_CATALOG_URLS]

    def _search_urls(self, barcode: str) -> List[str]:
        domain_query = " ".join(f"site:{domain}" for domain in self.allowed_domains[:8])
        queries = [
            f'"{barcode}" {self.extra_query_terms or "product"} {domain_query}'.strip(),
            f'"{barcode}" product',
            barcode,
        ]
        urls: List[str] = []
        for query in queries:
            if len(urls) >= self.max_search_results:
                break
            for search_url, params in (
                ("https://html.duckduckgo.com/html/", {"q": query}),
                ("https://www.bing.com/search", {"q": query}),
            ):
                if len(urls) >= self.max_search_results:
                    break
                html, err = self._get_html(search_url, params=params)
                if err or not html:
                    continue
                self._collect_urls_from_html(html, urls)
        return urls

    def lookup(self, barcode: str) -> ProductCandidate:
        urls: List[str] = []
        for url in self._direct_catalog_urls(barcode):
            urls.append(url)
        for url in self._search_urls(barcode):
            if url not in urls:
                urls.append(url)
        if not urls:
            return self.not_found(barcode, "search_no_results_or_blocked")
        best: Optional[ProductCandidate] = None
        best_score = -1
        errors: List[str] = []
        pages_checked = 0
        max_pages = self.max_pages_to_scrape + len(DIRECT_CATALOG_URLS)
        for url in urls:
            if pages_checked >= max_pages:
                break
            if not _is_catalog_url(url) and not _allowed_domain(url, self.allowed_domains, self.blocked_domains):
                continue
            pages_checked += 1
            html, err = self._get_html(url)
            if err or not html:
                errors.append(f"{_domain(url)}:{err}")
                continue
            candidate = _extract_page_candidate(url, html, barcode)
            if not candidate.found:
                errors.append(f"{_domain(url)}:{candidate.error or 'not_found'}")
                continue
            raw = candidate.raw or {}
            score = 0
            if candidate.product_name:
                score += 5
            if candidate.brand:
                score += 2
            if "openfoodfacts.org" in (candidate.source_url or ""):
                score += 4
            if re.search(r"\bupcitemdb\.com\b", candidate.product_name or "", re.I):
                score -= 8
            if re.search(r"^EAN\s+\d", candidate.product_name or "", re.I):
                score -= 5
            if candidate.image_url and _is_product_image_url(candidate.image_url):
                score += 3
            if candidate.country_of_origin_raw:
                score += 4
            if raw.get("barcode_match"):
                score += 6
            if candidate.quantity_raw:
                score += 2
            if score > best_score:
                best = candidate
                best_score = score
        if best:
            return best
        return self.not_found(barcode, "; ".join(errors[:4]) or "pages_not_parseable")
