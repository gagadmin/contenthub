from __future__ import annotations

import base64
import json
import os
from io import BytesIO
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from PIL import Image

from src.enrichment import detect_columns, enrich_one
from src.models import EnrichedProduct
from src.families import (
    DEFAULT_FAMILY_CONFIG,
    FAMILY_COLUMNS,
    apply_naming_convention,
    default_family_dataframe,
    family_rows_to_dataframe,
    family_rows_to_json,
    friendly_template,
)
from src.providers import (
    InternetScraperProvider,
    LocalCatalogProvider,
    ProviderConfig,
)
from src.providers.web_scraper import DEFAULT_SCRAPE_DOMAINS
from src.storage import (
    MONGODB_DB_NAME,
    append_history,
    ensure_data_dirs,
    history_csv_bytes,
    history_label,
    load_family_rows,
    load_history_rows,
    load_settings,
    recent_history,
    save_family_dataframe,
    save_settings,
    verify_mongodb_connection,
)

load_dotenv()
ensure_data_dirs()

APP_DIR = Path(__file__).resolve().parent
ASSET_DIR = APP_DIR / "assets"
LOGO_PATH = ASSET_DIR / "grand_content_hub_logo.png"
ICON_PATH = ASSET_DIR / "favicon.png"

try:
    page_icon = Image.open(ICON_PATH)
except Exception:
    page_icon = "G"

st.set_page_config(
    page_title="Grand Content Hub V3",
    page_icon=page_icon,
    layout="wide",
    initial_sidebar_state="expanded",
)

DEFAULT_SETTINGS: Dict[str, Any] = {
    "offline_only": False,
    "provider_names": ["Internet Scraper"],
    "user_agent": os.getenv(
        "WEB_SCRAPER_USER_AGENT",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36 GrandContentHub/3.0",
    ),
    "web_scraper_delay": float(os.getenv("WEB_SCRAPER_DELAY_SECONDS", "1.2")),
    "web_scraper_results": int(os.getenv("WEB_SCRAPER_MAX_RESULTS", "6")),
    "web_scraper_pages": int(os.getenv("WEB_SCRAPER_MAX_PAGES", "3")),
    "web_scraper_terms": os.getenv("WEB_SCRAPER_QUERY_TERMS", "product grocery barcode image country of origin"),
    "allowed_domains": os.getenv("WEB_SCRAPER_ALLOWED_DOMAINS", DEFAULT_SCRAPE_DOMAINS),
    "blocked_domains": os.getenv("WEB_SCRAPER_BLOCKED_DOMAINS", ""),
    "strict_review_threshold": 90,
    "review_threshold": 70,
}

NAV_GROUPS = [
    ("", [("Dashboard", "⌂")]),
    ("CONTENT", [("Content", "▤"), ("Products", "□"), ("Assets", "▧"), ("Bulk Operations", "▰")]),
    ("ENRICHMENT", [("Barcode Enrichment", "▥"), ("History", "◷"), ("Mappings", "⌁")]),
    ("CONFIGURATION", [("Configuration", "⚙"), ("Sources", "◉"), ("Naming Rules", "◇"), ("Users & Roles", "♙"), ("Settings", "☷")]),
]


def image_to_base64(path: Path) -> str:
    try:
        return base64.b64encode(path.read_bytes()).decode("utf-8")
    except Exception:
        return ""


LOGO_B64 = image_to_base64(LOGO_PATH)
ICON_B64 = image_to_base64(ICON_PATH)

