# Deploy Grand Content Hub V3

## Option A: Railway (recommended)

The repo includes `railway.toml` and a `Dockerfile` for [Railway](https://railway.com) deployment.

### 1. MongoDB (required)

Use [MongoDB Atlas](https://www.mongodb.com/cloud/atlas) or add a MongoDB plugin in Railway:

1. Create a cluster (Atlas M0 free tier is fine).
2. Add a database user and allow network access from anywhere (`0.0.0.0/0`).
3. Copy the connection string, e.g. `mongodb+srv://user:pass@cluster.mongodb.net/grand_content_hub`

### 2. Deploy from GitHub

1. Open [Railway Dashboard](https://railway.com/new).
2. Click **Deploy from GitHub repo** and select **`gagadmin/contenthub`**.
3. Railway detects the `Dockerfile` and `railway.toml` automatically.
4. Open the service **Variables** tab and add (required — do **not** use localhost):

```env
MONGODB_URI=mongodb+srv://USER:PASSWORD@CLUSTER.mongodb.net/grand_content_hub
MONGODB_DB_NAME=grand_content_hub
WEB_SCRAPER_ALLOWED_DOMAINS=gcc.luluhypermarket.com,www.carrefouruae.com
WEB_SCRAPER_USER_AGENT=Mozilla/5.0 GrandContentHub/3.0
```

> **Important:** `MONGODB_URI` must be your **MongoDB Atlas** connection string. If this variable is missing, the app falls back to `localhost` and will not work on Railway.

5. Open **Settings → Networking → Generate Domain** to get a public URL.
6. Click **Deploy** or **Redeploy** after saving variables.

Railway injects `PORT` at runtime; the app listens on `0.0.0.0:$PORT` via `start.sh`.

### 3. After deploy

- Every push to `main` can trigger a new deploy (enable in Railway service settings).
- Adjust scrape domains in the app under **Sources → Internet Scraper** if needed.

### CLI deploy (optional)

```bash
npm i -g @railway/cli
railway login
railway link
railway up
```

---

## Option B: Render

The repo includes a [Render Blueprint](https://render.com/docs/infrastructure-as-code) (`render.yaml`).

1. Create MongoDB Atlas (see above).
2. Open [Render → New Blueprint](https://dashboard.render.com/blueprint/new).
3. Connect **`gagadmin/contenthub`**, branch **`main`**.
4. Set **`MONGODB_URI`** when prompted.
5. Click **Deploy Blueprint**.

---

## Option C: Docker Compose (local / company server)

1. Copy the environment file:

```bash
cp .env.example .env
```

2. Edit `.env` and set `MONGODB_URI` (local MongoDB or Atlas).

3. Start:

```bash
docker compose up --build -d
```

4. Open `http://localhost:8501`

---

## Production notes

- Restrict the Internet Scraper to approved supplier/retailer domains.
- Do not publish scraped images until usage rights are approved.
- Keep `MONGODB_URI` and any API keys in environment variables only — never commit them.
