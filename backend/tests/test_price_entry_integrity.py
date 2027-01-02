from datetime import date
from decimal import Decimal
import importlib.util
from io import StringIO
import os
from pathlib import Path
import subprocess
import sys
import threading

from alembic.migration import MigrationContext
from alembic.operations import Operations
import pytest
from sqlalchemy import create_mock_engine, event, text
from sqlalchemy.schema import CreateIndex
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import DEFAULT_DATABASE_PATH, PROJECT_ROOT
from app.database.base import Base
from app.database.connection import create_database_engine
from app.models.instrument import Instrument
from app.models.position import Position
from app.models.price_entry import PriceEntry
from app.services.historical_performance import calculate_price_history
from app.services.performance import calculate_position_summary
from app.services.transactions import commit_transaction


PARTIAL_INDEX_NAME = "uq_price_entry_one_entry_per_position"
DATE_UNIQUE_CONSTRAINT_NAME = "uq_price_entry_position_date"
PREV_REVISION = "f0c1ff262c6a"
NEW_REVISION = "a7c4e91f2b30"
MIGRATION_PATH = (
    PROJECT_ROOT
    / "backend"
    / "alembic"
    / "versions"
    / "a7c4e91f2b30_add_unique_entry_price_per_position.py"
)


def _isolated_db(tmp_path: Path, filename: str) -> tuple[Path, str]:
    db_path = (tmp_path / filename).resolve()
    tmp_root = tmp_path.resolve()
    assert db_path.is_relative_to(tmp_root)
    assert db_path != DEFAULT_DATABASE_PATH.resolve()
    return db_path, f"sqlite:///{db_path.as_posix()}"