APP_CSS = f"""
<style>
:root {{
  --g-bg: #050506;
  --g-panel: #0b0d10;
  --g-panel-2: #11151b;
  --g-border: rgba(255,255,255,.10);
  --g-border-2: rgba(255,255,255,.16);
  --g-text: #f7f8fb;
  --g-muted: #a6adbb;
  --g-cyan: #10d9ff;
  --g-blue: #2563eb;
  --g-purple: #7c3aed;
  --g-green: #22c55e;
  --g-orange: #f97316;
  --g-pink: #ff3d7f;
}}

html, body, [class*="css"] {{ font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }}
.stApp {{
  background:
    radial-gradient(circle at 14% 8%, rgba(16,217,255,.10), transparent 24%),
    radial-gradient(circle at 84% 10%, rgba(124,58,237,.16), transparent 28%),
    radial-gradient(circle at 68% 86%, rgba(34,197,94,.06), transparent 28%),
    var(--g-bg);
  color: var(--g-text);
}}
.block-container {{ padding-top: 1.1rem; padding-bottom: 3rem; max-width: 1720px; }}
#MainMenu {{visibility: hidden;}}
footer {{visibility: hidden;}}
header[data-testid="stHeader"] {{ background: rgba(5,5,6,.62); backdrop-filter: blur(16px); }}

section[data-testid="stSidebar"] {{
  background: linear-gradient(180deg, #050506 0%, #070a0f 52%, #090710 100%);
  border-right: 1px solid var(--g-border);
}}
section[data-testid="stSidebar"] * {{ color: var(--g-text); }}
section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] {{ padding-top: 1rem; }}

.sidebar-logo {{ display:flex; align-items:center; gap:.7rem; padding:.25rem .1rem 1rem .1rem; }}
.sidebar-logo img {{ width: 232px; max-width: 96%; height:auto; }}
.nav-section {{ color:#7e8797; font-size:.72rem; font-weight:900; letter-spacing:.12em; margin:1.1rem .45rem .35rem; }}
.nav-selected {{
  display:flex; align-items:center; gap:.7rem; padding:.68rem .8rem; margin:.16rem 0;
  border-radius: 14px; font-weight:800;
  background: linear-gradient(90deg, rgba(16,217,255,.96), rgba(124,58,237,.92));
  box-shadow: 0 12px 32px rgba(16,217,255,.14);
  color:white;
}}
.nav-selected .icon {{ width:1.2rem; display:inline-flex; justify-content:center; }}
section[data-testid="stSidebar"] div.stButton > button {{
  width:100%; justify-content:flex-start; text-align:left; border:1px solid transparent; background:transparent;
  color:#c7cbd6 !important; border-radius:14px; padding:.62rem .8rem; font-weight:700;
  box-shadow:none;
}}
section[data-testid="stSidebar"] div.stButton > button:hover {{
  border-color: rgba(255,255,255,.13); background: rgba(255,255,255,.055); color:#fff !important;
}}
.sidebar-card {{
  background: linear-gradient(180deg, rgba(255,255,255,.055), rgba(255,255,255,.025));
  border:1px solid var(--g-border); border-radius:18px; padding:1rem; margin-top:1rem;
}}
.plan-row {{display:flex; align-items:center; justify-content:space-between; gap:.75rem;}}
.mini-progress {{height:8px; border-radius:99px; background:#1d2530; overflow:hidden; margin:.55rem 0 .25rem;}}
.mini-progress > span {{display:block; height:100%; width:49%; background:linear-gradient(90deg, var(--g-cyan), var(--g-purple));}}

.topbar {{
  display:flex; align-items:center; justify-content:space-between; gap:1rem; margin-bottom:1rem;
}}
.title-wrap h1 {{ font-size:1.72rem; margin:0; line-height:1.12; color:#fff; letter-spacing:-.03em; }}
.title-wrap p {{ margin:.22rem 0 0; color:var(--g-muted); font-size:.88rem; }}
.global-search {{
  display:flex; align-items:center; justify-content:space-between; min-width:360px; max-width:520px; flex:1;
  background:#080a0d; border:1px solid var(--g-border); border-radius:14px; padding:.75rem .9rem; color:#818998;
  box-shadow: inset 0 0 0 1px rgba(255,255,255,.02);
}}
.global-actions {{display:flex; align-items:center; gap:.65rem;}}
.icon-btn {{
  width:42px; height:42px; display:flex; align-items:center; justify-content:center; border-radius:15px;
  border:1px solid var(--g-border); background:#080a0d; position:relative; color:#e8ebf2;
}}
.badge-dot {{position:absolute; top:-4px; right:-3px; background:var(--g-pink); color:white; border-radius:999px; font-size:.68rem; font-weight:900; padding:.05rem .32rem;}}
.user-pill {{display:flex; align-items:center; gap:.65rem; border-left:1px solid var(--g-border); padding-left:.8rem;}}
.avatar {{width:42px; height:42px; border-radius:50%; display:flex; align-items:center; justify-content:center; font-weight:900; background:linear-gradient(135deg, #0ea5e9, #7c3aed);}}

.hero-v3 {{
  border:1px solid var(--g-border); border-radius:24px; padding:1.1rem 1.25rem; margin-bottom:1rem;
  background: linear-gradient(125deg, rgba(16,217,255,.12), rgba(124,58,237,.14) 54%, rgba(255,61,127,.08));
  box-shadow: 0 18px 60px rgba(0,0,0,.32);
}}
.hero-v3 h2 {{margin:.05rem 0 .3rem; font-size:1.35rem; color:#fff;}}
.hero-v3 p {{margin:0; color:#b8bfcc;}}
.g-card {{
  background: linear-gradient(180deg, rgba(255,255,255,.065), rgba(255,255,255,.028));
  border:1px solid var(--g-border); border-radius:20px; padding:1rem;
  box-shadow: 0 18px 60px rgba(0,0,0,.24);
}}
.g-card h3, .g-card h4 {{margin-top:0; color:#fff;}}
.step-title {{font-weight:900; color:#fff; font-size:1rem; margin-bottom:.35rem;}}
.step-subtitle {{color:#a6adbb; font-size:.86rem; margin-bottom:.8rem;}}
.gradient-upload {{
  border:1px dashed rgba(255,255,255,.42); border-radius:16px; padding:1.05rem;
  background:linear-gradient(135deg, #06b6d4 0%, #4f46e5 52%, #7c3aed 100%); text-align:center;
  color:white; font-weight:800; margin-bottom:.75rem;
}}
.file-chip {{ display:flex; align-items:center; justify-content:space-between; gap:.8rem; background:#050608; border:1px solid rgba(255,255,255,.1); border-radius:14px; padding:.75rem; margin-top:.7rem; }}
.excel-icon {{width:34px; height:34px; border-radius:8px; display:inline-flex; align-items:center; justify-content:center; background:#17a34a; color:#fff; font-weight:900;}}
.check-circle {{width:26px; height:26px; border-radius:50%; border:2px solid var(--g-green); display:inline-flex; align-items:center; justify-content:center; color:var(--g-green); font-weight:900;}}

.metric-grid {{display:grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap:.8rem; margin-bottom:1rem;}}
.metric-card {{
  background: linear-gradient(180deg, rgba(255,255,255,.065), rgba(255,255,255,.026)); border:1px solid var(--g-border);
  border-radius:18px; padding:1rem; box-shadow:0 14px 44px rgba(0,0,0,.22);
}}
.metric-card .label {{font-size:.75rem; color:#919aab; font-weight:900; letter-spacing:.08em; text-transform:uppercase;}}
.metric-card .value {{font-size:1.55rem; color:#fff; font-weight:950; margin:.18rem 0;}}
.metric-card .caption {{font-size:.82rem; color:#87909f;}}
.metric-cyan {{border-color:rgba(16,217,255,.26);}}
.metric-green {{border-color:rgba(34,197,94,.28);}}
.metric-orange {{border-color:rgba(249,115,22,.28);}}
.metric-pink {{border-color:rgba(255,61,127,.28);}}

.kpi-strip {{display:flex; flex-wrap:wrap; gap:.65rem; align-items:center; justify-content:flex-end;}}
.kpi {{min-width:108px; padding:.45rem .75rem; border-radius:13px; text-align:center; font-weight:900; border:1px solid rgba(255,255,255,.08);}}
.kpi small {{display:block; font-size:.72rem; opacity:.85;}}
.kpi.success {{background:rgba(34,197,94,.13); color:#42f07b;}}
.kpi.partial {{background:rgba(249,115,22,.14); color:#ff9b42;}}
.kpi.failed {{background:rgba(255,61,127,.13); color:#ff5c91;}}

.family-card {{
  border:1px solid var(--g-border); background:linear-gradient(180deg, rgba(255,255,255,.055), rgba(255,255,255,.02));
  border-radius:18px; padding:.95rem; margin:.75rem 0;
}}
.family-head {{display:flex; align-items:center; justify-content:space-between; gap:.6rem;}}
.family-name {{font-weight:950; font-size:1rem;}}
.family-icon {{width:32px; height:32px; border-radius:10px; display:inline-flex; align-items:center; justify-content:center; margin-right:.48rem;}}
.token-input {{background:rgba(255,255,255,.07); border:1px solid rgba(255,255,255,.08); border-radius:10px; padding:.54rem .65rem; font-family:ui-monospace, Menlo, Monaco, Consolas, monospace; font-size:.78rem; color:#f1f5f9;}}
.info-box {{background:rgba(249,115,22,.12); border:1px solid rgba(249,115,22,.24); border-radius:16px; padding:.85rem; color:#ffbf7c; font-size:.84rem;}}

div.stButton > button, div.stDownloadButton > button {{
  border:0 !important; border-radius:14px !important; padding:.65rem 1rem !important; color:white !important; font-weight:900 !important;
  background: linear-gradient(90deg, #0ea5e9, #7c3aed) !important;
  box-shadow: 0 12px 32px rgba(14,165,233,.18) !important;
}}
div.stButton > button:hover, div.stDownloadButton > button:hover {{ transform: translateY(-1px); box-shadow: 0 16px 42px rgba(124,58,237,.22) !important; }}
.stDownloadButton:nth-of-type(1) button {{background:linear-gradient(90deg,#16a34a,#22c55e) !important;}}

[data-testid="stFileUploader"] {{ background:rgba(255,255,255,.03); border-radius:14px; padding:.25rem; }}
[data-testid="stFileUploaderDropzone"] {{ background:linear-gradient(135deg,rgba(14,165,233,.18),rgba(124,58,237,.18)) !important; border-color:rgba(255,255,255,.18) !important; }}
[data-testid="stDataFrame"] {{ border:1px solid var(--g-border); border-radius:18px; overflow:hidden; }}
.stTextArea textarea, .stTextInput input, .stNumberInput input, .stSelectbox div[data-baseweb="select"], .stMultiSelect div[data-baseweb="select"] {{
  background:#07090c !important; color:#f8fafc !important; border-color:rgba(255,255,255,.12) !important; border-radius:12px !important;
}}
.stTabs [data-baseweb="tab-list"] {{gap:.6rem;}}
.stTabs [data-baseweb="tab"] {{background:rgba(255,255,255,.05); border-radius:12px; padding:.45rem .75rem; color:#cbd5e1;}}
.stTabs [aria-selected="true"] {{background:linear-gradient(90deg,rgba(16,217,255,.24),rgba(124,58,237,.24)); color:#fff;}}
hr {{border-color:rgba(255,255,255,.09);}}
.small-muted {{color:#8c95a5; font-size:.86rem;}}
.warning-line {{color:#ffbf7c; font-size:.86rem;}}
.success-chip {{color:#39e77a;}}
.partial-chip {{color:#ff9b42;}}
.failed-chip {{color:#ff5c91;}}
</style>
"""
st.markdown(APP_CSS, unsafe_allow_html=True)


