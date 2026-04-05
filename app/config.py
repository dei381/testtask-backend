from dataclasses import dataclass
import os


@dataclass(frozen=True)
class Settings:
    host: str
    port: int
    database_url: str
    jwt_secret: str
    jwt_expires_minutes: int
    payment_secret: str


def get_settings() -> Settings:
    return Settings(
        host=os.getenv("APP_HOST", "0.0.0.0"),
        port=int(os.getenv("APP_PORT", "8000")),
        database_url=os.getenv(
            "DATABASE_URL",
            "postgresql+asyncpg://app:app@localhost:5432/testtask",
        ),
        jwt_secret=os.getenv("JWT_SECRET", "change-me-jwt-secret"),
        jwt_expires_minutes=int(os.getenv("JWT_EXPIRES_MINUTES", "60")),
        payment_secret=os.getenv("PAYMENT_SECRET", "gfdmhghif38yrf9ew0jkf32"),
    )