def _run_alembic(db_path: Path, tmp_path: Path, *args: str) -> subprocess.CompletedProcess:
    resolved = db_path.resolve()
    assert resolved.is_relative_to(tmp_path.resolve())
    assert resolved != DEFAULT_DATABASE_PATH.resolve()

    env = os.environ.copy()
    env["DATABASE_URL"] = f"sqlite:///{resolved.as_posix()}"

    return subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=str(PROJECT_ROOT),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def _load_migration_module():
    spec = importlib.util.spec_from_file_location("migration_under_test", MIGRATION_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _inspect_sqlite_unique_indexes(conn) -> list[dict]:
    indexes = []
    rows = conn.execute(text("PRAGMA index_list('price_entry')")).fetchall()
    for row in rows:
        name = row[1]
        is_unique = bool(row[2])
        partial = bool(row[4])
        if not is_unique:
            continue
        col_rows = conn.execute(text(f"PRAGMA index_info('{name}')")).fetchall()
        columns = [col[2] for col in sorted(col_rows, key=lambda r: r[0])]
        ddl = conn.execute(
            text("SELECT sql FROM sqlite_master WHERE type = 'index' AND name = :name"),
            {"name": name},
        ).scalar()
        indexes.append(
            {
                "name": name,
                "columns": columns,
                "partial": partial,
                "sql": ddl,
            }
        )
    return indexes


def _seed_position(db: Session, name: str = "RELIANCE") -> Position:
    instrument = Instrument(category="STOCK", name=name)
    position = Position(instrument=instrument, quantity_scaled=10000)
    db.add(position)
    db.commit()
    db.refresh(position)
    return position


def test_duplicate_original_entry_rejected(test_engine):
    with Session(test_engine) as db:
        position = _seed_position(db)
        db.add(
            PriceEntry(
                position_id=position.id,
                price_date=date(2026, 1, 1),
                price_scaled=1000000,
                source="MANUAL",
                is_entry=True,
            )
        )
        db.commit()

        db.add(
            PriceEntry(
                position_id=position.id,
                price_date=date(2026, 1, 2),
                price_scaled=1100000,
                source="MANUAL",
                is_entry=True,
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()

        rows = db.query(PriceEntry).filter_by(position_id=position.id).all()
        assert len(rows) == 1
        assert rows[0].price_date == date(2026, 1, 1)


def test_multiple_non_entry_prices_on_different_dates_allowed(test_engine):
    with Session(test_engine) as db:
        position = _seed_position(db)
        db.add_all(
            [
                PriceEntry(
                    position_id=position.id,
                    price_date=date(2026, 1, 1),
                    price_scaled=1000000,
                    source="MANUAL",
                    is_entry=True,
                ),
                PriceEntry(
                    position_id=position.id,
                    price_date=date(2026, 1, 2),
                    price_scaled=1050000,
                    source="MANUAL",
                    is_entry=False,
                ),
                PriceEntry(
                    position_id=position.id,
                    price_date=date(2026, 1, 3),
                    price_scaled=1020000,
                    source="MANUAL",
                    is_entry=False,
                ),
            ]
        )
        db.commit()

        count = db.query(PriceEntry).filter_by(position_id=position.id).count()
        assert count == 3


def test_independent_positions_allow_own_entry_prices(test_engine):
    with Session(test_engine) as db:
        first = _seed_position(db, "RELIANCE")
        second = _seed_position(db, "TCS")

        db.add_all(
            [
                PriceEntry(
                    position_id=first.id,
                    price_date=date(2026, 1, 1),
                    price_scaled=1000000,
                    source="MANUAL",
                    is_entry=True,
                ),
                PriceEntry(
                    position_id=second.id,
                    price_date=date(2026, 1, 1),
                    price_scaled=2000000,
                    source="MANUAL",
                    is_entry=True,
                ),
            ]
        )
        db.commit()

        entry_count = db.query(PriceEntry).filter_by(is_entry=True).count()
        assert entry_count == 2


def test_duplicate_price_date_still_rejected(test_engine):
    with Session(test_engine) as db:
        position = _seed_position(db)
        db.add(
            PriceEntry(
                position_id=position.id,
                price_date=date(2026, 1, 1),
                price_scaled=1000000,
                source="MANUAL",
                is_entry=False,
            )
        )
        db.commit()

        db.add(
            PriceEntry(
                position_id=position.id,
                price_date=date(2026, 1, 1),
                price_scaled=1100000,
                source="MANUAL",
                is_entry=False,
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()


def test_updating_non_entry_to_duplicate_entry_rejected(test_engine):
    with Session(test_engine) as db:
        position = _seed_position(db)
        original_entry = PriceEntry(
            position_id=position.id,
            price_date=date(2026, 1, 1),
            price_scaled=1000000,
            source="MANUAL",
            is_entry=True,
        )
        non_entry = PriceEntry(
            position_id=position.id,
            price_date=date(2026, 1, 2),
            price_scaled=1050000,
            source="MANUAL",
            is_entry=False,
        )
        db.add_all([original_entry, non_entry])
        db.commit()

        non_entry.is_entry = True
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()

        entries = (
            db.query(PriceEntry)
            .filter_by(position_id=position.id, is_entry=True)
            .all()
        )
        assert len(entries) == 1
        assert entries[0].price_date == date(2026, 1, 1)


def test_transaction_rollback_and_session_reuse(test_engine):
    with Session(test_engine) as db:
        position = _seed_position(db)
        db.add(
            PriceEntry(
                position_id=position.id,
                price_date=date(2026, 1, 1),
                price_scaled=1000000,
                source="MANUAL",
                is_entry=True,
            )
        )
        commit_transaction(db)

        db.add(
            PriceEntry(
                position_id=position.id,
                price_date=date(2026, 1, 2),
                price_scaled=1100000,
                source="MANUAL",
                is_entry=True,
            )
        )
        with pytest.raises(IntegrityError):
            commit_transaction(db)

        # Session must remain usable after rollback.
        db.add(
            PriceEntry(
                position_id=position.id,
                price_date=date(2026, 1, 3),
                price_scaled=1200000,
                source="MANUAL",
                is_entry=False,
            )
        )
        commit_transaction(db)

        rows = (
            db.query(PriceEntry)
            .filter_by(position_id=position.id)
            .order_by(PriceEntry.price_date)
            .all()
        )
        assert [(r.price_date, r.is_entry) for r in rows] == [
            (date(2026, 1, 1), True),
            (date(2026, 1, 3), False),
        ]


def test_migration_upgrade_downgrade_and_record_preservation(tmp_path):
    db_path, db_url = _isolated_db(tmp_path, "migration_lifecycle.db")

    # Migrate to parent revision f0c1ff262c6a first.
    res = _run_alembic(db_path, tmp_path, "upgrade", PREV_REVISION)
    assert res.returncode == 0, res.stderr

    mig_engine = create_database_engine(db_url)
    try:
        with Session(mig_engine) as db:
            position = _seed_position(db)
            pos_id = position.id
            db.add_all(
                [
                    PriceEntry(
                        position_id=pos_id,
                        price_date=date(2026, 1, 1),
                        price_scaled=1000000,
                        source="MANUAL",
                        is_entry=True,
                    ),
                    PriceEntry(
                        position_id=pos_id,
                        price_date=date(2026, 1, 2),
                        price_scaled=1050000,
                        source="MANUAL",
                        is_entry=False,
                    ),
                ]
            )
            db.commit()
            expected_rows = [
                (r.id, r.position_id, r.price_date, r.price_scaled, r.source, r.is_entry)
                for r in db.query(PriceEntry).order_by(PriceEntry.id).all()
            ]
    finally:
        mig_engine.dispose()

    # Upgrade to head (new partial unique index).
    res = _run_alembic(db_path, tmp_path, "upgrade", "head")
    assert res.returncode == 0, res.stderr

    mig_engine = create_database_engine(db_url)
    try:
        with mig_engine.connect() as conn:
            unique_indexes = _inspect_sqlite_unique_indexes(conn)
            by_cols = [(idx["columns"], idx["partial"]) for idx in unique_indexes]
            assert (["position_id"], True) in by_cols
            assert (["position_id", "price_date"], False) in by_cols

            partial_idx = next(
                idx for idx in unique_indexes if idx["columns"] == ["position_id"]
            )
            assert partial_idx["name"] == PARTIAL_INDEX_NAME
            assert "is_entry = 1" in partial_idx["sql"]

            fk_rows = conn.execute(text("PRAGMA foreign_key_list('price_entry')")).fetchall()
            assert any(row[2] == "position" and row[6] == "CASCADE" for row in fk_rows)

        with Session(mig_engine) as db:
            current_rows = [
                (r.id, r.position_id, r.price_date, r.price_scaled, r.source, r.is_entry)
                for r in db.query(PriceEntry).order_by(PriceEntry.id).all()
            ]
            assert current_rows == expected_rows

            # Behaviour check: duplicate is_entry=True rejected.
            db.add(
                PriceEntry(
                    position_id=pos_id,
                    price_date=date(2026, 1, 3),
                    price_scaled=1080000,
                    source="MANUAL",
                    is_entry=True,
                )
            )
            with pytest.raises(IntegrityError):
                db.commit()
            db.rollback()

            # Behaviour check: duplicate (position_id, price_date) still rejected.
            db.add(
                PriceEntry(
                    position_id=pos_id,
                    price_date=date(2026, 1, 2),
                    price_scaled=1090000,
                    source="MANUAL",
                    is_entry=False,
                )
            )
            with pytest.raises(IntegrityError):
                db.commit()
            db.rollback()
    finally:
        mig_engine.dispose()

    # Downgrade back to f0c1ff262c6a: only new partial index is removed.
    res = _run_alembic(db_path, tmp_path, "downgrade", PREV_REVISION)
    assert res.returncode == 0, res.stderr

    mig_engine = create_database_engine(db_url)
    try:
        with mig_engine.connect() as conn:
            unique_indexes = _inspect_sqlite_unique_indexes(conn)
            by_cols = [(idx["columns"], idx["partial"]) for idx in unique_indexes]
            assert (["position_id"], True) not in by_cols
            assert (["position_id", "price_date"], False) in by_cols

        with Session(mig_engine) as db:
            after_downgrade_rows = [
                (r.id, r.position_id, r.price_date, r.price_scaled, r.source, r.is_entry)
                for r in db.query(PriceEntry).order_by(PriceEntry.id).all()
            ]
            assert after_downgrade_rows == expected_rows

            # Behaviour check: duplicate is_entry=True is now permitted again.
            db.add(
                PriceEntry(
                    position_id=pos_id,
                    price_date=date(2026, 1, 3),
                    price_scaled=1080000,
                    source="MANUAL",
                    is_entry=True,
                )
            )
            db.commit()
    finally:
        mig_engine.dispose()


def test_migration_fails_cleanly_with_existing_duplicate_entries(tmp_path):
    db_path, db_url = _isolated_db(tmp_path, "migration_duplicates.db")

    res = _run_alembic(db_path, tmp_path, "upgrade", PREV_REVISION)
    assert res.returncode == 0, res.stderr

    mig_engine = create_database_engine(db_url)
    try:
        with Session(mig_engine) as db:
            position = _seed_position(db)
            pos_id = position.id
            db.add_all(
                [
                    PriceEntry(
                        position_id=pos_id,
                        price_date=date(2026, 1, 1),
                        price_scaled=1000000,
                        source="MANUAL",
                        is_entry=True,
                    ),
                    PriceEntry(
                        position_id=pos_id,
                        price_date=date(2026, 1, 2),
                        price_scaled=1100000,
                        source="MANUAL",
                        is_entry=True,
                    ),
                ]
            )
            db.commit()
            before_rows = [
                (r.id, r.position_id, r.price_date, r.price_scaled, r.is_entry)
                for r in db.query(PriceEntry).order_by(PriceEntry.id).all()
            ]
    finally:
        mig_engine.dispose()

    # Attempt upgrade: must fail cleanly without modifying existing rows.
    res = _run_alembic(db_path, tmp_path, "upgrade", "head")
    assert res.returncode != 0
    combined = res.stdout + res.stderr
    assert f"position_id={pos_id}" in combined
    assert "duplicate entry prices" in combined

    mig_engine = create_database_engine(db_url)
    try:
        with mig_engine.connect() as conn:
            unique_indexes = _inspect_sqlite_unique_indexes(conn)
            assert all(idx["columns"] != ["position_id"] for idx in unique_indexes)

        with Session(mig_engine) as db:
            after_rows = [
                (r.id, r.position_id, r.price_date, r.price_scaled, r.is_entry)
                for r in db.query(PriceEntry).order_by(PriceEntry.id).all()
            ]
            assert after_rows == before_rows
    finally:
        mig_engine.dispose()


def test_migration_offline_sqlite_sql_generation(tmp_path):
    db_path, _ = _isolated_db(tmp_path, "offline_dummy.db")

    res = _run_alembic(db_path, tmp_path, "upgrade", f"{PREV_REVISION}:{NEW_REVISION}", "--sql")
    assert res.returncode == 0, res.stderr
    assert f"CREATE UNIQUE INDEX {PARTIAL_INDEX_NAME}" in res.stdout
    assert "WHERE is_entry = 1" in res.stdout
    assert not db_path.exists()


@pytest.mark.parametrize(
    "dialect_name, expected_predicate",
    [
        ("sqlite", "WHERE is_entry = 1"),
        ("postgresql", "WHERE is_entry IS TRUE"),
    ],
)
def test_migration_offline_dialect_predicates(dialect_name, expected_predicate, monkeypatch):
    migration = _load_migration_module()
    buffer = StringIO()
    ctx = MigrationContext.configure(
        dialect_name=dialect_name,
        opts={"as_sql": True, "output_buffer": buffer},
    )
    ops = Operations(ctx)
    monkeypatch.setattr(migration, "op", ops)

    migration.upgrade()
    sql_up = buffer.getvalue()
    assert f"CREATE UNIQUE INDEX {PARTIAL_INDEX_NAME}" in sql_up
    assert expected_predicate in sql_up

    buffer_down = StringIO()
    ctx_down = MigrationContext.configure(
        dialect_name=dialect_name,
        opts={"as_sql": True, "output_buffer": buffer_down},
    )
    ops_down = Operations(ctx_down)
    monkeypatch.setattr(migration, "op", ops_down)

    migration.downgrade()
    sql_down = buffer_down.getvalue()
    assert f"DROP INDEX {PARTIAL_INDEX_NAME}" in sql_down


def test_migration_rejects_unsupported_dialect(monkeypatch):
    migration = _load_migration_module()
    buffer = StringIO()
    ctx = MigrationContext.configure(
        dialect_name="mysql",
        opts={"as_sql": True, "output_buffer": buffer},
    )
    ops = Operations(ctx)
    monkeypatch.setattr(migration, "op", ops)

    with pytest.raises(NotImplementedError, match="Unsupported dialect 'mysql'"):
        migration.upgrade()
    assert "CREATE UNIQUE INDEX" not in buffer.getvalue()

    with pytest.raises(NotImplementedError, match="Unsupported dialect 'mysql'"):
        migration.downgrade()
    assert "DROP INDEX" not in buffer.getvalue()


@pytest.mark.parametrize(
    "dialect_name, expected_predicate",
    [
        ("sqlite", "WHERE is_entry = 1"),
        ("postgresql", "WHERE is_entry IS TRUE"),
        ("mysql", None),
    ],
)
def test_model_partial_index_ddl_if_guards_dialects(dialect_name, expected_predicate):
    statements = []

    def dump(sql, *multiparams, **params):
        if isinstance(sql, CreateIndex):
            statements.append(str(sql.compile(dialect=mock_engine.dialect)))

    mock_engine = create_mock_engine(f"{dialect_name}://", dump)
    Base.metadata.create_all(bind=mock_engine, tables=[PriceEntry.__table__])

    emitted = [s for s in statements if PARTIAL_INDEX_NAME in s]
    if expected_predicate is None:
        assert emitted == []
    else:
        assert len(emitted) == 1
        assert "CREATE UNIQUE INDEX" in emitted[0]
        assert expected_predicate in emitted[0]


def test_historical_calculations_preserved(test_engine):
    with Session(test_engine) as db:
        position = _seed_position(db)
        db.add_all(
            [
                PriceEntry(
                    position_id=position.id,
                    price_date=date(2026, 1, 5),
                    price_scaled=5000000,
                    source="MANUAL",
                    is_entry=False,
                ),
                PriceEntry(
                    position_id=position.id,
                    price_date=date(2026, 1, 10),
                    price_scaled=1000000,
                    source="MANUAL",
                    is_entry=True,
                ),
                PriceEntry(
                    position_id=position.id,
                    price_date=date(2026, 1, 12),
                    price_scaled=1200000,
                    source="MANUAL",
                    is_entry=False,
                ),
                PriceEntry(
                    position_id=position.id,
                    price_date=date(2026, 1, 15),
                    price_scaled=900000,
                    source="MANUAL",
                    is_entry=False,
                ),
            ]
        )
        db.commit()
        db.refresh(position)

        summary = calculate_position_summary(position)
        history = calculate_price_history(position.prices)

        assert summary["entry_price"] == Decimal("100")
        assert summary["latest_price"] == Decimal("90")
        assert summary["profit_loss"] == Decimal("-100")
        assert history["highest_price"] == Decimal("120")
        assert history["worst_change_pct"] == Decimal("-25")
        assert history["max_drawdown_pct"] == Decimal("-25")
        assert [r["classification"] for r in history["rows"]] == [
            "BACKGROUND",
            "ENTRY",
            "COUNTED",
            "COUNTED",
        ]


def test_zero_entry_behaviour_preserved(test_engine):
    with Session(test_engine) as db:
        position = _seed_position(db)
        db.add_all(
            [
                PriceEntry(
                    position_id=position.id,
                    price_date=date(2026, 1, 1),
                    price_scaled=1000000,
                    source="MANUAL",
                    is_entry=False,
                ),
                PriceEntry(
                    position_id=position.id,
                    price_date=date(2026, 1, 2),
                    price_scaled=1100000,
                    source="MANUAL",
                    is_entry=False,
                ),
            ]
        )
        db.commit()
        db.refresh(position)

        assert calculate_position_summary(position) is None
        with pytest.raises(ValueError, match="Expected exactly one entry price"):
            calculate_price_history(position.prices)


def test_competing_entry_writes_with_independent_connections(tmp_path):
    db_path, db_url = _isolated_db(tmp_path, "competing_entries.db")

    setup_engine = create_database_engine(db_url)
    try:
        Base.metadata.create_all(bind=setup_engine)
        with Session(setup_engine) as db:
            position = _seed_position(db)
            pos_id = position.id
    finally:
        setup_engine.dispose()

    def _make_engine():
        eng = create_database_engine(db_url)

        @event.listens_for(eng, "connect")
        def _set_busy_timeout(dbapi_connection, _):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA busy_timeout=5000")
            cursor.close()

        return eng

    barrier = threading.Barrier(2)
    results = []
    lock = threading.Lock()

    def _writer(price_date: date, price_scaled: int):
        eng = _make_engine()
        try:
            with Session(eng) as db:
                db.add(
                    PriceEntry(
                        position_id=pos_id,
                        price_date=price_date,
                        price_scaled=price_scaled,
                        source="MANUAL",
                        is_entry=True,
                    )
                )
                barrier.wait(timeout=5)
                try:
                    commit_transaction(db)
                    outcome = "committed"
                except IntegrityError:
                    outcome = "integrity_error"
                with lock:
                    results.append(outcome)
        finally:
            eng.dispose()

    t1 = threading.Thread(target=_writer, args=(date(2026, 1, 1), 1000000))
    t2 = threading.Thread(target=_writer, args=(date(2026, 1, 2), 1100000))
    t1.start()
    t2.start()
    t1.join(timeout=10)
    t2.join(timeout=10)

    assert sorted(results) == ["committed", "integrity_error"]

    verify_engine = create_database_engine(db_url)
    try:
        with Session(verify_engine) as db:
            entry_rows = (
                db.query(PriceEntry)
                .filter_by(position_id=pos_id, is_entry=True)
                .all()
            )
            assert len(entry_rows) == 1
    finally:
        verify_engine.dispose()
