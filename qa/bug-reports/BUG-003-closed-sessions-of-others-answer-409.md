<!--
Template: someone can see or do something they should not.
This is a filled-in example. The bug is not in the current version.
For a new report, copy this file and replace the text under each heading.
-->

# BUG-003 The API reveals which sessions of other users are closed

| | |
| --- | --- |
| **Reported** | December 26, 2026 |
| **Severity** | Medium. Nothing can be read or changed, but it leaks that a session exists and how it ended. |
| **How often** | Every time |
| **Where** | `POST /sessions/{id}/sets`, `/done` and `/skip` |
| **Environment** | Python 3.13, curl, two accounts |

## Before you start

- User A has a session with id 20 and has skipped it.
- User B is signed in with the cookie in `b.txt`.

## Request

User B tries to close user A's session:

```bash
curl -i -b b.txt -X POST http://localhost:8000/sessions/20/done
```

## Expected

403, the same answer as for a session that does not exist:

```text
HTTP/1.1 403 Forbidden

{"detail":"This session does not exist or is not yours."}
```

## Actual

409, with user A's status in it:

```text
HTTP/1.1 409 Conflict

{"detail":"This session is already closed (skipped). Closed sessions cannot be changed."}
```

## Who is affected

Every user. By counting through the ids, anyone with an account can learn how many
sessions were done or skipped by others.

## Likely cause

The status is checked before the owner. The owner has to come first.

## Check after the fix

User B gets the same 403 for A's open session, A's closed session, and an id that
does not exist.
