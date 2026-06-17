from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

from src.enrichment import detect_columns, enrich_dataframe
from src.families import normalize_family_rows
from src.providers import InternetScraperProvider, LocalCatalogProvider, ProviderConfig
from src.providers.web_scraper import DEFAULT_SCRAPE_DOMAINS

load_dotenv()


def read_table(path: str) -> pd.DataFrame:
    if path.lower().endswith((".xlsx", ".xls")):
        return pd.read_excel(path, dtype=str).fillna("")
    return pd.read_csv(path, dtype=str).fillna("")


def split_domains(value: str):
    return [
        part.strip().lower().replace("https://", "").replace("http://", "").strip("/")
        for part in str(value or "").replace("\n", ",").replace(";", ",").split(",")
        if part.strip()
    ]


def load_family_config(path: str):
    if not path:
        return None
    if path.lower().endswith(".json"):
        return normalize_family_rows(json.loads(Path(path).read_text(encoding="utf-8")))
    return normalize_family_rows(read_table(path))


def build_providers(args):
    user_agent = args.user_agent or os.getenv(
        "WEB_SCRAPER_USER_AGENT",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36 GrandContentHub/3.0",
    )
    providers = []
    if args.local_catalog:
        providers.append(LocalCatalogProvider(read_table(args.local_catalog)))
    if args.offline_only:
        return providers
    providers.append(
        InternetScraperProvider(
            ProviderConfig(user_agent=user_agent, min_delay_seconds=args.web_delay),
            max_search_results=args.web_results,
            max_pages_to_scrape=args.web_pages,
            allowed_domains=split_domains(args.allowed_domains or os.getenv("WEB_SCRAPER_ALLOWED_DOMAINS", DEFAULT_SCRAPE_DOMAINS)),
            blocked_domains=split_domains(args.blocked_domains or os.getenv("WEB_SCRAPER_BLOCKED_DOMAINS", "")),
            extra_query_terms=args.web_terms,
        )
    )
    return providers


def main():
    parser = argparse.ArgumentParser(description="Bulk enrich grocery products from barcodes using the Internet Scraper.")
    parser.add_argument("input", help="Input CSV/XLSX with barcode column.")
    parser.add_argument("output", help="Output CSV/XLSX file.")
    parser.add_argument("--barcode-col", default="", help="Barcode column name. Auto-detected if omitted.")
    parser.add_argument("--name-col", default="", help="Commercial name column name. Auto-detected if omitted.")
    parser.add_argument("--limit", type=int, default=0, help="Optional row limit.")
    parser.add_argument("--user-agent", default="", help="Custom browser User-Agent for web requests.")
    parser.add_argument("--local-catalog", default="", help="Approved local catalog CSV/XLSX checked first.")
    parser.add_argument("--family-config", default="", help="Family naming config JSON/CSV/XLSX.")
    parser.add_argument("--offline-only", action=argparse.BooleanOptionalAction, default=False)
    parser.add_argument("--web-delay", type=float, default=1.2, help="Delay between web-scraper requests.")
    parser.add_argument("--web-results", type=int, default=6, help="Search results to collect per barcode.")
    parser.add_argument("--web-pages", type=int, default=3, help="Pages to scrape per barcode.")
    parser.add_argument("--web-terms", default="product grocery barcode image country of origin", help="Extra query terms for web search.")
    parser.add_argument("--allowed-domains", default="", help=f"Comma-separated domain allowlist for web scraper. Default: {DEFAULT_SCRAPE_DOMAINS}")
    parser.add_argument("--blocked-domains", default="", help="Comma-separated additional blocked domains.")
    args = parser.parse_args()

    df = read_table(args.input)
    detected_barcode, detected_name = detect_columns(df)
    barcode_col = args.barcode_col or detected_barcode
    name_col = args.name_col or detected_name
    providers = build_providers(args)
    family_rules = load_family_config(args.family_config)
    result = enrich_dataframe(df, providers, barcode_col=barcode_col, name_col=name_col, limit=args.limit or None, family_rules=family_rules)
    if args.output.lower().endswith((".xlsx", ".xls")):
        result.to_excel(args.output, index=False)
    else:
        result.to_csv(args.output, index=False, encoding="utf-8-sig")
    print(f"Saved {len(result)} rows to {args.output}")


if __name__ == "__main__":
    main()
