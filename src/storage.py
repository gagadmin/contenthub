from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.database import Database

DATA_DIR = Path(os.getenv("GRAND_CONTENT_HUB_DATA_DIR", str(Path(__file__).resolve().parents[1] / "data")))
FAMILY_RULES_PATH = DATA_DIR / "family_rules.json"
SETTINGS_PATH = DATA_DIR / "settings.json"
HISTORY_DIR = DATA_DIR / "history"

MONGODB_DB_NAME = os.getenv("MONGODB_DB_NAME", "grand_content_hub")

SETTINGS_DOC_ID = "app_settings"
FAMILY_RULES_DOC_ID = "family_rules"

_client: Optional[MongoClient] = None
_db_override: Optional[Database] = None
_migration_done = False
_resolved_mongodb_uri: Optional[str] = None


def _is_railway() -> bool:
    return bool(os.getenv("RAILWAY_ENVIRONMENT") or os.getenv("RAILWAY_SERVICE_ID") or os.getenv("RAILWAY_PROJECT_ID"))


def get_mongodb_uri() -> str:
    global _resolved_mongodb_uri
    if _resolved_mongodb_uri is not None:
        return _resolved_mongodb_uri
    uri = os.getenv("MONGODB_URI", "").strip()
    if uri:
        if _is_railway() and any(host in uri for host in ("localhost", "127.0.0.1")):
            raise RuntimeError(
                "MONGODB_URI points to localhost on Railway. "
                "Set your MongoDB Atlas connection string in Railway → Service → Variables."
            )
        _resolved_mongodb_uri = uri
        return uri
    if _is_railway():
        raise RuntimeError(
            "MONGODB_URI is not set on Railway. "
            "Add your MongoDB Atlas connection string in Railway → Service → Variables, then redeploy."
        )
    _resolved_mongodb_uri = "mongodb://localhost:27017"
    return _resolved_mongodb_uri


def verify_mongodb_connection() -> None:
    if _db_override is not None:
        return
    get_database().command("ping")


def set_database(db: Database) -> None:
    """Test helper to inject a mongomock database."""
    global _db_override, _migration_done
    _db_override = db
    _migration_done = True


def reset_storage() -> None:
    global _client, _db_override, _migration_done
    if _client is not None:
        _client.close()
    _client = None
    _db_override = None
    _migration_done = False


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _get_client() -> MongoClient:
    global _client
    if _client is None:
        _client = MongoClient(get_mongodb_uri(), serverSelectionTimeoutMS=5000)
    return _client


def get_database() -> Database:
    if _db_override is not None:
        return _db_override
    return _get_client()[MONGODB_DB_NAME]


def ensure_data_dirs() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    HISTORY_DIR.mkdir(parents=True, exist_ok=True)


def _settings_collection() -> Collection:
    return get_database()["settings"]


def _family_rules_collection() -> Collection:
    return get_database()["family_rules"]


def _history_collection() -> Collection:
    return get_database()["enrichment_history"]


def _load_json_file(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def _migrate_from_files_if_needed() -> None:
    global _migration_done
    if _migration_done:
        return
    ensure_data_dirs()
    db = get_database()
    settings_col = db["settings"]
    family_col = db["family_rules"]
    history_col = db["enrichment_history"]

    if settings_col.find_one({"_id": SETTINGS_DOC_ID}) is None:
        file_settings = _load_json_file(SETTINGS_PATH, {})
        if isinstance(file_settings, dict) and file_settings:
            settings_col.replace_one(
                {"_id": SETTINGS_DOC_ID},
                {"_id": SETTINGS_DOC_ID, "data": file_settings, "updated_at": _utcnow()},
                upsert=True,
            )

    if family_col.find_one({"_id": FAMILY_RULES_DOC_ID}) is None:
        file_rows = _load_json_file(FAMILY_RULES_PATH, [])
        if isinstance(file_rows, list) and file_rows:
            family_col.replace_one(
                {"_id": FAMILY_RULES_DOC_ID},
                {"_id": FAMILY_RULES_DOC_ID, "rows": file_rows, "updated_at": _utcnow()},
                upsert=True,
            )

    if HISTORY_DIR.exists():
        existing_names = {doc.get("filename") for doc in history_col.find({}, {"filename": 1})}
        for path in sorted(HISTORY_DIR.glob("*.csv")):
            if path.name in existing_names:
                continue
            try:
                df = pd.read_csv(path, dtype=str).fillna("")
            except Exception:
                continue
            rows = df.to_dict(orient="records")
            history_col.insert_one(
                {
                    "filename": path.name,
                    "prefix": path.stem.split("_")[0] if "_" in path.stem else "enrichment",
                    "created_at": datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc),
                    "row_count": len(rows),
                    "rows": rows,
                    "source": "file_migration",
                }
            )
    _migration_done = True


