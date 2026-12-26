"""battery of the stations"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "7d27f1e7986c"
down_revision: str | None = "939d8eac83f3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "stations", sa.Column("battery", sa.Double(), server_default="100", nullable=False)
    )


def downgrade() -> None:
    op.drop_column("stations", "battery")
