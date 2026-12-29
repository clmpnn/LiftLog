---
title: "Troubleshooting: what each message means, and what to do"
description: >-
  Look for the message on your screen. Under each one: why it is there, and the steps that
  solve it. Help for the workout log Lift Log, from a lost change to a forgotten password.
---

# Troubleshooting

Look for the message on your screen. Under each one you find what it means, and what to do.

[All docs](index.md)

| Where | What you see |
| --- | --- |
| Workouts | [This workout was already open](#this-workout-was-already-open)<br>[That workout is closed](#that-workout-is-closed)<br>[This workout was changed in another tab](#this-workout-was-changed-in-another-tab)<br>[Another workout is open](#another-workout-is-open)<br>[This session does not exist or is not yours](#this-session-does-not-exist-or-is-not-yours)<br>[I want to start over](#i-want-to-start-over) |
| Signing in | [Wrong email or password](#wrong-email-or-password)<br>[The password email does not arrive](#the-password-email-does-not-arrive)<br>[This link is too old or was already used](#this-link-is-too-old-or-was-already-used) |
| The demo | [My demo is gone](#my-demo-is-gone)<br>[Too many people are trying the demo](#too-many-people-are-trying-the-demo) |
| For developers | [If you use the API](#if-you-use-the-api)<br>[If you run the app yourself](#if-you-run-the-app-yourself) |

## "This workout was already open"

<p><img src="pictures/already-open.png" width="300" alt="A yellow page that says Open since 7:33 AM. A box below says: This workout was already open. Finish or skip it before starting another."></p>

You started this workout earlier, maybe on another device, and it is still open. Only one
workout can be open at a time, and none of them closes by itself.

1. Read the time after **Open since**. That is when this workout started.
2. Press **Done** if you trained, or **Skip** if you did not.
3. The page turns white. Press **Start workout**.

The old workout is in **History** now. If it should not be there at all, press **Edit** next
to it, and then **Delete workout**.

## "That workout is closed"

<p><img src="pictures/closed.png" width="300" alt="A white page that says No workout open. A box below says: That workout is closed, so the set was not saved."></p>

You closed the workout in another tab or on another device, and this page did not know that
yet. If you pressed **Done** or **Skip**, the message says "already closed", and nothing
changed. If you were adding a set, that set was not saved.

To add a set that you forgot:

1. Open **History**. The newest workout is at the top.
2. Press **Edit** next to the workout.
3. Fill in the empty row under **Sets**.
4. Press **Save changes**.

To go on with the workout, choose **Open** in step 3 instead. It moves back to **Today**.

## "This workout was changed in another tab"

<p><img src="pictures/changed.png" width="300" alt="The page Edit workout, with a box that says: This workout was changed in another tab or on another device after you opened this page, so nothing was saved. Here it is as it is now."></p>

Something in this workout is newer than the page that you had open, such as a set that you
added on your phone. Saving would have undone that, so nothing was saved.

1. Look at the workout. The page shows it as it is now.
2. Make your change again.
3. Press **Save changes**.

## "Another workout is open"

<p><img src="pictures/another-open.png" width="300" alt="The page Edit workout, with Open chosen. A red box says: Another workout is open. Close that one first, or choose Done here."></p>

You are about to reopen an old workout, but only one can be open at a time.

- **To change the old one only**, choose **Done** and press **Save changes**. It does not have
  to be open for that.
- **To go on with the old one**, open **Today** first and press **Done** or **Skip**. Then edit
  the old one again.

## "This session does not exist or is not yours"

You deleted this workout in another tab or on another device. A deleted workout does not come
back. Press **Go to Today** to go on.

## I want to start over

1. Open **History**, and press **Clear everything** at the bottom.
2. Read how many workouts and sets will be deleted. An open workout is one of them.
3. Tick **Yes, delete all of this**, and enter your password.
4. Press **Clear everything**.

There is no undo. Your account stays, and other accounts are not touched.

## "Wrong email or password"

The message does not say which of the two is wrong. Otherwise, strangers could find out who
has an account.

1. Check Caps Lock and the language of your keyboard.
2. Read the email address once more, letter by letter.
3. Still refused? Press **Forgot your password?** and choose a new one.

## The password email does not arrive

1. Look in the spam folder.
2. Check the address that you entered. The page gives the same answer for an address without
   an account.
3. Wait five minutes, and ask again. Until then, no second email is sent.

If the sign-in page has no **Forgot your password?**, or the page says that the email could
not be sent, the problem is in the settings of the site. The owner finds the steps under
[Deploying](deploy.md#password-emails).

## "This link is too old or was already used"

<p><img src="pictures/link-too-old.png" width="300" alt="The page Forgot your password, with a box that says: This link is too old or was already used. Ask for a new one."></p>

The link in the email works once, for one hour.

1. Enter your email address on this page.
2. Press **Send link**.
3. Open the new email within an hour.

## My demo is gone

You were in the demo before, and now you see the sign-in page. A demo is deleted after a day,
with everything in it. Press **Try the demo** to get a new one.

If you want to keep what you log, [sign up](auth.md), or take the demo over while it is still
there: under **Account**, change the email and the password to your own.

## "Too many people are trying the demo"

There can be 200 demos at the same time, so that nobody can fill up the database. Each one
ends after a day. Come back tomorrow, or sign up instead. A made-up address that ends in
`@example.com` is fine for a look around.

## If you use the API

A 409 means that the request is fine, but the rules do not allow it right now. The API says
"session" where the pages say "workout".

| `detail` starts with | What to do |
| --- | --- |
| You already have an open session | Find it and close it, as shown below |
| This session is already closed | Send the whole session with [`PUT`](editing.md) instead |
| This session has changed | Get the session again, then repeat your change |

```bash
curl -b cookies.txt http://localhost:8000/sessions/open
curl -b cookies.txt -X POST http://localhost:8000/sessions/1/skip
curl -b cookies.txt -X POST http://localhost:8000/sessions
```

If the first answer is `null` and the start is still refused, you are signed in to a
different account in one of the two places.

A 403 for a session that you did have open means that it has been deleted since then.

To keep a copy of your closed sessions before you [clear your
log](endpoints.md#post-sessionsclear):

```bash
curl -b cookies.txt http://localhost:8000/sessions > history.json
```

## If you run the app yourself

### Signing in brings me back to the sign-in page

The browser is refusing the login cookie. This happens when `COOKIE_SECURE` is
on and the app is opened over plain http. For local use, check that `.env` has
this line, then restart the app:

```text
COOKIE_SECURE=false
```

### There is no password email

On your own machine, the email is not sent. It appears in the terminal where the app runs.

### pip says "No matching distribution found"

```text
ERROR: No matching distribution found for alembic==1.20.1
```

Your Python is older than 3.11, which is common on macOS. Check with
`python3 --version`. Install a newer Python, delete the `.venv` folder, and create it
again with the new version, for example `python3.13 -m venv .venv`.

### The app or Alembic stops with "Field required"

```text
2 validation errors for Settings
database_url
  Field required
secret_key
  Field required
```

The settings file is missing. Run `cp .env.example .env` in the project folder,
and run the commands from that folder.

### "SECRET_KEY is still the example value"

The key in `.env.example` is public, so the app only accepts it with a database on
your own machine. Make your own key and put it in `SECRET_KEY`:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

### "Connection refused" from PostgreSQL

The database is not running. Start it with `docker compose up -d --wait`.

If that fails because port 5432 is already in use, another PostgreSQL is running
on your machine. Change the port in two places, for example to 5433:

- in `docker-compose.yml`: `"127.0.0.1:5433:5432"`
- in `.env`: `DATABASE_URL=postgresql://liftlog:liftlog@localhost:5433/liftlog`

The tests follow `DATABASE_URL`, so they need no change.

### `relation "users" does not exist`

The tables have not been created. Run `alembic upgrade head`.

Next: [Deploying](deploy.md)