def load_settings(default: Dict[str, Any]) -> Dict[str, Any]:
    _migrate_from_files_if_needed()
    merged = dict(default)
    doc = _settings_collection().find_one({"_id": SETTINGS_DOC_ID})
    if doc and isinstance(doc.get("data"), dict):
        merged.update(doc["data"])
    return merged


def save_settings(settings: Dict[str, Any]) -> None:
    _migrate_from_files_if_needed()
    safe = dict(settings)
    for key in list(safe):
        if "key" in key.lower() or "token" in key.lower() or "secret" in key.lower():
            safe[key] = ""
    _settings_collection().replace_one(
        {"_id": SETTINGS_DOC_ID},
        {"_id": SETTINGS_DOC_ID, "data": safe, "updated_at": _utcnow()},
        upsert=True,
    )


def load_family_rows(default_rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    _migrate_from_files_if_needed()
    doc = _family_rules_collection().find_one({"_id": FAMILY_RULES_DOC_ID})
    rows = doc.get("rows") if doc else None
    return rows if isinstance(rows, list) and rows else default_rows


def save_family_dataframe(df: pd.DataFrame) -> None:
    _migrate_from_files_if_needed()
    rows = df.fillna("").to_dict(orient="records")
    _family_rules_collection().replace_one(
        {"_id": FAMILY_RULES_DOC_ID},
        {"_id": FAMILY_RULES_DOC_ID, "rows": rows, "updated_at": _utcnow()},
        upsert=True,
    )


def append_history(df: pd.DataFrame, filename_prefix: str = "enrichment") -> str:
    _migrate_from_files_if_needed()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{filename_prefix}_{timestamp}.csv"
    rows = df.fillna("").to_dict(orient="records")
    result = _history_collection().insert_one(
        {
            "filename": filename,
            "prefix": filename_prefix,
            "created_at": _utcnow(),
            "row_count": len(rows),
            "rows": rows,
            "source": "mongodb",
        }
    )
    return str(result.inserted_id)


def recent_history(limit: int = 10) -> List[Dict[str, Any]]:
    _migrate_from_files_if_needed()
    cursor = _history_collection().find({}, {"rows": 0}).sort("created_at", -1).limit(max(1, int(limit)))
    entries: List[Dict[str, Any]] = []
    for doc in cursor:
        entries.append(
            {
                "id": str(doc["_id"]),
                "name": doc.get("filename") or str(doc["_id"]),
                "row_count": int(doc.get("row_count") or 0),
                "created_at": doc.get("created_at"),
            }
        )
    return entries


def load_history_rows(history_id: str) -> List[Dict[str, Any]]:
    _migrate_from_files_if_needed()
    from bson.objectid import ObjectId

    doc = _history_collection().find_one({"_id": ObjectId(history_id)})
    if not doc:
        return []
    rows = doc.get("rows")
    return rows if isinstance(rows, list) else []


def history_csv_bytes(history_id: str) -> bytes:
    rows = load_history_rows(history_id)
    if not rows:
        return b""
    return pd.DataFrame(rows).to_csv(index=False, encoding="utf-8-sig").encode("utf-8-sig")


def history_label(entry: Dict[str, Any]) -> str:
    return str(entry.get("name") or entry.get("id") or "history")
