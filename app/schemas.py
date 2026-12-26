"""What comes in and goes out, with the limits on each field.

The JSON API and the HTML forms validate with the same models, so both apply
the same limits and show the same messages.
"""

from collections.abc import Iterable, Mapping
from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal

from fastapi import Path
from pydantic import (
    AfterValidator,
    AnyUrl,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    UrlConstraints,
)

from app.models import SessionStatus

# One sentence per field that states the whole rule, whichever part was broken.
# Keep these in step with the limits in the models below.
FIELD_RULES = {
    "email": "Enter a valid email address.",
    "password": "Enter a password of 8 to 128 characters.",
    "exercise_name": "Enter an exercise name of up to 100 characters.",
    "weight": "Enter 0.01 to 9999.99, with up to 2 decimals.",
    "reps": "Enter a whole number from 1 to 9999.",
    "reference_url": "Use a full https:// link, or leave it out.",
    "confirm": "Tick this box to go ahead.",
}


def field_errors(errors: Iterable[Mapping[str, Any]]) -> dict[str, str]:
    """Turn Pydantic's error list into one message per field."""
    messages: dict[str, str] = {}
    for error in errors:
        # A location looks like ("body", "weight"), ("path", "session_id"), or
        # just ("body",) when the body as a whole could not be read.
        names = [part for part in error["loc"] if part not in ("body", "path")]
        field = names[0] if names and isinstance(names[0], str) else "body"
        messages.setdefault(field, FIELD_RULES.get(field, error["msg"]))
    return messages


# --- In ---

SessionId = Annotated[int, Path(ge=1, le=2_147_483_647)]  # PostgreSQL's integer range
CurrentPassword = Annotated[str, Field(min_length=1, max_length=128)]


class LogIn(BaseModel):
    email: Annotated[EmailStr, AfterValidator(str.lower)]
    password: CurrentPassword


class SignUp(LogIn):
    password: Annotated[str, Field(min_length=8, max_length=128)]


ExerciseName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=100,
        pattern=r"^[^\x00-\x1f\x7f]*$",  # no control characters
    ),
]

# The URL is parsed the way browsers parse it, and saved in that parsed form.
# What is checked here is therefore exactly what a click will open.
HttpsUrl = Annotated[AnyUrl, UrlConstraints(allowed_schemes=["https"], max_length=2048)]


class SetIn(BaseModel):
    exercise_name: ExerciseName
    weight: Annotated[Decimal, Field(gt=0, max_digits=6, decimal_places=2)]
    reps: Annotated[int, Field(gt=0, le=9999)]
    reference_url: HttpsUrl | None = None


class ClearLog(BaseModel):
    password: CurrentPassword


class ClearForm(BaseModel):
    """The page asks for a tick too. Some password managers fill in a form and send
    it by themselves, and that must not be enough to delete a log."""

    confirm: Literal["yes"]
    password: CurrentPassword


# --- Out ---

UtcDatetime = Annotated[datetime, AfterValidator(lambda value: value.astimezone(UTC))]


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str


class SetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    set_number: int
    exercise_name: str
    weight: float
    reps: int
    reference_url: str | None


class SessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: SessionStatus
    started_at: UtcDatetime
    ended_at: UtcDatetime | None
    sets: list[SetOut]


class ClearedOut(BaseModel):
    """How many sessions and sets were deleted."""

    sessions: int
    sets: int


class ErrorOut(BaseModel):
    detail: str
    fields: dict[str, str] | None = Field(
        default=None, description="Only on 400: one message per field."
    )
