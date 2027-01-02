from collections.abc import Mapping
import os
from pathlib import Path

from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATABASE_PATH = PROJECT_ROOT / "paper_trading.db"
DEFAULT_DATABASE_URL = f"sqlite:///{DEFAULT_DATABASE_PATH.as_posix()}"


def is_sqlite_url(database_url: str) -> bool:
    return make_url(database_url).get_backend_name() == "sqlite"


def _is_absolute_sqlite_path(db_path: str) -> bool:
    if not db_path:
        return False

    return Path(db_path).is_absolute()


def validate_database_url(database_url: str) -> str:
    value = database_url.strip()

    if not value:
        raise ValueError("DATABASE_URL must not be empty")

    try:
        parsed = make_url(value)
    except ArgumentError as exc:
        raise ValueError(
            "DATABASE_URL is not a valid SQLAlchemy URL"
        ) from exc

    if parsed.get_backend_name() == "sqlite":
        database = parsed.database

        if database == ":memory:":
            return value

        if not database:
            url_without_query = value.split("?", 1)[0]
            if database is None and not url_without_query.endswith(":///"):
                return value
            raise ValueError(
                "SQLite DATABASE_URL must specify an absolute file path "
                "or use an in-memory URL"
            )

        if not _is_absolute_sqlite_path(database):
            raise ValueError(
                "File-based SQLite DATABASE_URL must use an absolute path"
            )

    return value


def get_database_url(env: Mapping[str, str] | None = None) -> str:
    source = os.environ if env is None else env
    raw_value = source.get("DATABASE_URL")

    if raw_value is None:
        return DEFAULT_DATABASE_URL

    return validate_database_url(raw_value)


def escape_alembic_url(database_url: str) -> str:
    return database_url.replace("%", "%%")


DATABASE_URL = get_database_url()
