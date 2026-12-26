"""Puts the app together. Start it with: uvicorn app.main:app --reload"""

from fastapi import Depends, FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException
from starlette.middleware.sessions import SessionMiddleware

from app import api, editing, pages
from app.auth import refuse_other_sites
from app.config import settings
from app.errors import AppError, NotSignedIn
from app.schemas import field_errors

app = FastAPI(
    title="Lift Log", redoc_url=None, dependencies=[Depends(refuse_other_sites)]
)
app.add_middleware(
    SessionMiddleware,
    secret_key=settings.secret_key,
    session_cookie="liftlog_login",
    max_age=14 * 24 * 60 * 60,  # 14 days
    same_site="lax",
    https_only=settings.cookie_secure,
)
app.include_router(api.router)
app.include_router(pages.router)
app.include_router(editing.router)
app.mount("/static", StaticFiles(directory=pages.STATIC_FILES))


# Errors: JSON for the API, a page for everything else.


def is_api(request: Request) -> bool:
    return request.url.path.startswith(("/sessions", "/auth/"))


@app.exception_handler(AppError)
def answer_refusal(request: Request, error: AppError) -> Response:
    if is_api(request):
        return JSONResponse({"detail": error.detail}, error.status_code)
    if isinstance(error, NotSignedIn):
        return pages.redirect("/login")
    return pages.error_page(request, error.status_code, error.detail)


@app.exception_handler(RequestValidationError)
def answer_bad_input(request: Request, error: RequestValidationError) -> Response:
    """Bad input is a 400 in this app. FastAPI's own default would be 422."""
    if is_api(request):
        body = {
            "detail": "Some input is not valid.",
            "fields": field_errors(error.errors()),
        }
        return JSONResponse(body, 400)
    return pages.error_page(request, 400, "This address is not valid.")


@app.exception_handler(HTTPException)
def answer_http_error(request: Request, error: HTTPException) -> Response:
    """Unknown addresses, wrong methods and unreadable requests."""
    if is_api(request):
        return JSONResponse({"detail": error.detail}, error.status_code, error.headers)
    return pages.error_page(request, error.status_code, error.detail)