def init_state() -> None:
    try:
        verify_mongodb_connection()
    except Exception as exc:
        st.error(f"MongoDB connection failed: {exc}")
        if os.getenv("RAILWAY_ENVIRONMENT") or os.getenv("RAILWAY_SERVICE_ID"):
            st.info(
                "On Railway, open your service → **Variables** and set `MONGODB_URI` to your "
                "MongoDB Atlas connection string (not localhost). Then redeploy."
            )
        st.stop()
    settings = load_settings(DEFAULT_SETTINGS)
    st.session_state.setdefault("nav_page", "Barcode Enrichment")
    st.session_state.setdefault("family_df", family_rows_to_dataframe(load_family_rows(DEFAULT_FAMILY_CONFIG)))
    st.session_state.setdefault("local_catalog_df", pd.DataFrame())
    st.session_state.setdefault("last_result_df", pd.DataFrame())
    st.session_state.setdefault("sample_text", "")
    for key, value in settings.items():
        st.session_state.setdefault(key, value)
    # Enrichment uses Internet Scraper only (ignore legacy saved provider lists).
    st.session_state["provider_names"] = ["Internet Scraper"]
    if not str(st.session_state.get("allowed_domains", "")).strip():
        st.session_state["allowed_domains"] = DEFAULT_SCRAPE_DOMAINS


init_state()


def split_domains(value: str) -> List[str]:
    parts = str(value or "").replace("\n", ",").replace(";", ",").split(",")
    out: List[str] = []
    for part in parts:
        item = part.strip().lower().replace("https://", "").replace("http://", "").strip("/")
        if item.startswith("www."):
            item = item[4:]
        if item:
            out.append(item)
    return out


def build_providers(local_catalog_df: pd.DataFrame | None = None):
    providers = []
    if local_catalog_df is not None and not local_catalog_df.empty:
        providers.append(LocalCatalogProvider(local_catalog_df))
    if st.session_state.offline_only:
        return providers
    providers.append(
        InternetScraperProvider(
            ProviderConfig(user_agent=st.session_state.user_agent, min_delay_seconds=float(st.session_state.web_scraper_delay)),
            max_search_results=int(st.session_state.web_scraper_results),
            max_pages_to_scrape=int(st.session_state.web_scraper_pages),
            allowed_domains=split_domains(st.session_state.allowed_domains),
            blocked_domains=split_domains(st.session_state.blocked_domains),
            extra_query_terms=st.session_state.web_scraper_terms,
        )
    )
    return providers


