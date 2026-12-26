---
title: Editing
---

# Editing

[All docs](index.md)

Everything you log can be changed later, whether the session is open or closed.

| What to change | On the pages | With the API |
| --- | --- | --- |
| A set: exercise, weight, reps, reference URL | **Edit workout** on Today, **Edit** on History | [`PUT /sessions/{id}`](endpoints.md#put-sessionsid) |
| The order of the sets | The same page: change a set's number | The order of the list in `sets` |
| Add or remove sets | The same page: fill in the empty row, or tick **Delete** | More or fewer items in `sets` |
| When a workout started and ended | The same page: **Started** and **Ended** | `started_at` and `ended_at` |
| The status, even back to open | The same page: **Status** | `status` |
| Add a workout you forgot | **Add a past workout** on History | [`POST /sessions`](endpoints.md#post-sessions) with a body |
| Delete a workout | **Delete workout** on its edit page | [`DELETE /sessions/{id}`](endpoints.md#delete-sessionsid) |
| Your email address or password | **Account** | [`PATCH /auth/account`](endpoints.md#patch-authaccount) |
| Delete everything you logged | **Clear everything** on History | [`POST /sessions/clear`](endpoints.md#post-sessionsclear) |
| Delete your account | **Delete account** on Account | [`POST /auth/account/delete`](endpoints.md#post-authaccountdelete) |

Only three things are fixed: ids, the date an account was created, and which account
a workout belongs to.

**There is no undo.** The app keeps no earlier versions, and what is deleted is gone.

## What still holds

- **One open session at a time.** Setting a second one to open is refused with a 409,
  the same as starting one.
- **The limits for a set** are the same as when you add it.
- **A closed session has an end**, and it is not before the start. An open session has
  no end, so one that you send along is ignored.
- **Done and Skip lock a session.** Adding a set to it or closing it again still
  answers 409. That way an old tab cannot change your history by accident. Editing is
  a separate step that you take on purpose.

## Edit with the API

1. Get the session, for example with `GET /sessions/3`.
2. Change what you like in the answer.
3. Send all of it back with `PUT /sessions/3`.

The session then looks exactly like what you sent. A set that is not in the list is
deleted. The order of the list is the order of the sets, so `set_number` is ignored.
Ids are ignored too, and the sets get new ones.

## The version

Every session comes with a `version`, a short code that is different whenever anything
in the session is. If you send it back, the app checks it. Suppose you add a set on
your phone while the edit page is open on your laptop. Saving on the laptop would
delete that set, so it is refused with a 409. Get the session again and repeat the
change.

Without a `version`, the edit replaces whatever is there. The pages always send one.

## Times

The API answers in UTC and accepts any time zone, as in `2026-12-20T10:30:00+01:00`.
A time without a time zone is a 400.

The pages show and take times in the time zone of your browser. Without JavaScript they
use UTC, and the labels say so. The fields do not show seconds, but a time that you
leave alone keeps them.

Next: [Signing in](auth.md)
