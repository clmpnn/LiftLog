---
title: Errors
---

# Errors

[All docs](index.md)

| Status | Meaning | What to do |
| --- | --- | --- |
| [400](#400-bad-input) | Something you sent is not valid | Fix the fields it names and send it again |
| [401](#401-not-signed-in) | The app does not know who you are | Sign in and send it again |
| [403](#403-not-yours) | You are signed in, but this is not yours | Check the session id and the account |
| [409](#409-against-the-rules-right-now) | The request is fine, but not possible right now | Look at the open session first |

Every error has a `detail` that says what happened. Only a 400 also has `fields`,
with one message for each field that needs fixing.

## 400: bad input

```bash
curl -i -b cookies.txt -X POST http://localhost:8000/sessions/1/sets \
  -H "Content-Type: application/json" \
  -d '{"exercise_name": "Bench press", "weight": 0, "reps": -1, "reference_url": "javascript:alert(1)"}'
```

```http
HTTP/1.1 400 Bad Request

{
  "detail": "Some input is not valid.",
  "fields": {
    "weight": "Enter 0.01 to 9999.99, with up to 2 decimals.",
    "reps": "Enter a whole number from 1 to 9999.",
    "reference_url": "Use a full https:// link, or leave it out."
  }
}
```

Nothing is saved when any field is wrong. Two names in `fields` are not fields of
the body: `body` means the JSON could not be read, and `session_id` means the id in
the address is not a usable number.

FastAPI normally answers bad input with 422. This app uses 400 everywhere.

## 401: not signed in

```bash
curl -i http://localhost:8000/sessions/open
```

```http
HTTP/1.1 401 Unauthorized

{
  "detail": "Sign in first."
}
```

[Signing in](auth.md) lists the usual reasons. A failed login is also a 401, with
"Wrong email or password."

## 403: not yours

```bash
curl -i -b other-user.txt -X POST http://localhost:8000/sessions/1/sets \
  -H "Content-Type: application/json" \
  -d '{"exercise_name": "Bench press", "weight": 82.5, "reps": 5}'
```

```http
HTTP/1.1 403 Forbidden

{
  "detail": "This session does not exist or is not yours."
}
```

A session that does not exist gets the same answer. If it were a 404, anyone could
find out which ids are in use.

`POST /sessions/clear` answers 403 with "Wrong password. Nothing was deleted." when
the password is wrong. It is not a 401, because the app does know who you are.

A 403 with "This request came from another website." is a different case, explained
under [Signing in](auth.md).

## 409: against the rules right now

There are three.

**You already have an open session.** Only one can be open at a time.

```bash
curl -i -b cookies.txt -X POST http://localhost:8000/sessions
```

```http
HTTP/1.1 409 Conflict

{
  "detail": "You already have an open session. Finish or skip it before starting another."
}
```

**The session is already closed.** This applies to adding a set and to closing it a
second time.

```bash
curl -i -b cookies.txt -X POST http://localhost:8000/sessions/1/done
```

```http
HTTP/1.1 409 Conflict

{
  "detail": "This session is already closed (done). Closed sessions cannot be changed."
}
```

**The email is taken.** `POST /auth/signup` answers "An account with this email
already exists."

Sending the same request again does not help with a 409. Something else has to
change first. [Troubleshooting](troubleshooting.md) covers the first two.

## Which error comes first

A request can be wrong in more than one way but gets one answer. The app checks in
this order: can the JSON be read (400), are you signed in (401), are the fields valid
(400), is the session yours (403), is it still open (409).

An address that does not exist answers 404.

Next: [Troubleshooting](troubleshooting.md)
