"""The HTML pages. They work without JavaScript and share their rules with the API.

The pages for editing a workout are in editing.py.
"""

import hashlib
from collections.abc import Mapping
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Any, TypeVar

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, ValidationError

from app import auth, demo, recovery, workouts
from app.auth import CurrentUser, MaybeUser
from app.config import settings
from app.db import Db
from app.errors import Conflict, Forbidden, NotSignedIn, Unavailable
from app.links import exercise_url
from app.models import SessionStatus, User
from app.schemas import (
    AccountIn,
    ConfirmForm,
    ForgotPassword,
    LogIn,
    ResetPassword,
    SessionId,
    SetIn,
    SignUp,
    field_errors,
)

router = APIRouter(include_in_schema=False)
templates = Jinja2Templates(directory=Path(__file__).parent / "templates")
STATIC_FILES = Path(__file__).parent / "static"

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


def static_url(name: str) -> str:
    """Return the address of a static file, with a code that depends on its content.

    Browsers keep these files for a while. A changed one gets a new address, so
    nobody sees a new page with an old stylesheet.
    """
    content = (STATIC_FILES / name).read_bytes()
    return f"/static/{name}?v={hashlib.sha256(content).hexdigest()[:8]}"


templates.env.globals.update(
    exercise_url=exercise_url,
    static_url=static_url,
    can_send_mail=lambda: settings.can_send_mail,
    has_demo=lambda: settings.demo,
    site_url=lambda: settings.app_url,
    demo_password=demo.PASSWORD,
)
templates.env.filters.update(
    plain_number=plain_number, utc_iso=utc_iso, utc_text=utc_text
)


def render(
    request: Request,
    template: str,
    status_code: int = 200,
    *,
    notice: str = "",
    **context: Any,
) -> Response:
    """Show a page. A notice on top is given here, or was left by the step before."""
    context["notice"] = notice or request.session.pop("notice", "")
    return templates.TemplateResponse(
        request, template, context, status_code=status_code, headers=PAGE_HEADERS
    )


def redirect(path: str) -> RedirectResponse:
    return RedirectResponse(path, status_code=303)


def leave_notice(request: Request, notice: str) -> None:
    """Let the next page say that something worked.

    The notice travels in the signed cookie and not in the address, so nobody can
    send a link to a page that says "Your account is deleted".
    """
    request.session["notice"] = notice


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
    model: type[Model], form: Mapping[str, Any]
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


@router.post("/demo")
def try_the_demo(request: Request, db: Db) -> Response:
    if not settings.demo:
        raise Forbidden("This site has no demo.")
    auth.sign_in(request, demo.start_demo(db))
    leave_notice(
        request,
        "This demo is yours alone, so change anything you like. It is gone in a day.",
    )
    return redirect("/today")


@router.post("/logout")
def log_out(request: Request, user: CurrentUser) -> Response:
    auth.sign_out(request)
    return redirect("/login")


# --- Forgot password ---


def show_forgot(
    request: Request,
    user: User | None,
    status_code: int = 200,
    *,
    form: dict[str, str] | None = None,
    errors: dict[str, str] | None = None,
    notice: str = "",
) -> Response:
    if form is None:
        form = {"email": user.email} if user else {}
    return render(
        request,
        "forgot_password.html",
        status_code,
        notice=notice,
        user=user,
        form=form,
        errors=errors or {},
    )


@router.get("/forgot-password")
def forgot_password_page(request: Request, user: MaybeUser) -> Response:
    return show_forgot(request, user)


@router.post("/forgot-password")
def forgot_password(
    request: Request, db: Db, user: MaybeUser, form: FormFields
) -> Response:
    data, errors = check_form(ForgotPassword, form)
    status_code = 400
    if data:
        try:
            leave_notice(request, recovery.send_link(db, data.email))
            return redirect("/forgot-password")
        except Unavailable as error:
            errors, status_code = {"email": error.detail}, error.status_code
    return show_forgot(request, user, status_code, form=form, errors=errors)


def show_reset(
    request: Request,
    db: Db,
    token: str,
    status_code: int = 200,
    errors: dict[str, str] | None = None,
) -> Response:
    """Show the page that a link leads to, or offer a new link if it is no good."""
    try:
        email = recovery.find_user(db, token).email
    except Forbidden as error:
        return show_forgot(request, None, error.status_code, notice=error.detail)
    return render(
        request,
        "reset_password.html",
        status_code,
        token=token,
        email=email,
        errors=errors or {},
    )


@router.get("/reset-password")
def reset_password_page(request: Request, db: Db, token: str = "") -> Response:
    return show_reset(request, db, token)


