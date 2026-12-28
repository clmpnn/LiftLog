# Lift Log

[![Tests](https://github.com/clmpnn/LiftLog/actions/workflows/tests.yml/badge.svg)](https://github.com/clmpnn/LiftLog/actions/workflows/tests.yml)

A workout diary with one rule: **you can have one workout open at a time.** The database
keeps that rule itself, so not even two taps at the same moment can break it.

**Live app:** https://liftlog-fawn.vercel.app. Press **Try the demo** to look around with
sample workouts, without signing up.

**Documentation:** https://clmpnn.github.io/LiftLog/, with
[troubleshooting](https://clmpnn.github.io/LiftLog/troubleshooting.html) sorted by the
message you see on the screen.

<p>
  <img src="screenshots/today-closed.png" width="270" alt="Today on a white page: No workout open, and one Start workout button">
  <img src="screenshots/today-open.png" width="270" alt="Today on a yellow page: Open since 9:00 PM, three sets, links to add a set and to edit the workout, and Done and Skip buttons">
  <img src="screenshots/edit.png" width="270" alt="Edit workout: the status, the start, the end, and every set as a row of fields">
</p>

The page is yellow while a workout is open, so you cannot forget one. You start a workout,
add sets, then finish it or skip it. Anything you logged can be corrected later.

If you have two minutes, these show the project best:

- [Three bug reports](qa/bug-reports) and [26 manual test cases](qa/test-cases.md)
- [How two requests at the same moment are tested](tests/test_turns.py)
- [The rules for workouts](app/workouts.py), about 200 lines of Python

## The rule

- A user has at most one open session. Starting a second one fails with 409, and so
  does opening a closed one again while another is open.
- **Done** and **Skip** lock a session. After that, adding a set or closing it again
  fails with 409, so an old tab cannot change your history by accident.
- Changing a session is a separate step, **Edit**. It covers everything: the status,
  the start, the end, and every set with its order. You can also add a workout you
  forgot and delete one that should not be there.
  [Editing](docs-site/editing.md) has the full list.
- An edit never undoes a change you have not seen. If the session changed after you
  opened the page, saving fails with 409.
- Nobody can read or change someone else's session. Trying fails with 403.

PostgreSQL enforces the first point itself, with a partial unique index:

```sql
CREATE UNIQUE INDEX uq_sessions_one_open_per_user ON sessions (user_id) WHERE status = 'open';
```

The app does not check first and write second. It tries to write, and if the index
refuses, it answers 409. Even a direct insert that goes around the app cannot create a
second open session.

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

Open <http://localhost:8000> and sign up, or press **Try the demo**.

## Run the tests

With PostgreSQL running:

```bash
pytest
```

The tests use a real PostgreSQL, because the rule lives there. They drop and
recreate their own database, `liftlog_test`, and never touch your data. GitHub Actions
runs all of them on every push.

[`tests/test_required.py`](tests/test_required.py) holds the ten behaviours the app
was specified with, in order. The other files cover what could break them: two
changes at the same moment, edits of an old copy, values at and just past every limit,
and what each page shows.

## What is where

| Path | What it holds |
| --- | --- |
| `app/workouts.py` | The rules for sessions and sets. Start reading here. |
| `app/models.py` | The three tables, with the index and the other constraints |
| `app/schemas.py` | Limits and messages for every field |
| `app/links.py` | The Google link |
| `app/auth.py` | Accounts and the login cookie |
| `app/demo.py` | The demo with sample workouts |
| `app/recovery.py`, `app/mail.py` | The link for a forgotten password, and the email with it |
| `app/api.py`, `app/pages.py` | The JSON API and the HTML pages, both thin |
| `app/editing.py` | The edit page, which turns a whole workout into a form and back |
| `migrations/` | The Alembic migration that creates the tables |
| [`docs-site/`](docs-site/index.md) | The documentation, ready for GitHub Pages |
| [`qa/`](qa/test-cases.md) | Twenty-six manual test cases and three example bug reports |

[Deploying](docs-site/deploy.md) has notes for two free hosts, for sending password emails
and for publishing the docs.

## Decisions

- **Bad input is a 400.** FastAPI's own answer would be 422.
- **A session that does not exist answers 403**, the same as someone else's.
  A 404 would let anyone find out which ids are in use.
- **An edit sends the whole session.** One route covers every change, and one lock and
  one version check protect them all. The price is that sets get new ids.
- **Changes to one account take turns.** Every request that changes something locks the
  account first. A set cannot slip into a session that is being closed, and two changes
  never end up waiting for each other.
- **Clearing your log or deleting your account takes a tick and your password**,
  because it cannot be undone. The password stops someone with your unlocked phone or a
  stolen login cookie. The tick stops a password manager that fills in and sends forms
  by itself.
- **A new password signs you out everywhere else.** The login cookie holds a code that
  depends on the password.
- **The link for a forgotten password is not stored anywhere.** It is signed, and it
  holds a code that depends on the password. The new password changes that code, so the
  link works once and needs no table.
- **Every demo is a real account of its own.** It follows the same rules as any other, so
  there is no second version of the app to keep in step. It is deleted after a day.
- **Weight has no unit.** Log in kg or in lb, but stick to one. `82,5` works as well as
  `82.5`, because many phones only offer the comma.
- **Sets are numbered within the session**, not per exercise.
- **The pages work without JavaScript.** A small script shows times in your time zone,
  adds rows to the edit page, and stops a double tap from saving a set twice.

## What I would fix next

1. **Limit login attempts.** Nothing slows down password guessing yet.
2. **Close sign-up after the first account.** This is a log for one person, but
   anyone who finds the address can create an account.
3. **Check the email address at sign-up.** Password emails go there, even if it has a
   typo and belongs to someone else.
4. **Rename an exercise everywhere.** A name that is wrong in fifty workouts has to be
   corrected fifty times.
5. **Undo.** The app keeps no earlier versions, so a wrong edit has to be corrected by
   hand.
6. **Load the history in pages.** It loads every closed session at once.
