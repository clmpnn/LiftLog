---
title: Deploying
---

# Deploying to a free host

[All docs](index.md)

These notes use Render for the app and Neon for the database. Both have a free
plan. The limits below were checked in December 2026.

Render also offers a free PostgreSQL, but it expires after 30 days and is deleted
14 days later. A workout log should last longer than that. Neon's free plan has
no time limit.

## 1. Create the database

1. Create a project on [Neon](https://neon.com).
2. Press **Connect** and turn **Connection pooling** off. The app runs its
   migrations over this connection, and Neon asks for a direct one for that.
3. Copy the connection string. It starts with `postgresql://`, and its host name
   does not contain `-pooler`.

## 2. Create the web service

On [Render](https://render.com), create a **Web Service** from your GitHub
repository with these values:

| Setting | Value |
| --- | --- |
| Language | Python 3 |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT` |
| Instance Type | Free |
| Health Check Path | `/login` |

Add these environment variables:

| Name | Value |
| --- | --- |
| `DATABASE_URL` | the connection string from Neon |
| `SECRET_KEY` | your own key, see below |
| `PYTHON_VERSION` | `3.13.18`, the version the app was tested with |

Make the key on your own machine:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Do not copy your local `.env` to the host. Leave `COOKIE_SECURE` out, because the
login cookie is limited to https unless that setting turns it off. If
`SECRET_KEY` is still the example value, the app refuses to start.

## 3. Know the limits

- After 15 minutes without a visit, Render puts a free service to sleep. The next
  visit takes about a minute.
- Anyone who finds the address can sign up. They get an empty log of their own
  and cannot see yours.

## Publishing these docs

GitHub Pages can publish a branch from its root or from a folder called `docs`,
and this folder is called `docs-site`. The workflow in
`.github/workflows/docs.yml` takes care of that.

1. In the repository, go to **Settings > Pages** and set **Source** to
   **GitHub Actions**.
2. Push to `main`, or run **Publish docs** from the **Actions** tab.

On GitHub's free plan the repository has to be public.
