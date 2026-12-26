"""The refusals the app makes on purpose. Bad input (400) comes from Pydantic."""


class AppError(Exception):
    status_code: int

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


class NotSignedIn(AppError):
    status_code = 401


class Forbidden(AppError):
    status_code = 403


class Conflict(AppError):
    status_code = 409


class Unavailable(AppError):
    status_code = 503


class Outdated(AppError):
    """An edit started from a copy that has changed in the meantime."""

    status_code = 409
