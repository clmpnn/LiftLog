"""The pages for editing a workout. Everything about it is a field in one form.

Each set is a row of fields called sets.0.weight, sets.0.reps and so on. An empty
row at the end is for a new set, and page.js adds more. A saved set also has a
hidden field with the number it had, so that a changed number can be recognised.
"""

import math
import re
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response

from app import workouts
from app.auth import CurrentUser
from app.db import Db
from app.errors import Conflict, Outdated
from app.models import SessionStatus, User, WorkoutSession
from app.pages import check_form, leave_notice, plain_number, redirect, render
from app.schemas import SessionId, SessionIn

router = APIRouter(include_in_schema=False)

SET_FIELD = re.compile(r"sets\.(\d+)\.(\w+)")
SET_CONTENT = ("exercise_name", "weight", "reps", "reference_url")


async def read_whole_form(request: Request) -> dict[str, str]:
    """Return every field, the empty ones too. A long workout has a lot of them."""
    form = await request.form(max_fields=10_000)
    return {name: value for name, value in form.items() if isinstance(value, str)}


WholeForm = Annotated[dict[str, str], Depends(read_whole_form)]
Row = dict[str, str]


# --- From a session to the form ---


def to_time_field(moment: datetime) -> str:
    """Write a time the way a datetime-local field holds it, like 2026-12-26T18:05.

    It is in UTC. page.js shows it in the reader's time zone, and sends UTC back.
    """
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M")


def fill_form(session: WorkoutSession) -> dict[str, str]:
    return {
        "version": session.version,
        "status": session.status,
        "started_at": to_time_field(session.started_at),
        "ended_at": to_time_field(session.ended_at) if session.ended_at else "",
    }


def fill_rows(session: WorkoutSession) -> list[Row]:
    return [
        {
            "was": str(item.set_number),
            "number": str(item.set_number),
            "exercise_name": item.exercise_name,
            "weight": plain_number(item.weight),
            "reps": str(item.reps),
            "reference_url": item.reference_url or "",
        }
        for item in session.sets
    ]


# --- From the form to a session ---


def read_rows(form: dict[str, str]) -> list[Row]:
    """Return the rows of the form, without the empty ones that were left empty."""
    rows: dict[str, Row] = {}
    for name, value in form.items():
        if match := SET_FIELD.fullmatch(name):
            rows.setdefault(match[1], {})[match[2]] = value
    return [
        row
        for row in rows.values()
        if row.get("was") or any(row.get(name, "").strip() for name in SET_CONTENT)
    ]


def read_time_field(text: str, saved: datetime | None) -> datetime | None:
    """Return the time in a field, or None if there is none.

    The field does not show seconds. A time that was left alone keeps the saved ones.
    """
    if saved and text == to_time_field(saved):
        return saved
    try:
        return datetime.fromisoformat(text).replace(tzinfo=UTC)
    except ValueError:
        return None


def new_place(row: Row) -> tuple[float, int]:
    """Return a sort key that puts a set exactly at the number it was given.

    Two sets then share that number: the one that moved, and the one that was
    there. A set that moves up goes before the other one, and one that moves down
    goes after it. A new set goes last, unless it has a number.
    """
    was = int(row["was"]) if row.get("was") else math.inf
    text = row.get("number", "").strip()
    number = int(text) if text else was
    return number, (number > was) - (number < was)


