from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Mapping, Optional, Sequence

import pandas as pd

from .uom import NUMBER_PATTERN, UNIT_PATTERN


DEFAULT_FAMILY_CONFIG: List[Dict[str, Any]] = [
    {
        "enabled": True,
        "family": "Detergent",
        "keywords": "detergent,laundry detergent,washing powder,fabric softener,softener,bleach,cleaner,dishwash,dishwashing,soap powder,liquid detergent",
        "naming_format": "{brand} {base_name} {display_size}",
        "include_uom": True,
        "uom_position": "suffix",
        "remove_uom_from_base": True,
        "title_case": False,
        "example": "Tide Laundry Detergent Lavender 2L",
    },
    {
        "enabled": True,
        "family": "Chips",
        "keywords": "chips,crisps,potato chips,tortilla chips,nachos,puffs,crunchy snack,snack chips,pringles,doritos,lays,lay's",
        "naming_format": "{brand} {base_name}",
        "include_uom": False,
        "uom_position": "omit",
        "remove_uom_from_base": True,
        "title_case": False,
        "example": "Lay's Salted Potato Chips",
    },
    {
        "enabled": True,
        "family": "Beverages",
        "keywords": "water,juice,cola,soda,drink,beverage,milk,tea,coffee,energy drink,sparkling",
        "naming_format": "{brand} {base_name} {display_size}",
        "include_uom": True,
        "uom_position": "suffix",
        "remove_uom_from_base": True,
        "title_case": False,
        "example": "Al Ain Drinking Water 1.5L",
    },
    {
        "enabled": True,
        "family": "General Grocery",
        "keywords": "grocery,food,pantry,cooking,spices,sauce,pasta,rice,cereal,biscuits,cookies,chocolate,candy",
        "naming_format": "{brand} {base_name} {display_size}",
        "include_uom": True,
        "uom_position": "suffix",
        "remove_uom_from_base": True,
        "title_case": False,
        "example": "Nutella Hazelnut Cocoa Spread 400g",
    },
    {
        "enabled": True,
        "family": "General",
        "keywords": "",
        "naming_format": "{brand} {base_name} {display_size}",
        "include_uom": True,
        "uom_position": "suffix",
        "remove_uom_from_base": True,
        "title_case": False,
        "example": "Brand Product Name 500g",
    },
]

FAMILY_COLUMNS = [
    "enabled",
    "family",
    "keywords",
    "naming_format",
    "include_uom",
    "uom_position",
    "remove_uom_from_base",
    "title_case",
    "example",
]


class SafeDict(dict):
    def __missing__(self, key: str) -> str:
        return ""


def default_family_dataframe() -> pd.DataFrame:
    return pd.DataFrame(DEFAULT_FAMILY_CONFIG, columns=FAMILY_COLUMNS)


def _clean(value: object) -> str:
    text = str(value or "").replace("\u00a0", " ").strip()
    text = re.sub(r"\s+", " ", text)
    return text


FIELD_LABEL_PREFIX = re.compile(
    r"^(brands?|manufacturers?|categories?|quantity|size|origins?|countries(?:\s+where\s+sold)?)\s*[:\-–]\s*",
    re.I,
)


def strip_field_label(value: object) -> str:
    """Remove scraped field labels like 'Brands: Oreo' -> 'Oreo'."""
    text = _clean(value)
    while text:
        cleaned = FIELD_LABEL_PREFIX.sub("", text, count=1).strip()
        if cleaned == text:
            break
        text = cleaned
    return text