@router.post("/reset-password")
def reset_password(request: Request, db: Db, form: FormFields) -> Response:
    data, errors = check_form(ResetPassword, {"token": "", **form})
    if data is None:
        return show_reset(request, db, form.get("token", ""), 400, errors)
    try:
        recovery.reset_password(db, data.token, data.new_password)
    except Forbidden as error:
        return show_forgot(request, None, error.status_code, notice=error.detail)
    auth.sign_out(request)
    leave_notice(request, "Your password is changed. Sign in with the new one.")
    return redirect("/login")


# --- Account ---


def show_account(
    request: Request,
    db: Db,
    user: User,
    status_code: int = 200,
    *,
    form: dict[str, str],
    errors: dict[str, str],
) -> Response:
    return render(
        request,
        "account.html",
        status_code,
        open_session=workouts.find_open_session(db, user),
        is_demo=demo.is_demo(user),
        form=form,
        errors=errors,
    )


@router.get("/account")
def account_page(request: Request, db: Db, user: CurrentUser) -> Response:
    return show_account(request, db, user, form={"email": user.email}, errors={})


@router.post("/account")
def change_account(
    request: Request, db: Db, user: CurrentUser, form: FormFields
) -> Response:
    # Clearing the email field is a mistake to point out, not "leave it as it is".
    data, errors = check_form(AccountIn, {"email": "", **form})
    status_code = 400
    if data:
        try:
            auth.change_account(db, user, data)
            auth.sign_in(request, user)
            leave_notice(request, "Your changes are saved.")
            return redirect("/account")
        except Conflict as error:
            errors, status_code = {"email": error.detail}, error.status_code
        except Forbidden as error:
            errors, status_code = {"password": error.detail}, error.status_code
    return show_account(request, db, user, status_code, form=form, errors=errors)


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
        session = workouts.find_session_to_log(db, user, session_id)
    except Conflict:
        notice = "That workout is closed, so no sets can be added to it."
        return show_today(request, db, user, notice, 409)
    return render(request, "add_set.html", open_session=session, form={}, errors={})


@router.post("/today/{session_id}/add-set")
def add_set(
    request: Request, db: Db, user: CurrentUser, session_id: SessionId, form: FormFields
) -> Response:
    try:
        session = workouts.find_session_to_log(db, user, session_id)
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
def history(request: Request, db: Db, user: CurrentUser) -> Response:
    return render(
        request,
        "history.html",
        open_session=workouts.find_open_session(db, user),
        sessions=workouts.list_closed_sessions(db, user),
    )


# --- Clear everything, delete the account ---


def show_confirm(
    request: Request,
    db: Db,
    user: User,
    template: str,
    status_code: int = 200,
    *,
    form: dict[str, str],
    errors: dict[str, str],
) -> Response:
    """Show a page that says what will be deleted, and asks for a tick and a password."""
    session_count, set_count = workouts.count_log(db, user)
    return render(
        request,
        template,
        status_code,
        open_session=workouts.find_open_session(db, user),
        session_count=session_count,
        set_count=set_count,
        email=user.email,
        is_demo=demo.is_demo(user),
        form=form,
        errors=errors,
    )


@router.get("/history/clear")
def clear_page(request: Request, db: Db, user: CurrentUser) -> Response:
    return show_confirm(request, db, user, "clear.html", form={}, errors={})


@router.post("/history/clear")
def clear(request: Request, db: Db, user: CurrentUser, form: FormFields) -> Response:
    data, errors = check_form(ConfirmForm, form)
    status_code = 400
    if data:
        try:
            workouts.clear_log(db, user, data.password)
            leave_notice(request, "Everything is cleared. Your account is still here.")
            return redirect("/history")
        except Forbidden as error:
            errors, status_code = {"password": error.detail}, error.status_code
    return show_confirm(
        request, db, user, "clear.html", status_code, form=form, errors=errors
    )


@router.get("/account/delete")
def delete_account_page(request: Request, db: Db, user: CurrentUser) -> Response:
    return show_confirm(request, db, user, "delete_account.html", form={}, errors={})


@router.post("/account/delete")
def delete_account(
    request: Request, db: Db, user: CurrentUser, form: FormFields
) -> Response:
    data, errors = check_form(ConfirmForm, form)
    status_code = 400
    if data:
        try:
            workouts.delete_account(db, user, data.password)
            auth.sign_out(request)
            leave_notice(request, "Your account is deleted, with everything in it.")
            return redirect("/login")
        except Forbidden as error:
            errors, status_code = {"password": error.detail}, error.status_code
    return show_confirm(
        request, db, user, "delete_account.html", status_code, form=form, errors=errors
    )


# --- Errors ---


def error_page(request: Request, status_code: int, detail: str) -> Response:
    title = "That did not work"
    if status_code in (404, 405):  # 405: a form's address was opened directly
        title, detail = "Page not found", "There is nothing at this address."
    return render(request, "error.html", status_code, title=title, detail=detail)
