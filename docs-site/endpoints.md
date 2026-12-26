---
title: Endpoints
---

# Endpoints

[All docs](index.md)

| Route | What it does | Login | Success | Can refuse with |
| --- | --- | --- | --- | --- |
| [`POST /auth/signup`](#post-authsignup) | Create an account and sign in | No | 201 | 400, 409 |
| [`POST /auth/login`](#post-authlogin) | Sign in | No | 200 | 400, 401 |
| [`POST /auth/forgot-password`](#post-authforgot-password) | Get a link by email to choose a new password | No | 202 | 400, 503 |
| [`POST /auth/reset-password`](#post-authreset-password) | Choose a new password with that link | No | 204 | 400, 403 |
| [`POST /sessions`](#post-sessions) | Start a session, or add one from the past | Yes | 201 | 400, 401, 409 |
| [`GET /sessions/open`](#get-sessionsopen) | Get the open session | Yes | 200 | 401 |
| [`POST /sessions/{id}/sets`](#post-sessionsidsets) | Add a set | Yes | 201 | 400, 401, 403, 409 |
| [`POST /sessions/{id}/done`](#post-sessionsiddone) | Finish the session | Yes | 200 | 400, 401, 403, 409 |
| [`POST /sessions/{id}/skip`](#post-sessionsidskip) | Skip the session | Yes | 200 | 400, 401, 403, 409 |
| [`GET /sessions`](#get-sessions) | Get your history | Yes | 200 | 401 |
| [`GET /sessions/{id}`](#get-sessionsid) | Get one session | Yes | 200 | 400, 401, 403 |
| [`PUT /sessions/{id}`](#put-sessionsid) | Change anything in a session | Yes | 200 | 400, 401, 403, 409 |
| [`DELETE /sessions/{id}`](#delete-sessionsid) | Delete a session | Yes | 204 | 400, 401, 403 |
| [`POST /sessions/clear`](#post-sessionsclear) | Delete your whole log | Yes | 200 | 400, 401, 403 |
| [`GET /auth/account`](#get-authaccount) | Get your account | Yes | 200 | 401 |
| [`PATCH /auth/account`](#patch-authaccount) | Change your email or password | Yes | 200 | 400, 401, 403, 409 |
| [`POST /auth/account/delete`](#post-authaccountdelete) | Delete your account | Yes | 204 | 400, 401, 403 |
| [`POST /auth/logout`](#post-authlogout) | Sign out | Yes | 204 | 401 |

Any route also answers 403 to a request that comes from [another
website](auth.md).

**About the examples.** They were recorded from one run of the app, on December 26,
2026, and are unchanged apart from layout. The app sends JSON on one line, and here it
is indented. Most headers and the ends of the login cookie and the token are left out.

**Times** are in UTC. **Ids** only go up, but they can skip numbers, because a refused
start uses one up. A session's `version` is different whenever anything in it is, and
[Editing](editing.md#the-version) says what it is for.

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

## POST /auth/forgot-password

Emails a link to choose a new password, if the address has an account. The answer is the
same if it has none.

```bash
curl -i -X POST http://localhost:8000/auth/forgot-password \
  -H "Content-Type: application/json" \
  -d '{"email": "lifter@example.com"}'
```

```http
HTTP/1.1 202 Accepted

{
  "detail": "If lifter@example.com has an account, a link is now in the terminal where the app runs. It works once, for one hour."
}
```

This is the answer on your own machine, where the email is printed in the terminal. With
a mail server, it says that the link is on its way.

An account gets one email every five minutes at most. Asking again earlier gets the same
answer, but no email. The answer is 503 if the site has no mail server, or if the mail
server does not take the email.

## POST /auth/reset-password

Changes the password without the old one. Take the `token` from the end of the link in
the email.

| Field | Required | Accepts |
| --- | --- | --- |
| `token` | Yes | The part of the link after `token=`. It works once, for one hour. |
| `new_password` | Yes | 8 to 128 characters |

```bash
curl -i -X POST http://localhost:8000/auth/reset-password \
  -H "Content-Type: application/json" \
  -d '{"token": "WzEsImIyNjk5...", "new_password": "my new password"}'
```

```http
HTTP/1.1 204 No Content
```

This signs you out everywhere, so sign in with the new password next. Answers 403 if the
link is too old or was already used.

## POST /sessions

Starts a session now. There is nothing to send.

```bash
curl -i -b cookies.txt -X POST http://localhost:8000/sessions
```

```http
HTTP/1.1 201 Created

{
  "id": 1,
  "status": "open",
  "started_at": "2026-12-26T08:59:46.149513Z",
  "ended_at": null,
  "sets": [],
  "version": "55ab37a6fec9d685"
}
```

Answers 409 if you already have an open session.
[Troubleshooting](troubleshooting.md) shows how to find and close it.

To add a session from the past, send all of it. The fields are those of
[`PUT /sessions/{id}`](#put-sessionsid), without the `version`.

```bash
curl -i -b cookies.txt -X POST http://localhost:8000/sessions \
  -H "Content-Type: application/json" \
  -d '{"status": "done", "started_at": "2026-12-20T10:30:00+01:00", "ended_at": "2026-12-20T11:15:00+01:00", "sets": [{"exercise_name": "Squat", "weight": 100, "reps": 5}]}'
```

```http
HTTP/1.1 201 Created

{
  "id": 3,
  "status": "done",
  "started_at": "2026-12-20T09:30:00Z",
  "ended_at": "2026-12-20T10:15:00Z",
  "sets": [
    {
      "id": 3,
      "set_number": 1,
      "exercise_name": "Squat",
      "weight": 100.0,
      "reps": 5,
      "reference_url": null
    }
  ],
  "version": "8fb3129ec2df9d1a"
}
```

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
  "started_at": "2026-12-26T08:59:46.149513Z",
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
  ],
  "version": "7c4d21b66665dad6"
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

Finishes the session and locks it: from then on, adding a set answers 409. There is
nothing to send. To correct something afterwards, [edit the session](editing.md).

```bash
curl -i -b cookies.txt -X POST http://localhost:8000/sessions/1/done
```

```http
HTTP/1.1 200 OK

{
  "id": 1,
  "status": "done",
  "started_at": "2026-12-26T08:59:46.149513Z",
  "ended_at": "2026-12-26T08:59:48.240000Z",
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
  ],
  "version": "02969a01c7841dd0"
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
  "started_at": "2026-12-26T08:59:48.261039Z",
  "ended_at": "2026-12-26T08:59:50.285063Z",
  "sets": [],
  "version": "c8aeb92b25a06044"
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
    "started_at": "2026-12-26T08:59:48.261039Z",
    "ended_at": "2026-12-26T08:59:50.285063Z",
    "sets": [],
    "version": "c8aeb92b25a06044"
  },
  {
    "id": 1,
    "status": "done",
    "started_at": "2026-12-26T08:59:46.149513Z",
    "ended_at": "2026-12-26T08:59:48.240000Z",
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
    ],
    "version": "02969a01c7841dd0"
  }
]
```

## GET /sessions/{id}

Returns one of your sessions, open or closed.

```bash
curl -i -b cookies.txt http://localhost:8000/sessions/3
```

```http
HTTP/1.1 200 OK

{
  "id": 3,
  "status": "done",
  "started_at": "2026-12-20T09:30:00Z",
  "ended_at": "2026-12-20T10:15:00Z",
  "sets": [
    {
      "id": 3,
      "set_number": 1,
      "exercise_name": "Squat",
      "weight": 100.0,
      "reps": 5,
      "reference_url": null
    }
  ],
  "version": "8fb3129ec2df9d1a"
}
```

## PUT /sessions/{id}

Changes a session, open or closed, into exactly what you send.
[Editing](editing.md) explains how to use it.

| Field | Required | Accepts |
| --- | --- | --- |
| `status` | Yes | `open`, `done` or `skipped` |
| `started_at` | Yes | A time from 2000 to 2099 with its time zone |
| `ended_at` | Yes, unless the status is `open` | The same, and not before `started_at` |
| `sets` | Yes | A list with the [fields of a set](#post-sessionsidsets) for each one, in their order. `[]` deletes them all. |
| `version` | No | The one you got. If the session has changed since then, the answer is 409. |

This corrects the weight of the squat and adds a second set:

```bash
curl -i -b cookies.txt -X PUT http://localhost:8000/sessions/3 \
  -H "Content-Type: application/json" \
  -d '{"status": "done", "started_at": "2026-12-20T09:30:00Z", "ended_at": "2026-12-20T10:15:00Z", "sets": [{"exercise_name": "Squat", "weight": 102.5, "reps": 5}, {"exercise_name": "Lunge", "weight": 20, "reps": 12}], "version": "8fb3129ec2df9d1a"}'
```

```http
HTTP/1.1 200 OK

{
  "id": 3,
  "status": "done",
  "started_at": "2026-12-20T09:30:00Z",
  "ended_at": "2026-12-20T10:15:00Z",
  "sets": [
    {
      "id": 4,
      "set_number": 1,
      "exercise_name": "Squat",
      "weight": 102.5,
      "reps": 5,
      "reference_url": null
    },
    {
      "id": 5,
      "set_number": 2,
      "exercise_name": "Lunge",
      "weight": 20.0,
      "reps": 12,
      "reference_url": null
    }
  ],
  "version": "0bd464c2470ccb6e"
}
```

Setting a second session to `open` answers 409. A mistake in a set is named with its
place in the list, counted from 0, as in `sets.1.weight`.

## DELETE /sessions/{id}

Deletes a session, open or closed, with its sets. There is no undo. The answer has no
body.

```bash
curl -i -b cookies.txt -X DELETE http://localhost:8000/sessions/3
```

```http
HTTP/1.1 204 No Content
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

A wrong password answers 403 and deletes nothing.

## GET /auth/account

Returns your account.

```bash
curl -i -b cookies.txt http://localhost:8000/auth/account
```

```http
HTTP/1.1 200 OK

{
  "id": 1,
  "email": "lifter@example.com"
}
```

## PATCH /auth/account

Changes your email address, your password, or both.

| Field | Required | Accepts |
| --- | --- | --- |
| `password` | Yes | Your current password |
| `email` | No | The new email address |
| `new_password` | No | The new password, 8 to 128 characters |

```bash
curl -i -b cookies.txt -c cookies.txt -X PATCH http://localhost:8000/auth/account \
  -H "Content-Type: application/json" \
  -d '{"password": "correct horse battery", "email": "new@example.com", "new_password": "battery staple horse"}'
```

```http
HTTP/1.1 200 OK
set-cookie: liftlog_login=eyJ1c2VyX2lk...; path=/; Max-Age=1209600; httponly; samesite=lax

{
  "id": 1,
  "email": "new@example.com"
}
```

A new password signs out every other browser and device. The answer has a new login
cookie, so save it, with `-c` in curl.

Answers 403 if the current password is wrong, and 409 if the new email already has an
account. Nothing is changed then.

## POST /auth/account/delete

Deletes your account with everything in it, and clears the login cookie. There is no
undo. The answer has no body.

```bash
curl -i -b cookies.txt -c cookies.txt -X POST http://localhost:8000/auth/account/delete \
  -H "Content-Type: application/json" \
  -d '{"password": "battery staple horse"}'
```

```http
HTTP/1.1 204 No Content
set-cookie: liftlog_login=null; path=/; expires=Thu, 01 Jan 1970 00:00:00 GMT; httponly; samesite=lax
```

A wrong password answers 403 and deletes nothing.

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
`/workouts/3/edit`. They return HTML and follow the same rules as the API. Use the
routes above for scripts.

Next: [Editing](editing.md)
