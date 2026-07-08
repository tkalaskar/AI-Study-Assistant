from sqlalchemy.exc import OperationalError

from scripts.run_migrations import _migration_connection_error


def test_migration_connection_error_explains_password_mismatch() -> None:
    exc = OperationalError(
        statement=None,
        params=None,
        orig=Exception('FATAL: password authentication failed for user "postgres"'),
    )

    message = _migration_connection_error(
        "postgresql+psycopg://postgres:secret@postgres:5432/pdf_rag",
        exc,
    )

    assert "postgres@postgres:5432/pdf_rag" in message
    assert "PostgreSQL rejected the password" in message
    assert "POSTGRES_PASSWORD" in message
    assert "docker compose down -v" in message
    assert "secret" not in message
