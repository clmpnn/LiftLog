"""Settings, read from environment variables or a local .env file."""

from typing import Self

from pydantic import AliasChoices, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url

EXAMPLE_SECRET_KEY = "example-key-for-local-use-only-do-not-deploy"
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        env_ignore_empty=True,  # an empty variable counts as not set
    )

    database_url: str
    secret_key: str = Field(min_length=32)  # signs the login cookie
    cookie_secure: bool = True  # send the login cookie over https only
    demo: bool = True  # offer a demo with sample workouts on the sign-in page

    # The mail server for people who forgot their password.
    smtp_host: str = ""
    smtp_port: int = 465
    smtp_user: str = ""
    smtp_password: str = ""
    mail_from: str = ""  # if it is not smtp_user

    # Where the links in emails lead, and where other sites find the picture for a
    # link to the app. It is never taken from the request, because then a visitor
    # could make the app send out links to another website. Render and Vercel set
    # the other two by themselves.
    app_url: str = Field(
        default="",
        validation_alias=AliasChoices(
            "APP_URL", "RENDER_EXTERNAL_URL", "VERCEL_PROJECT_PRODUCTION_URL"
        ),
    )

    @field_validator("app_url")
    @classmethod
    def complete_the_address(cls, address: str) -> str:
        """Vercel leaves out the https://."""
        if address and "://" not in address:
            address = f"https://{address}"
        return address.rstrip("/")

    @property
    def has_local_database(self) -> bool:
        return make_url(self.database_url).host in LOCAL_HOSTS

    @property
    def can_send_mail(self) -> bool:
        """Without a mail server, emails are printed in the terminal instead.

        That only helps on your own machine, where the app runs without https.
        """
        if self.smtp_host:
            return bool(self.app_url) or self.has_local_database
        return self.has_local_database and not self.cookie_secure

    @model_validator(mode="after")
    def keep_the_example_key_local(self) -> Self:
        """The example key is public, so anyone could forge a login with it."""
        if self.secret_key == EXAMPLE_SECRET_KEY and not self.has_local_database:
            raise ValueError(
                "SECRET_KEY is still the example value. Make a new one with: "
                'python -c "import secrets; print(secrets.token_hex(32))"'
            )
        return self


settings = Settings()
