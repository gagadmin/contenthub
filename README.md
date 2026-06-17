# Grand Content Hub V3

Grand Content Hub V3 is a web-based grocery product content enrichment tool. It lets a content team upload bulk barcodes, fetch product details from online sources, apply family-based naming rules, preview images and country-of-origin evidence, and export enriched catalog data for website/app upload.

## What is new in V3

- New **Grand Content Hub** branding using the uploaded logo style with updated wordmark.
- Black/dark UI with colorful buttons, cards, KPI chips, and sidebar navigation.
- Multi-page app: Dashboard, Content, Barcode Enrichment, Configuration, Sources, Naming Rules, History, and placeholders for future modules.
- Family naming rules with friendly tokens such as `[Brand]`, `[Product Line]`, `[Variant]`, `[Size]`.
- Example rule behavior:
  - Detergent: include UOM at the end.
  - Chips: omit UOM from the enhanced product name.
- Online enrichment providers plus local catalog priority.
- Internet scraper fallback for public product pages.
- Image URL capture with image-rights notes.
- Country of origin field with source URL where available.
- Persistent family configuration stored in `data/family_rules.json`.

## Quick UI preview

Open:

```text
OPEN_WEB_VERSION_HERE.html
```

or:

```text
WEB_PREVIEW/index.html
```

The preview opens directly in Chrome/Edge and does not require installation. It is only for checking the UI and sample workflow. The full internet enrichment requires the Python/Streamlit app.

## Run locally on Windows

Double-click:

```text
Run_App_Windows.bat
```

Then open:

```text
http://localhost:8501
```

## Run locally on Mac/Linux

```bash
chmod +x Run_App_Mac_Linux.sh
./Run_App_Mac_Linux.sh
```

## Run manually

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
streamlit run app.py
```

## Host online with Docker

```bash
cp .env.example .env
# edit .env

docker compose up --build
```

Open:

```text
http://localhost:8501
```

For a real company URL, deploy the Docker app on a server and place it behind your normal authentication/reverse proxy.

## Input file format

Required column:

```text
barcode
```

Optional columns:

```text
commercial_name
supplier
category
```

Example:

```csv
barcode,commercial_name,supplier,category
3017620422003,Nutella 350g,,Spreads
737628064502,Thai Kitchen Coconut Milk,,Grocery
```

## Sources

The full app can use:

- Approved local catalog uploaded by your team.
- Open Food Facts.
- UPCitemdb.
- Barcode Lookup API.
- Go-UPC API.
- Internet Scraper fallback using public search results and product-page parsing.

For production, use supplier/manufacturer/approved domains first. Configure allowed scraper domains in the Sources page or `.env`.

## Important safety and content notes

- The tool does **not** infer country of origin from barcode prefix.
- Country of origin is only filled when a source returns origin text or structured product data.
- Public web images are flagged as needing rights verification before publishing.
- The scraper does not bypass CAPTCHAs, logins, paywalls, robots controls, or anti-bot systems.

## Build Windows EXE

A Windows `.exe` must be built on Windows:

```text
Build_Windows_EXE.bat
```

Output:

```text
dist\GrandContentHubV3.exe
```

## Project structure

```text
app.py                         Streamlit web app
WEB_PREVIEW/index.html          Offline UI preview
assets/                         Grand Content Hub logo and design reference
src/                            Barcode, UOM, family rules, providers, enrichment engine
data/                           Persistent settings/history after running
Run_App_Windows.bat             One-click local web launcher
Build_Windows_EXE.bat           Windows EXE builder
Dockerfile / docker-compose.yml Web hosting files
```
