import sys
from pathlib import Path
from logging.config import fileConfig

from alembic import context

from sqlalchemy import pool

# Add the backend directory to Python's import path
backend_path = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(backend_path))

# Import the shared database configuration
from app.config import escape_alembic_url
from app.database.base import Base
from app.database.connection import DATABASE_URL, engine

# Import all models so SQLAlchemy registers their tables
from app.models import instrument, position, price_entry


# Alembic configuration
config = context.config

# Configure logging
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Use the same database URL as our application, escaping '%' for configparser
config.set_main_option("sqlalchemy.url", escape_alembic_url(DATABASE_URL))

# Tell Alembic about our SQLAlchemy models
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")

    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()