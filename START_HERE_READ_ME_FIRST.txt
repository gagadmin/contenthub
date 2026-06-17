GRAND CONTENT HUB V3 - START HERE
=================================

1) To check the UI/UX quickly, open:
   OPEN_WEB_VERSION_HERE.html

2) To open the offline UI preview directly, open:
   WEB_PREVIEW\index.html
   or double-click:
   OPEN_PREVIEW_WINDOWS.bat

3) To run the full web app locally on Windows, double-click:
   Run_App_Windows.bat
   Then open: http://localhost:8501

4) To run on Mac/Linux:
   chmod +x Run_App_Mac_Linux.sh
   ./Run_App_Mac_Linux.sh

5) To host online for the team with Docker:
   copy .env.example .env
   edit .env
   docker compose up --build
   Then open: http://server-ip:8501

Main modules included:
- Black/colorful Grand Content Hub V3 UI
- Sidebar pages: Dashboard, Content, Barcode Enrichment, Configuration, Sources, Naming Rules, History
- Barcode validation and GTIN-14 normalization
- Online enrichment providers
- Internet scraper fallback for product details, images, and country-of-origin text
- Family-based naming conventions
- Image URL and image-rights notes
- Excel/CSV export
- Persistent naming configuration in data/family_rules.json

Important:
- Country of origin is NOT inferred from barcode prefix.
- Scraped images must be reviewed for usage rights before publishing.
- For production scraping, restrict allowed domains to supplier/manufacturer/approved retailer websites.
