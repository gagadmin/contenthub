import pandas as pd
import mongomock

from src.families import DEFAULT_FAMILY_CONFIG
from src.storage import (
    append_history,
    history_csv_bytes,
    load_family_rows,
    load_history_rows,
    load_settings,
    recent_history,
    reset_storage,
    save_family_dataframe,
    save_settings,
    set_database,
)


def setup_function() -> None:
    reset_storage()
    set_database(mongomock.MongoClient().grand_content_hub_test)


def teardown_function() -> None:
    reset_storage()


def test_settings_round_trip():
    defaults = {"offline_only": False, "provider_names": ["Internet Scraper"]}
    save_settings({**defaults, "web_scraper_pages": 4})
    loaded = load_settings(defaults)
    assert loaded["web_scraper_pages"] == 4
    assert loaded["provider_names"] == ["Internet Scraper"]


def test_family_rules_round_trip():
    df = pd.DataFrame(DEFAULT_FAMILY_CONFIG)
    save_family_dataframe(df)
    rows = load_family_rows([])
    assert len(rows) >= 1
    assert rows[0]["family"]


def test_history_round_trip():
    df = pd.DataFrame([{"input_barcode": "123", "product_name": "Sample"}])
    history_id = append_history(df)
    entries = recent_history(limit=5)
    assert entries
    assert entries[0]["id"] == history_id
    rows = load_history_rows(history_id)
    assert rows[0]["product_name"] == "Sample"
    assert history_csv_bytes(history_id)
