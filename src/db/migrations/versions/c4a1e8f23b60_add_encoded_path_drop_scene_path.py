"""add encoded_path to videos, drop scene_path from scenes

Revision ID: c4a1e8f23b60
Revises: 7ebeb290bd29
Create Date: 2026-01-30

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "c4a1e8f23b60"
down_revision: Union[str, None] = "7ebeb290bd29"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("videos", sa.Column("encoded_path", sa.TEXT(), nullable=True))
    op.drop_column("scenes", "scene_path")


def downgrade() -> None:
    op.add_column("scenes", sa.Column("scene_path", sa.TEXT(), nullable=True))
    op.drop_column("videos", "encoded_path")
