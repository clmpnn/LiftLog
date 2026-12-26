---
title: Endpoints
---

# Endpoints

[All docs](index.md)

| Route | What it does | Login | Success | Can refuse with |
| --- | --- | --- | --- | --- |
| [`POST /auth/signup`](#post-authsignup) | Create an account and sign in | No | 201 | 400, 409 |
| [`POST /auth/login`](#post-authlogin) | Sign in | No | 200 | 400, 401 |
| [`POST /sessions`](#post-sessions) | Start a session | Yes | 201 | 401, 409 |
| [`GET /sessions/open`](#get-sessionsopen) | Get the open session | Yes | 200 | 401 |
| [`POST /sessions/{id}/sets`](#post-sessionsidsets) | Add a set | Yes | 201 | 400, 401, 403, 409 |
| [`POST /sessions/{id}/done`](#post-sessionsiddone) | Finish the session | Yes | 200 | 400, 401, 403, 409 |
| [`POST /sessions/{id}/skip`](#post-sessionsidskip) | Skip the session | Yes | 200 | 400, 401, 403, 409 |
| [`GET /sessions`](#get-sessions) | Get your history | Yes | 200 | 401 |
| [`POST /sessions/clear`](#post-sessionsclear) | Delete your whole log | Yes | 200 | 400, 401, 403 |
| [`POST /auth/logout`](#post-authlogout) | Sign out | Yes | 204 | 401 |

Any route also answers 403 to a request that comes from [another
website](auth.md).

**About the examples.** They were recorded from one run of the app, on December 26,
2026, and are unchanged apart from layout. The app sends JSON on one line, and here it
is indented. Most headers and the end of the login cookie are left out.

**Times** are in UTC. **Ids** only go up, but they can skip numbers, because a refused
start uses one up.

While the app is running, FastAPI's interactive version of this page is at
<http://localhost:8000/docs>.

## POST /auth/signup

Creates an account and signs you in. The password needs 8 to 128 characters.

```bash
curl -i -c cookies.txt -X POST http://localhost:8000/auth/signup \
  -H "Content-Type: application/json" \
  -d '{"email": "lifter@example.com", "password": "correct horse battery"}'
```

```http
HTTP/1.1 201 Created
set-cookie: liftlog_login=eyJ1c2VyX2lk...; path=/; Max-Age=1209600; httponly; samesite=lax

{
  "id": 1,
  "email": "lifter@example.com"
}
```

Answers 409 if the email already has an account.

## POST /auth/login

Signs you in. See [Signing in](auth.md) for how the cookie works.

```bash
curl -i -c cookies.txt -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "lifter@example.com", "password": "correct horse battery"}'
```

```http
HTTP/1.1 200 OK
set-cookie: liftlog_login=eyJ1c2VyX2lk...; path=/; Max-Age=1209600; httponly; samesite=lax

{
  "id": 1,
  "email": "lifter@example.com"
}
```

## POST /sessions

Starts a session. There is nothing to send.

```bash
curl -i -b cookies.txt -X POST http://localhost:8000/sessions
```

```http
HTTP/1.1 201 Created

{
  "id": 1,
  "status": "open",
  "started_at": "2026-12-26T05:11:31.385501Z",
  "ended_at": null,
  "sets": []
}
```

Answers 409 if you already have an open session.
[Troubleshooting](troubleshooting.md) shows how to find and close it.

## GET /sessions/open

Returns your open session with its sets.

```bash
curl -i -b cookies.txt http://localhost:8000/sessions/open
```

```http
HTTP/1.1 200 OK

{
  "id": 1,
  "status": "open",
  "started_at": "2026-12-26T05:11:31.385501Z",
  "ended_at": null,
  "sets": [
    {
      "id": 1,
      "set_number": 1,
      "exercise_name": "Bench press",
      "weight": 82.5,
      "reps": 5,
      "reference_url": null
    },
    {
      "id": 2,
      "set_number": 2,
      "exercise_name": "Bent-over row",
      "weight": 60.0,
      "reps": 10,
      "reference_url": "https://en.wikipedia.org/wiki/Bent-over_row"
    }
  ]
}
```

Having no open session is normal and not an error. The answer is then 200 with the
body `null`.

## POST /sessions/{id}/sets

Adds a set to an open session.

| Field | Required | Accepts |
| --- | --- | --- |
| `exercise_name` | Yes | 1 to 100 characters. Spaces around the name are removed. |
| `weight` | Yes | 0.01 to 9999.99, with up to 2 decimals. It has no unit, so pick kg or lb and stick to it. |
| `reps` | Yes | A whole number from 1 to 9999 |
| `reference_url` | No | An `https://` address of up to 2048 characters. Leave it out or send `null` for none. |

```bash
curl -i -b cookies.txt -X POST http://localhost:8000/sessions/1/sets \
  -H "Content-Type: application/json" \
  -d '{"exercise_name": "Bench press", "weight": 82.5, "reps": 5}'
```

```http
HTTP/1.1 201 Created

{
  "id": 1,
  "set_number": 1,
  "exercise_name": "Bench press",
  "weight": 82.5,
  "reps": 5,
  "reference_url": null
}
```

`set_number` counts the sets of the session, starting at 1. The app assigns it.

The bent-over row in the other examples was added the same way, with a
`reference_url`.

## POST /sessions/{id}/done

Finishes the session and locks it. There is nothing to send, and no way to undo it.

```bash
curl -i -b cookies.txt -X POST http://localhost:8000/sessions/1/done
```

```http
HTTP/1.1 200 OK

{
  "id": 1,
  "status": "done",
  "started_at": "2026-12-26T05:11:31.385501Z",
  "ended_at": "2026-12-26T05:12:26.984647Z",
  "sets": [
    {
      "id": 1,
      "set_number": 1,
      "exercise_name": "Bench press",
      "weight": 82.5,
      "reps": 5,
      "reference_url": null
    },
    {
      "id": 2,
      "set_number": 2,
      "exercise_name": "Bent-over row",
      "weight": 60.0,
      "reps": 10,
      "reference_url": "https://en.wikipedia.org/wiki/Bent-over_row"
    }
  ]
}
```

Closing a session that is already closed answers 409.

## POST /sessions/{id}/skip

Works like done, but marks the session as skipped. It stays in your history.

```bash
curl -i -b cookies.txt -X POST http://localhost:8000/sessions/2/skip
```

```http
HTTP/1.1 200 OK

{
  "id": 2,
  "status": "skipped",
  "started_at": "2026-12-26T05:12:27.033336Z",
  "ended_at": "2026-12-26T05:12:47.060866Z",
  "sets": []
}
```

## GET /sessions

Returns your history: closed sessions only, newest first. The open session is not
in it. Without any closed sessions the answer is `[]`.

```bash
curl -i -b cookies.txt http://localhost:8000/sessions
```

```http
HTTP/1.1 200 OK

[
  {
    "id": 2,
    "status": "skipped",
    "started_at": "2026-12-26T05:12:27.033336Z",
    "ended_at": "2026-12-26T05:12:47.060866Z",
    "sets": []
  },
  {
    "id": 1,
    "status": "done",
    "started_at": "2026-12-26T05:11:31.385501Z",
    "ended_at": "2026-12-26T05:12:26.984647Z",
    "sets": [
      {
        "id": 1,
        "set_number": 1,
        "exercise_name": "Bench press",
        "weight": 82.5,
        "reps": 5,
        "reference_url": null
      },
      {
        "id": 2,
        "set_number": 2,
        "exercise_name": "Bent-over row",
        "weight": 60.0,
        "reps": 10,
        "reference_url": "https://en.wikipedia.org/wiki/Bent-over_row"
      }
    ]
  }
]
```

## POST /sessions/clear

Deletes all of your sessions and sets, including the open session, and answers how
many there were. Your account stays, and other accounts are not touched.

There is no undo, so it takes your password as well as the login cookie. To keep a
copy, save the answer of `GET /sessions` first.

```bash
curl -i -b cookies.txt -X POST http://localhost:8000/sessions/clear \
  -H "Content-Type: application/json" \
  -d '{"password": "correct horse battery"}'
```

```http
HTTP/1.1 200 OK

{
  "sessions": 2,
  "sets": 2
}
```

A wrong password answers 403 and deletes nothing. This is the only way to delete
anything. There is no route for a single session or set.

## POST /auth/logout

Clears the login cookie. The answer has no body.

```bash
curl -i -b cookies.txt -c cookies.txt -X POST http://localhost:8000/auth/logout
```

```http
HTTP/1.1 204 No Content
set-cookie: liftlog_login=null; path=/; expires=Thu, 01 Jan 1970 00:00:00 GMT; httponly; samesite=lax
```

## The pages

The website has its own addresses for its forms, such as `/login`, `/today` and
`/history`. They return HTML and follow the same rules as the API. Use the routes
above for scripts.

Next: [Signing in](auth.md)
