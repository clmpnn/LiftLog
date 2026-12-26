# Lift Log

A private workout log for one person. Start a workout, add sets, then finish it or
skip it. Every exercise name links to a Google search for how to do it, or to a
reference you choose.

**Live demo:** https://liftlog-fawn.vercel.app

The product is one rule: **you can have one open workout at a time.**

<!-- Screenshot placeholder. These two images use sample data. Replace the files in
     screenshots/ with your own. -->
<p>
  <img src="screenshots/today-closed.png" width="270" alt="Today on a white page: No workout open, and one Start workout button">
  <img src="screenshots/today-open.png" width="270" alt="Today on a yellow page: Open since 9:00 PM, three sets, an Add a set link, and Done and Skip buttons">
</p>

The page is yellow while a workout is open, so you cannot forget one.

## The rule

- A user has at most one open session. Starting a second one fails with 409.
- **Done** and **Skip** close a session for good. After that, adding a set or
  closing it again fails with 409.
- Skipped sessions stay in the history. A single session or set can never be deleted.
- **Clear everything**, on History, is the one way to delete anything. It empties your
  whole log, including an open session, and leaves your account and everyone else's
  log alone.
- Nobody can read or change someone else's session. Trying fails with 403.

PostgreSQL enforces the first point itself, with a partial unique index:

```sql
CREATE UNIQUE INDEX uq_sessions_one_open_per_user ON sessions (user_id) WHERE status = 'open';
```

The app does not check first and insert second, because two requests at the same
moment could both pass the check. It tries the insert, and if the index refuses, it
answers 409. Even a direct insert that goes around the app cannot create a second
open session.

## Setup

You need Python 3.11 or newer, and Docker for PostgreSQL. The app itself runs on
your machine.

```bash
docker compose up -d --wait        # start PostgreSQL
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env
alembic upgrade head               # create the tables
uvicorn app.main:app --reload      # start the app
```

Open <http://localhost:8000> and sign up.

## Run the tests

With PostgreSQL running:

```bash
pytest
```

The tests use a real PostgreSQL, because the rule lives there. They drop and
recreate their own database, `liftlog_test`, and never touch your data.

[`tests/test_required.py`](tests/test_required.py) holds the ten behaviours the app
was specified with, in order. The other files cover what could break them: eight
starts at the same moment, a set added while the session is closing, values at and
just past every limit, and what each page shows.

## What is where

| Path | What it holds |
| --- | --- |
| `app/workouts.py` | The rules for sessions and sets. Start reading here. |
| `app/models.py` | The three tables, with the index and the other constraints |
| `app/schemas.py` | Limits and messages for every field |
| `app/links.py` | The Google link |
| `app/auth.py` | Accounts and the login cookie |
| `app/api.py`, `app/pages.py` | The JSON API and the HTML pages, both thin |
| `migrations/` | The Alembic migration that creates the tables |
| [`docs-site/`](docs-site/index.md) | The documentation, ready for GitHub Pages |
| [`qa/`](qa/test-cases.md) | Fourteen manual test cases and three example bug reports |

[Deploying](docs-site/deploy.md) has notes for a free host and for publishing the
docs.

## Decisions

- **Bad input is a 400.** FastAPI's own answer would be 422.
- **A session that does not exist answers 403**, the same as someone else's.
  A 404 would let anyone find out which ids are in use.
- **Clearing your log takes a tick and your password**, because it cannot be undone.
  The password stops someone with your unlocked phone or a stolen login cookie. The
  tick stops a password manager that fills in and sends forms by itself.
- **Weight has no unit.** Log in kg or in lb, but stick to one.
- **Sets are numbered within the session**, not per exercise.
- **The pages work without JavaScript.** A small script shows times in your time
  zone and stops a double tap from saving a set twice.

## Commit history

This first version was written in one pass, so it arrives in one piece. The
expected history from here on is small commits: one rule, route or fix at a time,
each with its test.

## What I would fix next

1. **Correct a set while the session is open.** A typo is permanent today.
2. **Limit login attempts.** Nothing slows down password guessing yet.
3. **Close sign-up after the first account.** This is a log for one person, but
   anyone who finds the address can create an account.
4. **Sign out everywhere.** Signing out clears the cookie in one browser. A stolen
   copy would keep working until its 14 days are over.
5. **Load the history in pages.** It loads every closed session at once.
6. **Run the tests on every push.**
