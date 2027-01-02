"""add unique entry price per position

Revision ID: a7c4e91f2b30
Revises: f0c1ff262c6a
Create Date: 2027-01-02 10:36:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "a7c4e91f2b30"
down_revision: Union[str, Sequence[str], None] = "f0c1ff262c6a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

INDEX_NAME = "uq_price_entry_one_entry_per_position"
SUPPORTED_ENTRY_PREDICATES = {
    "sqlite": "is_entry = 1",
    "postgresql": "is_entry IS TRUE",
}


def _get_supported_dialect() -> str:
    dialect_name = op.get_context().dialect.name
    if dialect_name not in SUPPORTED_ENTRY_PREDICATES:
        raise NotImplementedError(
            f"Unsupported dialect '{dialect_name}' for partial unique index "
            f"'{INDEX_NAME}'. Supported dialects: "
            f"{', '.join(sorted(SUPPORTED_ENTRY_PREDICATES))}."
        )
    return dialect_name


def upgrade() -> None:
    """Enforce at most one is_entry=True price entry per position."""
    dialect_name = _get_supported_dialect()
    context = op.get_context()

    # In online mode, fail fast if duplicate entry rows already exist.
    # Never delete, demote, or modify existing records automatically.
    if not context.as_sql:
        predicate = SUPPORTED_ENTRY_PREDICATES[dialect_name]
        duplicates = op.get_bind().execute(
            sa.text(
                f"SELECT position_id, COUNT(*) AS entry_count "
                f"FROM price_entry "
                f"WHERE {predicate} "
                f"GROUP BY position_id "
                f"HAVING COUNT(*) > 1 "
                f"ORDER BY position_id"
            )
        ).fetchall()

        if duplicates:
            summary = ", ".join(
                f"position_id={row[0]} (count={row[1]})"
                for row in duplicates
            )
            raise RuntimeError(
                f"Cannot create partial unique index '{INDEX_NAME}': "
                f"duplicate entry prices exist for {summary}. "
                f"Resolve duplicates manually before retrying migration."
            )

    op.create_index(
        INDEX_NAME,
        "price_entry",
        ["position_id"],
        unique=True,
        sqlite_where=sa.text(SUPPORTED_ENTRY_PREDICATES["sqlite"]),
        postgresql_where=sa.text(SUPPORTED_ENTRY_PREDICATES["postgresql"]),
    )


def downgrade() -> None:
    """Remove only the partial unique index for entry prices."""
    _get_supported_dialect()

    op.drop_index(
        INDEX_NAME,
        table_name="price_entry",
    )
