"""drop encoded_path from videos

Revision ID: c9a032303b01
Revises: 4cabf65102d8
Create Date: 2026-02-01 16:22:19.559196

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'c9a032303b01'
down_revision: Union[str, None] = '4cabf65102d8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_column('videos', 'encoded_path')


def downgrade() -> None:
    op.add_column('videos', sa.Column('encoded_path', sa.TEXT(), nullable=True))
