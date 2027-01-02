from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.config import DATABASE_URL, is_sqlite_url


def enable_sqlite_foreign_keys(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def create_database_engine(database_url: str):
    if is_sqlite_url(database_url):
        db_engine = create_engine(
            database_url,
            connect_args={"check_same_thread": False}
        )
        event.listen(
            db_engine,
            "connect",
            enable_sqlite_foreign_keys
        )
        return db_engine

    return create_engine(database_url)


engine = create_database_engine(DATABASE_URL)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()