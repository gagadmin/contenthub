# Deploy Grand Content Hub V3 as a Web App

## Option A: Docker Compose on a company server

1. Unzip the package on the server.
2. Copy the environment file:

```bash
cp .env.example .env
```

3. Edit `.env` and add API keys/contact email.
4. Start the app:

```bash
docker compose up --build -d
```

5. Open:

```text
http://server-ip:8501
```

For production, put the app behind your company authentication / VPN / reverse proxy.

## Persistent data

The Docker Compose file mounts:

```text
./data:/app/data
```

This keeps saved family rules, settings, and enrichment history outside the container.

## Important production recommendation

Use the Sources page to restrict the Internet Scraper to supplier/manufacturer/approved domains. Public images should not be published until image rights are approved.