def read_session(
    form: dict[str, str], rows: list[Row], saved: WorkoutSession | None
) -> tuple[SessionIn | None, dict[str, str]]:
    """Return the session that the form describes, or None and what is wrong."""
    wrong_numbers = {}
    places = {}
    for index, row in enumerate(rows):
        if row.get("delete"):
            continue
        try:
            places[index] = new_place(row)
        except ValueError:
            places[index] = (math.inf, 0)
            wrong_numbers[f"sets.{index}.number"] = "Enter the set number as 1, 2, 3."
    order = sorted(places, key=lambda index: places[index])

    start_text, end_text = form.get("started_at", ""), form.get("ended_at", "")
    started_at = read_time_field(start_text, saved.started_at if saved else None)
    ended_at = read_time_field(end_text, saved.ended_at if saved else None)
    if started_at and ended_at and start_text == end_text:
        ended_at = max(started_at, ended_at)  # the same minute is never too early

    session, errors = check_form(
        SessionIn,
        {
            "version": form.get("version"),
            "status": form.get("status"),
            "started_at": started_at,
            "ended_at": ended_at,
            "sets": [
                {
                    name: rows[index].get(name, "").strip() or None
                    for name in SET_CONTENT
                }
                for index in order
            ],
        },
    )
    # The sets were checked in their new order. Lead each message back to its row.
    errors = {
        SET_FIELD.sub(lambda m: f"sets.{order[int(m[1])]}.{m[2]}", name): message
        for name, message in errors.items()
    } | wrong_numbers
    return (None if errors else session), errors


# --- The pages ---


def page_of(session: WorkoutSession) -> str:
    """Return the address of the page that shows a workout."""
    if session.status == SessionStatus.OPEN:
        return "/today"
    return f"/history#workout-{session.id}"


def show_form(
    request: Request,
    db: Db,
    user: User,
    session: WorkoutSession | None,
    form: dict[str, str],
    rows: list[Row],
    status_code: int = 200,
    *,
    errors: dict[str, str] | None = None,
    notice: str = "",
) -> Response:
    return render(
        request,
        "edit.html",
        status_code,
        notice=notice,
        open_session=workouts.find_open_session(db, user),
        session=session,
        back=page_of(session) if session else "/history",
        form=form,
        rows=rows,
        errors=errors or {},
    )


def save(
    request: Request,
    db: Db,
    user: User,
    session: WorkoutSession | None,
    form: dict[str, str],
) -> Response:
    rows = read_rows(form)
    data, errors = read_session(form, rows, session)
    if data is None:
        return show_form(request, db, user, session, form, rows, 400, errors=errors)
    try:
        saved = workouts.save_session(db, user, data, session.id if session else None)
    except Conflict:
        message = "Another workout is open. Close that one first, or choose Done here."
        errors = {"status": message}
        return show_form(request, db, user, session, form, rows, 409, errors=errors)
    return redirect(page_of(saved))


@router.get("/workouts/new")
def add_page(request: Request, db: Db, user: CurrentUser) -> Response:
    form = {"status": SessionStatus.DONE.value}
    return show_form(request, db, user, None, form, [])


@router.post("/workouts/new")
def add(request: Request, db: Db, user: CurrentUser, form: WholeForm) -> Response:
    return save(request, db, user, None, form)


@router.get("/workouts/{session_id}/edit")
def edit_page(
    request: Request, db: Db, user: CurrentUser, session_id: SessionId
) -> Response:
    session = workouts.find_session(db, user, session_id)
    return show_form(request, db, user, session, fill_form(session), fill_rows(session))


@router.post("/workouts/{session_id}/edit")
def edit(
    request: Request, db: Db, user: CurrentUser, session_id: SessionId, form: WholeForm
) -> Response:
    session = workouts.find_session(db, user, session_id)
    try:
        return save(request, db, user, session, form)
    except Outdated:
        notice = (
            "This workout was changed in another tab or on another device after you "
            "opened this page, so nothing was saved. Here it is as it is now."
        )
        form, rows = fill_form(session), fill_rows(session)
        return show_form(request, db, user, session, form, rows, 409, notice=notice)


@router.get("/workouts/{session_id}/delete")
def delete_page(
    request: Request, db: Db, user: CurrentUser, session_id: SessionId
) -> Response:
    session = workouts.find_session(db, user, session_id)
    return render(
        request,
        "delete_workout.html",
        open_session=workouts.find_open_session(db, user),
        session=session,
    )


@router.post("/workouts/{session_id}/delete")
def delete(
    request: Request, db: Db, user: CurrentUser, session_id: SessionId
) -> Response:
    session = workouts.find_session(db, user, session_id)
    page = "/today" if session.status == SessionStatus.OPEN else "/history"
    workouts.delete_session(db, user, session_id)
    leave_notice(request, "The workout is deleted.")
    return redirect(page)
