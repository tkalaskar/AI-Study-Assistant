from pathlib import Path
import sys

from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from app.core.config import get_settings


def run_migrations() -> None:
    settings = get_settings()
    engine = create_engine(settings.database_url, pool_pre_ping=True)
    migrations_dir = Path(__file__).resolve().parents[1] / "migrations"

    try:
        with engine.begin() as connection:
            for migration_path in sorted(migrations_dir.glob("*.sql")):
                connection.exec_driver_sql(migration_path.read_text())
                print(f"Applied {migration_path.name}")
    except OperationalError as exc:
        raise SystemExit(_migration_connection_error(settings.database_url, exc)) from exc


def _migration_connection_error(database_url: str, exc: OperationalError) -> str:
    error_text = str(getattr(exc, "orig", exc))
    location = _redacted_database_location(database_url)
    message = [f"Could not connect to PostgreSQL at {location}."]

    if "password authentication failed" in error_text.lower():
        message.extend(
            [
                "PostgreSQL rejected the password.",
                "If you are using Docker Compose, keep POSTGRES_PASSWORD as the single source of truth and do not set a separate DATABASE_URL.",
                "If you changed POSTGRES_PASSWORD after postgres-data was created, either restore the original password or reset local data with: docker compose down -v",
            ]
        )
    else:
        message.append(f"Original database error: {error_text}")

    return "\n".join(message)


def _redacted_database_location(database_url: str) -> str:
    try:
        parsed_url = make_url(database_url)
    except Exception:
        return "<invalid DATABASE_URL>"

    host = parsed_url.host or "<missing-host>"
    port = parsed_url.port or 5432
    database = parsed_url.database or "<missing-db>"
    username = parsed_url.username or "<missing-user>"
    return f"{username}@{host}:{port}/{database}"


if __name__ == "__main__":
    run_migrations()