def _as_bool(value: object, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    text = str(value or "").strip().lower()
    if text in {"true", "yes", "y", "1", "on", "enabled"}:
        return True
    if text in {"false", "no", "n", "0", "off", "disabled"}:
        return False
    return default


def normalize_family_rows(data: Optional[object]) -> List[Dict[str, Any]]:
    if data is None:
        return [dict(row) for row in DEFAULT_FAMILY_CONFIG]
    if isinstance(data, str):
        data = json.loads(data)
    if isinstance(data, pd.DataFrame):
        rows = data.fillna("").to_dict("records")
    elif isinstance(data, Mapping):
        rows = data["families"] if isinstance(data.get("families"), list) else [dict(data)]
    elif isinstance(data, Sequence):
        rows = [dict(row) for row in data]
    else:
        rows = []
    normalized: List[Dict[str, Any]] = []
    for row in rows:
        normalized.append(
            {
                "enabled": _as_bool(row.get("enabled", True), True),
                "family": _clean(row.get("family", "General")) or "General",
                "keywords": _clean(row.get("keywords", "")),
                "naming_format": _clean(row.get("naming_format", "{brand} {base_name} {display_size}")) or "{brand} {base_name} {display_size}",
                "include_uom": _as_bool(row.get("include_uom", True), True),
                "uom_position": _clean(row.get("uom_position", "suffix")).lower() or "suffix",
                "remove_uom_from_base": _as_bool(row.get("remove_uom_from_base", True), True),
                "title_case": _as_bool(row.get("title_case", False), False),
                "example": _clean(row.get("example", "")),
            }
        )
    if not any(row["family"].lower() == "general" for row in normalized):
        normalized.append(dict(DEFAULT_FAMILY_CONFIG[-1]))
    return normalized


def family_rows_to_dataframe(rows: Optional[object]) -> pd.DataFrame:
    return pd.DataFrame(normalize_family_rows(rows), columns=FAMILY_COLUMNS)


def family_rows_to_json(rows: Optional[object]) -> str:
    return json.dumps({"families": normalize_family_rows(rows)}, ensure_ascii=False, indent=2)


def _keyword_list(rule: Mapping[str, Any]) -> List[str]:
    raw = _clean(rule.get("keywords", ""))
    return [item.strip().lower() for item in re.split(r"[,;|]", raw) if item.strip()]


def detect_family_rule(source_name: str, category: str = "", rules: Optional[object] = None) -> Dict[str, Any]:
    family_rules = normalize_family_rows(rules)
    text = f"{source_name} {category}".lower()
    text = re.sub(r"[^a-z0-9'&]+", " ", text)
    general: Optional[Dict[str, Any]] = None
    best: Optional[Dict[str, Any]] = None
    best_score = 0
    for rule in family_rules:
        if not _as_bool(rule.get("enabled", True), True):
            continue
        family = _clean(rule.get("family", "General"))
        if family.lower() == "general":
            general = rule
        score = 0
        if family and family.lower() in text:
            score += 5
        for keyword in _keyword_list(rule):
            if re.search(rf"\b{re.escape(keyword)}\b", text):
                score += 3 + min(len(keyword.split()), 3)
        if score > best_score:
            best = rule
            best_score = score
    return best or general or normalize_family_rows(None)[-1]


SIZE_RE = re.compile(
    rf"(?:pack\s*of\s*)?\b\d{{1,3}}\s*(?:x|×|\*)\s*{NUMBER_PATTERN}\s*(?:{UNIT_PATTERN})\b"
    rf"|\b{NUMBER_PATTERN}\s*(?:{UNIT_PATTERN})\s*(?:x|×|\*)\s*\d{{1,3}}\b"
    rf"|\b{NUMBER_PATTERN}\s*(?:{UNIT_PATTERN})\b",
    flags=re.I,
)


def _remove_brand(text: str, brand: str) -> str:
    text = _clean(text)
    brand = _clean(brand)
    if not text or not brand:
        return text
    text = re.sub(rf"^\s*{re.escape(brand)}\s+", "", text, flags=re.I)
    text = re.sub(rf"\b{re.escape(brand)}\s+{re.escape(brand)}\b", brand, text, flags=re.I)
    return _clean(text)


def remove_uom_phrases(text: str, display_size: str = "") -> str:
    text = _clean(text)
    if not text:
        return text
    if display_size:
        variants = {display_size, display_size.replace("×", "x"), display_size.replace("x", "×")}
        for variant in variants:
            if variant.strip():
                text = re.sub(re.escape(variant.strip()), " ", text, flags=re.I)
    text = SIZE_RE.sub(" ", text)
    text = re.sub(r"\b(pack|pkt|pcs?)\s*$", "", text, flags=re.I)
    return _clean(text)


def clean_base_name(source_name: str, brand: str = "", display_size: str = "", remove_uom: bool = True) -> str:
    name = _clean(source_name)
    name = _remove_brand(name, brand)
    if remove_uom:
        name = remove_uom_phrases(name, display_size)
    name = re.sub(r"\s*[-–—|•]+\s*$", "", name)
    name = re.sub(r"^[\s:-]+|[\s:-]+$", "", name)
    return _clean(name)


def _smart_title(text: str) -> str:
    tokens = []
    for token in text.split():
        if token.isupper() and len(token) <= 4:
            tokens.append(token)
        elif re.search(r"\d", token):
            tokens.append(token)
        else:
            tokens.append(token[:1].upper() + token[1:].lower())
    return " ".join(tokens)


def _dedupe_words(text: str) -> str:
    words = text.split()
    out: List[str] = []
    for word in words:
        if out and out[-1].lower().strip(" ,.-") == word.lower().strip(" ,.-"):
            continue
        out.append(word)
    return " ".join(out)


def normalize_template_tokens(template: str) -> str:
    """Support both engineering tokens ({brand}) and business-friendly tokens ([Brand])."""
    template = _clean(template)
    if not template:
        return "{brand} {base_name} {display_size}"
    replacements = {
        "brand": "brand",
        "product line": "base_name",
        "base name": "base_name",
        "name": "base_name",
        "product name": "source_name",
        "source name": "source_name",
        "variant": "variant",
        "flavor": "variant",
        "flavour": "variant",
        "size": "display_size",
        "uom": "display_size",
        "display size": "display_size",
        "family": "family",
        "category": "category",
    }

    def replace_square(match: re.Match[str]) -> str:
        key = _clean(match.group(1)).lower()
        return "{" + replacements.get(key, re.sub(r"[^a-z0-9_]+", "_", key).strip("_")) + "}"

    return re.sub(r"\[([^\]]+)\]", replace_square, template)


def friendly_template(template: str) -> str:
    template = _clean(template)
    replacements = {
        "{brand}": "[Brand]",
        "{base_name}": "[Product Line]",
        "{source_name}": "[Product Name]",
        "{product_name}": "[Product Name]",
        "{display_size}": "[Size]",
        "{size}": "[Size]",
        "{variant}": "[Variant]",
        "{family}": "[Family]",
        "{category}": "[Category]",
    }
    for src, dest in replacements.items():
        template = template.replace(src, dest)
    return template


def apply_naming_convention(
    source_name: str,
    brand: str = "",
    category: str = "",
    display_size: str = "",
    rules: Optional[object] = None,
) -> Dict[str, str]:
    rule = detect_family_rule(source_name, category, rules)
    include_uom = _as_bool(rule.get("include_uom", True), True)
    uom_position = _clean(rule.get("uom_position", "suffix")).lower()
    remove_uom = _as_bool(rule.get("remove_uom_from_base", True), True)
    naming_format = normalize_template_tokens(_clean(rule.get("naming_format", "{brand} {base_name} {display_size}")) or "{brand} {base_name} {display_size}")
    brand = strip_field_label(brand)
    source_name = strip_field_label(source_name)
    display_size = _clean(display_size)
    base_name = clean_base_name(source_name, brand, display_size, remove_uom=remove_uom)
    uom_for_template = display_size if include_uom and uom_position != "omit" else ""
    values = SafeDict(
        brand=brand,
        base_name=base_name,
        source_name=source_name,
        product_name=source_name,
        display_size=uom_for_template,
        size=uom_for_template,
        family=_clean(rule.get("family", "General")),
        category=_clean(category),
        variant="",
    )
    try:
        final = naming_format.format_map(values)
    except Exception:
        final = f"{brand} {base_name} {uom_for_template}"
    final = _clean(final)
    if include_uom and uom_for_template and uom_position == "prefix" and uom_for_template.lower() not in final.lower():
        final = f"{uom_for_template} {final}".strip()
    if include_uom and uom_for_template and uom_position == "suffix" and uom_for_template.lower() not in final.lower():
        final = f"{final} {uom_for_template}".strip()
    if not include_uom:
        final = remove_uom_phrases(final, display_size)
    if brand:
        final = re.sub(rf"^({re.escape(brand)}\s+){{2,}}", f"{brand} ", final, flags=re.I)
    final = _dedupe_words(_clean(final))
    if _as_bool(rule.get("title_case", False), False):
        final = _smart_title(final)
    return {
        "enhanced_name": final or source_name,
        "family": _clean(rule.get("family", "General")),
        "base_name": base_name,
        "naming_convention": naming_format,
    }
