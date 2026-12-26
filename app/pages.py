"""The HTML pages. They work without JavaScript and share their rules with the API."""

from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Any, TypeVar

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, ValidationError

from app import auth, workouts
from app.auth import CurrentUser, MaybeUser
from app.db import Db
from app.errors import Conflict, Forbidden, NotSignedIn
from app.links import exercise_url
from app.models import SessionStatus, User
from app.schemas import ClearForm, LogIn, SessionId, SetIn, SignUp, field_errors

router = APIRouter(include_in_schema=False)
templates = Jinja2Templates(directory=Path(__file__).parent / "templates")

PAGE_HEADERS = {
    # Pressing Back after signing out, or after closing a workout, reloads the
    # page instead of showing an old copy.
    "Cache-Control": "no-store",
    # Load nothing from other sites, run no inline scripts, allow no framing.
    "Content-Security-Policy": (
        "default-src 'none'; style-src 'self'; script-src 'self'; font-src 'self'; "
        "img-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
    ),
}


def plain_number(value: Decimal) -> str:
    """Show 100.00 as 100 and 82.50 as 82.5."""
    return f"{value.normalize():f}"


def utc_iso(value: datetime) -> str:
    return value.astimezone(UTC).isoformat()


def utc_text(value: datetime) -> str:
    """Show a time as Dec 26, 2026, 18:05 UTC. page.js turns it into local time."""
    value = value.astimezone(UTC)
    return f"{value:%b} {value.day}, {value:%Y, %H:%M} UTC"


templates.env.globals["exercise_url"] = exercise_url
templates.env.filters.update(
    plain_number=plain_number, utc_iso=utc_iso, utc_text=utc_text
)


def render(
    request: Request, template: str, status_code: int = 200, **context: Any
) -> Response:
    return templates.TemplateResponse(
        request, template, context, status_code=status_code, headers=PAGE_HEADERS
    )


def redirect(path: str) -> RedirectResponse:
    return RedirectResponse(path, status_code=303)


async def read_form(request: Request) -> dict[str, str]:
    """Return the submitted fields, leaving out the ones that were left blank."""
    form = await request.form()
    return {
        name: value
        for name, value in form.items()
        if isinstance(value, str) and value.strip()
    }


FormFields = Annotated[dict[str, str], Depends(read_form)]
Model = TypeVar("Model", bound=BaseModel)


def check_form(
    model: type[Model], form: dict[str, str]
) -> tuple[Model | None, dict[str, str]]:
    """Return the validated data, or None and one message per wrong field."""
    try:
        return model.model_validate(form), {}
    except ValidationError as error:
        return None, field_errors(error.errors())


# --- Sign in / sign up ---


@router.get("/")
def home() -> Response:
    return redirect("/today")


@router.get("/signup")
def sign_up_page(request: Request, user: MaybeUser) -> Response:
    if user:
        return redirect("/today")
    return render(request, "sign_up.html", form={}, errors={})


@router.post("/signup")
def sign_up(request: Request, db: Db, form: FormFields) -> Response:
    data, errors = check_form(SignUp, form)
    status_code = 400
    if data:
        try:
            auth.sign_in(request, auth.create_user(db, data))
            return redirect("/today")
        except Conflict as error:
            errors, status_code = {"email": error.detail}, error.status_code
    return render(request, "sign_up.html", status_code, form=form, errors=errors)


@router.get("/login")
def log_in_page(request: Request, user: MaybeUser) -> Response:
    if user:
        return redirect("/today")
    return render(request, "log_in.html", form={}, errors={})


@router.post("/login")
def log_in(request: Request, db: Db, form: FormFields) -> Response:
    data, errors = check_form(LogIn, form)
    status_code = 400
    if data:
        try:
            auth.sign_in(request, auth.check_login(db, data))
            return redirect("/today")
        except NotSignedIn as error:
            errors, status_code = {"password": error.detail}, error.status_code
    return render(request, "log_in.html", status_code, form=form, errors=errors)


@router.post("/logout")
def log_out(request: Request, user: CurrentUser) -> Response:
    auth.sign_out(request)
    return redirect("/login")


# --- Today ---


def show_today(
    request: Request, db: Db, user: User, notice: str = "", status_code: int = 200
) -> Response:
    session = workouts.find_open_session(db, user)
    return render(
        request, "today.html", status_code, open_session=session, notice=notice
    )


