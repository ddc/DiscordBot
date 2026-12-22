"""bot_configs_game

Revision ID: 0012
Revises: 0011

"""

import sqlalchemy as sa
from alembic import op
from collections.abc import Sequence

revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("bot_configs", sa.Column[str]("game", sa.String(), nullable=True))


def downgrade() -> None:
    op.drop_column("bot_configs", "game")