def read_upload(uploaded_file) -> pd.DataFrame:
    if uploaded_file is None:
        return pd.DataFrame()
    name = uploaded_file.name.lower()
    if name.endswith(".csv"):
        return pd.read_csv(uploaded_file, dtype=str).fillna("")
    if name.endswith(".xlsx") or name.endswith(".xls"):
        return pd.read_excel(uploaded_file, dtype=str).fillna("")
    raise ValueError("Unsupported file type. Upload CSV or Excel.")


def pasted_to_dataframe(text: str) -> pd.DataFrame:
    rows = []
    for line in str(text or "").splitlines():
        item = line.strip()
        if item:
            rows.append({"barcode": item, "commercial_name": ""})
    return pd.DataFrame(rows)


def dataframe_to_xlsx_bytes(df: pd.DataFrame) -> bytes:
    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="enriched_products")
    return output.getvalue()


def dataframe_to_csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False, encoding="utf-8-sig").encode("utf-8-sig")


def output_columns(df: pd.DataFrame) -> List[str]:
    preferred = [
        "input_barcode", "cleaned_barcode", "gtin14", "valid_gtin", "input_name",
        "product_name", "enhanced_product_name", "source_product_name", "family", "brand", "manufacturer", "category",
        "display_size", "selling_uom", "pack_count", "net_content_value", "net_content_unit",
        "total_content_value", "total_content_unit", "price_comparison_unit", "country_of_origin",
        "image_url", "image_source_url", "image_rights_note", "country_origin_source_url",
        "confidence", "review_status", "warnings", "source_summary", "source_urls", "source_candidates_json",
    ]
    return [c for c in preferred if c in df.columns] + [c for c in df.columns if c not in preferred]


def metric_card(label: str, value: str, caption: str = "", kind: str = "") -> None:
    st.markdown(
        f'<div class="metric-card metric-{kind}"><div class="label">{label}</div><div class="value">{value}</div><div class="caption">{caption}</div></div>',
        unsafe_allow_html=True,
    )


