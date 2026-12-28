
"""add unique price entry per position date

Revision ID: f0c1ff262c6a
Revises: 938f246ab918
Create Date: 2026-12-27 12:23:52.883126

"""

from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'f0c1ff262c6a'
down_revision: Union[str, Sequence[str], None] = '938f246ab918'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add a unique constraint using SQLite batch mode."""

    with op.batch_alter_table("price_entry") as batch_op:
        batch_op.create_unique_constraint(
            "uq_price_entry_position_date",
            ["position_id", "price_date"]
        )


def downgrade() -> None:
    """Remove the unique constraint using SQLite batch mode."""

    with op.batch_alter_table("price_entry") as batch_op:
        batch_op.drop_constraint(
            "uq_price_entry_position_date",
            type_="unique"
        )
