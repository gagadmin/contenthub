from src.providers.web_scraper import InternetScraperProvider, _extract_page_candidate
from src.providers.base import ProviderConfig


def test_web_scraper_extracts_jsonld_origin_image_and_name():
    html = """
    <html>
      <head>
        <script type="application/ld+json">
        {
          "@context": "https://schema.org",
          "@type": "Product",
          "name": "Tide Laundry Detergent Lavender 2L",
          "brand": {"@type": "Brand", "name": "Tide"},
          "gtin13": "1234567890128",
          "image": ["/images/tide.jpg"],
          "description": "Powerful laundry detergent. Country of Origin: Saudi Arabia."
        }
        </script>
      </head>
      <body>Barcode 1234567890128 Country of Origin: Saudi Arabia Ingredients...</body>
    </html>
    """
    candidate = _extract_page_candidate("https://example.com/products/tide", html, "1234567890128")
    assert candidate.found is True
    assert candidate.product_name == "Tide Laundry Detergent Lavender 2L"
    assert candidate.brand == "Tide"
    assert candidate.country_of_origin_raw == "Saudi Arabia"
    assert candidate.image_url == "https://example.com/images/tide.jpg"


def test_lookup_uses_direct_catalog_when_search_empty(monkeypatch):
    provider = InternetScraperProvider(ProviderConfig(user_agent="Mozilla/5.0", min_delay_seconds=0))
    monkeypatch.setattr(provider, "_search_urls", lambda barcode: [])
    candidate = provider.lookup("8934680033442")
    assert candidate.found is True
    assert candidate.product_name