@router.get("/today")
def today(request: Request, db: Db, user: CurrentUser) -> Response:
    return show_today(request, db, user)


@router.post("/today/start")
def start(request: Request, db: Db, user: CurrentUser) -> Response:
    try:
        workouts.start_session(db, user)
    except Conflict:
        notice = (
            "This workout was already open. Finish or skip it before starting another."
        )
        return show_today(request, db, user, notice, 409)
    return redirect("/today")


# The forms on Today name their session, so a page left open in an old tab can
# never close, or add a set to, a workout that was started later.


def close(
    request: Request, db: Db, user: User, session_id: int, status: SessionStatus
) -> Response:
    try:
        workouts.close_session(db, user, session_id, status)
    except Conflict:
        notice = "That workout was already closed, so nothing changed."
        return show_today(request, db, user, notice, 409)
    return redirect("/today")


@router.post("/today/{session_id}/done")
def done(
    request: Request, db: Db, user: CurrentUser, session_id: SessionId
) -> Response:
    return close(request, db, user, session_id, SessionStatus.DONE)


@router.post("/today/{session_id}/skip")
def skip(
    request: Request, db: Db, user: CurrentUser, session_id: SessionId
) -> Response:
    return close(request, db, user, session_id, SessionStatus.SKIPPED)


# --- Add set ---


@router.get("/today/{session_id}/add-set")
def add_set_page(
    request: Request, db: Db, user: CurrentUser, session_id: SessionId
) -> Response:
    try:
        session = workouts.lock_open_session(db, user, session_id)
    except Conflict:
        notice = "That workout is closed, so no sets can be added to it."
        return show_today(request, db, user, notice, 409)
    return render(request, "add_set.html", open_session=session, form={}, errors={})


@router.post("/today/{session_id}/add-set")
def add_set(
    request: Request, db: Db, user: CurrentUser, session_id: SessionId, form: FormFields
) -> Response:
    try:
        session = workouts.lock_open_session(db, user, session_id)
    except Conflict:
        notice = "That workout is closed, so the set was not saved."
        return show_today(request, db, user, notice, 409)
    data, errors = check_form(SetIn, form)
    if data is None:
        return render(
            request, "add_set.html", 400, open_session=session, form=form, errors=errors
        )
    workouts.add_set(db, user, session_id, data)
    return redirect("/today")


# --- History ---


@router.get("/history")
def history(
    request: Request, db: Db, user: CurrentUser, cleared: bool = False
) -> Response:
    """Show the closed sessions. Clearing the log leads here with ?cleared=true."""
    return render(
        request,
        "history.html",
        open_session=workouts.find_open_session(db, user),
        sessions=workouts.list_closed_sessions(db, user),
        cleared=cleared,
    )


# --- Clear everything ---


def show_clear(
    request: Request,
    db: Db,
    user: User,
    status_code: int = 200,
    *,
    form: dict[str, str],
    errors: dict[str, str],
) -> Response:
    session_count, set_count = workouts.count_log(db, user)
    return render(
        request,
        "clear.html",
        status_code,
        open_session=workouts.find_open_session(db, user),
        session_count=session_count,
        set_count=set_count,
        email=user.email,
        form=form,
        errors=errors,
    )


@router.get("/history/clear")
def clear_page(request: Request, db: Db, user: CurrentUser) -> Response:
    return show_clear(request, db, user, form={}, errors={})


@router.post("/history/clear")
def clear(request: Request, db: Db, user: CurrentUser, form: FormFields) -> Response:
    data, errors = check_form(ClearForm, form)
    status_code = 400
    if data:
        try:
            workouts.clear_log(db, user, data.password)
            return redirect("/history?cleared=true")
        except Forbidden as error:
            errors, status_code = {"password": error.detail}, error.status_code
    return show_clear(request, db, user, status_code, form=form, errors=errors)


# --- Errors ---


def error_page(request: Request, status_code: int, detail: str) -> Response:
    title = "That did not work"
    if status_code in (404, 405):  # 405: a form's address was opened directly
        title, detail = "Page not found", "There is nothing at this address."
    return render(request, "error.html", status_code, title=title, detail=detail)
