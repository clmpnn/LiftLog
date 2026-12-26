<!--
Template: the API gives the wrong answer or fails.
This is a filled-in example. The bug is not in the current version.
For a new report, copy this file and replace the text under each heading.
-->

# BUG-002 A weight of 0.001 causes a 500 instead of a 400

| | |
| --- | --- |
| **Reported** | December 26, 2026 |
| **Severity** | Medium. Nothing wrong is saved, but the user gets no explanation. |
| **How often** | Every time |
| **Where** | `POST /sessions/{id}/sets` |
| **Environment** | PostgreSQL 16, Python 3.13, curl |

## Before you start

Signed in with the cookie in `cookies.txt`, and session 20 open.

## Request

```bash
curl -i -b cookies.txt -X POST http://localhost:8000/sessions/20/sets \
  -H "Content-Type: application/json" \
  -d '{"exercise_name": "Band pull-apart", "weight": 0.001, "reps": 15}'
```

## Expected

400, with a message for `weight` that names the limits.

## Actual

```text
HTTP/1.1 500 Internal Server Error

Internal Server Error
```

## Evidence

From the server log. The weight has become `0.00`:

```text
psycopg.errors.CheckViolation: new row for relation "sets" violates check constraint "ck_sets_weight"
DETAIL:  Failing row contains (33, 20, Band pull-apart, 0.00, 15, 1, null).
```

## Likely cause

0.001 is more than 0, so it passes the check in the app. The column keeps two
decimals, so PostgreSQL rounds it to 0.00 and then refuses it. The app has to check
the number of decimals as well.

## Check after the fix

0.001 answers 400. 0.01, the smallest allowed weight, is still saved. Add both to
the limits in `tests/test_sets.py`.
