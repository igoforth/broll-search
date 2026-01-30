"""drop scene_clip_path

Revision ID: 7ebeb290bd29
Revises: b2c3d4e5f6a7
Create Date: 2026-01-30 13:19:39.973694

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "7ebeb290bd29"
down_revision: Union[str, None] = "b2c3d4e5f6a7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_column("scenes", "scene_clip_path")


def downgrade() -> None:
    op.add_column("scenes", sa.Column("scene_clip_path", sa.TEXT(), nullable=True))
