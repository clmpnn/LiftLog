---
title: Deploying
---

# Deploying to a free host

[All docs](index.md)

These notes use Neon for the database, and Vercel or Render for the app. All three
have a free plan. The [live demo](https://liftlog-fawn.vercel.app) runs on Vercel. The
limits below were checked in December 2026.

Render also offers a free PostgreSQL, but it expires after 30 days and is deleted
14 days later. A workout log should last longer than that. Neon's free plan has
no time limit.

## 1. Create the database

1. Create a project on [Neon](https://neon.com).
2. Press **Connect** and turn **Connection pooling** off. The app runs its
   migrations over this connection, and Neon asks for a direct one for that.
3. Copy the connection string. It starts with `postgresql://`, and its host name
   does not contain `-pooler`.

## 2. Make a key

The key signs the login cookie. Make your own one on your own machine, and keep it:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Do not copy your local `.env` to a host. If `SECRET_KEY` is still the example value, the
app refuses to start there. Leave `COOKIE_SECURE` out, because the login cookie is limited
to https unless that setting turns it off.

## 3a. Put the app on Vercel

Vercel does not create the tables, so do that first, from the project folder on your own
machine:

```bash
export DATABASE_URL="postgresql://..."    # the connection string from Neon
export SECRET_KEY="..."                   # your key from step 2
alembic upgrade head
```

In PowerShell, write `$env:DATABASE_URL = "postgresql://..."` instead of `export`, and the
same for the key.

1. Open [vercel.com/new](https://vercel.com/new) and press **Import** next to the
   repository. Vercel sees by itself that this is a FastAPI app.
2. Under **Environment Variables**, add `DATABASE_URL` and `SECRET_KEY` with the same two
   values.
3. Press **Deploy**.

Every push to `main` puts the new version online. If a new version changes the tables, run
`alembic upgrade head` as above before you push it.

## 3b. Or put it on Render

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
| `SECRET_KEY` | your key from step 2 |
| `PYTHON_VERSION` | `3.13.18`, the version the app was tested with |

The start command creates the tables, and updates them after every push.

## Know the limits

- After five minutes without a visit, Neon puts a free database to sleep. The next page
  takes a moment longer.
- After 15 minutes without a visit, Render puts a free service to sleep as well. The next
  visit then takes about a minute.
- Vercel's free plan is for personal use only, not for a business.
- Anyone who finds the address can sign up. They get an empty log of their own
  and cannot see yours.
- The sign-in page offers [a demo](auth.md#the-demo). On a site that is only for you, turn
  it off with the environment variable `DEMO` and the value `false`.

## Password emails

People who forget their password can get a link by email, once the app has a mail
server. Without one it runs as usual, but the sign-in page does not offer it. Add these
environment variables and deploy again:

| Name | Value |
| --- | --- |
| `SMTP_HOST` | the mail server, for example `smtp.gmail.com` |
| `SMTP_USER` | your user name there, for example your Gmail address |
| `SMTP_PASSWORD` | your password there |
| `SMTP_PORT` | only if it is not 465, for example `587` |
| `MAIL_FROM` | only if the sender is not `SMTP_USER`, as in `Lift Log <log@example.com>` |
| `APP_URL` | the address of the app, as in `https://log.example.com`. Render and Vercel set it by themselves. |

**Gmail** wants an app password, not the one you sign in with:

1. Turn on 2-Step Verification for your Google account.
2. Create an app password on <https://myaccount.google.com/apppasswords>.
3. Use it as `SMTP_PASSWORD`, without the spaces.

**Render's free plan** blocks the ports 465 and 587. There you need a provider that also
offers another port, such as Brevo with `SMTP_PORT=2525`. Vercel only blocks port 25.

To try it, press **Forgot your password?** on the sign-in page and enter the address of
your own account. If the email cannot be sent, the page says so, and the log of the app
has the answer of the mail server.

## Publishing these docs

GitHub Pages can publish a branch from its root or from a folder called `docs`,
and this folder is called `docs-site`. The workflow in
`.github/workflows/docs.yml` takes care of that.

1. In the repository, go to **Settings > Pages** and set **Source** to
   **GitHub Actions**.
2. Push to `main`, or run **Deploy docs** from the **Actions** tab.

On GitHub's free plan the repository has to be public.
