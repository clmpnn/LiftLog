---
title: Troubleshooting
---

# Troubleshooting

[All docs](index.md)

## I cannot start a session

`POST /sessions` answers 409:

```json
{"detail":"You already have an open session. Finish or skip it before starting another."}
```

**This means an open session still exists.** Sessions never close by themselves,
so it may be one you forgot last week. The pages show it by their colour: Today and
History are yellow while a workout is open, and Today says when it started.

Close it and start again:

- On the pages, open Today and press **Done** or **Skip**.
- With the API, find its id and close it:

  ```bash
  curl -b cookies.txt http://localhost:8000/sessions/open
  curl -b cookies.txt -X POST http://localhost:8000/sessions/1/skip
  curl -b cookies.txt -X POST http://localhost:8000/sessions
  ```

Use skip if you never trained. The session stays in your history as skipped. If it
should not be there at all, [delete it](editing.md) instead.

If `GET /sessions/open` answers `null` and the start is still refused, you are
signed in to a different account in one of the two places.

## I cannot add a set or close a session

A 409 on `/sets`, `/done` or `/skip` means that session is already closed:

```json
{"detail":"This session is already closed (done). Edit it if you want to change it."}
```

You may have closed it in another tab. If you did that by mistake, press **Edit** next
to it on History, choose **Open** and save. You can then go on where you were. To add a
forgotten set, use the same page and leave the status as it is.

If the answer is 403 for a session that you did have open, it has been deleted since
then.

## My changes were not saved

The page says that the workout was changed in another tab or on another device, or the
API answers 409:

```json
{"detail":"This session has changed since you opened it, so nothing was saved."}
```

Something in the workout is newer than the page you were on, for example a set that you
added on your phone. Saving would have undone that. The page now shows the workout as it
is, so make your change again there. With the API, get the session again first.

## I want to start over

Open History and press **Clear everything** at the bottom. It deletes all of your
workouts and sets, including an open workout, once you tick the box and enter your
password. Your account stays, and other accounts are not touched.

There is no undo. To keep a copy of your closed workouts, save them first:

```bash
curl -b cookies.txt http://localhost:8000/sessions > history.json
```

The API can do the same with [`POST /sessions/clear`](endpoints.md#post-sessionsclear).

## The password email does not arrive

- On your own machine it is not sent at all. Look in the terminal where the app runs.
- Look in the spam folder.
- Check the address. The page gives the same answer for an address without an account.
- Wait five minutes before you ask again. Until then, no second email is sent.

If the sign-in page has no **Forgot your password?**, or the page says that the email
could not be sent, the problem is in the settings of the site. See
[Deploying](deploy.md#password-emails).

## My demo is gone

The app shows the sign-in page, although you were in the demo before. A demo is deleted
after a day, with everything in it. Press **Try the demo** to get a new one.

If you want to keep what you log, [sign up](auth.md), or take the demo over while it is still
there: under **Account**, change the email and the password to your own.

## The demo says "Too many people are trying the demo"

There can be 200 demos at the same time, so that nobody can fill up the database. Each one
ends after a day. Come back later, or sign up instead. A made-up address that ends in
`@example.com` is fine for a look around.

## Signing in brings me back to the sign-in page

The browser is refusing the login cookie. This happens when `COOKIE_SECURE` is
on and the app is opened over plain http. For local use, check that `.env` has
this line, then restart the app:

```text
COOKIE_SECURE=false
```

## pip says "No matching distribution found"

```text
ERROR: No matching distribution found for alembic==1.20.1
```

Your Python is older than 3.11, which is common on macOS. Check with
`python3 --version`. Install a newer Python, delete the `.venv` folder, and create it
again with the new version, for example `python3.13 -m venv .venv`.

## The app or Alembic stops with "Field required"

```text
2 validation errors for Settings
database_url
  Field required
secret_key
  Field required
```

The settings file is missing. Run `cp .env.example .env` in the project folder,
and run the commands from that folder.

## "SECRET_KEY is still the example value"

The key in `.env.example` is public, so the app only accepts it with a database on
your own machine. Make your own key and put it in `SECRET_KEY`:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

## "Connection refused" from PostgreSQL

The database is not running. Start it with `docker compose up -d --wait`.

If that fails because port 5432 is already in use, another PostgreSQL is running
on your machine. Change the port in two places, for example to 5433:

- in `docker-compose.yml`: `"127.0.0.1:5433:5432"`
- in `.env`: `DATABASE_URL=postgresql://liftlog:liftlog@localhost:5433/liftlog`

The tests follow `DATABASE_URL`, so they need no change.

## `relation "users" does not exist`

The tables have not been created. Run `alembic upgrade head`.

Next: [Deploying](deploy.md)
