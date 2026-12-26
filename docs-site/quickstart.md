---
title: Quickstart
---

# Quickstart

[All docs](index.md)

You need Python 3.11 or newer, and Docker to run PostgreSQL. The app itself does
not run in Docker.

Run everything from the project folder.

**1. Start PostgreSQL.** The command returns once the database accepts
connections.

```bash
docker compose up -d --wait
```

**2. Install the app.**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

On Windows, use `python -m venv .venv` and `.venv\Scripts\activate` for the first
two lines.

**3. Create your settings.** The example values work as they are on your own
machine.

```bash
cp .env.example .env
```

**4. Create the tables.**

```bash
alembic upgrade head
```

**5. Start the app.**

```bash
uvicorn app.main:app --reload
```

Open <http://localhost:8000>, sign up, and press **Start workout**. The page
turns yellow and stays yellow until you press **Done** or **Skip**.

## Try the rule from a terminal

With the app running, open a second terminal. On Windows, use Git Bash or WSL for
the `curl` examples. The `-c` and `-b` options save the login cookie to a file and
send it back.

```bash
curl -c cookies.txt -X POST http://localhost:8000/auth/signup \
  -H "Content-Type: application/json" \
  -d '{"email": "me@example.com", "password": "correct horse battery"}'

curl -b cookies.txt -X POST http://localhost:8000/sessions
curl -b cookies.txt -X POST http://localhost:8000/sessions
```

The first start works. The second is refused with 409:

```json
{"detail":"You already have an open session. Finish or skip it before starting another."}
```

## Run the tests

The tests need the same PostgreSQL server. They drop and recreate a separate
database called `liftlog_test`, and never touch your own data.

```bash
pytest
```

## Stop

Press Ctrl+C to stop the app. `docker compose down` stops PostgreSQL and keeps
your data. `docker compose down -v` also deletes the data.

Next: [Endpoints](endpoints.md)
