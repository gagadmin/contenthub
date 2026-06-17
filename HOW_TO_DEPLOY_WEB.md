# Deploy Grand Content Hub V3

## Option A: Render (recommended)

The repo includes a [Render Blueprint](https://render.com/docs/infrastructure-as-code) (`render.yaml`) for one-click deployment.

### 1. MongoDB Atlas (required)

Render does not run MongoDB for this app. Create a free cluster at [MongoDB Atlas](https://www.mongodb.com/cloud/atlas):

1. Create a cluster (M0 free tier is fine).
2. Add a database user and password.
3. Allow network access from anywhere (`0.0.0.0/0`) or Render's outbound IPs.
4. Copy the connection string, e.g. `mongodb+srv://user:pass@cluster.mongodb.net/grand_content_hub`

### 2. Deploy the Blueprint

1. Open [Render Dashboard → New Blueprint](https://dashboard.render.com/blueprint/new).
2. Connect GitHub and select **`gagadmin/contenthub`**.
3. Branch: **`main`**
4. When prompted, set the secret environment variable:
   - **`MONGODB_URI`** = your Atlas connection string
5. Click **Deploy Blueprint**.

Render builds the Docker image and exposes the app at a URL like:

```text
https://grand-content-hub-v3.onrender.com
```

### 3. After deploy

- Auto-deploy is enabled: every push to `main` redeploys the service.
- Update scrape domains in the app under **Sources → Internet Scraper** if needed.

---

## Option B: Docker Compose (local / company server)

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
