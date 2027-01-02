from configparser import ConfigParser
from contextlib import nullcontext
import importlib.util
import os
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import config
from app.database import connection
from app.database.base import Base
from app.models.position import Position


def test_default_database_url_points_to_project_root_db():
    expected_root = Path(__file__).resolve().parents[2]
    expected_db_path = expected_root / "paper_trading.db"
    expected_url = f"sqlite:///{expected_db_path.as_posix()}"

    assert config.PROJECT_ROOT == expected_root
    assert config.DEFAULT_DATABASE_PATH == expected_db_path
    assert config.DEFAULT_DATABASE_PATH.is_absolute()
    assert config.DEFAULT_DATABASE_PATH.name == "paper_trading.db"
    assert config.DEFAULT_DATABASE_URL == expected_url
    assert config.get_database_url(env={}) == expected_url


def test_default_database_url_is_cwd_independent(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    resolved = config.get_database_url(env={})

    assert resolved == config.DEFAULT_DATABASE_URL
    assert str(tmp_path.as_posix()) not in resolved
    assert not (tmp_path / "paper_trading.db").exists()


def test_database_url_env_override_and_stripping(tmp_path):
    target = (tmp_path / "custom.db").as_posix()
    url = f"sqlite:///{target}"

    assert config.get_database_url(env={"DATABASE_URL": f"  {url}  "}) == url


def test_get_database_url_reads_os_environ(tmp_path, monkeypatch):
    target = (tmp_path / "env_override.db").as_posix()
    url = f"sqlite:///{target}"
    monkeypatch.setenv("DATABASE_URL", url)

    assert config.get_database_url() == url


@pytest.mark.parametrize("raw_value", ["", "   ", "\t\n"])
def test_empty_or_whitespace_database_url_raises(raw_value):
    with pytest.raises(ValueError, match="must not be empty"):
        config.get_database_url(env={"DATABASE_URL": raw_value})


def test_invalid_database_url_raises_without_echoing_value():
    sentinel = "not-a-valid-secret-url"

    with pytest.raises(ValueError, match="not a valid SQLAlchemy URL") as exc_info:
        config.get_database_url(env={"DATABASE_URL": sentinel})

    assert sentinel not in str(exc_info.value)


@pytest.mark.parametrize(
    "url",
    [
        "sqlite://",
        "sqlite:///:memory:",
        "sqlite+pysqlite:///:memory:",
    ],
)
def test_sqlite_in_memory_urls_allowed(url):
    assert config.get_database_url(env={"DATABASE_URL": url}) == url


@pytest.mark.parametrize(
    "url",
    [
        "sqlite:///",
        "sqlite+pysqlite:///",
        "sqlite:///?cache=shared",
    ],
)
def test_sqlite_empty_file_path_rejected(url):
    with pytest.raises(ValueError, match="absolute file path"):
        config.get_database_url(env={"DATABASE_URL": url})


WINDOWS_ABSOLUTE_SQLITE_URLS = [
    "sqlite:///C:/data/paper.db",
    r"sqlite:///C:\data\paper.db",
    r"sqlite:///\\server\share\paper.db",
]
POSIX_ABSOLUTE_SQLITE_URLS = [
    "sqlite:////var/lib/paper/paper.db",
]

HOST_ABSOLUTE_SQLITE_URLS = (
    WINDOWS_ABSOLUTE_SQLITE_URLS
    if os.name == "nt"
    else POSIX_ABSOLUTE_SQLITE_URLS
)
FOREIGN_ABSOLUTE_SQLITE_URLS = (
    POSIX_ABSOLUTE_SQLITE_URLS
    if os.name == "nt"
    else WINDOWS_ABSOLUTE_SQLITE_URLS
)


@pytest.mark.parametrize("url", HOST_ABSOLUTE_SQLITE_URLS)
def test_sqlite_host_native_absolute_paths_allowed(url):
    assert config.get_database_url(env={"DATABASE_URL": url}) == url


@pytest.mark.parametrize("url", FOREIGN_ABSOLUTE_SQLITE_URLS)
def test_sqlite_foreign_os_absolute_paths_rejected(url):
    with pytest.raises(ValueError, match="must use an absolute path"):
        config.get_database_url(env={"DATABASE_URL": url})


@pytest.mark.parametrize(
    "url",
    [
        "sqlite:///./paper_trading.db",
        "sqlite:///paper_trading.db",
        "sqlite:///../paper_trading.db",
        "sqlite:///data/paper_trading.db",
        "sqlite:///C:relative.db",
        r"sqlite:///\relative.db",
        "sqlite+pysqlite:///./relative.db",
    ],
)
def test_sqlite_relative_paths_rejected(url):
    with pytest.raises(ValueError, match="must use an absolute path"):
        config.get_database_url(env={"DATABASE_URL": url})


def test_non_sqlite_url_allowed_by_validator():
    url = "postgresql+psycopg://example_user:example_pass@localhost:5432/example_db"

    assert config.get_database_url(env={"DATABASE_URL": url}) == url


@pytest.mark.parametrize(
    "url, expected",
    [
        ("sqlite://", True),
        ("sqlite:///:memory:", True),
        ("sqlite:///C:/data/test.db", True),
        ("sqlite+pysqlite:////tmp/test.db", True),
        ("postgresql+psycopg://example_user:example_pass@localhost/db", False),
        ("mysql+pymysql://example_user:example_pass@localhost/db", False),
    ],
)
def test_is_sqlite_url(url, expected):
    assert config.is_sqlite_url(url) is expected


def test_sqlite_engine_enforces_foreign_keys():
    isolated_engine = connection.create_database_engine("sqlite://")
    try:
        Base.metadata.create_all(bind=isolated_engine)

        with isolated_engine.connect() as conn:
            pragma_value = conn.execute(text("PRAGMA foreign_keys")).scalar()
            assert pragma_value == 1

        with Session(isolated_engine) as db:
            db.add(Position(instrument_id=999999, quantity_scaled=1000))
            with pytest.raises(IntegrityError):
                db.commit()
            db.rollback()
    finally:
        isolated_engine.dispose()


def test_isolated_temp_file_sqlite_engine(tmp_path):
    db_file = tmp_path / "isolated.db"
    isolated_engine = connection.create_database_engine(
        f"sqlite:///{db_file.as_posix()}"
    )
    try:
        Base.metadata.create_all(bind=isolated_engine)
        assert db_file.exists()

        with isolated_engine.connect() as conn:
            assert conn.execute(text("PRAGMA foreign_keys")).scalar() == 1
    finally:
        isolated_engine.dispose()


def test_engine_options_for_sqlite_and_non_sqlite(monkeypatch):
    fake_engine = object()
    create_calls = []
    listen_calls = []

    def fake_create_engine(url, **kwargs):
        create_calls.append((url, kwargs))
        return fake_engine

    def fake_listen(target, identifier, fn):
        listen_calls.append((target, identifier, fn))

    monkeypatch.setattr(connection, "create_engine", fake_create_engine)
    monkeypatch.setattr(connection.event, "listen", fake_listen)

    result_sqlite = connection.create_database_engine("sqlite://")
    assert result_sqlite is fake_engine
    assert create_calls[-1] == (
        "sqlite://",
        {"connect_args": {"check_same_thread": False}},
    )
    assert listen_calls[-1] == (
        fake_engine,
        "connect",
        connection.enable_sqlite_foreign_keys,
    )

    non_sqlite_url = "postgresql+psycopg://example_user:example_pass@localhost/db"
    result_pg = connection.create_database_engine(non_sqlite_url)
    assert result_pg is fake_engine
    assert create_calls[-1] == (non_sqlite_url, {})
    assert len(listen_calls) == 1


def test_connection_exports_and_get_db_lifecycle(monkeypatch):
    assert connection.DATABASE_URL == config.DATABASE_URL
    assert connection.engine is not None
    assert callable(connection.enable_sqlite_foreign_keys)
    assert connection.SessionLocal is not None
    assert callable(connection.get_db)
    assert not hasattr(config, "load_dotenv")

    fake_session = MagicMock()
    monkeypatch.setattr(connection, "SessionLocal", lambda: fake_session)

    gen = connection.get_db()
    yielded = next(gen)
    assert yielded is fake_session
    fake_session.close.assert_not_called()

    with pytest.raises(StopIteration):
        next(gen)
    fake_session.close.assert_called_once()


def test_escape_alembic_url_round_trips_configparser():
    sample_url = "postgresql+psycopg://user:p%40ss@localhost/my%20db"
    parser = ConfigParser()
    parser.add_section("alembic")
    parser.set("alembic", "sqlalchemy.url", config.escape_alembic_url(sample_url))

    assert parser.get("alembic", "sqlalchemy.url") == sample_url


def _load_alembic_env(monkeypatch, fake_context):
    import alembic

    monkeypatch.setattr(alembic, "context", fake_context, raising=False)

    env_path = config.PROJECT_ROOT / "backend" / "alembic" / "env.py"
    spec = importlib.util.spec_from_file_location("test_alembic_env_module", env_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_alembic_env_offline_escapes_and_shares_url(monkeypatch):
    sample_url = "postgresql+psycopg://user:p%40ss@localhost/my%20db"
    parser = ConfigParser()
    parser.add_section("alembic")

    class FakeConfig:
        config_file_name = None

        def set_main_option(self, name, value):
            parser.set("alembic", name, value)

        def get_main_option(self, name):
            return parser.get("alembic", name)

    captured = {}
    fake_context = MagicMock()
    fake_context.config = FakeConfig()
    fake_context.is_offline_mode.return_value = True
    fake_context.configure.side_effect = lambda **kwargs: captured.update(kwargs)
    fake_context.begin_transaction.return_value = nullcontext()

    monkeypatch.setattr(connection, "DATABASE_URL", sample_url)

    _load_alembic_env(monkeypatch, fake_context)

    assert captured["url"] == sample_url
    assert captured["target_metadata"] is Base.metadata
    fake_context.run_migrations.assert_called_once()


def test_alembic_env_online_uses_shared_engine(monkeypatch):
    parser = ConfigParser()
    parser.add_section("alembic")

    class FakeConfig:
        config_file_name = None

        def set_main_option(self, name, value):
            parser.set("alembic", name, value)

        def get_main_option(self, name):
            return parser.get("alembic", name)

    fake_conn = object()
    fake_engine = MagicMock()
    fake_engine.connect.return_value = nullcontext(fake_conn)

    captured = {}
    fake_context = MagicMock()
    fake_context.config = FakeConfig()
    fake_context.is_offline_mode.return_value = False
    fake_context.configure.side_effect = lambda **kwargs: captured.update(kwargs)
    fake_context.begin_transaction.return_value = nullcontext()

    monkeypatch.setattr(connection, "engine", fake_engine)

    _load_alembic_env(monkeypatch, fake_context)

    fake_engine.connect.assert_called_once()
    assert captured["connection"] is fake_conn
    assert captured["target_metadata"] is Base.metadata
    fake_context.run_migrations.assert_called_once()
