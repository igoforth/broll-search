"""add_video_metadata

Revision ID: 4cabf65102d8
Revises: d5b2e9f34c71
Create Date: 2026-02-01 10:23:31.233392

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '4cabf65102d8'
down_revision: Union[str, None] = 'd5b2e9f34c71'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('videos', sa.Column('title', sa.Text(), nullable=True))
    op.add_column('videos', sa.Column('year', sa.Integer(), nullable=True))
    op.add_column('videos', sa.Column('genre', sa.Text(), nullable=True))
    op.add_column('videos', sa.Column('description', sa.Text(), nullable=True))
    op.add_column('videos', sa.Column('show_name', sa.Text(), nullable=True))
    op.add_column('videos', sa.Column('season_number', sa.Integer(), nullable=True))
    op.add_column('videos', sa.Column('episode_number', sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column('videos', 'episode_number')
    op.drop_column('videos', 'season_number')
    op.drop_column('videos', 'show_name')
    op.drop_column('videos', 'description')
    op.drop_column('videos', 'genre')
    op.drop_column('videos', 'year')
    op.drop_column('videos', 'title')
