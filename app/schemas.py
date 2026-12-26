"""What comes in and goes out, with the limits on each field.

The JSON API and the HTML forms validate with the same models, so both apply
the same limits and show the same messages.
"""

import re
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal

from fastapi import Path
from pydantic import (
    AfterValidator,
    AnyUrl,
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    UrlConstraints,
    ValidationInfo,
    field_validator,
)

from app.models import SessionStatus

# One sentence per field that states the whole rule, whichever part was broken.
# Keep these in step with the limits in the models below.
FIELD_RULES = {
    "email": "Enter a valid email address.",
    "password": "Enter a password of 8 to 128 characters.",
    "new_password": "Enter a password of 8 to 128 characters.",
    "status": "Choose open, done or skipped.",
    "started_at": "Enter a date and time from 2000 to 2099.",
    "ended_at": "Enter a date and time that is not before the start.",
    "exercise_name": "Enter an exercise name of up to 100 characters.",
    "weight": "Enter 0.01 to 9999.99, with up to 2 decimals.",
    "reps": "Enter a whole number from 1 to 9999.",
    "reference_url": "Use a full https:// link, or leave it out.",
    "confirm": "Tick this box to go ahead.",
    "token": "Send the token from the link in the email.",
}


def field_errors(errors: Iterable[Mapping[str, Any]]) -> dict[str, str]:
    """Turn Pydantic's error list into one message per field."""
    messages: dict[str, str] = {}
    for error in errors:
        # A location looks like ("body", "weight"), ("path", "session_id"),
        # ("body", "sets", 0, "weight"), or just ("body",) when the body as a
        # whole could not be read.
        names = [part for part in error["loc"] if part not in ("body", "path")]
        if not names or not isinstance(names[0], str):
            names = ["body"]
        rule = FIELD_RULES.get(str(names[-1]), error["msg"])
        if error["type"] == "timezone_aware":
            rule = "Add the time zone, like 2026-12-26T18:05:00Z."
        messages.setdefault(".".join(map(str, names)), rule)
    return messages


# --- In ---

SessionId = Annotated[int, Path(ge=1, le=2_147_483_647)]  # PostgreSQL's integer range
Email = Annotated[EmailStr, AfterValidator(str.lower)]
CurrentPassword = Annotated[str, Field(min_length=1, max_length=128)]
NewPassword = Annotated[str, Field(min_length=8, max_length=128)]


class LogIn(BaseModel):
    email: Email
    password: CurrentPassword


class SignUp(LogIn):
    password: NewPassword


class AccountIn(BaseModel):
    """What to change about an account. Anything left out stays as it is."""

    password: CurrentPassword
    email: Email | None = None
    new_password: NewPassword | None = None


class ForgotPassword(BaseModel):
    email: Email


class ResetPassword(BaseModel):
    token: str  # from the link in the email
    new_password: NewPassword


ExerciseName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=100,
        pattern=r"^[^\x00-\x1f\x7f]*$",  # no control characters
    ),
]


def read_decimal_comma(value: Any) -> Any:
    """Accept 82,5 for 82.5. Many phones only offer the comma, by their language.

    1,000 stays as it is and is refused, because it could mean 1 as well as 1000.
    """
    if isinstance(value, str) and re.fullmatch(r"\s*\d*,\d{1,2}\s*", value):
        return value.replace(",", ".")
    return value


Weight = Annotated[
    Decimal,
    Field(gt=0, max_digits=6, decimal_places=2),
    BeforeValidator(read_decimal_comma),
]

# The URL is parsed the way browsers parse it, and saved in that parsed form.
# What is checked here is therefore exactly what a click will open.
HttpsUrl = Annotated[AnyUrl, UrlConstraints(allowed_schemes=["https"], max_length=2048)]


class SetIn(BaseModel):
    exercise_name: ExerciseName
    weight: Weight
    reps: Annotated[int, Field(gt=0, le=9999)]
    reference_url: HttpsUrl | None = None


# Years outside this range are typing mistakes, and PostgreSQL and Python do not
# agree on what the most distant ones mean.
Moment = Annotated[
    AwareDatetime,
    Field(ge=datetime(2000, 1, 1, tzinfo=UTC), lt=datetime(2100, 1, 1, tzinfo=UTC)),
]


class SessionIn(BaseModel):
    """A whole session, the way it should be after saving."""

    status: SessionStatus
    started_at: Moment
    ended_at: Moment | None = Field(default=None, validate_default=True)
    sets: list[SetIn]  # in this order: the first one becomes set 1
    version: str | None = None  # from the copy that was edited, if there was one

    @field_validator("ended_at")
    @classmethod
    def fit_the_status(
        cls, ended_at: datetime | None, info: ValidationInfo
    ) -> datetime | None:
        """An open session has no end. A closed one ends at or after its start."""
        if info.data.get("status") == SessionStatus.OPEN:
            return None
        started_at = info.data.get("started_at")
        if ended_at is None or (started_at and ended_at < started_at):
            raise ValueError("no end, or an end before the start")
        return ended_at


class PasswordOnly(BaseModel):
    """What it takes to delete a whole log, or an account."""

    password: CurrentPassword


class ConfirmForm(BaseModel):
    """The pages ask for a tick too. Some password managers fill in a form and send
    it by themselves, and that must not be enough to delete everything."""

    confirm: Literal["yes"]
    password: CurrentPassword


# --- Out ---

UtcDatetime = Annotated[datetime, AfterValidator(lambda value: value.astimezone(UTC))]


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str


class MessageOut(BaseModel):
    detail: str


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
    version: str = Field(
        description="Different whenever anything in the session is. Send it back "
        "when you edit, and you cannot overwrite a change that you have not seen."
    )


class ClearedOut(BaseModel):
    """How many sessions and sets were deleted."""

    sessions: int
    sets: int


class ErrorOut(BaseModel):
    detail: str
    fields: dict[str, str] | None = Field(
        default=None, description="Only on 400: one message per field."
    )
