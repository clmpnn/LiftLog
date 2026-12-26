"""Settings, read from environment variables or a local .env file."""

from typing import Self

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url

EXAMPLE_SECRET_KEY = "example-key-for-local-use-only-do-not-deploy"
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    secret_key: str = Field(min_length=32)  # signs the login cookie
    cookie_secure: bool = True  # send the login cookie over https only

    @model_validator(mode="after")
    def keep_the_example_key_local(self) -> Self:
        """The example key is public, so anyone could forge a login with it."""
        is_local = make_url(self.database_url).host in LOCAL_HOSTS
        if self.secret_key == EXAMPLE_SECRET_KEY and not is_local:
            raise ValueError(
                "SECRET_KEY is still the example value. Make a new one with: "
                'python -c "import secrets; print(secrets.token_hex(32))"'
            )
        return self


settings = Settings()