def topbar(title: str, subtitle: str) -> None:
    st.markdown(
        f"""
        <div class="topbar">
          <div class="title-wrap">
            <h1>{title} <span style="color:#10d9ff">✦</span></h1>
            <p>{subtitle}</p>
          </div>
          <div class="global-search"><span>⌕&nbsp;&nbsp;Search products, barcodes, families...</span><span style="font-size:.74rem;border:1px solid rgba(255,255,255,.1);padding:.1rem .35rem;border-radius:7px;">⌘K</span></div>
          <div class="global-actions">
            <div class="icon-btn">♡<span class="badge-dot">3</span></div>
            <div class="icon-btn">?</div>
            <div class="user-pill"><div class="avatar">AM</div><div style="line-height:1.1"><b>Alex Morgan</b><br><span style="color:#8992a3;font-size:.78rem;">Admin</span></div></div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def hero(title: str, text: str) -> None:
    st.markdown(f'<div class="hero-v3"><h2>{title}</h2><p>{text}</p></div>', unsafe_allow_html=True)


def save_current_settings() -> None:
    settings = {key: st.session_state.get(key, DEFAULT_SETTINGS.get(key)) for key in DEFAULT_SETTINGS.keys()}
    save_settings(settings)


def render_sidebar() -> str:
    with st.sidebar:
        if LOGO_B64:
            st.markdown(f'<div class="sidebar-logo"><img src="data:image/png;base64,{LOGO_B64}" alt="Grand Content Hub" /></div>', unsafe_allow_html=True)
        else:
            st.markdown("### Grand Content Hub  `V3`")

        for section, items in NAV_GROUPS:
            if section:
                st.markdown(f'<div class="nav-section">{section}</div>', unsafe_allow_html=True)
            for label, icon in items:
                selected = st.session_state.nav_page == label
                if selected:
                    st.markdown(f'<div class="nav-selected"><span class="icon">{icon}</span><span>{label}</span></div>', unsafe_allow_html=True)
                else:
                    if st.button(f"{icon}  {label}", key=f"nav_{label}", use_container_width=True):
                        st.session_state.nav_page = label
                        st.rerun()
        st.markdown(
            """
            <div class="sidebar-card">
              <div class="plan-row"><div><span style="color:#8a94a6;font-size:.8rem;">Plan</span><br><b style="color:#10d9ff;">Enterprise</b></div><div style="background:linear-gradient(90deg,#0ea5e9,#2563eb);padding:.48rem .75rem;border-radius:10px;font-weight:900;">Manage</div></div>
              <div style="margin-top:1rem;color:#a6adbb;font-size:.82rem;">Records this month</div>
              <div class="mini-progress"><span></span></div>
              <div><b style="color:#10d9ff;">123,450</b> <span style="color:#8a94a6;">/ 250,000</span></div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        return st.session_state.nav_page


def render_family_panel(limit: int = 3) -> None:
    st.markdown('<div class="g-card"><div style="display:flex;justify-content:space-between;gap:.75rem;align-items:flex-start;"><div><h3 style="margin-bottom:.15rem;">Families & Naming Rules</h3><div class="small-muted">Define how product families are recognized and named.</div></div><div style="background:linear-gradient(90deg,#7c3aed,#9333ea);padding:.55rem .8rem;border-radius:12px;font-weight:900;white-space:nowrap;">Save Config</div></div>', unsafe_allow_html=True)
    df = family_rows_to_dataframe(st.session_state.family_df)
    color_cycle = [("#10d9ff", "🧴"), ("#f97316", "🍟"), ("#ff3d7f", "🥤"), ("#22c55e", "🛒"), ("#7c3aed", "◇")]
    for idx, row in df.head(limit).iterrows():
        color, icon = color_cycle[idx % len(color_cycle)]
        active = "Active" if bool(row.get("enabled", True)) else "Off"
        st.markdown(
            f"""
            <div class="family-card" style="box-shadow:inset 4px 0 0 {color};">
              <div class="family-head"><div class="family-name" style="color:{color};"><span class="family-icon" style="background:{color}22;color:{color};">{icon}</span>{row.get('family','Family')}</div><span style="font-size:.8rem;">{active}</span></div>
              <div class="small-muted" style="margin:.65rem 0 .32rem;">Naming Convention</div>
              <div class="token-input">{friendly_template(str(row.get('naming_format','')))}</div>
              <div class="small-muted" style="margin-top:.65rem;">Example</div>
              <div style="font-size:.86rem; color:#f8fafc;">{row.get('example','')}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    if st.button("＋ Add / Edit Families", use_container_width=True):
        st.session_state.nav_page = "Naming Rules"
        st.rerun()
    st.markdown('<div class="info-box">💡 Use tokens like <b>[Brand]</b>, <b>[Variant]</b>, <b>[Size]</b>, <b>[Flavor]</b>. These tokens will be replaced with actual values.</div></div>', unsafe_allow_html=True)


def render_source_toggles() -> None:
    st.markdown(
        '<div class="step-title">3. Data Source</div>'
        '<div class="step-subtitle">Product details, images, and country of origin are fetched from public web pages using the Internet Scraper.</div>',
        unsafe_allow_html=True,
    )
    st.session_state.provider_names = ["Internet Scraper"]
    st.session_state.allowed_domains = st.text_input(
        "Scrape domains (comma-separated)",
        value=st.session_state.allowed_domains,
        help="Only scrape product pages from these domains. Separate multiple domains with commas.",
        placeholder=DEFAULT_SCRAPE_DOMAINS,
        key="scrape_domains_enrichment",
    )
    st.caption("Default: gcc.luluhypermarket.com, www.carrefouruae.com")
    st.info("Internet Scraper is enabled. It searches the configured domains for each barcode.")
    if st.session_state.offline_only:
        st.warning("Offline mode is ON. Only the local catalog and barcode validation will run.")


def load_inputs(uploaded_file, pasted_text: str) -> pd.DataFrame:
    frames = []
    if uploaded_file is not None:
        frames.append(read_upload(uploaded_file))
    pasted_df = pasted_to_dataframe(pasted_text)
    if not pasted_df.empty:
        frames.append(pasted_df)
    if not frames:
        return pd.DataFrame()
    df = pd.concat(frames, ignore_index=True).fillna("")
    return df.drop_duplicates().reset_index(drop=True)


def run_enrichment(work_df: pd.DataFrame, row_limit: int | None = None) -> pd.DataFrame:
    if work_df.empty:
        return pd.DataFrame()
    barcode_col, name_col = detect_columns(work_df)
    if row_limit and row_limit > 0:
        work_df = work_df.head(row_limit)
    providers = build_providers(st.session_state.local_catalog_df)
    progress = st.progress(0, text="Starting enrichment...")
    status = st.empty()
    rows: List[Dict[str, Any]] = []
    total = len(work_df)
    for idx, (_, row) in enumerate(work_df.iterrows(), start=1):
        barcode = row.get(barcode_col, "")
        status.markdown(f"Processing **{idx}/{total}** — `{barcode}`")
        try:
            enriched = enrich_one(barcode, row.get(name_col, ""), providers, family_rules=st.session_state.family_df)
            rows.append(enriched.to_dict())
        except Exception as exc:  # Keep bulk jobs moving even if one source fails unexpectedly.
            rows.append(
                EnrichedProduct(
                    input_barcode=barcode,
                    input_name=row.get(name_col, ""),
                    review_status="ERROR",
                    confidence=0,
                    warnings=f"Unexpected processing error: {exc}",
                ).to_dict()
            )
        progress.progress(idx / total, text=f"Processed {idx} of {total}")
    progress.empty()
    status.empty()
    result_df = pd.DataFrame(rows)
    if not result_df.empty:
        result_df = result_df[output_columns(result_df)]
        try:
            append_history(result_df)
        except Exception:
            pass
    return result_df


def render_results(result_df: pd.DataFrame) -> None:
    if result_df.empty:
        return
    success = int((result_df.get("review_status", pd.Series(dtype=str)) == "AUTO_APPROVE").sum())
    review = int(result_df.get("review_status", pd.Series(dtype=str)).isin(["REVIEW", "MANUAL_CHECK", "MANUAL_RESEARCH"]).sum())
    failed = int(result_df.get("review_status", pd.Series(dtype=str)).isin(["INVALID_BARCODE", "NOT_FOUND", "ERROR"]).sum())
    h1, h2 = st.columns([1.1, 1])
    with h1:
        st.markdown(f'### Enrichment Preview <span style="font-size:.8rem;background:rgba(124,58,237,.28);padding:.25rem .55rem;border-radius:999px;">{len(result_df):,} rows</span>', unsafe_allow_html=True)
    with h2:
        st.markdown(f'<div class="kpi-strip"><div class="kpi success">{success:,}<small>Auto approve</small></div><div class="kpi partial">{review:,}<small>Need review</small></div><div class="kpi failed">{failed:,}<small>Failed</small></div></div>', unsafe_allow_html=True)

    preview_cols = [
        c for c in [
            "input_barcode", "product_name", "country_of_origin", "family", "image_url", "review_status", "confidence", "display_size", "warnings", "source_urls"
        ] if c in result_df.columns
    ]
    display_df = result_df[preview_cols].copy()
    column_config = {}
    if "image_url" in display_df.columns:
        column_config["image_url"] = st.column_config.ImageColumn("Image", width="small")
    if "source_urls" in display_df.columns:
        column_config["source_urls"] = st.column_config.TextColumn("Source URLs", width="medium")
    st.dataframe(display_df, use_container_width=True, height=430, column_config=column_config, hide_index=True)

    with st.expander("Review source audit, image rights notes, and raw candidates"):
        st.dataframe(result_df, use_container_width=True, height=360, hide_index=True)

    d1, d2, d3 = st.columns([1, 1, 2])
    with d1:
        st.download_button("▣ Export Excel", data=dataframe_to_xlsx_bytes(result_df), file_name="grand_content_hub_enriched_products_v3.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", use_container_width=True)
    with d2:
        st.download_button("▤ Export CSV", data=dataframe_to_csv_bytes(result_df), file_name="grand_content_hub_enriched_products_v3.csv", mime="text/csv", use_container_width=True)
    with d3:
        st.markdown('<div class="warning-line">Images from public web pages are flagged for rights verification. Country of origin is never inferred from barcode prefix.</div>', unsafe_allow_html=True)


def render_barcode_enrichment() -> None:
    topbar("Barcode Enrichment", "Enrich product content using trusted data sources to improve accuracy and completeness.")
    main_col, right_col = st.columns([3.25, 1.25], gap="large")
    with main_col:
        c1, c2, c3 = st.columns(3, gap="medium")
        with c1:
            with st.container(border=True):
                st.markdown('<div class="step-title">1. Upload Barcode File</div><div class="step-subtitle">Upload Excel or CSV with barcode and optional commercial_name.</div>', unsafe_allow_html=True)
                st.markdown('<div class="gradient-upload">☁<br>Drag & drop Excel or CSV file<br><span style="font-size:.8rem;font-weight:600;">Supports .xlsx, .xls, .csv</span></div>', unsafe_allow_html=True)
                uploaded_file = st.file_uploader("Choose file", type=["csv", "xlsx", "xls"], label_visibility="collapsed")
                if uploaded_file is not None:
                    st.markdown(f'<div class="file-chip"><span><span class="excel-icon">X</span>&nbsp;&nbsp;<b>{uploaded_file.name}</b></span><span class="check-circle">✓</span></div>', unsafe_allow_html=True)
        with c2:
            with st.container(border=True):
                st.markdown('<div class="step-title">2. Paste Barcodes</div><div class="step-subtitle">Paste or enter barcodes, one per line.</div>', unsafe_allow_html=True)
                pasted = st.text_area("Barcodes", value=st.session_state.sample_text, placeholder="8501234567890\n7622219423347\n8901030707015", height=174, label_visibility="collapsed")
                if st.button("▤ Sample Barcodes", use_container_width=True):
                    st.session_state.sample_text = "3017620422003\n737628064502\n5449000000996\n8000500310427\n6291003020033"
                    st.rerun()
                if not pasted and st.session_state.sample_text:
                    st.caption("Use the Sample Barcodes button to test quickly.")
        with c3:
            with st.container(border=True):
                render_source_toggles()

        with st.expander("⚙ Advanced Options", expanded=False):
            a1, a2, a3 = st.columns(3)
            with a1:
                st.session_state.offline_only = st.toggle("Offline/local catalog only", value=st.session_state.offline_only)
            with a2:
                row_limit = st.number_input("Row limit for this run", min_value=0, max_value=100000, value=0, step=25, help="0 means process all rows.")
            with a3:
                st.session_state.web_scraper_pages = st.number_input("Scraper pages per barcode", min_value=1, max_value=10, value=int(st.session_state.web_scraper_pages), step=1)
            local_catalog_upload = st.file_uploader("Optional approved local catalog first", type=["csv", "xlsx", "xls"], key="local_catalog_upload_content")
            if local_catalog_upload is not None:
                try:
                    st.session_state.local_catalog_df = read_upload(local_catalog_upload)
                    st.success(f"Loaded local catalog: {len(st.session_state.local_catalog_df):,} rows")
                except Exception as exc:
                    st.error(f"Could not read local catalog: {exc}")
            st.session_state.allowed_domains = st.text_input(
                "Scrape domains (comma-separated)",
                value=st.session_state.allowed_domains,
                help="Only scrape product pages from these domains.",
                key="scrape_domains_advanced",
            )

        input_df = pd.DataFrame()
        try:
            input_df = load_inputs(uploaded_file if 'uploaded_file' in locals() else None, pasted if 'pasted' in locals() else "")
        except Exception as exc:
            st.error(f"Could not read input: {exc}")

        action_col1, action_col2 = st.columns([2.8, 1])
        with action_col1:
            if input_df.empty:
                st.info("Upload a file or paste barcodes to start. Required column: barcode. Optional: commercial_name, supplier, category.")
            else:
                st.success(f"Ready to process {len(input_df):,} input rows.")
        with action_col2:
            run_clicked = st.button("▶ Run Enrichment", use_container_width=True)

        if run_clicked:
            if input_df.empty:
                st.error("No barcodes found. Upload a file or paste barcodes first.")
            elif not st.session_state.provider_names and st.session_state.local_catalog_df.empty:
                st.warning("No online sources selected and no local catalog loaded. The tool will only validate barcodes and parse UOM from commercial names.")
                st.session_state.last_result_df = run_enrichment(input_df, int(row_limit) if row_limit else None)
                st.toast("Enrichment complete", icon="✅")
            else:
                st.session_state.last_result_df = run_enrichment(input_df, int(row_limit) if row_limit else None)
                st.toast("Enrichment complete", icon="✅")

        render_results(st.session_state.last_result_df)

    with right_col:
        render_family_panel(limit=4)


def render_dashboard() -> None:
    topbar("Dashboard", "Command center for product content enrichment, review, and export.")
    hero("Welcome to Grand Content Hub V3", "A black-themed, colorful workspace for barcode enrichment, naming rules, images, country of origin, and content review.")
    result_df = st.session_state.last_result_df
    m1, m2, m3, m4 = st.columns(4)
    with m1: metric_card("Families", str(len(st.session_state.family_df)), "configured rules", "cyan")
    with m2: metric_card("Sources", str(len(st.session_state.provider_names)), "enabled online providers", "green")
    with m3: metric_card("Last run", f"{len(result_df):,}", "rows processed", "orange")
    with m4: metric_card("Local catalog", f"{len(st.session_state.local_catalog_df):,}", "approved rows loaded", "pink")
    st.markdown("### Quick actions")
    q1, q2, q3 = st.columns(3)
    with q1:
        with st.container(border=True):
            st.markdown("#### ▥ Barcode Enrichment\nUpload barcodes and fetch product content online.")
            if st.button("Start Enrichment", use_container_width=True):
                st.session_state.nav_page = "Barcode Enrichment"
                st.rerun()
    with q2:
        with st.container(border=True):
            st.markdown("#### ◇ Naming Rules\nConfigure how each product family should be named.")
            if st.button("Configure Naming", use_container_width=True):
                st.session_state.nav_page = "Naming Rules"
                st.rerun()
    with q3:
        with st.container(border=True):
            st.markdown("#### ◉ Sources\nManage API keys, web scraping, and approved domains.")
            if st.button("Configure Sources", use_container_width=True):
                st.session_state.nav_page = "Sources"
                st.rerun()


def render_content_library() -> None:
    topbar("Content", "Review enriched product content before publishing to the website or app.")
    result_df = st.session_state.last_result_df
    if result_df.empty:
        hero("No active enrichment results yet", "Go to Barcode Enrichment, run a batch, then return here to review and export approved content.")
        if st.button("Open Barcode Enrichment", use_container_width=False):
            st.session_state.nav_page = "Barcode Enrichment"
            st.rerun()
        return
    tabs = st.tabs(["Review Queue", "Approved", "Needs Review", "Image Rights"])
    with tabs[0]:
        render_results(result_df)
    with tabs[1]:
        approved = result_df[result_df.get("review_status", pd.Series(dtype=str)) == "AUTO_APPROVE"]
        st.dataframe(approved, use_container_width=True, height=520, hide_index=True)
    with tabs[2]:
        review = result_df[result_df.get("review_status", pd.Series(dtype=str)).isin(["REVIEW", "MANUAL_CHECK", "MANUAL_RESEARCH"])]
        st.dataframe(review, use_container_width=True, height=520, hide_index=True)
    with tabs[3]:
        rights = result_df[result_df.get("image_rights_note", pd.Series(dtype=str)).astype(str).str.len() > 0]
        st.dataframe(rights, use_container_width=True, height=520, hide_index=True)


def render_naming_rules() -> None:
    topbar("Naming Rules", "Create family-specific naming formats with UOM rules.")
    hero("Family Naming Configuration", "For detergent you can append UOM at the end. For chips you can remove UOM from the enhanced name. Use friendly tokens like [Brand], [Product Line], [Variant], [Size].")
    uploaded_family = st.file_uploader("Upload family configuration JSON/CSV/Excel", type=["json", "csv", "xlsx", "xls"], key="family_config_upload")
    if uploaded_family is not None:
        try:
            if uploaded_family.name.lower().endswith(".json"):
                payload = json.loads(uploaded_family.getvalue().decode("utf-8"))
                st.session_state.family_df = family_rows_to_dataframe(payload)
            else:
                st.session_state.family_df = family_rows_to_dataframe(read_upload(uploaded_family))
            st.success("Family configuration loaded.")
        except Exception as exc:
            st.error(f"Could not load family configuration: {exc}")

    edited = st.data_editor(
        family_rows_to_dataframe(st.session_state.family_df),
        num_rows="dynamic",
        use_container_width=True,
        column_order=FAMILY_COLUMNS,
        hide_index=True,
        key="family_editor_v3",
        column_config={
            "enabled": st.column_config.CheckboxColumn("Active"),
            "family": st.column_config.TextColumn("Family", required=True),
            "keywords": st.column_config.TextColumn("Recognition keywords"),
            "naming_format": st.column_config.TextColumn("Naming format"),
            "include_uom": st.column_config.CheckboxColumn("Include UOM"),
            "uom_position": st.column_config.SelectboxColumn("UOM Position", options=["suffix", "prefix", "omit"]),
            "remove_uom_from_base": st.column_config.CheckboxColumn("Remove UOM from base"),
            "title_case": st.column_config.CheckboxColumn("Title case"),
        },
    )
    b1, b2, b3, b4 = st.columns(4)
    with b1:
        if st.button("💾 Save Configuration", use_container_width=True):
            st.session_state.family_df = family_rows_to_dataframe(edited)
            save_family_dataframe(st.session_state.family_df)
            st.success(f"Saved family rules to MongoDB ({MONGODB_DB_NAME}).")
    with b2:
        if st.button("↩ Reset Defaults", use_container_width=True):
            st.session_state.family_df = default_family_dataframe()
            save_family_dataframe(st.session_state.family_df)
            st.success("Defaults restored.")
            st.rerun()
    with b3:
        st.download_button("⬇ JSON", data=family_rows_to_json(edited).encode("utf-8"), file_name="grand_content_hub_family_rules.json", mime="application/json", use_container_width=True)
    with b4:
        st.download_button("⬇ CSV", data=dataframe_to_csv_bytes(family_rows_to_dataframe(edited)), file_name="grand_content_hub_family_rules.csv", mime="text/csv", use_container_width=True)

    st.markdown("### Live naming preview")
    p1, p2, p3, p4 = st.columns(4)
    with p1:
        sample_name = st.text_input("Source name", value="Tide Original HE Liquid Laundry Detergent Lavender 2.72L")
    with p2:
        sample_brand = st.text_input("Brand", value="Tide")
    with p3:
        sample_category = st.text_input("Category", value="Detergent")
    with p4:
        sample_size = st.text_input("Detected UOM", value="2.72L")
    preview = apply_naming_convention(sample_name, sample_brand, sample_category, sample_size, edited)
    st.success(f"Enhanced name: {preview['enhanced_name']}  |  Family: {preview['family']}  |  Rule: {friendly_template(preview['naming_convention'])}")


def render_sources() -> None:
    topbar("Sources", "Configure Internet Scraper behavior and optional local catalog priority.")
    tabs = st.tabs(["Internet Scraper", "Approved Local Catalog", "Save Settings"])
    with tabs[0]:
        st.session_state.offline_only = st.toggle("Offline/local check only", value=st.session_state.offline_only, help="Disable all internet calls.")
        st.session_state.user_agent = st.text_input("Browser User-Agent", value=st.session_state.user_agent)
        s1, s2, s3 = st.columns(3)
        with s1:
            st.session_state.web_scraper_delay = st.number_input("Delay per web request, seconds", min_value=0.0, max_value=30.0, value=float(st.session_state.web_scraper_delay), step=0.5)
        with s2:
            st.session_state.web_scraper_results = st.number_input("Search results to collect", min_value=1, max_value=30, value=int(st.session_state.web_scraper_results), step=1)
        with s3:
            st.session_state.web_scraper_pages = st.number_input("Pages to scrape per barcode", min_value=1, max_value=10, value=int(st.session_state.web_scraper_pages), step=1)
        st.session_state.web_scraper_terms = st.text_input("Extra search terms", value=st.session_state.web_scraper_terms)
        st.session_state.allowed_domains = st.text_input(
            "Scrape domains (comma-separated)",
            value=st.session_state.allowed_domains,
            help="Only scrape product pages from these domains. Separate multiple domains with commas.",
            placeholder=DEFAULT_SCRAPE_DOMAINS,
            key="scrape_domains_sources",
        )
        st.caption(f"Default: {DEFAULT_SCRAPE_DOMAINS}")
        st.session_state.blocked_domains = st.text_area("Additional blocked domains", value=st.session_state.blocked_domains, height=90)
        st.info("The scraper searches DuckDuckGo and Bing, then reads public product pages. It does not bypass CAPTCHAs, logins, or paywalls.")
    with tabs[1]:
        local_catalog_upload = st.file_uploader("Upload approved local catalog", type=["csv", "xlsx", "xls"], key="config_local_catalog_upload")
        if local_catalog_upload is not None:
            try:
                st.session_state.local_catalog_df = read_upload(local_catalog_upload)
                st.success(f"Loaded local catalog: {len(st.session_state.local_catalog_df):,} rows")
            except Exception as exc:
                st.error(f"Could not read local catalog: {exc}")
        if not st.session_state.local_catalog_df.empty:
            st.dataframe(st.session_state.local_catalog_df.head(50), use_container_width=True, height=380)
            if st.button("Clear local catalog"):
                st.session_state.local_catalog_df = pd.DataFrame()
                st.rerun()
        else:
            st.caption("No local catalog loaded in this session.")
    with tabs[2]:
        if st.button("💾 Save source/settings configuration", use_container_width=True):
            save_current_settings()
            st.success(f"Saved settings to MongoDB ({MONGODB_DB_NAME}).")


def render_configuration() -> None:
    topbar("Configuration", "Manage naming rules, sources, scraper behavior, and app settings.")
    t1, t2, t3 = st.tabs(["Families", "Sources", "App Settings"])
    with t1:
        render_naming_rules()
    with t2:
        render_sources()
    with t3:
        st.markdown("### App Settings")
        st.write("Database:", MONGODB_DB_NAME)
        st.write("Storage backend: MongoDB")
        if st.button("Save all current non-secret settings"):
            save_current_settings()
            save_family_dataframe(st.session_state.family_df)
            st.success("Saved.")


def render_history() -> None:
    topbar("History", "View recent enrichment exports saved by the app.")
    entries = recent_history()
    if not entries:
        st.info("No history yet. Run an enrichment batch first.")
        return
    for entry in entries:
        with st.container(border=True):
            st.markdown(f"#### {history_label(entry)}")
            try:
                rows = load_history_rows(entry["id"])
                df = pd.DataFrame(rows).fillna("") if rows else pd.DataFrame()
                st.caption(f"{len(df):,} rows")
                st.dataframe(df.head(20), use_container_width=True, hide_index=True)
                csv_bytes = history_csv_bytes(entry["id"])
                if csv_bytes:
                    st.download_button(
                        "Download CSV",
                        data=csv_bytes,
                        file_name=entry.get("name") or "enrichment.csv",
                        mime="text/csv",
                        key=f"hist_{entry['id']}",
                    )
            except Exception as exc:
                st.warning(f"Could not open: {exc}")


def render_placeholder(page: str) -> None:
    topbar(page, "This module is included in the V3 navigation and ready for the next implementation phase.")
    hero(f"{page} module", "The main Barcode Enrichment, Content, Configuration, Sources, and Naming Rules modules are active. This page can be extended with your workflow requirements.")
    st.markdown("### Suggested next features")
    st.markdown(
        """
- Product approval workflow with roles and comments.
- Asset/image approval queue with rights status.
- PIM/CMS connector to push approved rows to your website and app.
- Department/category mapping rules.
        """
    )


page = render_sidebar()

try:
    if page == "Dashboard":
        render_dashboard()
    elif page == "Barcode Enrichment":
        render_barcode_enrichment()
    elif page == "Content":
        render_content_library()
    elif page == "Configuration":
        render_configuration()
    elif page == "Sources":
        render_sources()
    elif page == "Naming Rules":
        render_naming_rules()
    elif page == "History":
        render_history()
    elif page == "Bulk Operations":
        render_barcode_enrichment()
    else:
        render_placeholder(page)
except Exception as exc:
    st.error("The app hit an unexpected error.")
    st.exception(exc)
